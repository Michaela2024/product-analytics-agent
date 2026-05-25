import sqlite3

conn = sqlite3.connect('product_analytics.db')
cursor = conn.cursor()

# Check enterprise vs SMB churn rates
print("=== Churn by segment ===")
cursor.execute('''
    SELECT segment, 
           COUNT(*) as total,
           SUM(CASE WHEN status = 'churned' THEN 1 ELSE 0 END) as churned,
           ROUND(100.0 * SUM(CASE WHEN status = 'churned' THEN 1 ELSE 0 END) / COUNT(*), 1) as churn_pct
    FROM users 
    GROUP BY segment
''')
for row in cursor.fetchall():
    print(f"  {row[0]}: {row[3]}% churned ({row[2]}/{row[1]})")

# Check recent activation drop
print("\n=== Activation rates ===")
cursor.execute('''
    SELECT 
        CASE WHEN julianday('2026-05-25') - julianday(u.signup_date) <= 14 THEN 'last_2_weeks'
             ELSE 'before_that' END as period,
        COUNT(DISTINCT u.id) as signups,
        COUNT(DISTINCT f.user_id) as activated
    FROM users u
    LEFT JOIN funnel_steps f ON u.id = f.user_id AND f.step_name = 'activation'
    GROUP BY period
''')
for row in cursor.fetchall():
    rate = round(100 * row[2] / row[1], 1) if row[1] > 0 else 0
    print(f"  {row[0]}: {rate}% activated ({row[2]}/{row[1]})")

conn.close()