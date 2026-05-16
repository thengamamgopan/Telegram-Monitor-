# 📡 Telegram Keyword Monitor

Monitor public Telegram channels/groups for custom keywords.
Stores matches in SQLite, shows them on a web dashboard with date filters, PDF/CSV export, and live alerts.

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Get Telegram API credentials
1. Go to https://my.telegram.org
2. Log in with your Telegram account
3. Click "API development tools"
4. Create a new app — copy your **API ID** and **API Hash**

### 3. Configure channels and keywords
Either edit `scraper.py` directly (CHANNELS and KEYWORDS lists),
or use the dashboard Config tab after starting the server.

### 4. Start the dashboard server (Terminal 1)
```bash
python server.py
```
Open http://localhost:5000 in your browser.

### 5. Start the scraper (Terminal 2)
```bash
export API_ID=your_api_id
export API_HASH=your_api_hash
python scraper.py
```
First run will ask you to enter your phone number and OTP to log in to Telegram.
Session is saved locally — you won't need to log in again.

## Features
- ✅ Monitor multiple public channels/groups
- ✅ Custom keyword matching (case-insensitive)
- ✅ SQLite storage (no external DB needed)
- ✅ Web dashboard with date filter, keyword search, channel filter
- ✅ Export to CSV and PDF
- ✅ Live alerts when new keywords are matched
- ✅ Auto-refresh every 30 seconds
- ✅ Scrapes message history on startup

## Project Structure
```
telegram-scraper/
├── scraper.py          # Telegram scraper (Telethon)
├── server.py           # Flask API + serves dashboard
├── requirements.txt
├── static/
│   └── index.html      # Web dashboard
└── telegram_scraper.db # SQLite DB (auto-created)
```
