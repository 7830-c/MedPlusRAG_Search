"""
MedlinePlus Health Q&A -- Streamlit frontend

Run with:
    streamlit run app.py

This file works standalone out of the box using a mocked backend (see
MOCK MODE below) so the UI can be built and demoed before rag_backend.py
is ready. Once rag_backend.py (with an `ask()` function) is dropped into
the same folder, this file automatically uses the real backend instead --
no code changes needed.
"""

import html
import time
import logging
import streamlit as st

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    force=True,
)
logger = logging.getLogger("medlineplus_app")

# ---------------------------------------------------------------------------
# Page config + design tokens
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="MedlinePlus Health Search",
    page_icon="\u2695",
    layout="centered",
    initial_sidebar_state="collapsed",
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@500&display=swap');

:root {
    --bg: #F6FAF8;
    --surface: #FFFFFF;
    --ink: #12302B;
    --ink-muted: #5B7570;
    --display: #0E5C52;
    --accent: #1F8A6F;
    --accent-hover: #17705A;
    --accent-soft: #E7F3EF;
    --border: #DCE8E4;
    --caution-bg: #FBF1E6;
    --caution-border: #EBD3B0;
    --caution-ink: #8A5A20;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, sans-serif;
    color: var(--ink);
}

.stApp {
    background: var(--bg);
}

/* hide default Streamlit chrome for a cleaner product feel */
#MainMenu, footer { visibility: hidden; height: 0; }
header[data-testid="stHeader"] {
    visibility: visible !important;
    height: auto !important;
    background: transparent !important;
}
button[aria-label*="Toggle sidebar"],
button[aria-label*="Sidebar"],
button[aria-label*="sidebar"],
button[data-testid="collapsedControl"] {
    visibility: visible !important;
    opacity: 1 !important;
    color: var(--ink) !important;
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: 999px !important;
}
.block-container { padding-top: 2.75rem; max-width: 700px; }

.eyebrow {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--accent);
    font-weight: 500;
    margin-bottom: 0.6rem;
}

h1.hero-title {
    font-family: 'Fraunces', serif;
    font-optical-sizing: auto;
    font-weight: 600;
    font-size: 2.6rem;
    line-height: 1.12;
    color: var(--display);
    margin: 0 0 0.55rem 0;
    letter-spacing: -0.01em;
}

p.hero-sub {
    font-size: 1.02rem;
    color: var(--ink-muted);
    line-height: 1.55;
    margin: 0 0 1.3rem 0;
    max-width: 54ch;
}

.disclaimer-banner {
    background: var(--caution-bg);
    border: 1px solid var(--caution-border);
    color: var(--caution-ink);
    border-radius: 10px;
    padding: 0.75rem 1rem;
    font-size: 0.85rem;
    line-height: 1.5;
    margin-bottom: 2rem;
}
.disclaimer-banner b { font-weight: 600; }

/* search form */
div[data-testid="stForm"] {
    border: none;
    padding: 0;
}
/* search input -- style both the outer wrapper and inner input so no
   default (dark-theme) wrapper background can show through */
div[data-testid="stTextInput"] {
    background: var(--surface) !important;
    border-radius: 14px !important;
    border: 1px solid var(--border) !important;
    box-shadow: 0 1px 2px rgba(14, 92, 82, 0.05) !important;
    padding: 0.1rem !important;
}
div[data-testid="stTextInput"] > div {
    background: transparent !important;
    border-radius: 12px !important;
    border: none !important;
    box-shadow: none !important;
    overflow: hidden;
}
div[data-testid="stTextInput"] > div:focus-within {
    border-color: transparent !important;
    box-shadow: 0 0 0 3px var(--accent-soft) !important;
}
div[data-testid="stTextInput"] input,
div[data-testid="stTextInput"] textarea {
    background: var(--surface) !important;
    color: var(--ink) !important;
    -webkit-text-fill-color: var(--ink) !important;
    border: none !important;
    box-shadow: none !important;
    border-radius: 12px !important;
    padding: 0.85rem 1.1rem !important;
    font-size: 1rem !important;
}

