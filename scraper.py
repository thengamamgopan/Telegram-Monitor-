"""
Telegram Public Channel/Group Scraper
Monitors public channels for custom keywords and stores in SQLite
Requirements: pip install telethon flask flask-cors
"""

import asyncio
import sqlite3
import json
import os
from datetime import datetime
from telethon import TelegramClient, events

# ─── CONFIG ────────────────────────────────────────────────────────────────────
API_ID = os.environ.get("API_ID", "YOUR_API_ID")          # from my.telegram.org
API_HASH = os.environ.get("API_HASH", "YOUR_API_HASH")    # from my.telegram.org
SESSION_NAME = "telegram_scraper"
DB_PATH = "telegram_scraper.db"

# Channels/groups to monitor (public usernames, no @)
CHANNELS = [
    # "bbcnews",
    # "cnnbrk",
]

# Keywords to watch for (case-insensitive)
KEYWORDS = [
    # "bitcoin",
    # "breaking",
]
# ───────────────────────────────────────────────────────────────────────────────


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER,
            channel TEXT,
            sender TEXT,
            text TEXT,
            matched_keywords TEXT,
            date TEXT,
            link TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    c.execute("INSERT OR IGNORE INTO config VALUES ('keywords', ?)", (json.dumps(KEYWORDS),))
    c.execute("INSERT OR IGNORE INTO config VALUES ('channels', ?)", (json.dumps(CHANNELS),))
    conn.commit()
    conn.close()


def get_config():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT key, value FROM config")
    rows = c.fetchall()
    conn.close()
    return {row[0]: json.loads(row[1]) for row in rows}


def save_message(message_id, channel, sender, text, matched_keywords, date, link):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Check for duplicate before inserting
    c.execute("SELECT id FROM messages WHERE message_id = ? AND channel = ?", (message_id, channel))
    if c.fetchone():
        conn.close()
        return  # Skip duplicate

    c.execute("""
        INSERT INTO messages (message_id, channel, sender, text, matched_keywords, date, link)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        message_id,
        channel,
        sender,
        text,
        json.dumps(matched_keywords),
        date,
        link
    ))
    conn.commit()
    conn.close()


def find_keywords(text, keywords):
    matched = []
    text_lower = text.lower()
    for kw in keywords:
        if kw.lower() in text_lower:
            matched.append(kw)
    return matched


def clean_duplicates():
    """Remove any duplicate messages already in the DB."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        DELETE FROM messages WHERE id NOT IN (
            SELECT MIN(id) FROM messages GROUP BY message_id, channel
        )
    """)
    removed = conn.total_changes
    conn.commit()
    conn.close()
    if removed:
        print(f"[+] Removed {removed} duplicate message(s) from DB.")


async def scrape_history(client, channel_username, keywords, limit=100):
    """Scrape historical messages from a channel."""
    try:
        entity = await client.get_entity(channel_username)
        print(f"[+] Scraping history from: {channel_username}")
        count = 0
        async for message in client.iter_messages(entity, limit=limit):
            if message.text:
                matched = find_keywords(message.text, keywords)
                if matched:
                    sender = "channel"
                    date = message.date.strftime("%Y-%m-%d %H:%M:%S")
                    link = f"https://t.me/{channel_username}/{message.id}"
                    save_message(message.id, channel_username, sender, message.text, matched, date, link)
                    count += 1
                    print(f"  [MATCH] Keywords: {matched} | {date}")
        print(f"[+] Done scraping {channel_username} — {count} match(es) found.")
    except Exception as e:
        print(f"[!] Error scraping {channel_username}: {e}")


async def main():
    init_db()
    config = get_config()
    keywords = config.get("keywords", KEYWORDS)
    channels = config.get("channels", CHANNELS)

    if not channels:
        print("[!] No channels configured. Add channels via the dashboard Config tab or edit CHANNELS in scraper.py.")

    if not keywords:
        print("[!] No keywords configured. Add keywords via the dashboard Config tab or edit KEYWORDS in scraper.py.")

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start()
    print("[+] Telegram client started.")
    print(f"[+] Channels : {channels if channels else 'none'}")
    print(f"[+] Keywords : {keywords if keywords else 'none'}")

    # Clean any existing duplicates on startup
    clean_duplicates()

    # Scrape message history for each channel
    for ch in channels:
        await scrape_history(client, ch, keywords)

    # Listen for new incoming messages
    @client.on(events.NewMessage(chats=channels if channels else None))
    async def handler(event):
        config = get_config()
        kws = config.get("keywords", [])
        if event.message.text:
            matched = find_keywords(event.message.text, kws)
            if matched:
                channel = getattr(event.chat, "username", str(event.chat_id))
                sender = "channel"
                date = event.message.date.strftime("%Y-%m-%d %H:%M:%S")
                link = f"https://t.me/{channel}/{event.message.id}"
                save_message(event.message.id, channel, sender, event.message.text, matched, date, link)
                print(f"[ALERT] New match in @{channel} | Keywords: {matched} | {date}")

    print("[+] Listening for new messages... (Ctrl+C to stop)\n")
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
