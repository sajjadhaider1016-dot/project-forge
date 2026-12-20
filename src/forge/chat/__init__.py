"""Ask questions about a repository: `forgecheck ask` and `forgecheck chat`.

The repository is read locally; only the files chosen for a question (with secrets
redacted and sensitive files skipped) are sent to the model provider the user picks.
"""

from forge.chat.context import RepoIndex
from forge.chat.providers import ProviderError, resolve_provider
from forge.chat.session import ChatSession

__all__ = ["ChatSession", "ProviderError", "RepoIndex", "resolve_provider"]