/* selectbox styling for sidebar model selector */
div[data-testid="stSelectbox"] > div {
    background: var(--surface) !important;
    border-radius: 12px !important;
    border: 1.5px solid var(--border) !important;
    box-shadow: 0 1px 2px rgba(14, 92, 82, 0.04) !important;
    padding: 0.15rem 0.6rem !important;
}
div[data-testid="stSelectbox"] select {
    background: transparent !important;
    color: var(--ink) !important;
    -webkit-text-fill-color: var(--ink) !important;
    font-size: 0.95rem !important;
    appearance: menulist-button !important;
}

.answer-card,
.answer-card * {
    color: var(--ink) !important;
}
.stTextInput input::placeholder {
    color: #8CA6A0 !important;
    opacity: 1 !important;
}
.stFormSubmitButton button {
    border-radius: 12px !important;
    background: var(--accent) !important;
    color: white !important;
    border: none !important;
    padding: 0.7rem 1.7rem !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
    width: 100%;
    transition: background 0.15s ease;
}
.stFormSubmitButton button:hover {
    background: var(--accent-hover) !important;
}

/* grounding badge -- the signature element */
.grounding-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.72rem;
    color: var(--ink-muted);
    letter-spacing: 0.03em;
    margin: 1.1rem 0 0.5rem 0;
}
.grounding-dot {
    width: 6px; height: 6px; border-radius: 50%;
    background: var(--accent);
    display: inline-block;
}

/* answer card */
.answer-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.6rem 1.7rem;
    margin-top: 0.4rem;
    box-shadow: 0 1px 3px rgba(14, 92, 82, 0.05);
    line-height: 1.65;
    font-size: 0.98rem;
}
.answer-card h4 {
    font-family: 'Fraunces', serif;
    font-weight: 600;
    font-size: 1.02rem;
    color: var(--display);
    margin: 1.1rem 0 0.35rem 0;
}
.answer-card h4:first-child { margin-top: 0; }
.answer-card p { margin: 0 0 0.3rem 0; }

/* section labels for sources / related */
.section-label {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--ink-muted);
    margin: 1.7rem 0 0.6rem 0;
}

.chip-row { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.chip {
    display: inline-block;
    text-decoration: none !important;
    font-size: 0.86rem;
    font-weight: 500;
    padding: 0.42rem 0.9rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--ink) !important;
    transition: border-color 0.15s ease, color 0.15s ease;
}
.chip:hover { border-color: var(--accent); color: var(--accent) !important; }
.chip.source { background: var(--accent-soft); border-color: transparent; color: var(--display) !important; }
.chip.source:hover { color: var(--accent-hover) !important; }

.app-footer {
    margin-top: 3.5rem;
    padding-top: 1.2rem;
    border-top: 1px solid var(--border);
    font-size: 0.78rem;
    color: var(--ink-muted);
    text-align: center;
    line-height: 1.5;
}

@media (prefers-color-scheme: dark) {
    div[data-testid="stTextInput"] > div {
        background: var(--surface) !important;
    }
    .stTextInput input {
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
        background: transparent !important;
    }
}

/* ---------------------------------------------------------------------
   Boot / loading screen -- shown once per session while the backend
   (embedding model, vector DB) loads
   --------------------------------------------------------------------- */
.boot-screen {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 4.5rem 1rem 3rem 1rem;
    text-align: center;
}
.boot-eyebrow {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--accent);
    font-weight: 500;
    margin-bottom: 1.4rem;
}
.boot-ecg {
    width: 220px;
    height: 60px;
    margin-bottom: 1.6rem;
}
.boot-ecg path {
    fill: none;
    stroke: var(--accent);
    stroke-width: 2.5;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-dasharray: 340;
    stroke-dashoffset: 340;
    animation: ecg-draw 1.8s ease-in-out infinite;
}
@keyframes ecg-draw {
    0%   { stroke-dashoffset: 340; opacity: 0.35; }
    50%  { stroke-dashoffset: 0;   opacity: 1; }
    100% { stroke-dashoffset: -340; opacity: 0.35; }
}
.boot-msg-stack {
    position: relative;
    height: 1.4rem;
    width: 320px;
    max-width: 90vw;
}
.boot-msg {
    position: absolute;
    top: 0; left: 0; right: 0;
    font-size: 0.92rem;
    color: var(--ink-muted);
    opacity: 0;
    animation: boot-msg-cycle 6s infinite;
}
.boot-msg:nth-child(1) { animation-delay: 0s; }
.boot-msg:nth-child(2) { animation-delay: 2s; }
.boot-msg:nth-child(3) { animation-delay: 4s; }
@keyframes boot-msg-cycle {
    0%   { opacity: 0; }
    8%   { opacity: 1; }
    28%  { opacity: 1; }
    36%  { opacity: 0; }
    100% { opacity: 0; }
}
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Backend wiring -- uses the real rag_backend.ask() if available,
# otherwise falls back to a mock so the UI is fully demoable on its own.
# Shown behind a branded loading screen on first load of each session,
# since importing the embedding model can take a few seconds.
# ---------------------------------------------------------------------------

