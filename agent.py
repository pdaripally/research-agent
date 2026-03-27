"""LangGraph Research Assistant Agent.

Graph topology:
    planner → search → summarizer ──(need more)──► planner
                                  └─(have enough)─► responder → END
"""

import json
import logging
import os
from typing import TypedDict

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from tools import search_tool

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-6"
MAX_ITERATIONS = 3

# ─── shared LLM ─────────────────────────────────────────────────────────────

def _get_llm() -> ChatAnthropic:
    return ChatAnthropic(
        model=MODEL,
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY"),
        temperature=0,
    )


# ─── state ──────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    question: str
    search_queries: list[str]
    search_results: list[dict]          # accumulated across iterations
    summary: str                         # running synthesis
    final_answer: str
    citations: list[dict]               # {title, url, excerpt}
    iteration_count: int
    intermediate_steps: list[str]       # human-readable log for the UI
    current_node: str


# ─── nodes ──────────────────────────────────────────────────────────────────

def planner_node(state: AgentState) -> dict:
    """Decide what to search for given the question (and prior context)."""
    llm = _get_llm()
    steps = list(state.get("intermediate_steps", []))
    iteration = state.get("iteration_count", 0)

    prior_summary = state.get("summary", "")
    prior_context = (
        f"\n\nPrevious research summary:\n{prior_summary}"
        if prior_summary
        else ""
    )

    system = SystemMessage(content=(
        "You are a research planner. Given a question and any previous research, "
        "generate 2–3 focused search queries to gather the information needed. "
        "Return ONLY a JSON array of query strings, e.g. [\"query 1\", \"query 2\"]. "
        "Make queries specific and varied to maximise coverage."
    ))
    human = HumanMessage(content=(
        f"Research question: {state['question']}{prior_context}\n\n"
        "Generate search queries:"
    ))

    try:
        response = llm.invoke([system, human])
        raw = response.content.strip()
        # strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        queries = json.loads(raw)
        if not isinstance(queries, list):
            queries = [str(queries)]
    except Exception as exc:
        logger.error("Planner failed to parse queries: %s", exc)
        queries = [state["question"]]

    queries = [str(q) for q in queries[:3]]
    log_entry = (
        f"**Planner** (iteration {iteration + 1}): Generated {len(queries)} "
        f"search queries:\n"
        + "\n".join(f"  - {q}" for q in queries)
    )
    steps.append(log_entry)
    logger.info(log_entry)

    return {
        "search_queries": queries,
        "intermediate_steps": steps,
        "current_node": "planner",
        "iteration_count": iteration + 1,
    }


def search_node(state: AgentState) -> dict:
    """Execute the planned search queries and accumulate results."""
    steps = list(state.get("intermediate_steps", []))
    queries = state.get("search_queries", [])
    existing_results = list(state.get("search_results", []))

    new_results: list[dict] = []
    seen_urls: set[str] = {r["url"] for r in existing_results if r.get("url")}

    for query in queries:
        raw = search_tool.search(query)
        added = 0
        for item in raw:
            url = item.get("url", "")
            if url and url in seen_urls:
                continue
            seen_urls.add(url)
            item["_query"] = query  # track which query found this result
            new_results.append(item)
            added += 1

        log_entry = (
            f"**Search**: '{query}' → {added} new result(s) "
            f"(backend: {search_tool.backend_name})"
        )
        steps.append(log_entry)
        logger.info(log_entry)

    all_results = existing_results + new_results
    return {
        "search_results": all_results,
        "intermediate_steps": steps,
        "current_node": "search",
    }


def summarizer_node(state: AgentState) -> dict:
    """Synthesise search results and decide whether more searching is needed."""
    llm = _get_llm()
    steps = list(state.get("intermediate_steps", []))
    results = state.get("search_results", [])
    iteration = state.get("iteration_count", 0)

    # Build a compact representation of results for the LLM
    results_text = ""
    for i, r in enumerate(results, 1):
        results_text += (
            f"\n[{i}] Title: {r.get('title', 'N/A')}\n"
            f"    URL: {r.get('url', 'N/A')}\n"
            f"    Content: {r.get('content', '')[:500]}\n"
        )

    system = SystemMessage(content=(
        "You are a research analyst. Synthesise the search results below to answer "
        "the question. Then decide if the information is SUFFICIENT or if we need "
        "MORE_INFO.\n\n"
        "Return JSON with exactly these keys:\n"
        "{\n"
        '  "summary": "your synthesis of the findings so far",\n'
        '  "verdict": "SUFFICIENT" or "MORE_INFO",\n'
        '  "reason": "one sentence explaining your verdict"\n'
        "}"
    ))
    human = HumanMessage(content=(
        f"Question: {state['question']}\n\n"
        f"Search results:{results_text}\n\n"
        "Synthesise and decide:"
    ))

    verdict = "SUFFICIENT"
    summary = ""
    try:
        response = llm.invoke([system, human])
        raw = response.content.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        summary = data.get("summary", "")
        verdict = data.get("verdict", "SUFFICIENT").upper()
        reason = data.get("reason", "")
    except Exception as exc:
        logger.error("Summarizer parse error: %s", exc)
        summary = "Unable to fully synthesise results."
        verdict = "SUFFICIENT"
        reason = "Parse error — proceeding to answer."
        reason = str(exc)

    # Force SUFFICIENT once we hit the iteration cap
    if iteration >= MAX_ITERATIONS:
        verdict = "SUFFICIENT"
        reason = f"Reached maximum iterations ({MAX_ITERATIONS})."

    log_entry = (
        f"**Summarizer**: Verdict = **{verdict}** — {reason}"
    )
    steps.append(log_entry)
    logger.info(log_entry)

    return {
        "summary": summary,
        "intermediate_steps": steps,
        "current_node": "summarizer",
    }


