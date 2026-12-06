"""One CrewAI tool per ScrapingRabbit endpoint, built from the SDK's ENDPOINTS list.

A new API endpoint shows up here after `pip install -U scrapingrabbit`; nothing in this package lists endpoints by hand.
"""
import json
from typing import Any, Dict, List, Optional, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field, PrivateAttr, create_model
from scrapingrabbit import ENDPOINTS, ScrapingRabbit, ScrapingRabbitError

# Long answers (a full transcript, a big search page) are cut here so one call cannot flood the model's context.
DEFAULT_MAX_CHARS = 60_000
TOOL_PREFIX = "scrapingrabbit_"
# Every refusal this package returns ends with this, so the cache check can recognise it.
REFUSAL_SUFFIX = " (failed calls are not charged)"


def _cache_unless_refused(_arguments: Any = None, result: Any = None) -> bool:
    """CrewAI's cache hook: keep answers, never keep a refusal (a rate limit or timeout may pass on retry)."""
    return not (isinstance(result, str) and result.endswith(REFUSAL_SUFFIX))


def _input_model(endpoint: Dict[str, Any]) -> Type[BaseModel]:
    fields: Dict[str, Any] = {}
    for param in endpoint["params"]:
        if param["required"]:
            fields[param["name"]] = (str, Field(..., description=param["description"]))
        else:
            fields[param["name"]] = (Optional[str], Field(None, description=param["description"]))
    model_name = "".join(part.capitalize() for part in endpoint["name"].split("_")) + "Input"
    return create_model(model_name, **fields)


def _as_text(data: Any, max_chars: int) -> str:
    text = json.dumps(data, ensure_ascii=False)
    if len(text) > max_chars:
        return f"{text[:max_chars]}\n[cut at {max_chars} characters]"
    return text


class ScrapingRabbitTool(BaseTool):
    """Calls one ScrapingRabbit endpoint. Refusals are returned as text so the agent can adjust, not raised."""

    name: str
    description: str
    args_schema: Type[BaseModel]
    endpoint: str
    max_chars: int = DEFAULT_MAX_CHARS
    _client: Any = PrivateAttr()

    def __init__(self, client: Any, endpoint: Dict[str, Any], max_chars: int = DEFAULT_MAX_CHARS, **kwargs: Any):
        super().__init__(
            name=TOOL_PREFIX + endpoint["name"],
            description=endpoint["description"],
            args_schema=_input_model(endpoint),
            endpoint=endpoint["name"],
            max_chars=max_chars,
            cache_function=kwargs.pop("cache_function", _cache_unless_refused),
            **kwargs,
        )
        self._client = client

    def _run(self, **kwargs: Any) -> str:
        method = getattr(self._client, self.endpoint)
        try:
            data = method(**{name: value for name, value in kwargs.items() if value is not None})
        except ScrapingRabbitError as error:
            return f"{error.code}: {error.message}{REFUSAL_SUFFIX}"
        return _as_text(data, self.max_chars)


def scrapingrabbit_tools(
    api_key: Optional[str] = None,
    include: Optional[List[str]] = None,
    max_chars: int = DEFAULT_MAX_CHARS,
    client: Optional[Any] = None,
) -> List[BaseTool]:
    """Every ScrapingRabbit endpoint as a CrewAI tool (or only those named in `include`).

    Reads SCRAPINGRABBIT_API_KEY unless `api_key` or a configured `client` is given. Names are in scrapingrabbit.ENDPOINTS.
    """
    known = {endpoint["name"] for endpoint in ENDPOINTS}
    if include is not None:
        unknown = sorted(set(include) - known)
        if unknown:
            raise ValueError(f"Unknown ScrapingRabbit endpoints: {', '.join(unknown)}. Valid names are in scrapingrabbit.ENDPOINTS.")
    client = client or ScrapingRabbit(api_key=api_key)
    return [ScrapingRabbitTool(client, endpoint, max_chars) for endpoint in ENDPOINTS if include is None or endpoint["name"] in include]
