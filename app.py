import json
import streamlit as st
from agent import run_agent
import agent

st.set_page_config(page_title="Product Analytics Agent", layout="wide")
st.title("Product Analytics Agent")
st.markdown("*Ask questions about your product metrics, user segments, and feature adoption.*")

# Sidebar for tool call transparency
sidebar = st.sidebar
sidebar.title("Agent Reasoning")
sidebar.markdown("Tool calls will appear here as you ask questions.")

# Initialise conversation history in session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []
if "all_tool_calls" not in st.session_state:
    st.session_state.all_tool_calls = []

# Show example buttons when conversation is empty
if not st.session_state.messages:
    st.markdown("**Try one of these:**")
    cols = st.columns(2)
    examples = [
        "What happened to activation rates recently?",
        "Compare churn between enterprise and smb",
        "Show me a chart of ai_assistant usage over time",
        "How many signups did we get in Q1 2026?",
        "Are there any anomalies in our activation data?",
        "Compare feature usage between enterprise and smb",
    ]
    for i, example in enumerate(examples):
        if cols[i % 2].button(example, key=f"example_{i}"):
            st.session_state.example_query = example
            st.rerun()

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Check if an example button was clicked
if "example_query" in st.session_state:
    user_input = st.session_state.example_query
    del st.session_state.example_query
else:
    user_input = None

pending_input = st.chat_input("Ask about your product metrics...")
if pending_input:
    user_input = pending_input

if user_input:
    # Show user message
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Get agent response
    with st.chat_message("assistant"):
        with st.spinner("Analysing..."):
            answer, tool_calls, st.session_state.conversation_history = run_agent(
                user_input,
                st.session_state.conversation_history
            )
            st.markdown(answer)

            # Render any charts from tool calls
            for call in tool_calls:
                if call["tool"] == "generate_chart":
                    import pandas as pd
                    chart_result = agent.generate_chart(**call["input"])
                    chart_data = json.loads(chart_result)

                    if "features" in chart_data.get("data", {}):
                        for fname, fdata in chart_data["data"]["features"].items():
                            df = pd.DataFrame({"Month": pd.to_datetime(fdata["months"]), fname: fdata["values"]})
                            df = df.set_index("Month")
                            st.line_chart(df, use_container_width=True)
                    elif "months" in chart_data.get("data", {}):
                        df = pd.DataFrame({
                            "Month": pd.to_datetime(chart_data["data"]["months"]),
                            "Count": chart_data["data"]["values"]
                        })
                        df = df.set_index("Month")
                        if chart_data["chart_type"] == "bar":
                            st.bar_chart(df, use_container_width=True)
                        else:
                            st.line_chart(df, use_container_width=True)

    # Store assistant message
    st.session_state.messages.append({"role": "assistant", "content": answer})

    # Update sidebar with tool calls
    st.session_state.all_tool_calls.extend(tool_calls)

# Show all tool calls in sidebar
if st.session_state.all_tool_calls:
    sidebar.markdown("---")
    for i, call in enumerate(st.session_state.all_tool_calls):
        sidebar.markdown(f"**{i+1}. {call['tool']}**")
        sidebar.json(call["input"])