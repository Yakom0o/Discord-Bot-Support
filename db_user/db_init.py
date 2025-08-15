import aiosqlite
import os
import sys
import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import settings

async def init_db():
    async with aiosqlite.connect(settings.DB_PATH) as db:
        await db.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT,
            joined_at TEXT,
            created_at TEXT,
            rejoins INTEGER DEFAULT 0,
            rejections INTEGER DEFAULT 0,
            last_device TEXT DEFAULT 'Unknown',
            last_status TEXT DEFAULT 'Unknown'
        )
        ''')
        
        await db.execute('''
        CREATE TABLE IF NOT EXISTS verification_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            verifier_id INTEGER,
            action TEXT,
            timestamp TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        ''')
        
        await db.execute('''
        CREATE TABLE IF NOT EXISTS twin_accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            twin_id INTEGER,
            relationship_type TEXT,
            added_at TEXT,
            added_by INTEGER,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (twin_id) REFERENCES users (id)
        )
        ''')
        
        await db.execute('''
        CREATE TABLE IF NOT EXISTS support_voice_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            channel_id INTEGER,
            joined_at TEXT,
            left_at TEXT,
            duration_seconds INTEGER,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        ''')
        
        await db.commit()
        print("Database initialized successfully")

async def get_user_data(user_id):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM users WHERE id = ?", 
            (user_id,)
        )
        return await cursor.fetchone()

async def update_user_data(user_id, **kwargs):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id FROM users WHERE id = ?", 
            (user_id,)
        )
        user = await cursor.fetchone()
        
        if user:
            set_clause = ", ".join(f"{key} = ?" for key in kwargs.keys())
            query = f"UPDATE users SET {set_clause} WHERE id = ?"
            params = list(kwargs.values()) + [user_id]
            await db.execute(query, params)
        else:
            columns = ["id"] + list(kwargs.keys())
            placeholders = ["?"] * len(columns)
            query = f"INSERT INTO users ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
            params = [user_id] + list(kwargs.values())
            await db.execute(query, params)
        
        await db.commit()

async def increment_rejoins(user_id):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        await db.execute(
            "UPDATE users SET rejoins = rejoins + 1 WHERE id = ?", 
            (user_id,)
        )
        await db.commit()

async def increment_rejections(user_id):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        await db.execute(
            "UPDATE users SET rejections = rejections + 1 WHERE id = ?", 
            (user_id,)
        )
        await db.commit()

async def log_verification(user_id, verifier_id, action, timestamp):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        await db.execute(
            "INSERT INTO verification_log (user_id, verifier_id, action, timestamp) VALUES (?, ?, ?, ?)",
            (user_id, verifier_id, action, timestamp)
        )
        await db.commit()

async def get_twin_accounts(user_id):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT t.*, u.username 
            FROM twin_accounts t
            JOIN users u ON t.twin_id = u.id
            WHERE t.user_id = ?
            ORDER BY t.id
            """, 
            (user_id,)
        )
        return await cursor.fetchall()
        
async def add_twin_account(user_id, twin_id, relationship_type, added_by):
    timestamp = datetime.datetime.now().isoformat()
    
    async with aiosqlite.connect(settings.DB_PATH) as db:
        cursor = await db.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not await cursor.fetchone():
            await db.execute(
                "INSERT INTO users (id) VALUES (?)",
                (user_id,)
            )
            
        cursor = await db.execute("SELECT id FROM users WHERE id = ?", (twin_id,))
        if not await cursor.fetchone():
            await db.execute(
                "INSERT INTO users (id) VALUES (?)",
                (twin_id,)
            )
        
        cursor = await db.execute(
            "SELECT id FROM twin_accounts WHERE (user_id = ? AND twin_id = ?) OR (user_id = ? AND twin_id = ?)",
            (user_id, twin_id, twin_id, user_id)
        )
        if await cursor.fetchone():
            return
            
        await db.execute(
            """
            INSERT INTO twin_accounts (user_id, twin_id, relationship_type, added_at, added_by) 
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, twin_id, relationship_type, timestamp, added_by)
        )
        
        reverse_type = "твинк" if relationship_type == "основа" else "основа"
        await db.execute(
            """
            INSERT INTO twin_accounts (user_id, twin_id, relationship_type, added_at, added_by) 
            VALUES (?, ?, ?, ?, ?)
            """,
            (twin_id, user_id, reverse_type, timestamp, added_by)
        )
        
        await db.commit()

async def remove_twin_account(user_id, twin_number):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT * FROM twin_accounts 
            WHERE user_id = ? 
            ORDER BY id
            LIMIT 1 OFFSET ?
            """, 
            (user_id, twin_number - 1)
        )
        twin_record = await cursor.fetchone()
        
        if not twin_record:
            return False
            
        twin_id = twin_record["twin_id"]
        
        await db.execute(
            "DELETE FROM twin_accounts WHERE (user_id = ? AND twin_id = ?) OR (user_id = ? AND twin_id = ?)",
            (user_id, twin_id, twin_id, user_id)
        )
        
        await db.commit()
        return True

async def log_voice_join(user_id, channel_id):
    timestamp = datetime.datetime.now().isoformat()
    async with aiosqlite.connect(settings.DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO support_voice_sessions (user_id, channel_id, joined_at)
            VALUES (?, ?, ?)
            """,
            (user_id, channel_id, timestamp)
        )
        await db.commit()

async def log_voice_leave(user_id, channel_id):
    timestamp = datetime.datetime.now().isoformat()
    now = datetime.datetime.now()
    
    async with aiosqlite.connect(settings.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        cursor = await db.execute(
            """
            SELECT * FROM support_voice_sessions
            WHERE user_id = ? AND channel_id = ? AND left_at IS NULL
            ORDER BY joined_at DESC
            LIMIT 1
            """,
            (user_id, channel_id)
        )
        
        session = await cursor.fetchone()
        if session:
            joined_at = datetime.datetime.fromisoformat(session["joined_at"])
            duration_seconds = int((now - joined_at).total_seconds())
            
            await db.execute(
                """
                UPDATE support_voice_sessions
                SET left_at = ?, duration_seconds = ?
                WHERE id = ?
                """,
                (timestamp, duration_seconds, session["id"])
            )
            
            await db.commit()
            return duration_seconds
        
        return 0

async def get_support_stats(user_id):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        today = datetime.datetime.now()
        week_start = today - datetime.timedelta(days=today.weekday())
        week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start_iso = week_start.isoformat()
        
        next_week = week_start + datetime.timedelta(days=7)
        
        week_start_str = week_start.strftime("%d.%m.%Y")
        next_week_str = next_week.strftime("%d.%m.%Y")
        
        weekly_activity = [0] * 7
        
        cursor = await db.execute('''
            SELECT strftime('%w', joined_at) as day_of_week, SUM(duration_seconds) as total_duration
            FROM support_voice_sessions 
            WHERE user_id = ? AND joined_at >= ? AND duration_seconds IS NOT NULL
            GROUP BY day_of_week
        ''', (user_id, week_start_iso))
        
        voice_rows = await cursor.fetchall()
        for row in voice_rows:
            day_idx = (int(row[0]) - 1) % 7
            duration = row[1] or 0
            weekly_activity[day_idx] = duration
        
        cursor = await db.execute('''
            SELECT COUNT(*) 
            FROM verification_log 
            WHERE verifier_id = ? AND timestamp >= ? AND action IN ('male_verified', 'female_verified')
        ''', (user_id, week_start_iso))
        
        verification_count = (await cursor.fetchone())[0]
        
        cursor = await db.execute('''
            SELECT COUNT(*) 
            FROM verification_log 
            WHERE verifier_id = ? AND timestamp >= ? AND action = 'rejected'
        ''', (user_id, week_start_iso))
        
        rejection_count = (await cursor.fetchone())[0]
        
        weekly_total_seconds = sum(weekly_activity)
        
        return {
            "weekly_activity": weekly_activity,
            "weekly_total_seconds": weekly_total_seconds,
            "verification_count": verification_count,
            "rejection_count": rejection_count,
            "week_start": week_start_str,
            "next_reset": next_week_str
        }

async def get_day_support_stats(user_id, day_idx):
    async with aiosqlite.connect(settings.DB_PATH) as db:
        today = datetime.datetime.now()
        week_start = today - datetime.timedelta(days=today.weekday())
        week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
        
        day_date = week_start + datetime.timedelta(days=day_idx)
        next_day = day_date + datetime.timedelta(days=1)
        day_date_iso = day_date.isoformat()
        next_day_iso = next_day.isoformat()
        
        cursor = await db.execute('''
            SELECT COUNT(*) 
            FROM verification_log 
            WHERE verifier_id = ? 
            AND timestamp >= ? 
            AND timestamp < ?
            AND action IN ('male_verified', 'female_verified')
        ''', (user_id, day_date_iso, next_day_iso))
        
        verification_count = (await cursor.fetchone())[0]
        
        cursor = await db.execute('''
            SELECT COUNT(*) 
            FROM verification_log 
            WHERE verifier_id = ? 
            AND timestamp >= ? 
            AND timestamp < ?
            AND action = 'rejected'
        ''', (user_id, day_date_iso, next_day_iso))
        
        rejection_count = (await cursor.fetchone())[0]
        
        return {
            "verification_count": verification_count,
            "rejection_count": rejection_count,
            "date": day_date.strftime("%d.%m.%Y")
        } 