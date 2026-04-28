import openai

from settings import settings


class LLMClient:
    """Wraps any OpenAI-compatible REST endpoint."""

    def __init__(self, api_key: str, model: str, base_url: str | None = None) -> None:
        self._client = openai.AsyncOpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    async def complete(self, prompt: str) -> str:
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        return response.choices[0].message.content or ""


def _base_url(url) -> str | None:
    return str(url) if url else None


def get_client() -> LLMClient:
    return LLMClient(
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        base_url=_base_url(settings.llm_base_url),
    )


def get_eval_client() -> LLMClient:
    """Return an LLMClient for DeepEval judging.

    Reads EVAL_LLM_* from .env; falls back to the agent LLM settings if unset.
    """
    return LLMClient(
        api_key=settings.eval_llm_api_key or settings.llm_api_key,
        model=settings.eval_llm_model or settings.llm_model,
        base_url=_base_url(settings.eval_llm_base_url or settings.llm_base_url),
    )