def _mock_backend_ask(question: str, provider: str = "gemini"):
    logger.info(f"[MOCK] provider={provider} question={question!r}")
    time.sleep(1.1)  # simulate retrieval + generation latency
    return {
        "answer": (
            "**Summary**\n"
            "Asthma is a chronic disease that affects the airways in your lungs, "
            "causing them to become inflamed and narrowed.\n\n"
            "**Symptoms**\n"
            "Wheezing, shortness of breath, chest tightness, and coughing, "
            "especially at night or early morning.\n\n"
            "**Tests**\n"
            "Spirometry and peak flow measurement are commonly used to check "
            "how well your lungs are working.\n\n"
            "**Treatment**\n"
            "Inhaled corticosteroids and bronchodilators are commonly used to "
            "control symptoms and prevent flare-ups."
        ),
        "sources": [
            {"title": "Asthma", "url": "https://medlineplus.gov/asthma.html"},
        ],
        "related_topics": [
            {"title": "Asthma in Children", "url": "https://medlineplus.gov/asthmainchildren.html"},
            {"title": "Allergy", "url": "https://medlineplus.gov/allergy.html"},
            {"title": "Bronchitis", "url": "https://medlineplus.gov/bronchitis.html"},
        ],
    }


BOOT_SCREEN_HTML = """
<div class="boot-screen">
    <div class="boot-eyebrow">MedlinePlus-grounded health search</div>
    <svg class="boot-ecg" viewBox="0 0 220 60" xmlns="http://www.w3.org/2000/svg">
        <path d="M0,30 L50,30 L62,10 L74,50 L86,18 L98,30 L220,30" />
    </svg>
    <div class="boot-msg-stack">
        <div class="boot-msg">Loading the MedlinePlus knowledge base\u2026</div>
        <div class="boot-msg">Warming up the embedding model\u2026</div>
        <div class="boot-msg">Almost ready\u2026</div>
    </div>
</div>
"""

if "backend_mode" not in st.session_state:
    boot_placeholder = st.empty()
    boot_placeholder.markdown(BOOT_SCREEN_HTML, unsafe_allow_html=True)

    boot_start = time.time()
    try:
        from rag_backend import ask as backend_ask
        st.session_state["backend_mode"] = "live"
        logger.info(f"rag_backend found -- running in LIVE mode (loaded in {time.time() - boot_start:.2f}s)")
    except ImportError:
        st.session_state["backend_mode"] = "mock"
        logger.warning("rag_backend.py not found -- running in MOCK mode with sample data")

    boot_placeholder.empty()

BACKEND_MODE = st.session_state["backend_mode"]

if BACKEND_MODE == "live":
    from rag_backend import ask as backend_ask
else:
    backend_ask = _mock_backend_ask

