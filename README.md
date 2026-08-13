# AI Newsroom

A multi-agent newsroom web app that uses three AI agents — Researcher, Writer, and Editor — to produce polished news articles from a single topic.

## Architecture

1. **Researcher** — Searches the web for 5–7 key facts with source links
2. **Writer** — Turns those facts into a 300–500 word article
3. **Editor** — Reviews the draft and gives 3 specific improvement suggestions
4. **Writer** — Revises the article based on editor feedback

The final output is presented in four tabs: Facts, First Draft, Editor's Notes, and Final Article.

## Prerequisites

- Python 3.11+
- A [Backboard](https://backboard.io) account and API key

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your Backboard API key
export BACKBOARD_API_KEY="your-api-key-here"

# 3. Run the app
python app.py
```

The server starts on **http://localhost:5000**.

## Usage

1. Open http://localhost:5000 in your browser
2. Type a topic into the input box (e.g., "the rise of AI agents")
3. Click **"Run the Newsroom"**
4. Watch the live status bar cycle through each agent
5. Browse the four result tabs when the pipeline finishes

## How It Works

- On first run, three Backboard assistants are created and their IDs saved to `agents.json`
- Each pipeline run creates fresh threads per agent
- The Researcher uses Backboard's built-in web search (`web_search="Auto"`)
- The Writer revises in the same thread, preserving conversation context
- All assistant IDs are reused from `agents.json` on subsequent runs

## Project Structure

```
final_boss/
├── app.py            # Flask application + async pipeline logic
├── requirements.txt  # Python dependencies
├── README.md         # This file
├── agents.json       # Auto-generated: assistant IDs (created on first run)
└── templates/
    └── index.html    # Single-page frontend (dark theme, tabs, live status)
```
