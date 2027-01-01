"""
app.py

AstroMind — Streamlit entry point.

Run with:
    streamlit run app.py

Architecture:
    - st.session_state["chain"]    : AstroMindChain (one per browser session)
    - st.session_state["messages"] : List[dict]     (chat history for display)
    - ui/chat.py                   : renders chat bubbles + handles input

Two modes, chosen with PUBLIC_DEMO:
    - true (default) : public demo. Nothing is written to disk, usage is limited.
    - false          : local use. Conversations are saved in SQLite.
"""

import os
import sqlite3
import sys
import threading
from datetime import datetime, timezone

# chromadb needs SQLite 3.35 or newer and some hosts have an older one.
# This must run before anything imports chromadb.
if sqlite3.sqlite_version_info < (3, 35, 0):
    __import__("pysqlite3")
    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")

import streamlit as st
from dotenv import load_dotenv

st.set_page_config(
    page_title  = "AstroMind",
    page_icon   = "🚀",
    layout      = "wide",
    initial_sidebar_state = "expanded",
)

# ── Settings ───────────────────────────────────────────────────────────────────
# Locally they come from .env, online from the host's secrets.

load_dotenv()
if st.secrets.load_if_toml_exists():  # no secrets file is normal on a local machine
    for name, value in st.secrets.items():
        if isinstance(value, (str, int, bool)):
            os.environ.setdefault(name, str(value))

DEMO          = os.getenv("PUBLIC_DEMO", "true").strip().lower() != "false"
DAILY_LIMIT   = int(os.getenv("DEMO_DAILY_LIMIT", "15"))
SESSION_LIMIT = 6
MAX_CHARS     = 500


def show_unavailable(error: Exception) -> None:
    """Short message for the visitor, error type for the owner in the server log."""
    print(f"[app] start failed: {type(error).__name__}", flush=True)
    st.title("🚀 AstroMind")
    st.warning("The AI service is not available right now. Please try again later.")
    st.markdown("The code is on [GitHub](https://github.com/realjewo12/AstroMind).")
    st.stop()


try:
    from data.database import Database
    from knowledge.download import ensure_documents
    from knowledge.vectorstore import get_vectorstore
    from orchestration.chain import AstroMindChain
    from ui.chat import render_chat
except EnvironmentError as error:
    print(f"[app] {error}", flush=True)  # names the missing settings, not their values
    show_unavailable(error)


# ── Shared between all visitors ────────────────────────────────────────────────

@st.cache_resource(show_spinner="Preparing the NASA documents. The first start takes a few minutes...")
def prepare_documents() -> list:
    """Index the NASA PDFs once. Returns their names, or [] if there are none."""
    try:
        names = ensure_documents()
        if names:
            get_vectorstore()
        return names
    except Exception as error:
        print(f"[app] document index failed: {type(error).__name__}: {error}", flush=True)
        return []


class DailyCounter:
    """Counts the messages sent today by all visitors, to protect the AI quota."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._day, self._count = None, 0

    def take(self, limit: int) -> bool:
        today = datetime.now(timezone.utc).date()
        with self._lock:
            if today != self._day:
                self._day, self._count = today, 0
            if self._count >= limit:
                return False
            self._count += 1
            return True


@st.cache_resource
def daily_counter() -> DailyCounter:
    return DailyCounter()


def check_limits():
    """Return the reason to refuse a message, or None to accept it."""
    sent = st.session_state.get("sent", 0)
    if sent >= SESSION_LIMIT:
        return f"This demo allows {SESSION_LIMIT} messages per visit. Thank you for trying AstroMind!"
    if not daily_counter().take(DAILY_LIMIT):
        return "The demo has reached its message limit for today. Please come back tomorrow."
    st.session_state["sent"] = sent + 1
    return None


# ── Session state initialisation ───────────────────────────────────────────────
# st.session_state persists across Streamlit re-runs for this browser tab.

def new_chain() -> AstroMindChain:
    return AstroMindChain(
        astronaut_id    = "astronaut-01",
        mission_context = "Lunar outpost rotation, Day 45.",
        # Demo: a private database in memory, gone when the visit ends
        db              = Database(":memory:") if DEMO else None,
    )


documents = prepare_documents()

if "chain" not in st.session_state:
    try:
        st.session_state["chain"] = new_chain()
    except Exception as error:
        show_unavailable(error)

if "messages" not in st.session_state:
    st.session_state["messages"] = []

# ── Sidebar ────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("🚀 AstroMind")
    st.caption("Psychological support companion for long-duration spaceflight.")
    st.divider()

    st.markdown("**Session**")
    chain = st.session_state["chain"]
    st.text(f"ID: {chain.session_id[:16]}...")
    st.text(f"Turns: {chain.turn_count()}")

    st.divider()
    st.markdown("**NASA documents searched**")
    if documents:
        for name in documents:
            st.caption(name)
    else:
        st.caption("None available right now: answers come from the AI model alone.")

    # New session button. It does not reset the demo's message limit.
    if st.button("Start New Session", use_container_width=True):
        st.session_state["chain"].close()
        st.session_state["chain"]    = new_chain()
        st.session_state["messages"] = []
        st.rerun()

    st.divider()
    st.caption("[Source code on GitHub](https://github.com/realjewo12/AstroMind)")

# ── Main chat area ─────────────────────────────────────────────────────────────

st.header("AstroMind Companion", divider="gray")

if DEMO:
    st.info(
        "**Student project demo, not medical advice and not a NASA product.** "
        "Play the role of an astronaut, for example: *I haven't slept well for three "
        "nights and the crew is getting on my nerves.* Please don't enter personal "
        "information: messages are sent to IBM watsonx.ai to be answered. This app does "
        "not save them. Nobody monitors this chat. If you need real support, visit "
        "[findahelpline.com](https://findahelpline.com)."
    )
    render_chat(
        chain       = st.session_state["chain"],
        messages    = st.session_state["messages"],
        demo        = True,
        use_rag     = bool(documents),
        before_send = check_limits,
        max_chars   = MAX_CHARS,
    )
else:
    st.caption("Conversations are saved on this computer. Nobody is notified of alerts.")
    render_chat(
        chain    = st.session_state["chain"],
        messages = st.session_state["messages"],
        use_rag  = bool(documents),
    )
