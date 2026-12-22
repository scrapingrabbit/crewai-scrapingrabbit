# crewai-scrapingrabbit

CrewAI tools for the [ScrapingRabbit](https://scrapingrabbit.com) web data API: YouTube transcripts and comments, TikTok, Instagram, X, Amazon, Google and SEO data for your crews.

- Every API endpoint as a CrewAI tool, with typed, described arguments.
- API refusals come back to the agent as text it can act on.
- You pay only for successful calls. Failed calls are free, and so is a 404 (not found). A successful call with an empty result, such as a profile without posts, is charged like any other.
- New accounts get 1,000 free credits and a first key, no card needed: [scrapingrabbit.com/login](https://scrapingrabbit.com/login).

## Install

```bash
pip install crewai-scrapingrabbit
export SCRAPINGRABBIT_API_KEY=sr_live_...
```

## Use

The crew also needs a model key for CrewAI itself (`OPENAI_API_KEY` by default, or set `llm=` on the agent).

```python
from crewai import Agent, Crew, Task
from crewai_scrapingrabbit import scrapingrabbit_tools

researcher = Agent(
    role="Video researcher",
    goal="Summarise YouTube videos accurately",
    backstory="You read transcripts before you write.",
    tools=scrapingrabbit_tools(include=["youtube_transcript", "youtube_tag_extractor"]),
)
task = Task(
    description="Summarise https://www.youtube.com/watch?v=dQw4w9WgXcQ in five bullet points.",
    expected_output="Five bullet points",
    agent=researcher,
)
print(Crew(agents=[researcher], tasks=[task]).kickoff())
```

Leave out `include` to get every endpoint. Names come from `scrapingrabbit.ENDPOINTS`:

```python
from scrapingrabbit import ENDPOINTS
print([e["name"] for e in ENDPOINTS])
```

Each tool returns the answer's data as JSON text, cut at 60,000 characters (change with `max_chars=`).

## Also available

[LangChain tools](https://github.com/scrapingrabbit/langchain-scrapingrabbit) · [Python client](https://github.com/scrapingrabbit/scrapingrabbit-python) · [Node.js client](https://github.com/scrapingrabbit/scrapingrabbit-node) · [MCP server](https://github.com/scrapingrabbit/scrapingrabbit-mcp)

## Develop

```bash
pip install -e .
python -m unittest discover -s tests   # runs the tools against a local fake API
```

## License

MIT
