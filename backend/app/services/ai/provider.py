from __future__ import annotations

import base64
import json
import re
from abc import ABC, abstractmethod
from typing import Any, Optional

import httpx
from openai import AuthenticationError, OpenAI
from sqlalchemy.orm import Session

from backend.app.core.config import get_env_api_key, is_valid_configured_api_key
from backend.app.models.entities import AIProviderSetting


class AIProviderError(Exception):
    """Raised when an AI provider call fails."""


class MissingAPIKeyError(AIProviderError):
    """Raised when the configured AI provider API key is missing."""


class AIProvider(ABC):
    """Abstract AI provider interface enabling modular provider implementations."""

    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.7) -> dict[str, Any]:
        """Generate a structured JSON response from the text model."""

    @abstractmethod
    def generate_image_bytes(self, prompt: str, size: str = "1024x1024") -> bytes:
        """Generate an image and return raw PNG/JPG bytes."""

    @abstractmethod
    def test_connection(self) -> dict[str, Any]:
        """Verify API connectivity and credentials."""


def _parse_json_from_text(raw: str) -> dict[str, Any]:
    """Extract and parse a JSON object from model output."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    raise AIProviderError("AI model returned invalid JSON output.")


class OpenAIProvider(AIProvider):
    """OpenAI and OpenAI-compatible provider implementation."""

    def __init__(
        self,
        api_key: str,
        text_model: str = "gpt-4o-mini",
        image_model: str = "dall-e-3",
        base_url: str = "",
    ) -> None:
        clean_key = (api_key or "").strip()
        if not is_valid_configured_api_key(clean_key):
            raise MissingAPIKeyError(
                "OpenAI API key is missing or still set to a placeholder. Go to Settings -> AI Configuration (or .env) and enter your real sk-... key."
            )
        self.api_key = clean_key
        self.text_model = text_model or "gpt-4o-mini"
        self.image_model = image_model or "dall-e-3"
        self.base_url = base_url.strip()
        client_kwargs: dict[str, Any] = {
            "api_key": self.api_key,
            "timeout": 90.0,
            "max_retries": 2,
        }
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
        self.client = OpenAI(**client_kwargs)

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.7) -> dict[str, Any]:
        try:
            response = self.client.chat.completions.create(
                model=self.text_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or ""
            return _parse_json_from_text(content)
        except AuthenticationError as exc:
            raise MissingAPIKeyError(
                "OpenAI rejected your API key (401 invalid_api_key). Update it in Settings -> AI Provider Configuration or .env."
            ) from exc
        except Exception as exc:
            if "invalid_api_key" in str(exc).lower() or "401" in str(exc):
                raise MissingAPIKeyError(
                    "OpenAI rejected your API key (401 invalid_api_key). Update it in Settings -> AI Provider Configuration or .env."
                ) from exc
            # Fallback if a custom OpenAI-compatible endpoint rejects response_format
            if "response_format" in str(exc).lower():
                try:
                    response = self.client.chat.completions.create(
                        model=self.text_model,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt + "\n\nRespond ONLY with valid JSON."},
                        ],
                        temperature=temperature,
                    )
                    content = response.choices[0].message.content or ""
                    return _parse_json_from_text(content)
                except Exception as retry_exc:
                    raise AIProviderError(f"AI text generation failed: {retry_exc}") from retry_exc
            raise AIProviderError(f"AI text generation failed: {exc}") from exc

    def generate_image_bytes(self, prompt: str, size: str = "1024x1024") -> bytes:
        try:
            kwargs: dict[str, Any] = {
                "model": self.image_model,
                "prompt": prompt,
                "size": size,
                "n": 1,
            }
            if "dall-e" in self.image_model.lower():
                kwargs["response_format"] = "b64_json"
            result = self.client.images.generate(**kwargs)
            item = result.data[0]
            if getattr(item, "b64_json", None):
                return base64.b64decode(item.b64_json)
            if getattr(item, "url", None):
                with httpx.Client(timeout=45.0) as http_client:
                    img_resp = http_client.get(item.url)
                    img_resp.raise_for_status()
                    return img_resp.content
            raise AIProviderError("Image API did not return image bytes or URL.")
        except Exception as exc:
            raise AIProviderError(f"AI image generation failed: {exc}") from exc

    def test_connection(self) -> dict[str, Any]:
        try:
            models = self.client.models.list()
            available_ids = [m.id for m in list(models.data)[:10]] if getattr(models, "data", None) else []
            return {
                "connected": True,
                "provider": "openai" if not self.base_url else "openai_compatible",
                "text_model": self.text_model,
                "image_model": self.image_model,
                "sample_models": available_ids,
                "message": "API connection verified successfully.",
            }
        except AuthenticationError as exc:
            raise MissingAPIKeyError(
                "OpenAI rejected your API key (401 invalid_api_key). Update it in Settings -> AI Provider Configuration or .env."
            ) from exc
        except Exception as exc:
            if "invalid_api_key" in str(exc).lower() or "401" in str(exc):
                raise MissingAPIKeyError(
                    "OpenAI rejected your API key (401 invalid_api_key). Update it in Settings -> AI Provider Configuration or .env."
                ) from exc
            raise AIProviderError(f"Connection test failed: {exc}") from exc


def get_ai_provider(db: Session) -> AIProvider:
    """Construct the active AIProvider from DB settings + environment API key."""
    setting: Optional[AIProviderSetting] = db.query(AIProviderSetting).first()
    env_var = setting.api_key_env_var if setting else "OPENAI_API_KEY"
    api_key = get_env_api_key(env_var)
    if not setting:
        return OpenAIProvider(api_key=api_key)

    provider_name = (setting.provider_name or "openai").lower()
    if provider_name in {"openai", "openai_compatible"}:
        return OpenAIProvider(
            api_key=api_key,
            text_model=setting.text_model,
            image_model=setting.image_model,
            base_url=setting.base_url if provider_name == "openai_compatible" else "",
        )
    raise AIProviderError(f"Unsupported AI provider '{setting.provider_name}'.")
