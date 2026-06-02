import sqlite3
import random
from datetime import datetime, timedelta

DB_NAME = "product_analytics.db"

def create_tables(conn):
    cursor = conn.cursor()
    cursor.executescript('''
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS events;
        DROP TABLE IF EXISTS funnel_steps;
        DROP TABLE IF EXISTS subscriptions;

        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            email TEXT,
            signup_date TEXT,
            subscription_tier TEXT,
            segment TEXT,
            status TEXT
        );

        CREATE TABLE events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            event_type TEXT,
            feature_name TEXT,
            timestamp TEXT
        );

        CREATE TABLE funnel_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            step_name TEXT,
            completed_at TEXT
        );

        CREATE TABLE subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            tier TEXT,
            started_at TEXT,
            ended_at TEXT,
            churn_reason TEXT
        );
    ''')
    conn.commit()

def generate_users(conn, num_users=2000):
    cursor = conn.cursor()
    
    segments = ['smb', 'mid-market', 'enterprise']
    segment_weights = [0.6, 0.25, 0.15]
    
    tiers = ['free', 'starter', 'pro', 'enterprise']
    
    start_date = datetime(2025, 1, 1)
    
    users = []
    for i in range(1, num_users + 1):
        segment = random.choices(segments, weights=segment_weights)[0]
        
        # Enterprise users more likely to be on higher tiers
        if segment == 'enterprise':
            tier = random.choices(tiers, weights=[0.1, 0.1, 0.3, 0.5])[0]
        elif segment == 'mid-market':
            tier = random.choices(tiers, weights=[0.2, 0.3, 0.35, 0.15])[0]
        else:
            tier = random.choices(tiers, weights=[0.5, 0.3, 0.15, 0.05])[0]
        
        days_offset = random.randint(0, 510)
        signup_date = start_date + timedelta(days=days_offset)
        if signup_date > datetime(2026, 5, 25):
            signup_date = datetime(2026, 5, 25) - timedelta(days=random.randint(0, 30))
        
        # Enterprise users churn less - this is a pattern the agent should find
        if segment == 'enterprise':
            status = random.choices(['active', 'churned'], weights=[0.85, 0.15])[0]
        else:
            status = random.choices(['active', 'churned'], weights=[0.65, 0.35])[0]
        
        email = f"user{i}@example.com"
        
        users.append((i, email, signup_date.strftime('%Y-%m-%d'), tier, segment, status))
    
    cursor.executemany('INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)', users)
    conn.commit()
    print(f"Generated {num_users} users")

def generate_events(conn, num_users=2000):
    cursor = conn.cursor()
    
    features = ['dashboard', 'reports', 'integrations', 'collaboration', 'ai_assistant']
    event_types = ['login', 'feature_used', 'page_viewed', 'file_uploaded', 'invite_sent']
    
    events = []
    
    for user_id in range(1, num_users + 1):
        # Each user generates between 10 and 80 events
        num_events = random.randint(10, 80)
        
        # Get this user's signup date to only create events after it
        cursor.execute('SELECT signup_date, status FROM users WHERE id = ?', (user_id,))
        signup_date_str, status = cursor.fetchone()
        signup_date = datetime.strptime(signup_date_str, '%Y-%m-%d')
        
        # Churned users stop generating events earlier
        if status == 'churned':
            max_days = random.randint(30, 180)
        else:
            max_days = (datetime(2026, 5, 25) - signup_date).days
        
        if max_days <= 0:
            max_days = 7
        
        for _ in range(num_events):
            days_after_signup = random.randint(0, max_days)
            event_date = signup_date + timedelta(days=days_after_signup)
            hour = random.randint(8, 22)
            minute = random.randint(0, 59)
            event_date = event_date.replace(hour=hour, minute=minute)
            if event_date > datetime(2026, 5, 25):
                continue
            
            event_type = random.choice(event_types)
            
            # ai_assistant is the feature with accelerating adoption
            if event_date > datetime(2026, 3, 1):
                feature = random.choices(features, weights=[0.2, 0.2, 0.15, 0.15, 0.3])[0]
            else:
                feature = random.choices(features, weights=[0.25, 0.25, 0.2, 0.2, 0.1])[0]
            
            events.append((user_id, event_type, feature, event_date.strftime('%Y-%m-%d %H:%M:%S')))
    
    cursor.executemany('INSERT INTO events (user_id, event_type, feature_name, timestamp) VALUES (?, ?, ?, ?)', events)
    conn.commit()
    print(f"Generated {len(events)} events")

