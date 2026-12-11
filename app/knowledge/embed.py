from __future__ import annotations

import os
from typing import Protocol

import httpx


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAICompatibleEmbedder:
    def __init__(self, base_url: str, api_key: str, model: str, http_client=None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.http_client = http_client

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self.http_client or httpx
        response = client.post(
            f"{self.base_url}/embeddings",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={"model": self.model, "input": texts},
            timeout=60.0,
        )
        response.raise_for_status()
        data = response.json()["data"]
        return [
            [float(value) for value in item["embedding"]]
            for item in sorted(data, key=lambda item: item.get("index", 0))
        ]


def build_embedder_from_env() -> OpenAICompatibleEmbedder | None:
    api_key = os.getenv("VALVEMIND_EMBED_API_KEY", "").strip()
    if not api_key:
        return None
    return OpenAICompatibleEmbedder(
        base_url=os.getenv("VALVEMIND_EMBED_BASE_URL", "https://api.openai.com/v1"),
        api_key=api_key,
        model=os.getenv("VALVEMIND_EMBED_MODEL", "text-embedding-3-small"),
    )
