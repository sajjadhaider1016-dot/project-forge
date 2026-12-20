# Ask questions about your code

`forgecheck ask` answers one question in the terminal; `forgecheck chat` opens a chat window for a
conversation. Both read the
repository on your machine and send only what each question needs to the AI provider you choose.

## Set up a provider

The simplest way: run `forgecheck chat`. If no key is set, the window opens on a setup screen:
pick a provider, paste your API key, and tick "Remember on this computer" to skip this next time.
"AI settings" in the window changes it later.

| Provider | Key (environment variable) | Model |
|---|---|---|
| Groq (free tier, recommended) | `GROQ_API_KEY`, from [console.groq.com/keys](https://console.groq.com/keys) | chosen from the models your key can use (a large general model such as `openai/gpt-oss-120b`) |
| Claude (Anthropic) | `ANTHROPIC_API_KEY`; also run `pip install "forgecheck[chat]"` | `claude-opus-5-5` |
| OpenAI | `OPENAI_API_KEY` | required: `--model NAME` or `FORGE_CHAT_MODEL` |
| Google Gemini | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) | `gemini-flash-latest` |

Order of precedence: command-line options, then environment variables, then the choice saved
from the window. With several keys set, Forge picks Groq, then Anthropic, then OpenAI, then Gemini.
Override with `--provider` / `FORGE_CHAT_PROVIDER` and `--model` / `FORGE_CHAT_MODEL`.

The saved choice lives in your user profile, not in the repository:
`%APPDATA%\forgecheck\chat.json` on Windows, `~/.config/forgecheck/chat.json` elsewhere (file
readable only by you on macOS and Linux). Unticking "Remember" deletes it. It holds your key in
plain text, like other developer tools' config files; don't use it on a shared account.

Windows (Command Prompt), using an environment variable instead of the window:

```bat
set GROQ_API_KEY=your-key
cd C:\path\to\your-project
forgecheck chat
```

PowerShell uses `$env:GROQ_API_KEY = "your-key"`; macOS and Linux use `export GROQ_API_KEY=your-key`.

Advanced: Forge never uses a local model unless you ask for one. `--provider ollama --model NAME`
uses a local Ollama server, and `--provider openai --base-url URL --model NAME` uses any other
OpenAI-compatible server.

## Examples

```bash
forgecheck ask "where is the login handled and how is the session token made?"
forgecheck ask -C ../api "why would /orders return 500 when the cart is empty?"
forgecheck ask --file src/billing.py "is there a rounding bug in charge()?"
forgecheck verify . --execute --evidence-out .forge-evidence/verify.json
forgecheck ask --evidence .forge-evidence "which tests failed and what is the likely cause?"
forgecheck chat . --provider groq
```

## The chat window

`forgecheck chat [PATH]` starts a small web server on `127.0.0.1` and opens the chat window in your
default browser. Answers stream in as they are written, code blocks have a Copy button, and each
answer lists the files it was based on. Use the "Always include" box to pin files and "New
conversation" to start over. Press Ctrl+C in the terminal to stop.

- `--no-browser` prints the link instead of opening it; `--port N` picks the port.
- `--terminal` chats in the terminal instead (also used automatically when input is piped).
- Only this computer can reach the window: the server listens on the loopback address, every
  request needs a random per-run token from the link, requests naming another host are refused,
  and the page loads nothing from the internet. Answers are shown as text, never run as HTML.

In the terminal (`--terminal`):

| Command | Effect |
|---|---|
| `/add PATH` | Always include this file (a unique file name is enough) |
| `/drop PATH` | Stop always including it |
| `/files` | Files sent with the last answer, and pinned files |
| `/clear` | Forget the conversation |
| `/exit` | Leave (also Ctrl+D, or Ctrl+Z then Enter on Windows) |

## What is sent, and what is not

For each question Forge sends:

- a short overview of the repository (languages, entry points, test folders, file list);
- the files that best match the question, whole when small and as numbered excerpts when large,
  up to `--max-context` KB (default 60); files you pinned come first;
- Forge evidence you passed with `--evidence`;
- the conversation so far (questions and answers, without the earlier file excerpts).

Forge never reads `.env` files (except `.env.example`-style templates), private keys,
certificates, credential files, lock files or binaries, and redacts secret values in everything it
sends, using the same patterns as `forgecheck scan secrets`. Redaction is pattern-based and can miss
unusual secrets; run `forgecheck ask --dry-run ...` (add `--json` for the full text) to see exactly
what would leave your machine. Keys are read from the environment only and are never written or
printed. Use Ollama for code that must not leave your computer.

## How files are chosen

Retrieval is local keyword search with no index to build: each question's words (identifiers are
also split, so `makeSessionToken` matches `session` and `token`) are scored against file paths and
contents, rarer words counting more. The previous question is included, so follow-ups such as "and
where is it called?" stay on topic. If the answer says it needs a file it was not shown, `/add` it.

## Limits

- Answers come from a language model and can be wrong. The assistant is told to separate what the
  code shows, what Forge's evidence shows, and its own suggestions, and to cite `path:line`; check
  the cited lines before acting.
- `ask` and `chat` do not run commands or change files. Use `forgecheck verify` to test a change.
- Very large repositories are searched up to 20,000 files; files over 512 KB are skipped.
