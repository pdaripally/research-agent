"""Gradio UI for the Research Assistant Agent."""

import logging

import gradio as gr

from agent import stream_research

logger = logging.getLogger(__name__)

# ─── node display names ──────────────────────────────────────────────────────
NODE_LABELS = {
    "planner": "Planning search queries...",
    "search": "Searching the web...",
    "summarizer": "Synthesising results...",
    "responder": "Writing final answer...",
}

EXAMPLE_QUESTIONS = [
    "What are the latest breakthroughs in fusion energy?",
    "How does the gut microbiome affect mental health?",
    "What are the main causes and effects of urban heat islands?",
    "Explain the current state of quantum computing and its practical applications.",
    "What is the impact of social media on teenage mental health?",
]

CSS = """
#status-box {
    font-size: 0.9em;
    background: #f0f4f8;
    border-left: 4px solid #4f8ef7;
    padding: 8px 12px;
    border-radius: 4px;
}
#answer-box {
    min-height: 200px;
}
.node-badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 0.8em;
    font-weight: 600;
}
"""


def research_generator(question: str):
    """
    Generator yielding (status, answer, steps_md) tuples as the graph runs.
    Gradio streams these into the UI components.
    """
    if not question.strip():
        yield "Please enter a research question.", "", ""
        return

    accumulated_steps: list[str] = []
    current_answer = ""
    status = "Starting research..."

    yield status, current_answer, ""

    try:
        for node_name, state_update in stream_research(question):
            status = NODE_LABELS.get(node_name, f"Running: {node_name}...")

            # Accumulate intermediate steps
            new_steps = state_update.get("intermediate_steps", [])
            if new_steps:
                accumulated_steps = new_steps  # state holds the full list

            # Update answer if available
            if state_update.get("final_answer"):
                current_answer = state_update["final_answer"]

            steps_md = _format_steps(accumulated_steps)
            yield status, current_answer, steps_md

        # Final state
        final_status = "Research complete."
        if not current_answer:
            current_answer = "_No answer was generated. Check your API keys and try again._"
        yield final_status, current_answer, _format_steps(accumulated_steps)

    except Exception as exc:
        logger.exception("Research pipeline error")
        error_msg = f"**Error**: {exc}\n\nPlease check your API keys and try again."
        yield "Error", error_msg, _format_steps(accumulated_steps)


def _format_steps(steps: list[str]) -> str:
    if not steps:
        return "_No steps recorded yet._"
    return "\n\n---\n\n".join(steps)


# ─── UI layout ───────────────────────────────────────────────────────────────

def build_ui() -> gr.Blocks:
    with gr.Blocks(title="Research Assistant Agent") as demo:
        gr.Markdown(
            "# Research Assistant Agent\n"
            "Powered by LangGraph + Claude + Web Search. "
            "Ask any research question and get a cited answer."
        )

        with gr.Row():
            question_input = gr.Textbox(
                label="Research Question",
                placeholder="e.g. What are the latest breakthroughs in fusion energy?",
                lines=2,
                scale=5,
            )

        with gr.Row():
            submit_btn = gr.Button("Research", variant="primary", scale=1)
            clear_btn = gr.Button("Clear", scale=1)

        status_box = gr.Textbox(
            label="Status",
            value="Ready — enter a question and click Research.",
            interactive=False,
            elem_id="status-box",
        )

        answer_output = gr.Markdown(
            label="Research Findings",
            elem_id="answer-box",
            value="",
        )

        with gr.Accordion("Intermediate Steps (agent trace)", open=False):
            steps_output = gr.Markdown(value="_Steps will appear here during research._")

        gr.Examples(
            examples=EXAMPLE_QUESTIONS,
            inputs=question_input,
            label="Example Questions",
        )

        # ── wiring ───────────────────────────────────────────────────────────
        submit_btn.click(
            fn=research_generator,
            inputs=[question_input],
            outputs=[status_box, answer_output, steps_output],
        )

        question_input.submit(
            fn=research_generator,
            inputs=[question_input],
            outputs=[status_box, answer_output, steps_output],
        )

        def clear_all():
            return (
                "",
                "Ready — enter a question and click Research.",
                "",
                "_Steps will appear here during research._",
            )

        clear_btn.click(
            fn=clear_all,
            outputs=[question_input, status_box, answer_output, steps_output],
        )

    return demo
