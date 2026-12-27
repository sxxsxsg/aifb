"""BYOK LLM client: any OpenAI-compatible chat endpoint.

The API key comes from the OS keyring (reference in config) or the
AIFB_LLM_API_KEY environment variable for local dev. It is never stored
in a profile and never sent anywhere except the configured endpoint.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass
from typing import List, Optional

from ..profiles import secrets


@dataclass
class LlmConfig:
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    api_key_ref: Optional[str] = None  # keyring reference

    def api_key(self) -> str:
        key = secrets.get_secret(self.api_key_ref) or os.environ.get(
            "AIFB_LLM_API_KEY")
        if not key:
            raise RuntimeError(
                "no LLM API key: set AIFB_LLM_API_KEY or a keyring reference")
        return key


class LlmClient:
    def __init__(self, config: LlmConfig):
        self.config = config

    def chat(self, messages: List[dict], timeout: float = 120.0) -> str:
        if not self.config.base_url.startswith(("https://", "http://")):
            raise RuntimeError("LLM base_url must be http(s)")
        body = json.dumps({
            "model": self.config.model,
            "messages": messages,
            "temperature": 0,
        }).encode("utf-8")
        req = urllib.request.Request(
            self.config.base_url.rstrip("/") + "/chat/completions",
            data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.config.api_key()}"})
        # Never route the LLM call through inherited proxy env vars.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
