import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


class SandboxViolation(ValueError):
    pass


@dataclass(frozen=True)
class CommandResult:
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str
    truncated: bool = False


class LocalSandbox:
    """Restricted local inspection sandbox.

    It never invokes a shell, confines paths to one root, uses an allowlist, strips
    credentials from the child environment, limits runtime, and bounds output.
    This is suitable for repository inspection, not hostile-code isolation. Use a
    container/VM sandbox before evaluating untrusted code in production.
    """

    SAFE_COMMANDS: dict[str, set[str] | None] = {
        "pwd": None,
        "ls": None,
        "find": None,
        "rg": None,
        "git": {"status", "diff", "log", "show", "branch", "rev-parse"},
        "python": {"-m"},
        "python3": {"-m"},
        "pytest": None,
        "ruff": {"check", "format"},
    }
    SAFE_PYTHON_MODULES = {"pytest", "compileall"}

    def __init__(self, root: Path, timeout_seconds: int = 20, max_output: int = 30_000):
        self.root = root.resolve()
        self.timeout_seconds = timeout_seconds
        self.max_output = max_output

    def resolve(self, relative_path: str = ".") -> Path:
        path = (self.root / relative_path).resolve()
        if path != self.root and self.root not in path.parents:
            raise SandboxViolation("Path escapes the sandbox root")
        return path

    def read_text(self, relative_path: str, max_bytes: int = 100_000) -> str:
        path = self.resolve(relative_path)
        if not path.is_file():
            raise SandboxViolation("Requested path is not a file")
        if path.stat().st_size > max_bytes:
            raise SandboxViolation(f"File exceeds {max_bytes} byte read limit")
        return path.read_text(encoding="utf-8", errors="replace")

    def list_files(self, relative_path: str = ".", limit: int = 500) -> list[str]:
        base = self.resolve(relative_path)
        if not base.is_dir():
            raise SandboxViolation("Requested path is not a directory")
        files: list[str] = []
        for path in sorted(base.rglob("*")):
            if path.is_file():
                files.append(str(path.relative_to(self.root)))
                if len(files) >= limit:
                    break
        return files

    def run(self, command: list[str], relative_cwd: str = ".") -> CommandResult:
        if not command:
            raise SandboxViolation("Command cannot be empty")
        executable = Path(command[0]).name
        allowed_subcommands = self.SAFE_COMMANDS.get(executable)
        if executable not in self.SAFE_COMMANDS:
            raise SandboxViolation(f"Command '{executable}' is not allowlisted")
        if allowed_subcommands is not None:
            if len(command) < 2 or command[1] not in allowed_subcommands:
                raise SandboxViolation(f"Subcommand is not allowed for '{executable}'")
        if executable in {"python", "python3"}:
            if len(command) < 3 or command[1] != "-m" or command[2] not in self.SAFE_PYTHON_MODULES:
                raise SandboxViolation("Only approved Python modules may run")
        if any(Path(argument).is_absolute() for argument in command[1:]):
            raise SandboxViolation("Absolute paths are not allowed in command arguments")
        if any(".." in Path(argument).parts for argument in command[1:]):
            raise SandboxViolation("Parent path traversal is not allowed in command arguments")

        cwd = self.resolve(relative_cwd)
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": "C.UTF-8",
            "PYTHONPATH": "src",
        }
        try:
            completed = subprocess.run(
                command,
                cwd=cwd,
                env=environment,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise SandboxViolation(f"Command exceeded {self.timeout_seconds}s timeout") from exc
        stdout, out_cut = self._bound(completed.stdout)
        stderr, err_cut = self._bound(completed.stderr)
        return CommandResult(command, completed.returncode, stdout, stderr, out_cut or err_cut)

    def _bound(self, value: str) -> tuple[str, bool]:
        if len(value) <= self.max_output:
            return value, False
        return value[: self.max_output] + "\n[output truncated]", True
