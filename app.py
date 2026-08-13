"""
AI Newsroom — Multi-agent news article pipeline
"""

import asyncio
import json
import os
from flask import Flask, render_template, request, jsonify

from backboard import BackboardClient, BackboardError

app = Flask(__name__)

AGENTS_FILE = os.path.join(os.path.dirname(__file__), "agents.json")

# ── System prompts ──────────────────────────────────────────────────────────

RESEARCHER_PROMPT = """You are a professional fact-finding journalist. Given a topic, search the web and return exactly 5 to 7 key facts. Each fact must be a concise, specific sentence. After each fact, include at least one source URL on its own line prefixed with "Source: ". Return the facts as a numbered list. Do not write an article — just the facts and sources."""

WRITER_PROMPT = """You are a punchy, fast-paced news writer. Your style is sharp, engaging, and modern. Given a set of facts, write a 300-500 word news article with a compelling headline at the top prefixed with "## ". Write in clear, lively prose. Use short paragraphs. End with a strong closing thought. Do not include the raw facts or source URLs in the article body."""

EDITOR_PROMPT = """You are a tough but fair editor-in-chief. You review a news article draft and provide exactly 3 specific, actionable improvements. Each improvement should reference a specific sentence or section of the article and explain what to change and why. Format as a numbered list. Be constructive but direct."""

# ── Assistant management ────────────────────────────────────────────────────

def load_agents():
    """Load assistant IDs from agents.json if it exists."""
    if os.path.exists(AGENTS_FILE):
        with open(AGENTS_FILE, "r") as f:
            return json.load(f)
    return None


def save_agents(agents):
    """Save assistant IDs to agents.json."""
    with open(AGENTS_FILE, "w") as f:
        json.dump(agents, f, indent=2)


def _run_async(coro):
    """Run an async coroutine, handling nested event loop issues."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None:
        return asyncio.run(coro)
    # Running inside Flask reloader's event loop — use a nested approach
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(asyncio.run, coro)
        return future.result()


def ensure_assistants_sync(api_key: str) -> dict:
    """Ensure the three assistants exist. Returns dict of agent ids."""
    agents = load_agents()
    if agents:
        return agents
    return _run_async(_create_assistants(api_key))


async def _create_assistants(api_key: str) -> dict:
    """Create the three assistant definitions via Backboard API."""
    async with BackboardClient(api_key) as client:
        specs = [
            ("researcher", "Fact-finding journalist", RESEARCHER_PROMPT),
            ("writer", "Punchy news writer", WRITER_PROMPT),
            ("editor", "Tough but fair editor", EDITOR_PROMPT),
        ]
        agents = {}
        for key, desc, prompt in specs:
            assistant = await client.create_assistant(
                name=f"Newsroom {key.capitalize()}",
                description=desc,
                system_prompt=prompt,
            )
            agents[key] = str(assistant.assistant_id)

    save_agents(agents)
    return agents


# ── Pipeline ────────────────────────────────────────────────────────────────

async def run_pipeline(api_key: str, agents: dict, topic: str) -> dict:
    """
    Run the full newsroom pipeline:
    1. Researcher searches the web for facts
    2. Writer drafts an article from facts
    3. Editor reviews and gives 3 improvements
    4. Writer revises based on feedback
    Returns {facts, draft, critique, final_article}
    """
    result = {
        "facts": "",
        "draft": "",
        "critique": "",
        "final_article": "",
    }

    async with BackboardClient(api_key) as client:
        # Step 1 — Researcher (new thread, web search)
        researcher_resp = await client.send_message(
            content=f"Research this topic: {topic}",
            assistant_id=agents["researcher"],
            web_search="Auto",
        )
        result["facts"] = researcher_resp.content or ""

        # Step 2 — Writer (new thread)
        writer_thread = await client.create_thread(assistant_id=agents["writer"])
        writer_resp = await client.add_message(
            thread_id=str(writer_thread.thread_id),
            content=f"Write a news article based on these researched facts:\n\n{result['facts']}",
        )
        result["draft"] = writer_resp.content or ""

        # Step 3 — Editor (new thread)
        editor_resp = await client.send_message(
            content=f"Review this article draft and give me exactly 3 specific improvements:\n\n{result['draft']}",
            assistant_id=agents["editor"],
        )
        result["critique"] = editor_resp.content or ""

        # Step 4 — Writer revises (SAME thread as step 2)
        revision_resp = await client.add_message(
            thread_id=str(writer_thread.thread_id),
            content=f"Here is feedback from the editor. Revise the article based on these 3 improvements:\n\n{result['critique']}",
        )
        result["final_article"] = revision_resp.content or ""

    return result


# ── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/report", methods=["POST"])
def api_report():
    """Kicks off the multi-agent pipeline as a background task, returns result."""
    data = request.get_json(force=True)
    topic = (data.get("topic") or "").strip()

    if not topic:
        return jsonify({"error": "Please provide a topic."}), 400

    api_key = os.environ.get("BACKBOARD_API_KEY", "")
    if not api_key:
        return jsonify({"error": "BACKBOARD_API_KEY environment variable is not set."}), 500

    async def _run():
        try:
            agents = ensure_assistants_sync(api_key)
            result = await run_pipeline(api_key, agents, topic)
            return result, None
        except BackboardError as e:
            return None, f"Backboard API error: {e}"
        except Exception as e:
            return None, f"Pipeline error: {e}"

    result, error = _run_async(_run())

    if error:
        return jsonify({"error": error}), 500

    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=8080)
