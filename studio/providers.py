"""Only this adapter sees the session credential."""

import json
import os
import httpx
from .pixels import decode


class ProviderError(ValueError):
    pass


class OpenAI:
    def __init__(self, key, limit, budget=10.0):
        self.budget = budget
        self.reserved = 0.0
        self.key = key
        self.limit = limit
        self.calls = 0
        self.usage = []

    async def request(self, path, **kwargs):
        if self.calls >= self.limit:
            raise ProviderError(
                "Request budget reached. Increase the per-job limit in Settings."
            )
        reserve = float(
            os.getenv("SPRITE_IMAGE_RESERVE_USD", "0.25")
            if path.startswith("images/")
            else os.getenv("SPRITE_TEXT_RESERVE_USD", "0.20")
        )
        if reserve <= 0 or self.reserved + reserve > self.budget + 1e-8:
            raise ProviderError(
                "Estimated job cost limit reached. Adjust the budget in Settings."
            )
        self.reserved += reserve
        self.calls += 1
        try:
            async with httpx.AsyncClient(timeout=150) as client:
                r = await client.post(
                    "https://api.openai.com/v1/" + path,
                    headers={"Authorization": "Bearer " + self.key},
                    **kwargs,
                )
                if not r.is_success:
                    raise ProviderError(
                        f"OpenAI returned HTTP {r.status_code}. Check your key, credits and model access."
                    )
                data = r.json()
                self.usage.append(data.get("usage") or {})
                return data
        except (httpx.HTTPError, KeyError, TypeError, json.JSONDecodeError):
            raise ProviderError("Provider connection or response failed") from None

    async def structured(self, prompt, images=()):
        content = [{"type": "text", "text": prompt}] + [
            {"type": "image_url", "image_url": {"url": im}} for im in images
        ]
        data = await self.request(
            "chat/completions",
            json={
                "model": "gpt-4.1",
                "max_completion_tokens": 12000,
                "messages": [{"role": "user", "content": content}],
                "response_format": {"type": "json_object"},
            },
        )
        try:
            return json.loads(data["choices"][0]["message"]["content"])
        except (ValueError, TypeError, IndexError, KeyError):
            raise ProviderError(
                "Provider returned malformed structured output"
            ) from None

    async def image(self, prompt, refs):
        fields = {
            "model": "gpt-image-1",
            "prompt": prompt,
            "size": "1024x1024",
            "background": "transparent",
            "quality": "medium",
        }
        if refs:
            from .pixels import png

            files = [
                ("image[]", ("reference.png", png(decode(im)), "image/png"))
                for im in refs
            ]
            result = await self.request("images/edits", data=fields, files=files)
        else:
            result = await self.request("images/generations", json=fields)
        try:
            return decode(
                "data:image/png;base64," + result["data"][0]["b64_json"],
                max_bytes=12_000_000,
            )
        except (KeyError, IndexError, ValueError):
            raise ProviderError("Provider returned an invalid image") from None


class Mock:
    """Deterministic fixtures selected explicitly in the UI."""

    calls = 0
    usage = ()