# ---------------------------------------------------------------------------
# Sidebar -- LLM provider switch + backend status
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("### Settings")
    provider_choice = st.selectbox(
        "Model",
        options=["Groq", "Gemini"],
        index=0,
        help="Switch which LLM generates the answer from the retrieved context.",
    )
    selected_provider = provider_choice.lower()

    st.markdown("---")
    if BACKEND_MODE == "live":
        st.markdown("**Backend:** :green[Live] -- connected to rag_backend")
    else:
        st.markdown("**Backend:** :orange[Mock] -- rag_backend.py not found")
    st.caption(f"Active provider: `{selected_provider}`")

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.markdown('<div class="eyebrow">MedlinePlus-grounded health search</div>', unsafe_allow_html=True)
st.markdown('<h1 class="hero-title">Ask a health question.</h1>', unsafe_allow_html=True)
st.markdown(
    '<p class="hero-sub">Answers are generated only from MedlinePlus.gov content -- '
    'no guessing, no outside knowledge. Ask about a condition, its symptoms, or how it\u2019s tested and treated.</p>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="disclaimer-banner"><b>Not medical advice.</b> This tool shares general health '
    'information from MedlinePlus.gov and cannot diagnose symptoms. Always consult a healthcare '
    'provider for personal medical concerns.</div>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Search form
# ---------------------------------------------------------------------------

with st.form(key="search_form", clear_on_submit=False):
    query = st.text_input(
        label="Health question",
        placeholder="Ask a health question... e.g. \u201cWhat is asthma?\u201d",
        label_visibility="collapsed",
    )
    submitted = st.form_submit_button("Search")

# ---------------------------------------------------------------------------
# Result rendering
# ---------------------------------------------------------------------------

def render_answer(question: str, provider: str):
    logger.info(f"Received query: {question!r} | provider={provider}")
    start_time = time.time()

    with st.spinner(""):
        placeholder = st.empty()
        placeholder.markdown(
            '<div class="grounding-badge"><span class="grounding-dot"></span>'
            'Searching MedlinePlus\u2026</div>',
            unsafe_allow_html=True,
        )
        try:
            result = backend_ask(question, provider=provider)
        except Exception:
            logger.exception(f"backend_ask failed for query: {question!r}")
            placeholder.empty()
            st.error("Something went wrong generating the answer. Check the terminal logs for details.")
            return
        placeholder.empty()

    elapsed = time.time() - start_time
    n_sources = len(result.get("sources", []))
    logger.info(
        f"Answer generated in {elapsed:.2f}s | provider={provider} | "
        f"sources={n_sources} | related={len(result.get('related_topics', []))}"
    )

    st.markdown(
        f'<div class="grounding-badge"><span class="grounding-dot"></span>'
        f'Grounded in {n_sources} MedlinePlus topic{"s" if n_sources != 1 else ""}</div>',
        unsafe_allow_html=True,
    )

    # answer text -- escape user-facing HTML, then apply light markdown
    # (**bold** headers -> <h4>, paragraphs -> <p>) without a full markdown lib
    answer_html = format_answer(result.get("answer", ""))
    st.markdown(f'<div class="answer-card">{answer_html}</div>', unsafe_allow_html=True)

    sources = result.get("sources", [])
    if sources:
        st.markdown('<div class="section-label">Sources</div>', unsafe_allow_html=True)
        chips = "".join(
            f'<a class="chip source" href="{html.escape(s["url"])}" target="_blank">{html.escape(s["title"])} \u2197</a>'
            for s in sources
        )
        st.markdown(f'<div class="chip-row">{chips}</div>', unsafe_allow_html=True)

    related = result.get("related_topics", [])
    if related:
        st.markdown('<div class="section-label">Related topics</div>', unsafe_allow_html=True)
        chips = "".join(
            f'<a class="chip" href="{html.escape(r["url"])}" target="_blank">{html.escape(r["title"])}</a>'
            for r in related
        )
        st.markdown(f'<div class="chip-row">{chips}</div>', unsafe_allow_html=True)


def format_answer(raw: str) -> str:
    """
    Turn the LLM's answer text into safe, lightly-styled HTML.
    Supports **Header** lines (rendered as <h4>) and blank-line-separated
    paragraphs. Everything else is HTML-escaped first so the model's
    output can never break the page layout.
    """
    escaped = html.escape(raw)
    lines = escaped.split("\n")
    out = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("**") and stripped.endswith("**") and len(stripped) > 4:
            out.append(f"<h4>{stripped[2:-2]}</h4>")
        else:
            out.append(f"<p>{stripped}</p>")
    return "".join(out) if out else "<p>No answer generated.</p>"


if submitted and query.strip():
    render_answer(query.strip(), selected_provider)
elif submitted and not query.strip():
    st.markdown(
        '<div class="grounding-badge">Type a question above to search.</div>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.markdown(
    '<div class="app-footer">Content sourced from MedlinePlus.gov, a service of the National Library '
    'of Medicine. This tool is an independent project and is not affiliated with or endorsed by '
    'MedlinePlus or the NLM.</div>',
    unsafe_allow_html=True,
)

if BACKEND_MODE == "mock":
    st.caption("\u26a0\ufe0f Running in mock mode -- rag_backend.py not found, showing a sample answer.")