"""Linux filesystem isolation for real experiment processes; no host-root mount."""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess
import sys


class IsolationError(RuntimeError):
    pass


def within(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


@lru_cache(maxsize=4)
def _probe(binary: str) -> None:
    # Trusted capability probe only. The actual sandbox below has no '/' bind.
    result = subprocess.run([binary, "--ro-bind", "/", "/", "--unshare-user", "--unshare-pid",
                             "--die-with-parent", "/bin/true"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    if result.returncode:
        raise IsolationError("Real mode requires working Bubblewrap user namespaces; execution was refused")


def require_isolation() -> str:
    binary = shutil.which("bwrap") if sys.platform == "linux" else None
    if not binary:
        raise IsolationError("Real mode requires Bubblewrap (bwrap) on Linux; execution was refused")
    _probe(binary)
    return binary


def sandbox_command(argv: list[str], source: Path, runtime: Path, project: Path,
                    protected: list[Path], *, generation: bool) -> list[str]:
    """Expose masked source and trusted runtime only; test inputs are stage-specific."""
    binary = require_isolation()
    source, runtime, project = source.resolve(), runtime.resolve(), project.resolve()
    protected = [path.resolve() for path in protected]
    result = [binary, "--unshare-user", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
              "--die-with-parent", "--new-session", "--as-pid-1", "--cap-drop", "ALL", "--clearenv"]
    roots = []
    for name in ("/usr", "/bin", "/sbin", "/lib", "/lib64", sys.prefix, sys.base_prefix):
        path = Path(name).resolve()
        if not path.is_dir() or any(within(path, root) for root in roots):
            continue
        if path == Path("/") or path == project or path == source:
            raise IsolationError("Unsafe Python runtime directory; execution was refused")
        roots.append(path)
        # Keep original interpreter paths, including virtual-environment prefixes.
        result += ["--ro-bind", str(path), str(path)]
    for name in ("/bin", "/sbin", "/lib", "/lib64"):
        path = Path(name)
        if path.is_symlink():
            result += ["--symlink", str(path.resolve()), name]
    for name in ("/etc/alternatives", "/etc/ssl/certs", "/etc/ssl/openssl.cnf", "/etc/resolv.conf",
                 "/etc/hosts", "/etc/nsswitch.conf", "/etc/ld.so.cache"):
        path = Path(name)
        if path.exists():
            result += ["--ro-bind", name, name]
    # A checkout under /usr or an environment prefix must not become visible.
    for path in protected:
        if path in roots:
            raise IsolationError("Protected input overlaps a runtime root; execution was refused")
        if any(within(path, root) for root in roots):
            result += ["--tmpfs", str(path)] if path.is_dir() else ["--ro-bind", os.devnull, str(path)]
    # Read-only runtime code excludes benchmark/, cases/, .git and local config.
    result += ["--dir", "/app/reproduction"]
    for name in ("code_agent", "open-cookbook"):
        path = project / name
        if path.is_dir():
            result += ["--ro-bind", str(path), "/app/" + name]
    for name in ("real.py", "run.py", "isolation.py"):
        result += ["--ro-bind", str(project / "reproduction" / name), "/app/reproduction/" + name]
    # Only explicit command scripts/files are added, never their parent directories.
    for index, argument in enumerate(argv):
        path = Path(argument)
        if not path.is_absolute() or not path.is_file():
            continue
        path = path.resolve()
        if any(within(path, root) for root in roots) and not any(within(path, p) for p in protected):
            continue
        if generation and (any(within(path, p) for p in protected) or path.suffix not in (".py", ".sh")):
            raise IsolationError("Generation may not mount reference inputs or private configuration files")
        result += ["--ro-bind", str(path), str(path)]
    result += ["--bind", str(source), "/workspace", "--bind", str(runtime), "/run/opencook",
               "--tmpfs", "/tmp", "--dir", "/tmp/home", "--proc", "/proc", "--dev", "/dev",
               "--setenv", "PATH", str(Path(sys.executable).parent) + ":/usr/local/bin:/usr/bin:/bin",
               "--setenv", "HOME", "/tmp/home", "--setenv", "TMPDIR", "/tmp",
               "--setenv", "LC_ALL", "C.UTF-8", "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
               "--setenv", "PYTHONNOUSERSITE", "1", "--setenv", "GIT_CONFIG_NOSYSTEM", "1",
               "--setenv", "GIT_CONFIG_GLOBAL", os.devnull, "--remount-ro", "/", "--chdir", "/workspace",
               "--", *argv]
    return result
