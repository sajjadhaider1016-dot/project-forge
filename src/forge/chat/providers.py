"""Model providers for `forgecheck ask` / `forgecheck chat`.

Forge itself has no runtime dependencies, so:

* Anthropic (Claude) uses the official `anthropic` SDK, installed with
  ``pip install "forgecheck[chat]"``. It reads ``ANTHROPIC_API_KEY`` or an ``ant auth login`` profile.
* OpenAI and any OpenAI-compatible server (Ollama, LM Studio, OpenRouter, Groq, ...) and
  Google Gemini are called over plain HTTPS with the standard library.

Keys are read from the environment only; they are never written to disk or printed.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

PROVIDERS = ("anthropic", "openai", "gemini", "ollama")

DEFAULT_MODELS = {
    "anthropic": "claude-opus-5-5",
    "gemini": "gemini-flash-latest",
}
DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "ollama": "http://localhost:11434/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}
HTTP_TIMEOUT_S = 300

OnText = Callable[[str], None]
Message = dict[str, str]  # {"role": "user"|"assistant", "content": "..."}


class ProviderError(Exception):
    """A provider could not be set up or the request failed. The message is safe to show."""


@dataclass
class Reply:
    text: str
    stop_reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class Provider:
    name = "provider"

    def __init__(self, model: str) -> None:
        self.model = model

    def reply(self, system: str, messages: list[Message], on_text: OnText | None = None) -> Reply:
        raise NotImplementedError

    def describe(self) -> str:
        return f"{self.name} ({self.model})"


# --------------------------------------------------------------------------- Anthropic


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model: str, api_key: str | None = None) -> None:
        super().__init__(model)
        try:
            import anthropic
        except ImportError:
            raise ProviderError(
                'the Anthropic provider needs the anthropic package: pip install "forgecheck[chat]"'
            ) from None
        # Typed as Any: the SDK is optional, so Forge's type check must pass without it.
        self._sdk: Any = anthropic
        self._client: Any = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()

    def reply(self, system: str, messages: list[Message], on_text: OnText | None = None) -> Reply:
        sdk = self._sdk
        try:
            # Streaming keeps long answers under HTTP timeouts and shows text as it arrives.
            # "fallbacks: default" lets the API retry on another model if the first one declines.
            with self._client.beta.messages.stream(
                model=self.model,
                max_tokens=64000,
                system=system,
                messages=messages,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                for chunk in stream.text_stream:
                    if on_text:
                        on_text(chunk)
                final: Any = stream.get_final_message()
        except sdk.AuthenticationError:
            raise ProviderError(
                "Anthropic rejected the credentials (check ANTHROPIC_API_KEY or run: ant auth login)"
            ) from None
        except sdk.PermissionDeniedError:
            raise ProviderError("this Anthropic key is not allowed to use that model") from None
        except sdk.NotFoundError:
            raise ProviderError(f"Anthropic does not know the model {self.model!r} (use --model)") from None
        except sdk.RateLimitError:
            raise ProviderError("Anthropic rate limit reached; try again shortly") from None
        except sdk.APIStatusError as exc:
            raise ProviderError(f"Anthropic API error {exc.status_code}: {exc.message}") from None
        except sdk.APIConnectionError:
            raise ProviderError("could not reach the Anthropic API (network or proxy problem)") from None
        except TypeError as exc:
            # No credentials at all: the SDK raises when it cannot build auth headers.
            raise ProviderError(
                f"no Anthropic credentials: set ANTHROPIC_API_KEY or run ant auth login ({exc})"
            ) from None
        text = "".join(b.text for b in final.content if b.type == "text")
        if final.stop_reason == "refusal" and not text:
            text = "(The model declined to answer this question.)"
            if on_text:
                on_text(text)
        usage = getattr(final, "usage", None)
        return Reply(
            text,
            final.stop_reason,
            getattr(usage, "input_tokens", None),
            getattr(usage, "output_tokens", None),
        )


# --------------------------------------------------------------------------- plain HTTPS providers


def _post_sse(url: str, body: dict[str, Any], headers: dict[str, str], who: str) -> Iterator[dict[str, Any]]:
    """POST a JSON body and yield each JSON object from a server-sent-events response."""
    if not url.lower().startswith(("https://", "http://")):
        raise ProviderError(f"{who}: the base URL must start with https:// or http://")
    req = urllib.request.Request(  # noqa: S310 - scheme checked above
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "text/event-stream", **headers},
        method="POST",
    )
    try:
        resp = urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S)  # noqa: S310 - scheme checked above
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            payload = json.loads(exc.read().decode("utf-8", "replace") or "{}")
            error = payload.get("error", payload) if isinstance(payload, dict) else payload
            detail = error.get("message", "") if isinstance(error, dict) else str(error)
        except (ValueError, OSError):
            pass
        hint = {
            401: " (check the API key)",
            403: " (key not allowed)",
            404: " (check --model / --base-url)",
            429: " (rate limited)",
        }
        raise ProviderError(
            f"{who} API error {exc.code}{hint.get(exc.code, '')}: {detail[:300]}".rstrip(": ")
        ) from None
    except urllib.error.URLError as exc:
        raise ProviderError(f"could not reach {who} at {url.split('?')[0]}: {exc.reason}") from None
    except TimeoutError:
        raise ProviderError(f"{who} did not answer within {HTTP_TIMEOUT_S} s") from None
    with resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                return
            try:
                obj = json.loads(data)
            except ValueError:
                continue
            if isinstance(obj, dict):
                if "error" in obj:
                    err = obj["error"]
                    raise ProviderError(f"{who} error: {err.get('message', err) if isinstance(err, dict) else err}")
                yield obj


class OpenAICompatibleProvider(Provider):
    """OpenAI Chat Completions, also served by Ollama, LM Studio, OpenRouter, Groq and others."""

    def __init__(self, name: str, model: str, base_url: str, api_key: str | None) -> None:
        super().__init__(model)
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def describe(self) -> str:
        where = "" if self.base_url == DEFAULT_BASE_URLS.get(self.name) else f" at {self.base_url}"
        return f"{self.name} ({self.model}){where}"

    def reply(self, system: str, messages: list[Message], on_text: OnText | None = None) -> Reply:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        body = {
            "model": self.model,
            "stream": True,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        parts: list[str] = []
        stop = None
        for event in _post_sse(f"{self.base_url}/chat/completions", body, headers, self.name):
            for choice in event.get("choices") or []:
                delta = (choice.get("delta") or {}).get("content")
                if delta:
                    parts.append(delta)
                    if on_text:
                        on_text(delta)
                stop = choice.get("finish_reason") or stop
        return Reply("".join(parts), stop)


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, model: str, api_key: str, base_url: str) -> None:
        super().__init__(model)
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def reply(self, system: str, messages: list[Message], on_text: OnText | None = None) -> Reply:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages
            ],
        }
        url = f"{self.base_url}/models/{self.model}:streamGenerateContent?alt=sse"
        parts: list[str] = []
        stop = None
        for event in _post_sse(url, body, {"x-goog-api-key": self.api_key}, "gemini"):
            for cand in event.get("candidates") or []:
                for part in (cand.get("content") or {}).get("parts") or []:
                    text = part.get("text")
                    if text and not part.get("thought"):
                        parts.append(text)
                        if on_text:
                            on_text(text)
                stop = cand.get("finishReason") or stop
        return Reply("".join(parts), stop)


# --------------------------------------------------------------------------- selection


def _env(*names: str) -> str | None:
    for n in names:
        value = os.environ.get(n, "").strip()
        if value:
            return value
    return None


def detect_provider() -> str | None:
    """Pick a provider from whichever API key is set (Anthropic, then OpenAI, then Gemini)."""
    if _env("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        return "anthropic"
    if _env("OPENAI_API_KEY"):
        return "openai"
    if _env("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        return "gemini"
    return None


SETUP_HELP = """no AI provider is configured. Pick one:
  Claude (Anthropic):  pip install "forgecheck[chat]"  then  set ANTHROPIC_API_KEY=...   (or: ant auth login)
  OpenAI:              set OPENAI_API_KEY=...  and  FORGE_CHAT_MODEL=<model name>
  Google Gemini:       set GEMINI_API_KEY=...
  Local (Ollama):      ollama pull <model>  then  forgecheck chat --provider ollama --model <model>
