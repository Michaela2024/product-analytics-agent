import json
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

client = Anthropic()
MODEL = "claude-haiku-4-5-20251001"

# Define the tools so Claude knows what's available
TOOLS = [
    {
        "name": "query_metrics",
        "description": "Query a product metric for a date range, optionally filtered by segment. Available metrics: activation_rate, churn_rate, feature_usage, signups. Available segments: smb, mid-market, enterprise.",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {"type": "string", "description": "The metric to query: activation_rate, churn_rate, feature_usage, or signups"},
                "date_from": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
                "date_to": {"type": "string", "description": "End date in YYYY-MM-DD format"},
                "segment": {"type": "string", "description": "User segment: smb, mid-market, enterprise, or all", "default": "all"}
            },
            "required": ["metric_name", "date_from", "date_to"]
        }
    },
    {
        "name": "compare_segments",
        "description": "Compare a metric between two user segments. Available metrics: churn_rate, signups, feature_usage. Available segments: smb, mid-market, enterprise.",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric": {"type": "string", "description": "The metric to compare: churn_rate, signups, or feature_usage"},
                "segment_a": {"type": "string", "description": "First segment: smb, mid-market, or enterprise"},
                "segment_b": {"type": "string", "description": "Second segment: smb, mid-market, or enterprise"}
            },
            "required": ["metric", "segment_a", "segment_b"]
        }
    },
    {
        "name": "detect_anomalies",
        "description": "Detect unusual changes in a metric over a recent period compared to the historical baseline. Available metrics: activation_rate, signups, feature_usage.",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric": {"type": "string", "description": "The metric to check: activation_rate, signups, or feature_usage"},
                "lookback_days": {"type": "integer", "description": "Number of recent days to compare against baseline", "default": 14}
            },
            "required": ["metric"]
        }
    },
    {
        "name": "get_feature_usage",
        "description": "Get feature usage breakdown over time. Shows how many events each feature generated per month.",
        "input_schema": {
            "type": "object",
            "properties": {
                "feature_name": {"type": "string", "description": "Specific feature: dashboard, reports, integrations, collaboration, ai_assistant, or all", "default": "all"},
                "months": {"type": "integer", "description": "Number of recent months to show", "default": 6}
            },
            "required": []
        }
    }
]

# Import the actual tool functions from your MCP server
from mcp_server import query_metrics, compare_segments, detect_anomalies, get_feature_usage

# Map tool names to functions
TOOL_FUNCTIONS = {
    "query_metrics": query_metrics,
    "compare_segments": compare_segments,
    "detect_anomalies": detect_anomalies,
    "get_feature_usage": get_feature_usage,
}

SYSTEM_PROMPT = """You are a product analytics assistant. You help product leaders understand their data by querying metrics, comparing segments, detecting anomalies, and analysing feature usage. 

Today's date is 2026-05-25. When users ask about recent data, use dates relative to today. Always use lowercase for segment names (smb, mid-market, enterprise).

When answering questions, use the available tools to get real data. Don't make up numbers. If a question requires multiple tools, call them one at a time and build up your answer."""


def run_agent(user_message, conversation_history=None):
    if conversation_history is None:
        conversation_history = []

    conversation_history.append({"role": "user", "content": user_message})

    tool_calls_log = []

    while True:
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=conversation_history,
        )

        # If Claude wants to use a tool
        if response.stop_reason == "tool_use":
            # Add Claude's response to history
            conversation_history.append({"role": "assistant", "content": response.content})

            # Process each tool call
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_name = block.name
                    tool_input = block.input
                    tool_calls_log.append({"tool": tool_name, "input": tool_input})

                    # Call the actual function
                    func = TOOL_FUNCTIONS.get(tool_name)
                    if func:
                        result = func(**tool_input)
                    else:
                        result = f"Unknown tool: {tool_name}"

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result),
                    })

            conversation_history.append({"role": "user", "content": tool_results})

        # If Claude is done (no more tool calls)
        else:
            assistant_text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    assistant_text += block.text

            conversation_history.append({"role": "assistant", "content": assistant_text})
            return assistant_text, tool_calls_log, conversation_history