# Research Assistant Agent

A fully autonomous research agent built with **LangGraph**, **Claude**, and **Gradio**.
Ask any question — the agent plans searches, browses the web, synthesises findings, and delivers a cited Markdown answer.

---

## Architecture

```
question
   │
   ▼
┌──────────┐    ┌────────┐    ┌────────────┐
│  planner │───▶│ search │───▶│ summarizer │
└──────────┘    └────────┘    └──────┬─────┘
      ▲                      MORE    │  SUFFICIENT
      └─────────────────────────────┘         │
                                              ▼
                                       ┌──────────┐
                                       │ responder│
                                       └────┬─────┘
                                            │
                                           END
```

### Nodes

| Node | Responsibility |
|---|---|
| **planner** | Generates 2–3 targeted search queries from the question + prior context |
| **search** | Executes queries via Tavily (or DuckDuckGo), deduplicates results |
| **summarizer** | Synthesises results, decides `SUFFICIENT` or `MORE_INFO` |
| **responder** | Writes final Markdown answer with inline `[N]` citations |
| **router** | Conditional edge: loops back to planner (max 3 iterations) or proceeds to responder |

### State (`AgentState`)

```python
question          str        # user's original question
search_queries    list[str]  # queries planned for this iteration
search_results    list[dict] # accumulated {title, url, content} across iterations
summary           str        # running synthesis from summarizer
final_answer      str        # Markdown answer with citations
citations         list[dict] # {title, url, excerpt}
iteration_count   int        # current loop count (max 3)
intermediate_steps list[str] # human-readable log visible in the UI
current_node      str        # most recently executed node
```

---

## Setup

### 1. Clone / navigate to the project

```bash
cd research_agent
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure API keys

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Required
ANTHROPIC_API_KEY=sk-ant-...

# Optional — falls back to DuckDuckGo if not set
TAVILY_API_KEY=tvly-...
```

Get keys:
- Anthropic API key: <https://console.anthropic.com>
- Tavily API key (free tier available): <https://tavily.com>

### 5. Run

```bash
python main.py
```

Open <http://localhost:7860> in your browser.

---

## Usage

1. Type a research question in the text box.
2. Press **Enter** or click **Research**.
3. Watch the **Status** indicator as each node executes.
4. Read the cited answer in the main panel.
5. Expand **Intermediate Steps** to see the full agent trace.

### Example questions to try

- "What are the latest breakthroughs in fusion energy?"
- "How does the gut microbiome affect mental health?"
- "What is the impact of social media on teenage mental health?"
- "Explain the current state of quantum computing and its practical applications."
- "What are the main causes and effects of urban heat islands?"

---

## Project structure

```
research_agent/
├── agent.py          # LangGraph graph: nodes, router, state
├── tools.py          # Search tool (Tavily / DuckDuckGo wrapper)
├── ui.py             # Gradio interface
├── main.py           # Entry point
├── requirements.txt
├── .env.example
└── README.md
```

---

## Notes

- **Model**: `claude-sonnet-4-6` (Claude Sonnet 4.6) — configurable in `agent.py`.
- **Max iterations**: 3 — configurable via `MAX_ITERATIONS` in `agent.py`.
- **Search**: Tavily is preferred for richer results. DuckDuckGo is the zero-config fallback.
- **Streaming**: the Gradio UI updates in real time as each node completes.