On macOS/Linux use export NAME=value instead of set. Use --dry-run to see what would be sent."""


def resolve_provider(name: str | None = None, model: str | None = None, base_url: str | None = None) -> Provider:
    name = (name or _env("FORGE_CHAT_PROVIDER") or detect_provider() or "").lower()
    if not name:
        raise ProviderError(SETUP_HELP)
    if name not in PROVIDERS:
        raise ProviderError(f"unknown provider {name!r}; choose one of: {', '.join(PROVIDERS)}")
    model = model or _env("FORGE_CHAT_MODEL") or DEFAULT_MODELS.get(name)
    if not model:
        raise ProviderError(f"the {name} provider needs a model name: use --model NAME or set FORGE_CHAT_MODEL")
    base_url = base_url or _env("FORGE_CHAT_BASE_URL")
    if name == "anthropic":
        return AnthropicProvider(model)
    if name == "gemini":
        key = _env("GEMINI_API_KEY", "GOOGLE_API_KEY")
        if not key:
            raise ProviderError("set GEMINI_API_KEY to use Gemini")
        return GeminiProvider(model, key, base_url or DEFAULT_BASE_URLS["gemini"])
    if name == "openai":
        base = base_url or _env("OPENAI_BASE_URL") or DEFAULT_BASE_URLS["openai"]
        key = _env("OPENAI_API_KEY")
        if not key and base == DEFAULT_BASE_URLS["openai"]:
            raise ProviderError("set OPENAI_API_KEY to use OpenAI (or --base-url for a compatible local server)")
        return OpenAICompatibleProvider("openai", model, base, key)
    return OpenAICompatibleProvider("ollama", model, base_url or DEFAULT_BASE_URLS["ollama"], _env("OLLAMA_API_KEY"))
