"""Entry point — loads .env and launches the Gradio UI on localhost:7860."""

import logging
import os
import sys

from dotenv import load_dotenv

# Load environment variables from .env (if present)
load_dotenv()

# ─── basic logging ────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── pre-flight checks ────────────────────────────────────────────────────────
def check_env() -> bool:
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        logger.error(
            "ANTHROPIC_API_KEY is not set.\n"
            "  Copy .env.example to .env and add your key, then rerun."
        )
        return False

    tavily_key = os.environ.get("TAVILY_API_KEY", "").strip()
    if tavily_key:
        logger.info("Search backend: Tavily")
    else:
        logger.info("Search backend: DuckDuckGo (TAVILY_API_KEY not set)")

    return True


def main() -> None:
    if not check_env():
        sys.exit(1)

    from ui import build_ui

    demo = build_ui()
    logger.info("Launching Research Assistant Agent at http://localhost:7860")
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
    )


if __name__ == "__main__":
    main()
