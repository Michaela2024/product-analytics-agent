from mcp.server.fastmcp import FastMCP
from analytics import query_metrics as _qm
from analytics import compare_segments as _cs
from analytics import detect_anomalies as _da
from analytics import get_feature_usage as _gfu

mcp = FastMCP("ProductAnalytics", log_level="ERROR")

@mcp.tool(name="query_metrics", description="Query a product metric.")
def query_metrics(metric_name="signups", date_from="2026-01-01", date_to="2026-05-25", segment="all"):
    return _qm(metric_name, date_from, date_to, segment)

@mcp.tool(name="compare_segments", description="Compare a metric between two segments.")
def compare_segments(metric="churn_rate", segment_a="smb", segment_b="enterprise"):
    return _cs(metric, segment_a, segment_b)

@mcp.tool(name="detect_anomalies", description="Detect unusual changes in a metric.")
def detect_anomalies(metric="activation_rate", lookback_days=14):
    return _da(metric, lookback_days)

@mcp.tool(name="get_feature_usage", description="Get feature usage breakdown over time.")
def get_feature_usage(feature_name="all", months=6):
    return _gfu(feature_name, months)

if __name__ == "__main__":
    mcp.run(transport="stdio")