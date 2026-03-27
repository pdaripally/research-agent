Build a Research Assistant Agent using LangGraph (Python)
Create a fully functional Research Assistant Agent with the following specifications:
Agent Architecture (LangGraph)

Use LangGraph to define a stateful agent graph with the following nodes:

planner — takes the user's question and decides what to search for
search — performs web searches using Tavily (or DuckDuckGo as fallback)
summarizer — reads and condenses the search results
responder — composes a final answer with inline citations
router — conditional edge that decides whether more searching is needed or if the agent is ready to respond


Use StateGraph with a typed AgentState (TypedDict) to track: question, search_queries, search_results, summary, final_answer, citations, and iteration_count
Add a max iteration guard (e.g. 3 loops) to prevent infinite loops

Tools

Web search via Tavily API (with TAVILY_API_KEY env var) — fall back to DuckDuckGo (duckduckgo-search package) if key not set
Use langchain_community tool wrappers where applicable

LLM

Use ChatAnthropic with claude-sonnet-4-20250514 as the backbone LLM for all nodes
Load the API key from ANTHROPIC_API_KEY env var

UI (Gradio)

Build a clean Gradio interface (gradio package) with:

A text input for the user's question
A "Research" submit button
A main output area showing the final answer with cited sources (rendered as Markdown)
A collapsible/accordion section showing the agent's intermediate steps (which queries were searched, what was found)
A status indicator showing the current node being executed (streaming updates if possible)



Project Structure
research_agent/
├── agent.py          # LangGraph graph definition and nodes
├── tools.py          # Search tool setup
├── ui.py             # Gradio interface
├── main.py           # Entry point
├── requirements.txt  # All dependencies
└── .env.example      # Template for API keys
Requirements.txt should include:
langgraph, langchain, langchain-anthropic, langchain-community, tavily-python, duckduckgo-search, gradio, python-dotenv
Additional Requirements

All nodes should log their activity so intermediate steps are visible in the UI
Citations should include: source title, URL, and a short excerpt
The UI should be launchable with python main.py and open on localhost:7860
Include a README.md with setup instructions and example questions to try
Handle errors gracefully (API failures, empty results, etc.)


