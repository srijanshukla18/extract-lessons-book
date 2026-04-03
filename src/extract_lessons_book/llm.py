from __future__ import annotations

import json
from urllib import error, request

from .models import LLMSettings
from .prompts import SYSTEM_PROMPT, build_advice_prompt, build_flowchart_prompt, build_synthesis_prompt


class OpenAICompatibleLLM:
    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings

    def extract_advice(self, book_title: str, book_text: str) -> str:
        return self._chat(build_advice_prompt(book_title, book_text))

    def synthesize_advice(self, book_title: str, chunk_markdown: list[str]) -> str:
        return self._chat(build_synthesis_prompt(book_title, chunk_markdown))

    def generate_flowchart(self, book_title: str, advice_markdown: str) -> str:
        return self._chat(build_flowchart_prompt(book_title, advice_markdown))

    def _chat(self, user_prompt: str) -> str:
        if not self.settings.api_key:
            raise ValueError("Missing API key. Set OPENAI_API_KEY or pass --llm-api-key.")

        payload = {
            "model": self.settings.model,
            "temperature": self.settings.temperature,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        url = self.settings.base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        req = request.Request(url, data=body, headers=headers, method="POST")

        try:
            with request.urlopen(req, timeout=self.settings.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"LLM request failed with HTTP {exc.code}: {detail}") from exc

        return _extract_message_content(data).strip()


def _extract_message_content(payload: dict) -> str:
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError(f"Unexpected LLM response: {payload}")
    message = choices[0].get("message") or {}
    content = message.get("content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        fragments: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                fragments.append(item.get("text", ""))
            elif isinstance(item, dict) and "text" in item:
                fragments.append(str(item["text"]))
            else:
                fragments.append(str(item))
        return "".join(fragments)
    return str(content)
