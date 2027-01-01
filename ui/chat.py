"""
ui/chat.py

Streamlit chat UI components for AstroMind.

Handles:
- Rendering the full message history as st.chat_message bubbles
- Capturing user input and calling AstroMindChain.chat()
- Storing results in st.session_state
- Displaying per-message mood badge and risk indicator

Public API
----------
    from ui.chat import render_chat

    render_chat(chain, session_state_messages)
"""

from __future__ import annotations

from typing import Callable, Optional

import streamlit as st

from core.mood_engine import MoodEngine, RiskLevel
from orchestration.chain import AstroMindChain, ChatResult


# ── Risk colour map ────────────────────────────────────────────────────────────

_RISK_COLOUR = {
    RiskLevel.LOW:    "#16a34a",   # green
    RiskLevel.MEDIUM: "#d97706",   # amber
    RiskLevel.HIGH:   "#dc2626",   # red
}

_RISK_LABEL = {
    RiskLevel.LOW:    "LOW",
    RiskLevel.MEDIUM: "MEDIUM",
    RiskLevel.HIGH:   "HIGH",
}


# Shown when a message is HIGH risk. In the public demo the visitor is a real
# person and nobody is alerted, so the text must say so and point to real help.

_LOCAL_ALERT = (
    "**Safety flag raised.** This message has been saved as an alert in the "
    "local database. Nobody is notified automatically. If you are in immediate "
    "distress, please contact the flight surgeon."
)

DEMO_HELP = (
    "**AstroMind is a demo and nobody has been alerted.** If you are really "
    "struggling or in danger, please contact your local emergency number or someone "
    "you trust now. You can find a free helpline at "
    "[findahelpline.com](https://findahelpline.com)."
)


def _show_safety_message(demo: bool) -> None:
    st.error(DEMO_HELP if demo else _LOCAL_ALERT, icon="🚨")


# ── Message history rendering ──────────────────────────────────────────────────

def render_history(messages: list, demo: bool = False) -> None:
    """
    Render all previous messages from st.session_state as chat bubbles.

    Each message dict has:
        role    : "user" | "assistant"
        content : str   (the display text)
        result  : ChatResult | None   (None for user messages)
    """
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

            # Show mood badge under each AI response
            if msg["role"] == "assistant" and msg.get("result"):
                result: ChatResult = msg["result"]
                _render_mood_badge(result, demo)


def _render_mood_badge(result: ChatResult, demo: bool = False) -> None:
    """Render a compact mood + wellness + risk badge under an AI message."""
    risk    = result.report.risk
    colour  = _RISK_COLOUR[risk]
    label   = _RISK_LABEL[risk]
    mood    = result.report.mood.capitalize()
    wellness = result.report.wellness

    st.markdown(
        f'<div style="margin-top:6px; font-size:12px; color:#57606a;">'
        f'Mood: <b>{mood}</b> &nbsp;|&nbsp; '
        f'Wellness: <b>{wellness}/100</b> &nbsp;|&nbsp; '
        f'Risk: <b style="color:{colour};">{label}</b>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # HIGH risk — show prominent warning
    if risk == RiskLevel.HIGH:
        _show_safety_message(demo)


# ── Input handler ──────────────────────────────────────────────────────────────

def handle_input(
    chain: AstroMindChain,
    messages: list,
    demo: bool = False,
    use_rag: bool = True,
    before_send: Optional[Callable[[], Optional[str]]] = None,
    max_chars: Optional[int] = None,
) -> None:
    """
    Render the chat input box. When the user submits a message:
    1. Append the user message to history
    2. Call chain.chat() with a spinner
    3. Append the AI response to history
    4. Streamlit re-renders automatically

    Parameters
    ----------
    chain    : AstroMindChain   The active session chain
    messages : list             st.session_state["messages"] (mutated in place)
    demo     : bool             Public demo: the safety message points to real help
    use_rag  : bool             False when no NASA document could be indexed
    before_send : callable      Returns a reason to refuse the message, or None
    max_chars   : int           Longest message accepted
    """
    user_input = st.chat_input("How are you feeling today?", max_chars=max_chars)

    if user_input:
        # ── Show user message immediately ──────────────────────────────────
        messages.append({"role": "user", "content": user_input, "result": None})
        with st.chat_message("user"):
            st.markdown(user_input)

        # ── Usage limits ───────────────────────────────────────────────────
        refusal = before_send() if before_send else None
        if refusal:
            st.info(refusal)
            if MoodEngine._scan_keywords(user_input):
                _show_safety_message(demo)
            messages.pop()
            return

        # ── Call backend ───────────────────────────────────────────────────
        with st.chat_message("assistant"):
            with st.spinner("AstroMind is thinking..."):
                try:
                    result: ChatResult = chain.chat(user_input, use_rag=use_rag)
                except Exception as e:
                    # Server log only: the visitor sees the short message below
                    print(f"[chat] {type(e).__name__}", flush=True)
                    err_msg = (
                        "Connection to the AI service was interrupted. "
                        "Please send your message again."
                    )
                    st.warning(err_msg)
                    # Crisis words still get the safety message if the AI fails
                    if MoodEngine._scan_keywords(user_input):
                        _show_safety_message(demo)
                    # Remove the user message we already appended so
                    # the user can retry cleanly
                    messages.pop()
                    return

            # Display the AI response text
            st.markdown(result.response.response)
            _render_mood_badge(result, demo)

        # ── Persist to session history ─────────────────────────────────────
        messages.append({
            "role":    "assistant",
            "content": result.response.response,
            "result":  result,
        })


# ── Public entry point ─────────────────────────────────────────────────────────

def render_chat(chain: AstroMindChain, messages: list, demo: bool = False, **options) -> None:
    """
    Full chat UI: render history then handle new input.

    Call this once per Streamlit re-run from app.py.
    """
    render_history(messages, demo)
    handle_input(chain, messages, demo, **options)