def generate_funnel_steps(conn, num_users=2000):
    cursor = conn.cursor()
    
    steps = ['signup', 'activation', 'first_value', 'converted']
    
    funnel_data = []
    
    for user_id in range(1, num_users + 1):
        cursor.execute('SELECT signup_date, segment FROM users WHERE id = ?', (user_id,))
        signup_date_str, segment = cursor.fetchone()
        signup_date = datetime.strptime(signup_date_str, '%Y-%m-%d')
        
        # Everyone completes signup
        funnel_data.append((user_id, 'signup', signup_date.strftime('%Y-%m-%d %H:%M:%S')))
        
        # Activation: drop rate depends on signup date
        # Recent signups (last 2 weeks) have worse activation - this is the seeded anomaly
        days_ago = (datetime(2026, 5, 25) - signup_date).days
        
        if days_ago <= 14:
            activation_chance = 0.45  # Something broke recently
        elif segment == 'enterprise':
            activation_chance = 0.80
        else:
            activation_chance = 0.65
        
        if random.random() < activation_chance:
            activated = signup_date + timedelta(days=random.randint(1, 5))
            funnel_data.append((user_id, 'activation', activated.strftime('%Y-%m-%d %H:%M:%S')))
        else:
            continue  # Didn't activate, skip remaining steps
        
        # First value
        if random.random() < 0.55:
            first_value = activated + timedelta(days=random.randint(1, 14))
            funnel_data.append((user_id, 'first_value', first_value.strftime('%Y-%m-%d %H:%M:%S')))
        else:
            continue
        
        # Converted to paid
        if random.random() < 0.30:
            converted = first_value + timedelta(days=random.randint(3, 30))
            funnel_data.append((user_id, 'converted', converted.strftime('%Y-%m-%d %H:%M:%S')))
    
    cursor.executemany('INSERT INTO funnel_steps (user_id, step_name, completed_at) VALUES (?, ?, ?)', funnel_data)
    conn.commit()
    print(f"Generated {len(funnel_data)} funnel steps")

def generate_subscriptions(conn, num_users=2000):
    cursor = conn.cursor()
    
    churn_reasons = ['too_expensive', 'missing_features', 'switched_competitor', 'no_longer_needed', 'poor_support']
    
    subscriptions = []
    
    for user_id in range(1, num_users + 1):
        cursor.execute('SELECT signup_date, subscription_tier, status, segment FROM users WHERE id = ?', (user_id,))
        signup_date_str, tier, status, segment = cursor.fetchone()
        signup_date = datetime.strptime(signup_date_str, '%Y-%m-%d')
        
        if tier == 'free':
            continue  # Free users don't have subscriptions
        
        started_at = signup_date + timedelta(days=random.randint(1, 30))
        
        if status == 'churned':
            duration = random.randint(30, 270)
            ended_at = started_at + timedelta(days=duration)
            
            # SMB users churn for price, enterprise for missing features
            if segment == 'smb':
                reason = random.choices(churn_reasons, weights=[0.35, 0.2, 0.2, 0.15, 0.1])[0]
            else:
                reason = random.choices(churn_reasons, weights=[0.1, 0.35, 0.25, 0.15, 0.15])[0]
            
            subscriptions.append((user_id, tier, started_at.strftime('%Y-%m-%d'), ended_at.strftime('%Y-%m-%d'), reason))
        else:
            subscriptions.append((user_id, tier, started_at.strftime('%Y-%m-%d'), None, None))
    
    cursor.executemany('INSERT INTO subscriptions (user_id, tier, started_at, ended_at, churn_reason) VALUES (?, ?, ?, ?, ?)', subscriptions)
    conn.commit()
    print(f"Generated {len(subscriptions)} subscriptions")

def generate_subscriptions(conn, num_users=2000):
    cursor = conn.cursor()
    
    churn_reasons = ['too_expensive', 'missing_features', 'switched_competitor', 'no_longer_needed', 'poor_support']
    
    subscriptions = []
    
    for user_id in range(1, num_users + 1):
        cursor.execute('SELECT signup_date, subscription_tier, status, segment FROM users WHERE id = ?', (user_id,))
        signup_date_str, tier, status, segment = cursor.fetchone()
        signup_date = datetime.strptime(signup_date_str, '%Y-%m-%d')
        
        if tier == 'free':
            continue  # Free users don't have subscriptions
        
        started_at = signup_date + timedelta(days=random.randint(1, 30))
        
        if status == 'churned':
            duration = random.randint(30, 270)
            ended_at = started_at + timedelta(days=duration)
            
            # SMB users churn for price, enterprise for missing features
            if segment == 'smb':
                reason = random.choices(churn_reasons, weights=[0.35, 0.2, 0.2, 0.15, 0.1])[0]
            else:
                reason = random.choices(churn_reasons, weights=[0.1, 0.35, 0.25, 0.15, 0.15])[0]
            
            subscriptions.append((user_id, tier, started_at.strftime('%Y-%m-%d'), ended_at.strftime('%Y-%m-%d'), reason))
        else:
            subscriptions.append((user_id, tier, started_at.strftime('%Y-%m-%d'), None, None))
    
    cursor.executemany('INSERT INTO subscriptions (user_id, tier, started_at, ended_at, churn_reason) VALUES (?, ?, ?, ?, ?)', subscriptions)
    conn.commit()
    print(f"Generated {len(subscriptions)} subscriptions")

if __name__ == '__main__':
    conn = sqlite3.connect(DB_NAME)
    create_tables(conn)
    generate_users(conn)
    generate_events(conn)
    generate_funnel_steps(conn)
    generate_subscriptions(conn)
    conn.close()
    print(f"Database created: {DB_NAME}")