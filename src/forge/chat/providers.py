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
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROVIDERS = ("groq", "anthropic", "openai", "gemini", "ollama")

DEFAULT_MODELS = {
    "anthropic": "claude-opus-5-5",
    "gemini": "gemini-flash-latest",
}
DEFAULT_BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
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
    """Pick a provider from whichever API key is set (Groq, then Anthropic, then OpenAI, then Gemini)."""
    if _env("GROQ_API_KEY"):
        return "groq"
    if _env("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        return "anthropic"
    if _env("OPENAI_API_KEY"):
        return "openai"
    if _env("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        return "gemini"
    return None


SETUP_HELP = """no AI provider is set up. Easiest: run  forgecheck chat  and pick a provider in the window.
Or set one API key before running Forge:
  Groq (free tier):    set GROQ_API_KEY=...
  Claude (Anthropic):  pip install "forgecheck[chat]"  then  set ANTHROPIC_API_KEY=...
  OpenAI:              set OPENAI_API_KEY=...  and  set FORGE_CHAT_MODEL=<model name>
  Google Gemini:       set GEMINI_API_KEY=...
On macOS/Linux use export NAME=value instead of set. Use --dry-run to see what would be sent."""

# Cloud providers offered in the chat window's setup screen. Ollama stays available only
# when asked for explicitly with --provider ollama.
CLOUD_PROVIDERS = {
    "groq": {"label": "Groq", "key_env": "GROQ_API_KEY", "keys_url": "https://console.groq.com/keys"},
    "anthropic": {
        "label": "Claude (Anthropic)",
        "key_env": "ANTHROPIC_API_KEY",
        "keys_url": "https://console.anthropic.com/",
    },
    "openai": {"label": "OpenAI", "key_env": "OPENAI_API_KEY", "keys_url": "https://platform.openai.com/api-keys"},
    "gemini": {"label": "Google Gemini", "key_env": "GEMINI_API_KEY", "keys_url": "https://aistudio.google.com/apikey"},
}
_ENV_KEYS = {
    "groq": ("GROQ_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
    "openai": ("OPENAI_API_KEY",),
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "ollama": ("OLLAMA_API_KEY",),
}


# --------------------------------------------------------------------------- saved settings


def settings_path() -> Path:
    """Where `forgecheck chat` remembers the provider chosen in the window (per user, not per repo)."""
    override = _env("FORGE_CHAT_SETTINGS")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "forgecheck" / "chat.json"


def load_settings() -> dict[str, str]:
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if k in ("provider", "api_key", "model") and isinstance(v, str) and v}


def save_settings(provider: str, api_key: str, model: str | None) -> Path:
    """Store the choice in the user's own profile, readable only by them where the OS supports it."""
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"provider": provider, "api_key": api_key, **({"model": model} if model else {})}
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    os.replace(tmp, path)
    return path


def forget_settings() -> bool:
    try:
        settings_path().unlink()
        return True
    except OSError:
        return False


# --------------------------------------------------------------------------- resolution


def resolve_provider(
    name: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    use_saved: bool = True,
) -> Provider:
    """Precedence: arguments, then environment variables, then the choice saved from the chat window."""
    saved = load_settings() if use_saved else {}
    name = (name or _env("FORGE_CHAT_PROVIDER") or detect_provider() or saved.get("provider") or "").lower()
    if not name:
        raise ProviderError(SETUP_HELP)
    if name not in PROVIDERS:
        raise ProviderError(f"unknown provider {name!r}; choose one of: {', '.join(PROVIDERS)}")
    same = saved.get("provider") == name
    key = api_key or _env(*_ENV_KEYS[name]) or (saved.get("api_key") if same else None)
    model = model or _env("FORGE_CHAT_MODEL") or (saved.get("model") if same else None) or DEFAULT_MODELS.get(name)
    base_url = base_url or _env("FORGE_CHAT_BASE_URL")
    if name == "groq":
        if not key:
            raise ProviderError("set GROQ_API_KEY to use Groq (free key at https://console.groq.com/keys)")
        base = base_url or DEFAULT_BASE_URLS["groq"]
        # Groq's line-up changes often, so ask which models this key can use and pick a strong one.
        return OpenAICompatibleProvider("groq", model or best_groq_model(base, key), base, key)
    if not model:
        raise ProviderError(f"the {name} provider needs a model name: use --model NAME or set FORGE_CHAT_MODEL")
    if name == "anthropic":
        return AnthropicProvider(model, key)
    if name == "gemini":
        if not key:
            raise ProviderError("set GEMINI_API_KEY to use Gemini")
        return GeminiProvider(model, key, base_url or DEFAULT_BASE_URLS["gemini"])
    if name == "openai":
        base = base_url or _env("OPENAI_BASE_URL") or DEFAULT_BASE_URLS["openai"]
        if not key and base == DEFAULT_BASE_URLS["openai"]:
            raise ProviderError("set OPENAI_API_KEY to use OpenAI (or --base-url for a compatible server)")
        return OpenAICompatibleProvider("openai", model, base, key)
    return OpenAICompatibleProvider("ollama", model, base_url or DEFAULT_BASE_URLS["ollama"], key)


_NOT_CHAT = re.compile(r"whisper|guard|tts|playai|orpheus|audio|speech|vision|embed|compound|allam|distil")
# Larger general models first; the first one the key can use wins.
GROQ_PREFERENCE = ("gpt-oss-120b", "kimi-k2", "llama-4-maverick", "qwen3", "llama-3.3-70b", "gpt-oss-20b", "llama")


def pick_groq_model(ids: list[str]) -> str | None:
    """Choose a general chat model from Groq's /models listing."""
    usable = sorted(mid for mid in ids if not _NOT_CHAT.search(mid.lower()))
    for wanted in GROQ_PREFERENCE:
        matches = [mid for mid in usable if wanted in mid.lower()]
        if matches:
            return max(matches)  # dated variants sort after the base name, e.g. kimi-k2-instruct-0905
    return usable[0] if usable else None


def list_models(base_url: str, api_key: str | None, who: str) -> list[str]:
    """GET {base_url}/models from an OpenAI-compatible API."""
    url = f"{base_url.rstrip('/')}/models"
    if not url.lower().startswith(("https://", "http://")):
        raise ProviderError(f"{who}: the base URL must start with https:// or http://")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    req = urllib.request.Request(url, headers=headers)  # noqa: S310 - scheme checked above
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - scheme checked above
            payload = json.loads(resp.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as exc:
        hint = {401: " (check the API key)", 403: " (key not allowed)"}.get(exc.code, "")
        raise ProviderError(f"{who} API error {exc.code}{hint}") from None
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ProviderError(f"could not reach {who} at {url}: {getattr(exc, 'reason', exc)}") from None
    except ValueError:
        raise ProviderError(f"{who} returned an unreadable model list") from None
    data = payload.get("data") if isinstance(payload, dict) else None
    return [str(m.get("id")) for m in data or [] if isinstance(m, dict) and m.get("id")]


def best_groq_model(base_url: str, api_key: str) -> str:
    model = pick_groq_model(list_models(base_url, api_key, "groq"))
    if not model:
        raise ProviderError("Groq did not list a chat model for this key; name one with --model")
    return model


def anthropic_sdk_installed() -> bool:
    import importlib.util

    return importlib.util.find_spec("anthropic") is not None
