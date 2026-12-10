from __future__ import annotations

import os

import httpx


class OpenAICompatibleClient:
    def __init__(self, base_url: str, api_key: str, model: str, http_client=None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.http_client = http_client

    def chat(self, messages: list[dict]) -> str:
        client = self.http_client or httpx
        response = client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={"model": self.model, "messages": messages, "temperature": 0},
            timeout=60.0,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


def build_client_from_env() -> OpenAICompatibleClient | None:
    api_key = os.getenv("VALVEMIND_LLM_API_KEY")
    if not api_key:
        return None
    return OpenAICompatibleClient(
        base_url=os.getenv("VALVEMIND_LLM_BASE_URL", "https://api.openai.com/v1"),
        api_key=api_key,
        model=os.getenv("VALVEMIND_LLM_MODEL", "gpt-4o-mini"),
    )
