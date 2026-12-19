"""Safe command runner.

* argv lists only; ``shell=False`` always.
* Timeout with process-tree termination.
* Output capped (the tail is kept, because errors usually appear last).
* An execution policy that blocks destructive, publishing, deployment,
  dependency-installation and inline-shell commands by default.

The policy is a guard-rail, not a sandbox: a permitted program (for example a
test runner) can still execute arbitrary code from the repository.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from forge.pathsearch import which as safe_which

DEFAULT_TIMEOUT_S = 600.0
DEFAULT_MAX_OUTPUT = 256 * 1024
POLICY_NAME = "forge-default-v1"


@dataclass(frozen=True)
class ExecutionPolicy:
    allow_install: bool = False
    allow_network_tools: bool = False
    allow_production: bool = False
    name: str = POLICY_NAME


DEFAULT_POLICY = ExecutionPolicy()

_ALWAYS_DENY = {
    "rm",
    "rmdir",
    "del",
    "erase",
    "rd",
    "format",
    "mkfs",
    "dd",
    "shred",
    "shutdown",
    "reboot",
    "halt",
    "poweroff",
    "sudo",
    "su",
    "doas",
    "runas",
    "chown",
    "diskpart",
    "reg",
    "regedit",
    "crontab",
    "launchctl",
    "systemctl",
    "service",
    "dropdb",
    "dropuser",
    "kill",
    "killall",
    "pkill",
    "taskkill",
    "mv",
    "move",
}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish", "cmd", "powershell", "pwsh"}
_SHELL_INLINE_FLAGS = {"-c", "/c", "/k", "-command", "-encodedcommand", "-e", "-ec", "-enc"}
_NETWORK_TOOLS = {
    "curl",
    "wget",
    "scp",
    "sftp",
    "ssh",
    "rsync",
    "nc",
    "ncat",
    "netcat",
    "ftp",
    "telnet",
    "invoke-webrequest",
}
_CLOUD_CLIS = {
    "aws",
    "gcloud",
    "az",
    "doctl",
    "flyctl",
    "fly",
    "heroku",
    "vercel",
    "netlify",
    "firebase",
    "railway",
    "eb",
    "serverless",
    "sls",
    "ansible-playbook",
    "ansible",
    "cdk",
    "sam",
    "wrangler",
    "pulumi",
}
_GIT_READ_ONLY = {
    "status",
    "diff",
    "log",
    "show",
    "rev-parse",
    "ls-files",
    "describe",
    "blame",
    "rev-list",
    "merge-base",
    "cat-file",
    "symbolic-ref",
    "for-each-ref",
    "version",
    "--version",
    "shortlog",
    "name-rev",
    "ls-tree",
    "grep",
    "check-ignore",
    "var",
    "help",
}
_PUBLISH = {
    ("npm", "publish"),
    ("npm", "unpublish"),
    ("npm", "deprecate"),
    ("pnpm", "publish"),
    ("yarn", "publish"),
    ("yarn", "npm"),
    ("twine", "upload"),
    ("cargo", "publish"),
    ("cargo", "yank"),
    ("gem", "push"),
    ("poetry", "publish"),
    ("flit", "publish"),
    ("hatch", "publish"),
    ("uv", "publish"),
    ("mvn", "deploy"),
    ("gradle", "publish"),
    ("gradlew", "publish"),
    ("dotnet", "nuget"),
    ("docker", "push"),
    ("podman", "push"),
    ("gh", "release"),
    ("gh", "pr"),
    ("gh", "repo"),
    ("gh", "api"),
    ("goreleaser", "release"),
}
_INSTALL = {
    ("pip", "install"),
    ("pip3", "install"),
    ("pip", "uninstall"),
    ("pip3", "uninstall"),
    ("npm", "install"),
    ("npm", "i"),
    ("npm", "ci"),
    ("npm", "add"),
    ("npm", "uninstall"),
    ("npm", "update"),
    ("pnpm", "install"),
    ("pnpm", "i"),
    ("pnpm", "add"),
    ("yarn", "add"),
    ("yarn", "install"),
    ("cargo", "install"),
    ("go", "install"),
    ("go", "get"),
    ("gem", "install"),
    ("bundle", "install"),
    ("composer", "install"),
    ("composer", "require"),
    ("poetry", "install"),
    ("poetry", "add"),
    ("uv", "pip"),
    ("uv", "add"),
    ("uv", "sync"),
    ("apt", "install"),
    ("apt-get", "install"),
    ("brew", "install"),
    ("choco", "install"),
    ("winget", "install"),
    ("dotnet", "add"),
    ("conda", "install"),
    ("pipx", "install"),
    ("npx", "--yes"),
    ("npx", "-y"),
}
_INFRA_SUBCOMMANDS = {
    "kubectl": {
        "apply",
        "delete",
        "create",
        "replace",
        "patch",
        "scale",
        "rollout",
        "drain",
        "edit",
        "set",
        "label",
        "annotate",
        "cordon",
        "taint",
        "exec",
        "cp",
    },
    "helm": {"install", "upgrade", "uninstall", "delete", "rollback"},
    "terraform": {"apply", "destroy", "import", "state", "taint", "untaint", "force-unlock"},
    "tofu": {"apply", "destroy", "import", "state", "taint", "untaint", "force-unlock"},
    "docker": {"rm", "rmi", "kill", "stop", "prune", "system", "volume", "network", "swarm", "service", "stack"},
    "docker-compose": {"down", "rm", "kill", "stop"},
}


def _program_name(argv0: str) -> str:
    name = Path(argv0.replace("\\", "/")).name.lower()
    for ext in (".exe", ".cmd", ".bat", ".ps1", ".com"):
        if name.endswith(ext):
            name = name[: -len(ext)]
    return name


def check_policy(argv: Sequence[str], policy: ExecutionPolicy = DEFAULT_POLICY) -> str | None:
    """Return a reason string if ``argv`` is blocked by ``policy``; otherwise None."""
    if not argv or not argv[0].strip():
        return "empty command"
    if any("\0" in a for a in argv):
        return "NUL byte in argument"
    prog = _program_name(argv[0])
    args = [a.lower() for a in argv[1:]]
    # `python -m pip install ...` / `py -m pip install` are installs too.
    if prog in {"python", "python3", "py"} or prog.startswith("python3."):
        if len(args) >= 2 and args[0] == "-m":
            inner = [args[1], *args[2:]]
            return check_policy(inner, policy) if inner[0] in {"pip", "pip3", "twine", "uv"} else None
        if args and args[0] == "-c":
            return "inline interpreter code (-c) is not allowed; put it in a file"
        return None
    if (
        prog in {"node", "ruby", "perl", "php", "deno", "bun"}
        and args
        and args[0] in {"-e", "--eval", "-p", "-r", "--print"}
    ):
        return f"inline interpreter code ({args[0]}) is not allowed; put it in a file"
    if prog in _ALWAYS_DENY:
        return f"'{prog}' is destructive or privileged and is always blocked"
    if prog in _SHELLS and any(a in _SHELL_INLINE_FLAGS for a in args):
        return f"inline shell execution ('{prog} {argv[1]}') bypasses argv safety and is blocked"
    if prog == "git":
        sub, rest, i = "", [], 0
        while i < len(args):
            a = args[i]
            if a in {"-c", "-C", "--git-dir", "--work-tree", "--namespace", "--exec-path"}:
                i += 2
                continue
            if a.startswith("-"):
                if a in {"--version", "--help"}:
                    sub = a
                    break
                i += 1
                continue
            sub, rest = a, args[i + 1 :]
            break
        args = [sub, *rest]
        if sub == "branch" and any(
            a in {"-d", "-m", "-c", "--delete", "--move", "--copy", "-f", "--force"} for a in rest
        ):
            return "git branch modification is blocked"
        if sub == "config" and not any(a in {"--get", "--list", "-l", "--get-all"} for a in rest):
            return "git config writes are blocked"
        if sub == "remote" and rest and rest[0] not in {"-v", "--verbose", "show", "get-url"}:
            return "git remote modification is blocked"
        if sub and sub not in _GIT_READ_ONLY | {"branch", "config", "remote"}:
            return f"'git {sub}' can modify the repository or a remote and is blocked"
        return None
    first = args[0] if args else ""
    second = args[1] if len(args) > 1 else ""
    if (prog, first) in _PUBLISH or (
        prog in {"npm", "pnpm", "yarn"} and first == "run" and second.startswith("publish")
    ):
        return f"publishing ('{prog} {first}') requires explicit human action outside forge"
    if (prog, first) in _INSTALL and not policy.allow_install:
        return f"dependency installation ('{prog} {first}') is blocked; rerun with --allow-install if intended"
    if prog in _CLOUD_CLIS and not policy.allow_production:
        return f"cloud/deployment CLI '{prog}' is blocked; production operations need explicit authorization"
    if prog in _INFRA_SUBCOMMANDS and first in _INFRA_SUBCOMMANDS[prog] and not policy.allow_production:
        return f"'{prog} {first}' changes infrastructure and is blocked"
    if prog == "docker" and first == "compose" and second in _INFRA_SUBCOMMANDS["docker-compose"]:
        return f"'docker compose {second}' is blocked"
    if prog in _NETWORK_TOOLS and not policy.allow_network_tools:
        return f"network tool '{prog}' is blocked; use 'forgecheck probe' for endpoint checks"
    if prog in {"npm", "pnpm", "yarn"} and any(a in {"deploy", "release"} for a in args[:2]):
        return f"'{prog} {' '.join(args[:2])}' looks like a release/deploy and is blocked"
    return None


@dataclass
class CommandResult:
    argv: list[str]
    cwd: str
    exit_code: int | None = None
    duration_s: float | None = None
    timed_out: bool = False
    interrupted: bool = False
    stdout: str = ""
    stderr: str = ""
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    error: str | None = None
    blocked: str | None = None
    resolved_program: str | None = None
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and self.error is None and self.blocked is None


class _TailBuffer:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.buf = bytearray()
        self.truncated = False

    def feed(self, chunk: bytes) -> None:
        self.buf.extend(chunk)
        if len(self.buf) > self.limit:
            del self.buf[: len(self.buf) - self.limit]
            self.truncated = True

    def text(self) -> str:
        return self.buf.decode("utf-8", errors="replace")


def _pump(stream: object, sink: _TailBuffer) -> None:
    read = stream.read  # type: ignore[attr-defined]
    while True:
        chunk = read(65536)
        if not chunk:
            break
        sink.feed(chunk)


def _kill_tree(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is not None:
        return
    try:
        if sys.platform == "win32":
            # Full path: a taskkill.exe earlier on PATH (for example in the repository) must not run.
            taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
            subprocess.run(
                [str(taskkill), "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=15, check=False
            )
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        proc.kill()
    except OSError:
        pass


def run_command(
    argv: Sequence[str],
    cwd: Path,
    *,
    timeout: float = DEFAULT_TIMEOUT_S,
    max_output: int = DEFAULT_MAX_OUTPUT,
    env: Mapping[str, str] | None = None,
    policy: ExecutionPolicy = DEFAULT_POLICY,
    enforce_policy: bool = True,
) -> CommandResult:
    argv = [str(a) for a in argv]
    result = CommandResult(argv=argv, cwd=str(cwd))
    if enforce_policy:
        reason = check_policy(argv, policy)
        if reason:
            result.blocked = reason
            return result
    if not argv:
        result.error = "empty command"
        return result
    if os.path.isabs(argv[0]):
        program: str | None = argv[0]
    elif os.sep in argv[0] or (os.altsep and os.altsep in argv[0]):
        local = Path(cwd) / argv[0]  # an explicit relative path means the command's directory
        program = str(local) if local.is_file() else None
    else:
        program = safe_which(argv[0])
    if program is None:
        result.error = f"program not found on PATH: {argv[0]}"
        return result
    result.resolved_program = Path(program).name
    if not cwd.is_dir():
        result.error = f"working directory does not exist: {cwd}"
        return result
    run_env = dict(os.environ if env is None else env)
    run_env.setdefault("PYTHONIOENCODING", "utf-8")
    run_env.setdefault("NO_COLOR", "1")
    # Do not litter the inspected repository with __pycache__ directories, and avoid stale
    # bytecode when a file is edited and re-run within the same second.
    run_env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    run_env.setdefault("CI", run_env.get("CI", "1"))
    kwargs: dict[str, object] = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    out, err = _TailBuffer(max_output), _TailBuffer(max_output)
    start = time.monotonic()
    try:
        proc = subprocess.Popen(
            [program, *argv[1:]],
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=run_env,
            shell=False,
            **kwargs,  # type: ignore[call-overload]
        )
    except PermissionError:
        result.error = f"permission denied executing {argv[0]}"
        return result
    except OSError as exc:
        result.error = f"could not start {argv[0]}: {exc.strerror or exc}"
        return result
    threads = [
        threading.Thread(target=_pump, args=(proc.stdout, out), daemon=True),
        threading.Thread(target=_pump, args=(proc.stderr, err), daemon=True),
    ]
    for t in threads:
        t.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        result.timed_out = True
        _kill_tree(proc)
        proc.wait(timeout=30)
    except KeyboardInterrupt:
        result.interrupted = True
        _kill_tree(proc)
        proc.wait(timeout=30)
    for t in threads:
        t.join(timeout=10)
    result.duration_s = round(time.monotonic() - start, 3)
    result.exit_code = proc.returncode
    result.stdout, result.stdout_truncated = out.text(), out.truncated
    result.stderr, result.stderr_truncated = err.text(), err.truncated
    if result.timed_out:
        result.error = f"timed out after {timeout:g}s; process tree terminated"
    elif result.interrupted:
        result.error = "interrupted by user; process tree terminated"
    return result


def tail(text: str, max_chars: int = 4000) -> str:
    return text if len(text) <= max_chars else "…" + text[-max_chars:]


def python_executable() -> str:
    return sys.executable or "python"
