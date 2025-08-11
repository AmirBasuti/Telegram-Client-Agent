# Project Sentinel - Persian VPN Assistant
# پروژه سنتینل - دستیار فارسی VPN

A sophisticated Persian-native Telegram assistant for V2Ray VPN services using AI and advanced language processing.

## Features / ویژگی‌ها

- 🤖 **Persian-Native AI**: Google Gemini with cultural understanding
- 📱 **Telegram Integration**: Personal account userbot with Telethon
- 🧠 **Smart Memory**: Dual database (PostgreSQL + ChromaDB) for context awareness
- 🛠️ **Advanced Tools**: Server monitoring, ticket system, proactive assistance
- 🎯 **Cultural Intelligence**: Taarof, Persian calendar, regional dialects
- ⚡ **Real-time Support**: Instant server status checks and intelligent escalation

## Architecture / معماری

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Telegram      │────│  FastAPI Server  │────│  Google Gemini  │
│   (Telethon)    │    │  (Core Engine)   │    │   (AI Brain)    │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                │
                ┌───────────────┼───────────────┐
                │               │               │
        ┌───────▼─────┐  ┌──────▼──────┐  ┌────▼─────┐
        │ PostgreSQL  │  │  ChromaDB   │  │  Tools   │
        │ (Facts)     │  │ (Memory)    │  │ (Actions)│
        └─────────────┘  └─────────────┘  └──────────┘
```

## Quick Start / شروع سریع

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

3. **Setup Database**:
   ```bash
   python scripts/setup_database.py
   ```

4. **Run the Assistant**:
   ```bash
   python main.py
   ```

## Configuration / پیکربندی

See `config/settings.py` for detailed configuration options including:
- Telegram API credentials
- Database connections
- AI model settings
- Persian language preferences

## Project Structure / ساختار پروژه

- `app/` - Core application code
- `config/` - Configuration files
- `database/` - Database models and migrations
- `tools/` - Custom function tools
- `utils/` - Utility modules
- `scripts/` - Setup and maintenance scripts
- `docs/` - Documentation

## License

MIT License
