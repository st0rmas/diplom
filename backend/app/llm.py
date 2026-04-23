from __future__ import annotations

from dataclasses import dataclass
import logging
from time import perf_counter
from typing import Any

import requests

from app.config import Settings, get_settings
from app.prompts import assistant_system_prompt, planner_system_prompt, rag_answer_prompt, tool_summary_prompt


logger = logging.getLogger("portmind.llm")


@dataclass
class ProviderConfig:
    provider: str
    model: str


class BaseProvider:
    def chat(self, model: str, messages: list[dict[str, str]], *, temperature: float = 0.0) -> str:
        raise NotImplementedError

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class OllamaProvider(BaseProvider):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = settings.ollama_url.rstrip("/")

    def chat(self, model: str, messages: list[dict[str, str]], *, temperature: float = 0.0) -> str:
        started = perf_counter()
        logger.info("ollama.chat.start model=%s messages=%s", model, len(messages))
        response = requests.post(
            f"{self.base_url}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature},
            },
            timeout=self.settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        logger.info("ollama.chat.done model=%s elapsed=%.2fs", model, perf_counter() - started)
        return payload["message"]["content"].strip()

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        started = perf_counter()
        logger.info("ollama.embed.start model=%s inputs=%s", model, len(texts))
        response = requests.post(
            f"{self.base_url}/api/embed",
            json={"model": model, "input": texts},
            timeout=self.settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        logger.info("ollama.embed.done model=%s elapsed=%.2fs", model, perf_counter() - started)
        return payload["embeddings"]


class YandexCloudProvider(BaseProvider):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.api_url = settings.yandex_cloud_api_url or "https://llm.api.cloud.yandex.net/v1/chat/completions"
        self.api_key = settings.yandex_cloud_api_key
        self.folder_id = settings.yandex_cloud_folder_id
        self.project_id = settings.yandex_cloud_project_id

    def chat(self, model: str, messages: list[dict[str, str]], *, temperature: float = 0.0) -> str:
        if not self.api_key:
            raise ValueError("YANDEX_CLOUD_API_KEY не задан.")

        started = perf_counter()
        logger.info("yandex.chat.start model=%s messages=%s", model, len(messages))
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.project_id or self.folder_id:
            headers["OpenAI-Project"] = self.project_id or self.folder_id or ""

        response = requests.post(
            self._chat_endpoint(),
            headers=headers,
            json={
                "model": self._model_uri(model),
                "messages": messages,
                "temperature": temperature,
                "max_tokens": self.settings.yandex_cloud_max_tokens,
            },
            timeout=90,
        )
        if not response.ok:
            logger.error(
                "yandex.chat.error model=%s status=%s body=%s",
                model,
                response.status_code,
                response.text[:2000],
            )
            response.raise_for_status()
        data = response.json()
        logger.info("yandex.chat.done model=%s elapsed=%.2fs", model, perf_counter() - started)
        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"Неожиданный ответ Yandex Cloud: {data}") from exc

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError("Embedding через Yandex Cloud ещё не подключён.")

    def _model_uri(self, model: str) -> str:
        if model.startswith("gpt://"):
            return model
        if not self.folder_id:
            raise ValueError("YANDEX_CLOUD_FOLDER_ID нужен, если модель задана не полным URI gpt://...")
        return f"gpt://{self.folder_id}/{model}"

    def _chat_endpoint(self) -> str:
        normalized = self.api_url.rstrip("/")
        if normalized.endswith("/chat/completions"):
            return normalized
        if normalized.endswith("/v1"):
            return f"{normalized}/chat/completions"
        return normalized


def _provider_factory(provider_name: str, settings: Settings) -> BaseProvider:
    normalized = provider_name.lower().strip()
    if normalized == "ollama":
        return OllamaProvider(settings)
    if normalized in {"yandex", "yandex_cloud", "yandex-cloud"}:
        return YandexCloudProvider(settings)
    raise ValueError(f"Неподдерживаемый LLM provider: {provider_name}")


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._planner_provider = _provider_factory(self.settings.planner_provider, self.settings)
        self._answer_provider = _provider_factory(self.settings.answer_provider, self.settings)
        self._embedding_provider = _provider_factory(self.settings.embedding_provider, self.settings)

    @property
    def planner_config(self) -> ProviderConfig:
        return ProviderConfig(provider=self.settings.planner_provider, model=self.settings.planner_model)

    @property
    def answer_config(self) -> ProviderConfig:
        return ProviderConfig(provider=self.settings.answer_provider, model=self.settings.answer_model)

    @property
    def embedding_config(self) -> ProviderConfig:
        return ProviderConfig(provider=self.settings.embedding_provider, model=self.settings.embedding_model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        logger.info("embedding.request provider=%s model=%s texts=%s", self.settings.embedding_provider, self.settings.embedding_model, len(texts))
        return self._embedding_provider.embed(self.settings.embedding_model, texts)

    def run_planner(self, question: str, tool_catalog: str, collection_available: bool) -> str:
        logger.info(
            "planner.request provider=%s model=%s collection_available=%s question=%r",
            self.settings.planner_provider,
            self.settings.planner_model,
            collection_available,
            question[:200],
        )
        user_prompt = f"""
User question:
{question}

Document collection is available: {"yes" if collection_available else "no"}

Available tools:
{tool_catalog}

Return JSON with this exact shape:
{{
  "route": "tool_only|rag_only|tool_plus_rag|clarify|reject_out_of_domain",
  "intent": "short_intent_name",
  "entities": [{{"type": "entity_type", "value": "entity_value"}}],
  "arguments": {{}},
  "confidence": 0.0,
  "fallback_policy": "short fallback rule",
  "reason": "short explanation"
}}
""".strip()
        return self._planner_provider.chat(
            self.settings.planner_model,
            [
                {"role": "system", "content": planner_system_prompt()},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
        )

    def answer_from_context(self, question: str, context_blocks: list[str]) -> str:
        logger.info(
            "answer.request provider=%s model=%s context_blocks=%s question=%r",
            self.settings.answer_provider,
            self.settings.answer_model,
            len(context_blocks),
            question[:200],
        )
        return self._answer_provider.chat(
            self.settings.answer_model,
            [
                {"role": "system", "content": assistant_system_prompt()},
                {"role": "user", "content": rag_answer_prompt(question, context_blocks)},
            ],
            temperature=0.1,
        )

    def summarize_tool_result(self, question: str, tool_result: dict[str, Any]) -> str:
        logger.info(
            "tool.summary.request provider=%s model=%s tool=%s operation=%s question=%r",
            self.settings.answer_provider,
            self.settings.answer_model,
            tool_result.get("tool_name"),
            tool_result.get("operation"),
            question[:200],
        )
        return self._answer_provider.chat(
            self.settings.answer_model,
            [
                {"role": "system", "content": assistant_system_prompt()},
                {"role": "user", "content": tool_summary_prompt(question, tool_result)},
            ],
            temperature=0.1,
        )

    def ping(self) -> dict[str, Any]:
        try:
            response = requests.get(f"{self.settings.ollama_url}/api/tags", timeout=3)
            return {"ok": response.ok, "status_code": response.status_code}
        except requests.RequestException as exc:
            return {"ok": False, "error": str(exc)}
