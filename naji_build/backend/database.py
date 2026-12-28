import sqlite3
from pathlib import Path

DATA_DIR = Path("/data")
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "naji.db"

def connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS launch_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            launched INTEGER NOT NULL DEFAULT 0,
            launched_at INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            device_token TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL DEFAULT 'کاربر ناجی',
            avatar TEXT NOT NULL DEFAULT '',
            nobi INTEGER NOT NULL DEFAULT 0,
            plus_until INTEGER NOT NULL DEFAULT 0,
            theme TEXT NOT NULL DEFAULT 'default',
            created_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            avatar TEXT NOT NULL DEFAULT '',
            owner_id TEXT,
            discoverable INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL,
            FOREIGN KEY(owner_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS chat_members (
            chat_id INTEGER NOT NULL,
            user_id TEXT NOT NULL,
            joined_at INTEGER NOT NULL,
            PRIMARY KEY(chat_id, user_id),
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            sender_id TEXT NOT NULL,
            body TEXT NOT NULL,
            message_type TEXT NOT NULL DEFAULT 'text',
            sender_is_admin INTEGER NOT NULL DEFAULT 0,
            amount INTEGER NOT NULL DEFAULT 0,
            reply_to INTEGER,
            created_at INTEGER NOT NULL,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(sender_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS user_blocks (
            blocker_id TEXT NOT NULL, blocked_id TEXT NOT NULL, created_at INTEGER NOT NULL,
            PRIMARY KEY(blocker_id, blocked_id),
            FOREIGN KEY(blocker_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(blocked_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS hidden_chats (
            user_id TEXT NOT NULL, chat_id INTEGER NOT NULL, hidden_at INTEGER NOT NULL,
            PRIMARY KEY(user_id, chat_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS group_transfer_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
            from_user_id TEXT NOT NULL, to_user_id TEXT NOT NULL,
            management_chat_id INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
            created_at INTEGER NOT NULL, decided_at INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(from_user_id) REFERENCES users(id),
            FOREIGN KEY(to_user_id) REFERENCES users(id),
            FOREIGN KEY(management_chat_id) REFERENCES chats(id)
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            product_key TEXT NOT NULL,
            product_name TEXT NOT NULL,
            price INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            support_chat_id INTEGER NOT NULL,
            created_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(support_chat_id) REFERENCES chats(id)
        );
        CREATE TABLE IF NOT EXISTS wheel_claims (
            user_id TEXT PRIMARY KEY,
            claimed_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS user_bans (
            user_id TEXT PRIMARY KEY,
            banned_until INTEGER NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            created_at INTEGER NOT NULL,
            banned_by TEXT NOT NULL DEFAULT '',
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS group_bans (
            chat_id INTEGER PRIMARY KEY,
            banned_until INTEGER NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            created_at INTEGER NOT NULL,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS admin_users (
            user_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'pending',
            password_hash TEXT NOT NULL DEFAULT '',
            created_at INTEGER NOT NULL,
            activated_at INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS owned_themes (
            user_id TEXT NOT NULL, theme TEXT NOT NULL, purchased_at INTEGER NOT NULL,
            PRIMARY KEY(user_id, theme), FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS message_reactions (
            message_id INTEGER NOT NULL, user_id TEXT NOT NULL, reaction TEXT NOT NULL,
            created_at INTEGER NOT NULL, PRIMARY KEY(message_id,user_id),
            FOREIGN KEY(message_id) REFERENCES messages(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS pinned_messages (
            chat_id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL, pinned_by TEXT NOT NULL, pinned_at INTEGER NOT NULL,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(message_id) REFERENCES messages(id) ON DELETE CASCADE,
            FOREIGN KEY(pinned_by) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS user_presence (
            user_id TEXT PRIMARY KEY, last_seen INTEGER NOT NULL, online INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS message_reads (
            message_id INTEGER NOT NULL, user_id TEXT NOT NULL, read_at INTEGER NOT NULL,
            PRIMARY KEY(message_id,user_id),
            FOREIGN KEY(message_id) REFERENCES messages(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS message_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER NOT NULL, chat_id INTEGER NOT NULL,
            reporter_id TEXT NOT NULL, reported_user_id TEXT NOT NULL,
            message_body TEXT NOT NULL, message_type TEXT NOT NULL,
            reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
            created_at INTEGER NOT NULL, resolved_at INTEGER NOT NULL DEFAULT 0,
            resolved_by TEXT NOT NULL DEFAULT '',
            UNIQUE(message_id, reporter_id),
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(reporter_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(reported_user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS user_ban_owned_groups (
            user_id TEXT NOT NULL, chat_id INTEGER NOT NULL,
            had_prior_ban INTEGER NOT NULL DEFAULT 0,
            prior_banned_until INTEGER NOT NULL DEFAULT 0,
            prior_reason TEXT NOT NULL DEFAULT '',
            prior_created_at INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(user_id, chat_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_message_reports_status ON message_reports(status, created_at);
        CREATE TABLE IF NOT EXISTS message_reactions (
            message_id INTEGER NOT NULL, user_id TEXT NOT NULL, reaction TEXT NOT NULL,
            created_at INTEGER NOT NULL, PRIMARY KEY(message_id,user_id),
            FOREIGN KEY(message_id) REFERENCES messages(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS pinned_messages (
            chat_id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL, pinned_by TEXT NOT NULL, pinned_at INTEGER NOT NULL,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(message_id) REFERENCES messages(id) ON DELETE CASCADE,
            FOREIGN KEY(pinned_by) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS user_presence (
            user_id TEXT PRIMARY KEY, last_seen INTEGER NOT NULL, online INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS message_reads (
            message_id INTEGER NOT NULL, user_id TEXT NOT NULL, read_at INTEGER NOT NULL,
            PRIMARY KEY(message_id,user_id),
            FOREIGN KEY(message_id) REFERENCES messages(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id, id);
        CREATE INDEX IF NOT EXISTS idx_members_user ON chat_members(user_id);
        """)
        # A database that already contains users is treated as previously launched.
        existing_users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        db.execute(
            "INSERT OR IGNORE INTO launch_state(id, launched, launched_at) VALUES(1, ?, 0)",
            (1 if existing_users else 0,)
        )
        # Safe migrations for databases created by earlier NAJI versions.
        message_columns = {row[1] for row in db.execute("PRAGMA table_info(messages)").fetchall()}
        if "sender_is_admin" not in message_columns:
            db.execute("ALTER TABLE messages ADD COLUMN sender_is_admin INTEGER NOT NULL DEFAULT 0")
        if "reply_to" not in message_columns:
            db.execute("ALTER TABLE messages ADD COLUMN reply_to INTEGER")
        ban_columns = {row[1] for row in db.execute("PRAGMA table_info(user_bans)").fetchall()}
        if "banned_by" not in ban_columns:
            db.execute("ALTER TABLE user_bans ADD COLUMN banned_by TEXT NOT NULL DEFAULT ''")
        if "original_name" not in ban_columns:
            db.execute("ALTER TABLE user_bans ADD COLUMN original_name TEXT NOT NULL DEFAULT ''")
        if "original_avatar" not in ban_columns:
            db.execute("ALTER TABLE user_bans ADD COLUMN original_avatar TEXT NOT NULL DEFAULT ''")
