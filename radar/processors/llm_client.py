"""LLM client using DeepSeek API (openai-compat)."""

import json
import os
from typing import Any

from openai import AsyncOpenAI


class LLMClient:
    """Thin wrapper around AsyncOpenAI for structured JSON extraction."""

    def __init__(self, model: str = ""):
        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        base_url = os.getenv("DEEPSEEK_API_URL", "https://api.deepseek.com")
        self.model = model or os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")
        if not api_key:
            raise RuntimeError("DEEPSEEK_API_KEY not set in environment")
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    async def extract_json(self, prompt: str, text: str, max_tokens: int = 2000) -> dict:
        """Send prompt + text to LLM and parse JSON response."""
        content = f"{prompt}\n\n{text}"
        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": content}],
            temperature=0.0,
            max_tokens=max_tokens,
        )
        raw = resp.choices[0].message.content.strip()
        return self._parse_json(raw)

    async def chat(self, system: str, user: str, max_tokens: int = 2000) -> str:
        """Simple chat completion."""
        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.0,
            max_tokens=max_tokens,
            extra_body={"thinking": {"type": "enabled"}}, 
            reasoning_effort="xhigh"
        )
        return resp.choices[0].message.content.strip()

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """Parse JSON from LLM output, handling markdown code fences."""
        text = raw.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # remove first fence line
            if lines[0].startswith("```"):
                lines = lines[1:]
            # remove last fence line
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"_raw": raw, "_parse_error": True}