def responder_node(state: AgentState) -> dict:
    """Compose the final answer with inline citations."""
    llm = _get_llm()
    steps = list(state.get("intermediate_steps", []))
    results = state.get("search_results", [])
    summary = state.get("summary", "")

    # Build numbered source list for the LLM
    sources_text = ""
    for i, r in enumerate(results, 1):
        sources_text += (
            f"\n[{i}] {r.get('title', 'N/A')}\n"
            f"    URL: {r.get('url', '')}\n"
            f"    Excerpt: {r.get('content', '')[:400]}\n"
        )

    system = SystemMessage(content=(
        "You are a research writer. Write a comprehensive, well-structured answer "
        "to the question using the research summary and sources. "
        "Use inline citations like [1], [2] to reference sources. "
        "End with a '## Sources' section listing each cited source as:\n"
        "**[N]** [Title](URL) — brief excerpt\n\n"
        "Format the answer in Markdown."
    ))
    human = HumanMessage(content=(
        f"Question: {state['question']}\n\n"
        f"Research summary:\n{summary}\n\n"
        f"Sources:{sources_text}\n\n"
        "Write the final answer:"
    ))

    try:
        response = llm.invoke([system, human])
        final_answer = response.content.strip()
    except Exception as exc:
        logger.error("Responder error: %s", exc)
        final_answer = (
            f"I encountered an error composing the final answer: {exc}\n\n"
            f"Here is what I found:\n\n{summary}"
        )

    # Extract citations from results (all sources used)
    citations = [
        {
            "title": r.get("title", "N/A"),
            "url": r.get("url", ""),
            "excerpt": r.get("content", "")[:200],
        }
        for r in results
        if r.get("url")
    ]

    log_entry = (
        f"**Responder**: Composed final answer using {len(results)} source(s), "
        f"{len(citations)} with URLs."
    )
    steps.append(log_entry)
    logger.info(log_entry)

    return {
        "final_answer": final_answer,
        "citations": citations,
        "intermediate_steps": steps,
        "current_node": "responder",
    }


# ─── router ─────────────────────────────────────────────────────────────────

def router(state: AgentState) -> str:
    """Route from summarizer: more searching or compose final answer."""
    summary = state.get("summary", "")
    iteration = state.get("iteration_count", 0)

    if iteration >= MAX_ITERATIONS:
        return "responder"

    # The summarizer embeds verdict in its log entry — reparse from state
    steps = state.get("intermediate_steps", [])
    for step in reversed(steps):
        if "**Summarizer**" in step:
            if "MORE_INFO" in step:
                return "planner"
            break

    return "responder"


# ─── graph factory ──────────────────────────────────────────────────────────

def build_graph():
    workflow = StateGraph(AgentState)

    workflow.add_node("planner", planner_node)
    workflow.add_node("search", search_node)
    workflow.add_node("summarizer", summarizer_node)
    workflow.add_node("responder", responder_node)

    workflow.set_entry_point("planner")
    workflow.add_edge("planner", "search")
    workflow.add_edge("search", "summarizer")
    workflow.add_conditional_edges(
        "summarizer",
        router,
        {
            "planner": "planner",
            "responder": "responder",
        },
    )
    workflow.add_edge("responder", END)

    return workflow.compile()


def run_research(question: str) -> AgentState:
    """Synchronous entry point for non-streaming usage."""
    graph = build_graph()
    initial_state: AgentState = {
        "question": question,
        "search_queries": [],
        "search_results": [],
        "summary": "",
        "final_answer": "",
        "citations": [],
        "iteration_count": 0,
        "intermediate_steps": [],
        "current_node": "",
    }
    return graph.invoke(initial_state)


def stream_research(question: str):
    """Generator that yields (node_name, partial_state) tuples for the UI."""
    graph = build_graph()
    initial_state: AgentState = {
        "question": question,
        "search_queries": [],
        "search_results": [],
        "summary": "",
        "final_answer": "",
        "citations": [],
        "iteration_count": 0,
        "intermediate_steps": [],
        "current_node": "",
    }
    for chunk in graph.stream(initial_state, stream_mode="updates"):
        for node_name, state_update in chunk.items():
            yield node_name, state_update
