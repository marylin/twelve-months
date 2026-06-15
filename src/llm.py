"""Thin async wrapper over Microsoft Foundry models (Azure OpenAI).

One entry point, `complete(model, system, user)`, used by every agent role. Uses the Azure OpenAI chat
completions API directly for reliability (the Agent Framework responses-API client is rejected by this
resource). Auth: API key if provided, else Microsoft Entra via DefaultAzureCredential.
"""
import os
import asyncio
import functools
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

_client = None
DEFAULT_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "900"))


@functools.lru_cache(maxsize=1)
def _token_provider():
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider
    cred = DefaultAzureCredential(exclude_managed_identity_credential=True)
    return get_bearer_token_provider(cred, "https://cognitiveservices.azure.com/.default")


def _get_client():
    global _client
    if _client is None:
        from openai import AsyncAzureOpenAI
        kwargs = dict(
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        )
        key = os.getenv("AZURE_OPENAI_KEY")
        if key:
            kwargs["api_key"] = key
        else:
            kwargs["azure_ad_token_provider"] = _token_provider()
        _client = AsyncAzureOpenAI(**kwargs)
    return _client


async def complete(model: str, system: str, user: str, max_tokens: int | None = None,
                   temperature: float = 0.85) -> str:
    """Run one role-scoped completion and return its text."""
    resp = await _get_client().chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_tokens=max_tokens or DEFAULT_MAX_TOKENS,
        temperature=temperature,
    )
    return (resp.choices[0].message.content or "").strip()


def run_sync(coro):
    """Run an async coroutine from sync code (Streamlit). Handles an already-running loop."""
    try:
        return asyncio.run(coro)
    except RuntimeError:
        import threading
        result: dict = {}

        def _worker():
            loop = asyncio.new_event_loop()
            try:
                result["v"] = loop.run_until_complete(coro)
            finally:
                loop.close()

        t = threading.Thread(target=_worker)
        t.start()
        t.join()
        return result["v"]
