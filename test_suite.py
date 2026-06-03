import sqlite3
import json
from datetime import datetime

DB_NAME = "product_analytics.db"

passed = 0
failed = 0

def test(name, condition, detail=""):
    global passed, failed
    if condition:
        print(f"  PASS: {name}")
        passed += 1
    else:
        print(f"  FAIL: {name} - {detail}")
        failed += 1


# === DATA QUALITY TESTS ===
print("\n=== Data Quality ===")

conn = sqlite3.connect(DB_NAME)
cursor = conn.cursor()

# No future signup dates
cursor.execute("SELECT MAX(signup_date) FROM users")
max_signup = cursor.fetchone()[0]
test("No future signup dates", max_signup <= "2026-05-25", f"Max: {max_signup}")

# No future event dates
cursor.execute("SELECT MAX(timestamp) FROM events")
max_event = cursor.fetchone()[0]
test("No future event dates", max_event <= "2026-05-25 23:59:59", f"Max: {max_event}")

# Expected number of users
cursor.execute("SELECT COUNT(*) FROM users")
user_count = cursor.fetchone()[0]
test("User count is 2000", user_count == 2000, f"Got: {user_count}")

# Events in expected range
cursor.execute("SELECT COUNT(*) FROM events")
event_count = cursor.fetchone()[0]
test("Event count between 40000-100000", 40000 <= event_count <= 100000, f"Got: {event_count}")

# All segments present
cursor.execute("SELECT DISTINCT segment FROM users ORDER BY segment")
segments = [r[0] for r in cursor.fetchall()]
test("All segments present", segments == ["enterprise", "mid-market", "smb"], f"Got: {segments}")

# All statuses present
cursor.execute("SELECT DISTINCT status FROM users ORDER BY status")
statuses = [r[0] for r in cursor.fetchall()]
test("All statuses present", statuses == ["active", "churned"], f"Got: {statuses}")

conn.close()


# === SEEDED PATTERN TESTS ===
print("\n=== Seeded Patterns ===")

conn = sqlite3.connect(DB_NAME)
cursor = conn.cursor()

# Enterprise churn lower than SMB
cursor.execute("SELECT 100.0 * SUM(CASE WHEN status='churned' THEN 1 ELSE 0 END) / COUNT(*) FROM users WHERE segment='enterprise'")
enterprise_churn = cursor.fetchone()[0]
cursor.execute("SELECT 100.0 * SUM(CASE WHEN status='churned' THEN 1 ELSE 0 END) / COUNT(*) FROM users WHERE segment='smb'")
smb_churn = cursor.fetchone()[0]
test("Enterprise churn < SMB churn", enterprise_churn < smb_churn, f"Enterprise: {enterprise_churn:.1f}%, SMB: {smb_churn:.1f}%")

# Activation drop in last 2 weeks
cursor.execute('''
    SELECT COUNT(DISTINCT f.user_id) * 100.0 / COUNT(DISTINCT u.id)
    FROM users u LEFT JOIN funnel_steps f ON u.id = f.user_id AND f.step_name = 'activation'
    WHERE julianday('2026-05-25') - julianday(u.signup_date) <= 14
''')
recent_activation = cursor.fetchone()[0]
cursor.execute('''
    SELECT COUNT(DISTINCT f.user_id) * 100.0 / COUNT(DISTINCT u.id)
    FROM users u LEFT JOIN funnel_steps f ON u.id = f.user_id AND f.step_name = 'activation'
    WHERE julianday('2026-05-25') - julianday(u.signup_date) > 14
''')
baseline_activation = cursor.fetchone()[0]
test("Recent activation < baseline by >10pp", baseline_activation - recent_activation > 10,
     f"Recent: {recent_activation:.1f}%, Baseline: {baseline_activation:.1f}%")

# AI assistant adoption accelerating
cursor.execute("SELECT COUNT(*) FROM events WHERE feature_name='ai_assistant' AND timestamp < '2026-03-01'")
before_march = cursor.fetchone()[0]
cursor.execute("SELECT COUNT(*) FROM events WHERE feature_name='ai_assistant' AND timestamp >= '2026-03-01'")
after_march = cursor.fetchone()[0]
test("AI assistant usage higher after March 2026", after_march > before_march,
     f"Before March: {before_march}, After March: {after_march}")

conn.close()


# === TOOL OUTPUT TESTS ===
print("\n=== Tool Outputs ===")

from mcp_server import query_metrics, compare_segments, detect_anomalies, get_feature_usage
from agent import generate_chart

# query_metrics returns a string with numbers
result = query_metrics("signups", "2026-01-01", "2026-05-25", "all")
test("query_metrics returns result", "Signups" in result, f"Got: {result[:80]}")

# compare_segments returns both segments
result = compare_segments("churn_rate", "enterprise", "smb")
test("compare_segments returns both segments", "enterprise" in result and "smb" in result, f"Got: {result[:80]}")

# detect_anomalies flags the activation drop
result = detect_anomalies("activation_rate", 14)
test("detect_anomalies finds activation drop", "ANOMALY" in result, f"Got: {result[:80]}")

# get_feature_usage returns data
result = get_feature_usage("ai_assistant", 6)
test("get_feature_usage returns data", "ai_assistant" in result, f"Got: {result[:80]}")

# generate_chart returns valid JSON
result = generate_chart("line", "signups")
test("generate_chart returns valid JSON", json.loads(result) is not None, f"Got: {result[:80]}")

# Chart data has no future months
chart_data = json.loads(result)
months = chart_data["data"]["months"]
test("Chart has no future months", all(m <= "2026-05" for m in months), f"Max month: {max(months)}")


# === AGENT TOOL SELECTION TESTS ===
print("\n=== Agent Tool Selection ===")

from agent import run_agent

# Test that agent picks detect_anomalies for anomaly questions
answer, tools, _ = run_agent("Are there any anomalies in activation rates?")
tool_names = [t["tool"] for t in tools]
test("Agent uses detect_anomalies for anomaly question", "detect_anomalies" in tool_names, f"Used: {tool_names}")

# Test that agent picks compare_segments for comparison questions
answer, tools, _ = run_agent("Compare churn between enterprise and smb")
tool_names = [t["tool"] for t in tools]
test("Agent uses compare_segments for comparison question", "compare_segments" in tool_names, f"Used: {tool_names}")

# Test that agent picks generate_chart for chart questions
answer, tools, _ = run_agent("Show me a chart of signups over time")
tool_names = [t["tool"] for t in tools]
test("Agent uses generate_chart for chart question", "generate_chart" in tool_names, f"Used: {tool_names}")


# === SUMMARY ===
print(f"\n{'='*40}")
print(f"Results: {passed} passed, {failed} failed out of {passed + failed} tests")
if failed == 0:
    print("All tests passed!")
else:
    print("Some tests failed - review above.")