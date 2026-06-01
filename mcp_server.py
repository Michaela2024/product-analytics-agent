import sqlite3
from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP("ProductAnalytics", log_level="ERROR")

DB_NAME = "product_analytics.db"

def get_connection():
    return sqlite3.connect(DB_NAME)

@mcp.tool(
    name="query_metrics",
    description="Query a product metric for a date range, optionally filtered by segment. Available metrics: activation_rate, churn_rate, feature_usage, signups. Available segments: smb, mid-market, enterprise.",
)
def query_metrics(
    metric_name: str = Field(description="The metric to query: activation_rate, churn_rate, feature_usage, or signups"),
    date_from: str = Field(description="Start date in YYYY-MM-DD format"),
    date_to: str = Field(description="End date in YYYY-MM-DD format"),
    segment: str = Field(default="all", description="User segment to filter by: smb, mid-market, enterprise, or all"),
):
    conn = get_connection()
    cursor = conn.cursor()

    if metric_name == "signups":
        query = "SELECT COUNT(*) FROM users WHERE signup_date BETWEEN ? AND ?"
        params = [date_from, date_to]
        if segment != "all":
            query += " AND segment = ?"
            params.append(segment)
        cursor.execute(query, params)
        result = cursor.fetchone()[0]
        conn.close()
        return f"Signups from {date_from} to {date_to} (segment: {segment}): {result}"

    elif metric_name == "churn_rate":
        base_query = "SELECT COUNT(*) FROM users WHERE signup_date <= ?"
        churned_query = "SELECT COUNT(*) FROM users WHERE status = 'churned' AND signup_date <= ?"
        params = [date_to]
        if segment != "all":
            base_query += " AND segment = ?"
            churned_query += " AND segment = ?"
            params.append(segment)
        cursor.execute(base_query, params)
        total = cursor.fetchone()[0]
        cursor.execute(churned_query, params)
        churned = cursor.fetchone()[0]
        conn.close()
        rate = round(100 * churned / total, 1) if total > 0 else 0
        return f"Churn rate as of {date_to} (segment: {segment}): {rate}% ({churned}/{total})"

    conn.close()
    return f"Metric '{metric_name}' not yet implemented"

@mcp.tool(
    name="compare_segments",
    description="Compare a metric between two user segments. Available metrics: churn_rate, signups, feature_usage. Available segments: smb, mid-market, enterprise.",
)
def compare_segments(
    metric: str = Field(description="The metric to compare: churn_rate, signups, or feature_usage"),
    segment_a: str = Field(description="First segment: smb, mid-market, or enterprise"),
    segment_b: str = Field(description="Second segment: smb, mid-market, or enterprise"),
):
    conn = get_connection()
    cursor = conn.cursor()

    results = {}
    for segment in [segment_a, segment_b]:
        if metric == "churn_rate":
            cursor.execute("SELECT COUNT(*) FROM users WHERE segment = ?", (segment,))
            total = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM users WHERE segment = ? AND status = 'churned'", (segment,))
            churned = cursor.fetchone()[0]
            results[segment] = f"{round(100 * churned / total, 1)}% ({churned}/{total})" if total > 0 else "No data"
        elif metric == "signups":
            cursor.execute("SELECT COUNT(*) FROM users WHERE segment = ?", (segment,))
            results[segment] = cursor.fetchone()[0]
        elif metric == "feature_usage":
            cursor.execute("SELECT feature_name, COUNT(*) as count FROM events WHERE user_id IN (SELECT id FROM users WHERE segment = ?) GROUP BY feature_name ORDER BY count DESC", (segment,))
            rows = cursor.fetchall()
            results[segment] = ", ".join([f"{row[0]}: {row[1]}" for row in rows])

    conn.close()
    return f"Comparison of {metric}:\n  {segment_a}: {results[segment_a]}\n  {segment_b}: {results[segment_b]}"

@mcp.tool(
    name="detect_anomalies",
    description="Detect unusual changes in a metric over a recent period compared to the historical baseline. Available metrics: activation_rate, signups, feature_usage.",
)
def detect_anomalies(
    metric: str = Field(description="The metric to check: activation_rate, signups, or feature_usage"),
    lookback_days: int = Field(default=14, description="Number of recent days to compare against the baseline"),
):
    conn = get_connection()
    cursor = conn.cursor()

    if metric == "activation_rate":
        # Recent period
        cursor.execute('''
            SELECT COUNT(DISTINCT u.id) as signups,
                   COUNT(DISTINCT f.user_id) as activated
            FROM users u
            LEFT JOIN funnel_steps f ON u.id = f.user_id AND f.step_name = 'activation'
            WHERE julianday('2026-05-25') - julianday(u.signup_date) <= ?
        ''', (lookback_days,))
        recent = cursor.fetchone()
        recent_rate = round(100 * recent[1] / recent[0], 1) if recent[0] > 0 else 0

        # Baseline (everything before the recent period)
        cursor.execute('''
            SELECT COUNT(DISTINCT u.id) as signups,
                   COUNT(DISTINCT f.user_id) as activated
            FROM users u
            LEFT JOIN funnel_steps f ON u.id = f.user_id AND f.step_name = 'activation'
            WHERE julianday('2026-05-25') - julianday(u.signup_date) > ?
        ''', (lookback_days,))
        baseline = cursor.fetchone()
        baseline_rate = round(100 * baseline[1] / baseline[0], 1) if baseline[0] > 0 else 0

        diff = round(recent_rate - baseline_rate, 1)
        status = "ANOMALY DETECTED" if abs(diff) > 10 else "Normal"

        conn.close()
        return f"{status}: Activation rate last {lookback_days} days: {recent_rate}% vs baseline: {baseline_rate}% (difference: {diff} percentage points)"

    conn.close()
    return f"Metric '{metric}' not yet implemented for anomaly detection"

@mcp.tool(
    name="get_feature_usage",
    description="Get feature usage breakdown over time. Shows how many events each feature generated per month.",
)
def get_feature_usage(
    feature_name: str = Field(default="all", description="Specific feature to analyse: dashboard, reports, integrations, collaboration, ai_assistant, or all"),
    months: int = Field(default=6, description="Number of recent months to show"),
):
    conn = get_connection()
    cursor = conn.cursor()

    if feature_name == "all":
        cursor.execute('''
            SELECT feature_name, 
                   strftime('%Y-%m', timestamp) as month,
                   COUNT(*) as count
            FROM events
            GROUP BY feature_name, month
            ORDER BY month, count DESC
        ''')
    else:
        cursor.execute('''
            SELECT feature_name,
                   strftime('%Y-%m', timestamp) as month,
                   COUNT(*) as count
            FROM events
            WHERE feature_name = ?
            GROUP BY month
            ORDER BY month
        ''', (feature_name,))

    rows = cursor.fetchall()
    conn.close()

    results = []
    for row in rows:
        results.append(f"{row[0]} | {row[1]} | {row[2]} events")

    return "Feature | Month | Events\n" + "\n".join(results)

if __name__ == "__main__":
    mcp.run(transport="stdio")