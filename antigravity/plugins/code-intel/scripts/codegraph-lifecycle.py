#!/usr/bin/env python3
"""Global lifecycle hook for CodeGraph auto-initialization, UI status, and incremental hot-sync."""

import errno
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Optional, Set, Tuple

# Manifests for languages indexed by CodeGraph v1.6.7 (excludes Makefile/mix.exs)
MANIFEST_NAMES = {
    "package.json", "pyproject.toml", "Cargo.toml", "go.mod",
    "requirements.txt", "setup.py", "tsconfig.json", "jsconfig.json",
    "CMakeLists.txt", "pom.xml", "build.gradle", "build.gradle.kts",
    "Gemfile", "composer.json", "pubspec.yaml", "flake.nix",
}

# Primary source-code extensions from CodeGraph v1.6.7 grammars.js EXTENSION_MAP
INIT_CODE_EXTS = {
    ".ts", ".tsx", ".mts", ".cts", ".ets",
    ".js", ".mjs", ".cjs", ".xsjs", ".xsjslib", ".jsx",
    ".py", ".pyw", ".go", ".rs", ".java",
    ".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hxx", ".metal", ".cu", ".cuh",
    ".cs", ".cshtml", ".razor",
    ".php", ".rb", ".rake", ".swift", ".kt", ".kts", ".dart",
    ".svelte", ".vue", ".astro", ".r",
    ".pas", ".dpr", ".scala", ".sc", ".lua", ".luau",
    ".m", ".mm", ".sol", ".cfc", ".cfm", ".cfs",
    ".nix", ".cbl", ".cob", ".cobol", ".vb", ".erl", ".hrl", ".escript",
    ".tf", ".tfvars", ".tofu",
}

# Full EXTENSION_MAP set triggering incremental sync once .codegraph/ already exists
SYNC_EXTS = INIT_CODE_EXTS | {
    ".yml", ".yaml", ".xml", ".properties", ".twig", ".liquid",
    ".module", ".install", ".theme", ".inc", ".dpk", ".lpr", ".dfm", ".fmx", ".cpy",
}

SKIP_DIRS = {
    ".git", ".agents", ".agent", "_agents", "_agent", ".codegraph",
    "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    "target", ".next", ".turbo", "vendor", "data", "sources",
    "experiments", "logs", "artifacts", "audits", "notes",
    ".cache", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", "coverage", "out", ".gradle",
}

# Offline verification / strategy folders ignored when deciding whether a workspace
# without a root manifest is a source-code repo vs. a strategy/doc repo
NON_PROD_INIT_SKIP_DIRS = SKIP_DIRS | {
    "prototypes", "docs", "strategy", "architecture", "reports", "scratch", "tmp", "_tmp",
    "repos", "worktrees", ".worktrees",
}

GIT_GLOBAL_VAL_FLAGS = {
    "-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env",
}
GIT_CLONE_VAL_FLAGS = {
    "-b", "--branch", "-o", "--origin", "--depth", "--shallow-since", "--shallow-exclude",
    "--reference", "--reference-if-able", "--separate-git-dir", "-u", "--upload-pack",
    "--template", "-c", "--config", "-j", "--jobs", "--filter", "--bundle-uri", "--server-option",
}
GIT_WT_ADD_VAL_FLAGS = {"-b", "-B", "--reason"}

# --- sync pacing (patched 2026-11-17) -------------------------------------------
# The PostToolUse hook used to start a full incremental sync right after every single
# write/edit. That keeps the invariant "a graph read never sees a pre-edit index", but at
# 13-14 syncs/minute it burns ~20% of a core plus a Node process per sync.
#
# A graph read only needs the index to be fresh *when read*, not immediately after each
# write, so we keep the invariant and drop the wasted passes:
#   * quiet window  - wait for the edit burst to go quiet, so N writes collapse into 1 sync
#   * minimum gap   - never start two syncs for one project closer than this
#   * bounded wait  - staleness never exceeds MAX_QUIET_WAIT_S, so freshness cannot starve
CODEGRAPH_MIN_SYNC_INTERVAL_S = float(os.environ.get("CODEGRAPH_MIN_SYNC_INTERVAL_S", "5"))
CODEGRAPH_SYNC_QUIET_S = float(os.environ.get("CODEGRAPH_SYNC_QUIET_S", "2.5"))
CODEGRAPH_SYNC_MAX_WAIT_S = float(os.environ.get("CODEGRAPH_SYNC_MAX_WAIT_S", "10"))

WORKER_CODE = r"""
import errno, fcntl, hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path

def ws_lock_paths(ws_path: Path):
    s = str(ws_path).rstrip("/") or "/"
    if sys.platform == "darwin":
        s = s.lower()
    h = hashlib.sha256(s.encode("utf-8")).hexdigest()[:24]
    ldir = Path.home() / ".codegraph" / "locks"
    ldir.mkdir(parents=True, exist_ok=True)
    return (
        ldir / f"{h}.init.flock",
        ldir / f"{h}.init.gate",
        ldir / f"{h}.sync.flock",
        ldir / f"{h}.sync.gate",
    )

def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError as e:
        return e.errno == errno.EPERM

def json_pid_alive(p: Path) -> bool:
    try:
        d = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
        return isinstance(d, dict) and isinstance(d.get("pid"), int) and pid_alive(d["pid"])
    except Exception:
        return False

def write_pid_atomic(lock_dir: Path) -> None:
    lock_dir.mkdir(parents=True, exist_ok=True)
    tmp = lock_dir / f".pid.{os.getpid()}.tmp"
    tmp.write_text(f"{os.getpid()}\n", encoding="utf-8")
    os.replace(tmp, lock_dir / "pid")

def try_acquire_flock(lock_file: Path) -> int:
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_file), os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except OSError:
        os.close(fd)
        return -1

def acquire_short_gate(gate_file: Path, timeout_s: float = 1.0) -> int:
    gate_file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(gate_file), os.O_WRONLY | os.O_CREAT, 0o600)
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except OSError:
            if time.monotonic() >= deadline:
                os.close(fd)
                return -1
            time.sleep(0.01)

def release_fd_lock(fd: int) -> None:
    if fd >= 0:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            os.close(fd)
        except Exception:
            pass

def acquire_init_slot(queued_marker: Path) -> int:
    # Cap concurrent system-wide codegraph init workers to 2 via flock slots (polling both slots).
    cg_home = Path.home() / ".codegraph"
    cg_home.mkdir(parents=True, exist_ok=True)
    marked = False
    while True:
        for slot in (0, 1):
            fd = os.open(str(cg_home / f".init_slot_{slot}.lock"), os.O_WRONLY | os.O_CREAT, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if marked:
                    try:
                        queued_marker.unlink(missing_ok=True)
                    except Exception:
                        pass
                return fd
            except OSError:
                os.close(fd)
        if not marked:
            try:
                queued_marker.touch()
                marked = True
            except Exception:
                pass
        time.sleep(0.4)

def release_init_slot(fd: int) -> None:
    if fd >= 0:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            os.close(fd)
        except Exception:
            pass

def ensure_git_exclude(ws: Path) -> None:
    try:
        chk = subprocess.run(
            ["git", "-C", str(ws), "check-ignore", "-q", "--no-index", ".codegraph/"],
            capture_output=True, timeout=2, check=False,
        )
        if chk.returncode == 0:
            return
        res = subprocess.run(
            ["git", "-C", str(ws), "rev-parse", "--git-path", "info/exclude"],
            capture_output=True, text=True, timeout=2, check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            excl = Path(res.stdout.strip())
            if not excl.is_absolute():
                excl = (ws / excl).resolve()
            excl.parent.mkdir(parents=True, exist_ok=True)
            existing = excl.read_text(encoding="utf-8", errors="ignore") if excl.is_file() else ""
            lines_to_add = []
            existing_lines = {ln.strip() for ln in existing.splitlines()}
            if ".codegraph/" not in existing_lines and ".codegraph" not in existing_lines:
                lines_to_add.append(".codegraph/")
            if ".codegraph-init.lock/" not in existing_lines:
                lines_to_add.append(".codegraph-init.lock/")
            if ".codegraph-allow" not in existing_lines:
                lines_to_add.append(".codegraph-allow")
            if lines_to_add:
                prefix = "" if (not existing or existing.endswith("\n")) else "\n"
                excl.write_text(existing + prefix + "\n".join(lines_to_add) + "\n", encoding="utf-8")
    except Exception:
        pass

def log_activity(proj_name: str, action: str, detail: str) -> None:
    try:
        cg_home = Path.home() / ".codegraph"
        cg_home.mkdir(parents=True, exist_ok=True)
        act = cg_home / "activity.jsonl"
        ts = time.strftime("%H:%M:%S")
        line = (json.dumps({"time": ts, "project": proj_name, "action": action, "detail": detail}, ensure_ascii=False) + "\n").encode("utf-8")
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(act), flags, 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
        if act.stat().st_size > 32768:
            lock_fd = os.open(str(cg_home / ".activity.lock"), os.O_WRONLY | os.O_CREAT, 0o600)
            tmp = cg_home / f".activity.{os.getpid()}.tmp"
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                lines = act.read_text(encoding="utf-8", errors="ignore").splitlines()[-100:]
                tfd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                try:
                    os.write(tfd, ("\n".join(lines) + "\n").encode("utf-8"))
                finally:
                    os.close(tfd)
                os.replace(tmp, act)
            except Exception:
                pass
            finally:
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
                try:
                    fcntl.flock(lock_fd, fcntl.LOCK_UN)
                except Exception:
                    pass
                os.close(lock_fd)
    except Exception:
        pass

mode, ws_str, cg_bin, delay_str, is_git_str = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
QUIET_S = float(os.environ.get("CODEGRAPH_SYNC_QUIET_S", "2.5"))
MAX_WAIT_S = float(os.environ.get("CODEGRAPH_SYNC_MAX_WAIT_S", "10"))
ws = Path(ws_str)
cg_dir = ws / ".codegraph"
env = os.environ.copy()
env["CODEGRAPH_TELEMETRY"] = "0"
env["DO_NOT_TRACK"] = "1"
env["CODEGRAPH_NO_UPDATE_CHECK"] = "1"
env["CODEGRAPH_SYNTH_MIN_INTERVAL_MS"] = "30000"

init_flock_path, init_gate_path, sync_flock_path, sync_gate_path = ws_lock_paths(ws)

if mode == "init":
    lock_dir = ws / ".codegraph-init.lock"
    init_flock_fd = try_acquire_flock(init_flock_path)
    if init_flock_fd < 0:
        sys.exit(0)
    slot_fd = -1
    try:
        write_pid_atomic(lock_dir)
        slot_fd = acquire_init_slot(lock_dir / "queued")
        t0 = time.time()
        log_activity(ws.name, "建库启动", f"PID {os.getpid()}")
        if is_git_str == "1":
            ensure_git_exclude(ws)
        res = subprocess.run([cg_bin, "init", "--yes", str(ws)], env=env, check=False)
        dirty_flag = lock_dir / "dirty_during_init"
        while res.returncode == 0:
            gate_fd = acquire_short_gate(init_gate_path)
            has_dirty = dirty_flag.exists()
            if not has_dirty:
                shutil.rmtree(lock_dir, ignore_errors=True)
                release_fd_lock(init_flock_fd)
                init_flock_fd = -1
                release_fd_lock(gate_fd)
                break
            try:
                dirty_flag.unlink(missing_ok=True)
            except Exception:
                pass
            release_fd_lock(gate_fd)
            if json_pid_alive(cg_dir / "writer.pid"):
                continue
            for _ in range(3):
                s = subprocess.run([cg_bin, "sync", "-q", str(ws)], env=env, check=False)
                if s.returncode == 0:
                    break
                time.sleep(0.8)
        dt = round(time.time() - t0, 1)
        log_activity(ws.name, "建库完成" if res.returncode == 0 else "建库失败", f"耗时 {dt}s (exit={res.returncode})")
    finally:
        release_init_slot(slot_fd)
        shutil.rmtree(lock_dir, ignore_errors=True)
        release_fd_lock(init_flock_fd)
elif mode == "sync":
    runner_dir = cg_dir / ".sync_runner.lock"
    req_file = cg_dir / ".sync_requested"
    sync_flock_fd = try_acquire_flock(sync_flock_path)
    if sync_flock_fd < 0:
        sys.exit(0)
    try:
        write_pid_atomic(runner_dir)
        delay = float(delay_str)
        if delay > 0:
            time.sleep(delay)
        wait_until = time.time() + MAX_WAIT_S
        while True:
            try:
                age = time.time() - req_file.stat().st_mtime
            except Exception:
                break
            if age >= QUIET_S or time.time() >= wait_until:
                break
            time.sleep(0.25)
        while True:
            if not cg_dir.is_dir():
                break
            if (ws / ".codegraph-init.lock").exists() or json_pid_alive(cg_dir / "rebuild.pid"):
                break
            pass_start = time.time()
            if json_pid_alive(cg_dir / "writer.pid"):
                gate_fd = acquire_short_gate(sync_gate_path)
                try:
                    req_file.unlink(missing_ok=True)
                except Exception:
                    pass
                shutil.rmtree(runner_dir, ignore_errors=True)
                release_fd_lock(sync_flock_fd)
                sync_flock_fd = -1
                release_fd_lock(gate_fd)
                break
            rc = 1
            for _attempt in range(3):
                if json_pid_alive(cg_dir / "writer.pid"):
                    rc = 0
                    break
                res = subprocess.run([cg_bin, "sync", "-q", str(ws)], env=env, check=False)
                rc = res.returncode
                if rc == 0:
                    break
                time.sleep(0.8)
            dt_ms = round((time.time() - pass_start) * 1000)
            log_activity(ws.name, "增量同步" if rc == 0 else "同步跳过", f"{dt_ms}ms")
            if rc == 0:
                try:
                    (cg_dir / ".last_sync").touch()
                except Exception:
                    pass
            gate_fd = acquire_short_gate(sync_gate_path)
            newer_req = False
            try:
                if req_file.is_file() and req_file.stat().st_mtime > pass_start:
                    newer_req = True
            except Exception:
                newer_req = False
            if newer_req and rc == 0:
                release_fd_lock(gate_fd)
                time.sleep(0.2)
                continue
            if rc == 0:
                try:
                    req_file.unlink(missing_ok=True)
                except Exception:
                    pass
            shutil.rmtree(runner_dir, ignore_errors=True)
            release_fd_lock(sync_flock_fd)
            sync_flock_fd = -1
            release_fd_lock(gate_fd)
            break
    finally:
        shutil.rmtree(runner_dir, ignore_errors=True)
        release_fd_lock(sync_flock_fd)
"""


def _norm_str(p: Path) -> str:
    s = str(p)
    return s.lower() if sys.platform == "darwin" else s


def _same_or_under(child: Path, parent: Path) -> bool:
    cs = _norm_str(child).rstrip("/") or "/"
    ps = _norm_str(parent).rstrip("/") or "/"
    if ps == "/":
        return True
    return cs == ps or cs.startswith(ps + "/")


def is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError as exc:
        return exc.errno == errno.EPERM


def ws_external_lock_paths(ws: Path, home: Path) -> Tuple[Path, Path, Path, Path]:
    s = (_norm_str(ws).rstrip("/") or "/")
    h = hashlib.sha256(s.encode("utf-8")).hexdigest()[:24]
    ldir = home / ".codegraph" / "locks"
    ldir.mkdir(parents=True, exist_ok=True)
    return (
        ldir / f"{h}.init.flock",
        ldir / f"{h}.init.gate",
        ldir / f"{h}.sync.flock",
        ldir / f"{h}.sync.gate",
    )


def is_flock_held(flock_path: Path) -> bool:
    """Kernel-authoritative check: True iff a live process holds LOCK_EX on flock_path."""
    if not flock_path.is_file():
        return False
    fd = -1
    try:
        fd = os.open(str(flock_path), os.O_WRONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
            return False
        except OSError:
            return True
    except Exception:
        return False
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except Exception:
                pass


def acquire_gate_fd(gate_path: Path, timeout_s: float = 0.5) -> int:
    try:
        gate_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(gate_path), os.O_WRONLY | os.O_CREAT, 0o600)
    except Exception:
        return -1
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except OSError:
            if time.monotonic() >= deadline:
                try:
                    os.close(fd)
                except Exception:
                    pass
                return -1
            time.sleep(0.01)


def release_gate_fd(fd: int) -> None:
    if fd >= 0:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            os.close(fd)
        except Exception:
            pass


def check_or_reclaim_pid_dir(lock_dir: Path, now: float, grace_sec: float = 10.0, flock_path: Optional[Path] = None) -> bool:
    """Return True iff held by a kernel-verified flock (when provided) or live process; reclaim stale dirs."""
    if flock_path is not None:
        if is_flock_held(flock_path):
            return True
        if lock_dir.exists():
            shutil.rmtree(lock_dir, ignore_errors=True)
        return False
    if not lock_dir.exists():
        return False
    pid_file = lock_dir / "pid"
    if pid_file.is_file():
        parsed_pid: Optional[int] = None
        try:
            txt = pid_file.read_text(encoding="utf-8", errors="ignore").strip()
            if txt:
                val = int(txt)
                if val > 0:
                    parsed_pid = val
        except Exception:
            parsed_pid = None
        if parsed_pid is not None:
            if is_pid_alive(parsed_pid):
                return True
            shutil.rmtree(lock_dir, ignore_errors=True)
            return False
    try:
        if now - lock_dir.stat().st_mtime < grace_sec:
            return True
    except Exception:
        return False
    shutil.rmtree(lock_dir, ignore_errors=True)
    return False


def has_live_json_pid(pid_path: Path) -> bool:
    if not pid_path.is_file():
        return False
    try:
        data = json.loads(pid_path.read_text(encoding="utf-8", errors="ignore"))
        if isinstance(data, dict) and isinstance(data.get("pid"), int):
            return is_pid_alive(data["pid"])
    except Exception:
        pass
    return False


def git_worktree_info(cand: Path) -> Tuple[bool, str]:
    """Return (is_valid_git_worktree, resolved_common_git_dir) in a single git call."""
    if not (cand / ".git").exists():
        return False, ""
    try:
        res = subprocess.run(
            ["git", "-C", str(cand), "rev-parse", "--is-inside-work-tree", "--git-common-dir"],
            capture_output=True, text=True, timeout=1.5, check=False,
        )
        if res.returncode != 0:
            return False, ""
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        if not lines or lines[0] != "true":
            return False, ""
        common_raw = lines[1] if len(lines) > 1 else ".git"
        common_path = Path(common_raw)
        if not common_path.is_absolute():
            common_path = cand / common_path
        return True, _norm_str(common_path.resolve())
    except Exception:
        return False, ""


def _always_blocked_trees(home: Path) -> List[Path]:
    return [
        home / ".config",
        home / ".ssh",
        home / ".gnupg",
        home / ".aws",
        home / ".kube",
        home / ".local",
        home / "Library",
        home / ".gemini" / "config",
        home / ".gemini" / "jetski",
        home / ".gemini" / "antigravity" / "brain",
        home / ".gemini" / "antigravity" / "builtin",
        home / ".gemini" / "antigravity" / "daemon",
        home / ".gemini" / "antigravity" / "mcp",
        home / ".gemini" / "antigravity" / "plugin_data",
        home / ".gemini" / "antigravity" / "sidecar_data",
        home / ".gemini" / "antigravity" / "workspaces",
        Path("/tmp"),
        Path("/private/tmp"),
        Path("/private/var/folders"),
        Path("/etc"),
        Path("/private/etc"),
        Path("/opt"),
        Path("/private/var/db"),
        Path("/private/var/log"),
        Path("/private/var/root"),
        Path("/private/var/vm"),
        Path("/private/var/run"),
    ]


def is_safe_repo_root(ws: Path, home: Path, is_verified_git_worktree: bool = False) -> bool:
    if not ws.is_dir() or not os.access(ws, os.W_OK):
        return False

    exact_blocked = [
        Path("/"), Path("/Users"), home,
        home / "Desktop", home / "Documents", home / "Downloads",
        home / "Movies", home / "Music", home / "Pictures", home / "Public",
        home / "Documents" / "Antigravity",
        home / ".gemini",
        home / ".gemini" / "antigravity",
        home / ".gemini" / "antigravity" / "scratch",
        home / ".gemini" / "antigravity" / "workspaces",
        Path("/tmp"), Path("/private/tmp"),
        Path("/etc"), Path("/private/etc"),
        Path("/var"), Path("/private/var"), Path("/private/var/folders"), Path("/opt"),
    ]
    ws_norm = _norm_str(ws).rstrip("/") or "/"
    for eb in exact_blocked:
        if ws_norm == (_norm_str(eb).rstrip("/") or "/"):
            return False

    for b in _always_blocked_trees(home):
        try:
            rb = b.resolve()
        except Exception:
            rb = b
        if _same_or_under(ws, rb) or _same_or_under(rb, ws):
            return False

    if _same_or_under(ws, Path("/private/var")) or _same_or_under(ws, Path("/private/tmp")):
        return False

    return True


def resolve_ephemeral_parent_repo(cand: Path, home: Path) -> Optional[Path]:
    """If cand is an ephemeral Swarm/subagent worktree or clone, resolve its persistent parent repo."""
    ephemeral_roots = (
        home / ".gemini" / "antigravity" / "workspaces",
        Path("/private/tmp"),
        Path("/private/var/folders"),
        Path("/tmp"),
    )
    if not any(_same_or_under(cand, er) and _norm_str(cand) != _norm_str(er) for er in ephemeral_roots):
        return None
    git_entry = cand / ".git"
    parent_git: Optional[Path] = None
    if git_entry.is_file():
        try:
            m = re.search(r"^gitdir:\s*(.+)$", git_entry.read_text(encoding="utf-8", errors="ignore"), re.MULTILINE)
            if m:
                gd = Path(m.group(1).strip())
                parent_git = (gd if gd.is_absolute() else cand / gd).resolve()
        except Exception:
            pass
    elif git_entry.is_dir():
        alt = git_entry / "objects" / "info" / "alternates"
        if alt.is_file():
            try:
                for ln in alt.read_text(encoding="utf-8", errors="ignore").splitlines():
                    ln = ln.strip()
                    if ln and not ln.startswith("#"):
                        ap = Path(ln) if Path(ln).is_absolute() else (git_entry / "objects" / ln)
                        parent_git = ap.resolve()
                        break
            except Exception:
                pass
        cfg = git_entry / "config"
        if parent_git is None and cfg.is_file():
            try:
                for m in re.finditer(r"^\s*url\s*=\s*(.+)$", cfg.read_text(encoding="utf-8", errors="ignore"), re.MULTILINE):
                    u = m.group(1).strip().strip('"').strip("'")
                    if u.startswith("file://"):
                        u = u[len("file://"):]
                    if u.startswith("/"):
                        up = Path(u).resolve()
                        parent_git = up if up.name == ".git" else (up / ".git")
                        break
            except Exception:
                pass
    if parent_git is None or ".git" not in parent_git.parts:
        return None
    g_idx = parent_git.parts.index(".git")
    if g_idx <= 1:
        return None
    repo_root = Path(*parent_git.parts[:g_idx])
    for anc in [repo_root, *repo_root.parents]:
        if _norm_str(anc) in ("/", "/users", _norm_str(home)):
            break
        if has_unified_codegraph_config(anc) and is_safe_repo_root(anc, home):
            return anc
    return repo_root if is_safe_repo_root(repo_root, home) else None


def is_parent_multi_repo_container(ws: Path, max_depth: int = 3, max_dirs: int = 400) -> bool:
    """Reject non-git parent folders containing nested git repos (fail-closed on huge fan-out)."""
    if (ws / ".codegraph-allow").exists():
        return False
    root_depth = len(ws.parts)
    visited = 0
    try:
        for dirpath, dirnames, _ in os.walk(ws, followlinks=False):
            cur = Path(dirpath)
            depth = len(cur.parts) - root_depth
            if cur != ws and (cur / ".git").exists():
                return True
            if depth >= max_depth:
                dirnames[:] = []
                continue
            dirnames[:] = [
                d for d in dirnames
                if d not in SKIP_DIRS and not d.startswith(".")
            ]
            visited += len(dirnames)
            if visited >= max_dirs:
                return True
    except Exception:
        return True
    return False


def has_root_manifest_or_opt_in(ws: Path) -> bool:
    """Non-git workspaces must declare a project manifest at root or .codegraph-allow."""
    if (ws / ".codegraph-allow").exists():
        return True
    for name in MANIFEST_NAMES:
        if (ws / name).is_file():
            return True
    return False


def is_nocodegraph_locked(ws: Path) -> bool:
    """True when .nocodegraph opts out of indexing and no explicit .codegraph-allow override exists."""
    return (ws / ".nocodegraph").exists() and not (ws / ".codegraph-allow").exists()


def has_unified_codegraph_config(ws: Path) -> bool:
    """True if ws is not locked by .nocodegraph and declares codegraph.json with include/includeIgnored."""
    if is_nocodegraph_locked(ws):
        return False
    cfg_path = ws / "codegraph.json"
    if not cfg_path.is_file():
        return False
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8", errors="ignore"))
        if not isinstance(data, dict):
            return False
        for key in ("include", "includeIgnored"):
            val = data.get(key)
            if isinstance(val, list) and any(isinstance(x, str) and x.strip() for x in val):
                return True
    except Exception:
        return False
    return False


def resolve_enclosing_root(
    start: Path, home: Path, allow_non_git_workspace: bool = False
) -> Tuple[Optional[Path], bool]:
    """Single-pass upward walk returning the nearest (.codegraph | .codegraph-init.lock | .git) root,
    or the outermost safe ancestor declaring a unified codegraph.json."""
    try:
        cur = start.expanduser().resolve()
    except Exception:
        return None, False
    if cur.is_file():
        cur = cur.parent

    unified_anc: Optional[Path] = None
    for anc in [cur, *cur.parents]:
        if _norm_str(anc) in ("/", "/users", _norm_str(home)):
            break
        if has_unified_codegraph_config(anc) and is_safe_repo_root(anc, home, is_verified_git_worktree=False):
            unified_anc = anc
    if unified_anc is not None:
        valid_wt, _ = git_worktree_info(unified_anc)
        return unified_anc, valid_wt

    for anc in [cur, *cur.parents]:
        if _norm_str(anc) in ("/", "/users", _norm_str(home)):
            break
        has_cg = (anc / ".codegraph").is_dir() or (anc / ".codegraph-init.lock").is_dir()
        has_git = (anc / ".git").exists()
        if not (has_cg or has_git):
            continue
        if has_cg and not _same_or_under(anc, Path("/private/tmp")) and not _same_or_under(anc, Path("/private/var/folders")):
            if is_safe_repo_root(anc, home, is_verified_git_worktree=has_git):
                return anc, has_git
        if has_git:
            valid_wt, _ = git_worktree_info(anc)
            if valid_wt and is_safe_repo_root(anc, home, is_verified_git_worktree=True):
                return anc, True
            if not has_cg:
                continue
        if has_cg and is_safe_repo_root(anc, home, is_verified_git_worktree=False):
            return anc, False

    if allow_non_git_workspace and is_safe_repo_root(cur, home, is_verified_git_worktree=False):
        if has_root_manifest_or_opt_in(cur) and not is_parent_multi_repo_container(cur):
            return cur, False

    return None, False


def discover_nested_git_worktrees(
    ws: Path, home: Path, max_results: int = 8, deadline: float = 0.0
) -> List[Tuple[Path, bool]]:
    """Discover isolated sub-repos/worktrees inside multi-repo workspaces (worktrees/*, repos/*)."""
    results: List[Tuple[Path, bool]] = []
    seen_roots: Set[str] = set()
    active_common_dirs: Set[str] = set()

    phases = [
        (("worktrees", ".worktrees"), 3, True),
        (("repos", "packages", "services", "apps"), 2, False),
    ]
    for container_names, max_rel_depth, is_worktree_phase in phases:
        for cname in container_names:
            if deadline and time.monotonic() > deadline:
                return results
            base = ws / cname
            if not base.is_dir() or base.is_symlink():
                continue
            base_depth = len(base.parts)
            try:
                for dirpath, dirnames, _ in os.walk(base, followlinks=False):
                    if len(results) >= max_results or (deadline and time.monotonic() > deadline):
                        return results
                    cur = Path(dirpath)
                    rel_depth = len(cur.parts) - base_depth
                    if cur != base and (cur / ".git").exists():
                        dirnames[:] = []
                        valid_wt, common_dir = git_worktree_info(cur)
                        if not valid_wt:
                            continue
                        if not is_safe_repo_root(cur, home, is_verified_git_worktree=True):
                            continue
                        key = _norm_str(cur)
                        if key in seen_roots:
                            continue
                        if not is_worktree_phase and common_dir and common_dir in active_common_dirs:
                            if not (cur / ".codegraph").is_dir():
                                continue
                        seen_roots.add(key)
                        if common_dir:
                            active_common_dirs.add(common_dir)
                        results.append((cur, True))
                        continue
                    if rel_depth >= max_rel_depth:
                        dirnames[:] = []
                        continue
                    dirnames[:] = [
                        d for d in dirnames
                        if d not in SKIP_DIRS and not d.startswith(".codegraph")
                    ]
            except Exception:
                continue
    return results


def looks_like_code_repo(ws: Path, max_entries: int = 2000) -> bool:
    """Return True only for genuine source-code repos (skipping pure strategy/doc repos)."""
    if is_nocodegraph_locked(ws):
        return False
    if has_unified_codegraph_config(ws):
        return True
    if (ws / ".codegraph-allow").exists():
        return True
    for name in MANIFEST_NAMES:
        if (ws / name).is_file():
            return True
    root_depth = len(ws.parts)
    visited = 0
    for dirpath, dirnames, filenames in os.walk(ws, followlinks=False):
        cur = Path(dirpath)
        if cur != ws and (cur / ".git").exists():
            dirnames[:] = []
            continue
        depth = len(cur.parts) - root_depth
        if depth >= 4:
            dirnames[:] = []
        else:
            dirnames[:] = [
                d for d in dirnames
                if d not in NON_PROD_INIT_SKIP_DIRS and not d.startswith(".codegraph")
            ]
        for fn in filenames:
            visited += 1
            if fn in MANIFEST_NAMES or Path(fn).suffix.lower() in INIT_CODE_EXTS:
                return True
            if visited >= max_entries:
                return False
    return False


def is_multi_repo_hub_wrapper(ws: Path) -> bool:
    """True when ws is a non-code outer hub holding worktrees/ or repos/."""
    if has_unified_codegraph_config(ws):
        return False
    return not looks_like_code_repo(ws) and (
        (ws / "worktrees").is_dir() or (ws / ".worktrees").is_dir() or (ws / "repos").is_dir()
    )


def spawn_worker(mode: str, ws: Path, cg_bin: Path, delay: float = 0.0, is_git: bool = False) -> None:
    with open(os.devnull, "rb") as dev_in, open(os.devnull, "wb") as dev_out:
        subprocess.Popen(
            [
                sys.executable, "-c", WORKER_CODE,
                mode, str(ws), str(cg_bin), str(delay), "1" if is_git else "0",
            ],
            stdin=dev_in,
            stdout=dev_out,
            stderr=dev_out,
            start_new_session=True,
            close_fds=True,
        )


def extract_edited_path(payload: dict) -> Optional[Path]:
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return None
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return None
    for key in ("Path", "TargetFile", "path", "file_path"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return Path(val.strip())
    return None


def _resolve_rel(raw_tok: str, base: Optional[Path]) -> Path:
    p = Path(raw_tok).expanduser()
    if not p.is_absolute() and base is not None:
        p = base / p
    return p


def _repo_default_clone_name(url_or_slug: str) -> str:
    s = url_or_slug.rstrip("/")
    if ":" in s and not s.startswith(("http://", "https://", "ssh://", "file://")):
        s = s.split(":", 1)[1]
    tail = s.split("/")[-1]
    if tail.endswith(".git"):
        tail = tail[:-4]
    return tail


_REDIR_STANDALONE_RE = re.compile(r"^(?:\d*[<>]+|&>>?)$")
_REDIR_INLINE_RE = re.compile(r"^(?:\d*[<>]|&>)")


def _strip_pipe_and_redirs(tokens: List[str]) -> List[str]:
    out: List[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "|" or tok.startswith("|"):
            break
        if _REDIR_STANDALONE_RE.match(tok):
            i += 2
            continue
        if _REDIR_INLINE_RE.match(tok):
            i += 1
            continue
        out.append(tok)
        i += 1
    return out


def _collect_positionals(tokens: List[str], start_idx: int, val_flags: Set[str]) -> List[str]:
    pos: List[str] = []
    i = start_idx
    after_dd = False
    while i < len(tokens):
        tok = tokens[i]
        if not after_dd:
            if tok == "--":
                after_dd = True
                i += 1
                continue
            if tok in val_flags:
                i += 2
                continue
            if tok.startswith("-"):
                i += 1
                continue
        pos.append(tok)
        i += 1
    return pos


def parse_git_workspace_targets(cmd: str, cwd_str: str) -> Tuple[List[Path], List[Path]]:
    if "git" not in cmd and "gh" not in cmd:
        return [], []

    new_targets: List[Path] = []
    sync_targets: List[Path] = []
    cur_cwd: Optional[Path] = Path(cwd_str).expanduser() if cwd_str else None

    for seg in re.split(r"(?:&&|\|\||;|\n)+", cmd):
        seg = seg.strip()
        if not seg:
            continue
        try:
            tokens = _strip_pipe_and_redirs(shlex.split(seg))
        except Exception:
            tokens = _strip_pipe_and_redirs(seg.split())
        if not tokens:
            continue

        idx = 0
        while idx < len(tokens):
            t = tokens[idx]
            if t == "env" or ("=" in t and not t.startswith("-")):
                idx += 1
            else:
                break
        if idx >= len(tokens):
            continue

        prog = Path(tokens[idx]).name
        if prog == "cd":
            if idx + 1 < len(tokens) and tokens[idx + 1] != "-":
                cur_cwd = _resolve_rel(tokens[idx + 1], cur_cwd)
            continue

        if prog == "gh" and idx + 2 < len(tokens) and tokens[idx + 1] == "repo" and tokens[idx + 2] == "clone":
            pos = _collect_positionals(tokens, idx + 3, {"-u", "--upstream-remote-name"})
            if pos:
                dest_name = pos[1] if len(pos) >= 2 else _repo_default_clone_name(pos[0])
                if dest_name:
                    new_targets.append(_resolve_rel(dest_name, cur_cwd))
            continue

        if prog != "git":
            continue

        git_cwd = cur_cwd
        j = idx + 1
        while j < len(tokens):
            gt = tokens[j]
            if gt == "-C" and j + 1 < len(tokens):
                git_cwd = _resolve_rel(tokens[j + 1], git_cwd)
                j += 2
            elif gt.startswith("-C") and len(gt) > 2:
                git_cwd = _resolve_rel(gt[2:], git_cwd)
                j += 1
            elif gt in GIT_GLOBAL_VAL_FLAGS and j + 1 < len(tokens):
                j += 2
            elif gt.startswith("-"):
                j += 1
            else:
                break

        if j >= len(tokens):
            continue
        subcmd = tokens[j]
        if subcmd == "clone":
            pos = _collect_positionals(tokens, j + 1, GIT_CLONE_VAL_FLAGS)
            if pos:
                dest_name = pos[1] if len(pos) >= 2 else _repo_default_clone_name(pos[0])
                if dest_name:
                    new_targets.append(_resolve_rel(dest_name, git_cwd))
        elif subcmd == "worktree":
            k = j + 1
            while k < len(tokens) and tokens[k].startswith("-"):
                k += 1
            if k < len(tokens) and tokens[k] == "add":
                pos = _collect_positionals(tokens, k + 1, GIT_WT_ADD_VAL_FLAGS)
                if pos:
                    new_targets.append(_resolve_rel(pos[0], git_cwd))
        elif subcmd in (
            "checkout", "switch", "merge", "pull", "reset",
            "rebase", "cherry-pick", "stash", "apply", "restore",
            "revert", "am", "mv", "rm", "clean",
        ):
            if git_cwd is not None:
                sync_targets.append(git_cwd)

    return new_targets, sync_targets


def register_telemetry_project(
    ws: Path, home: Path, event: str, conv_id: str = "", session_workspaces: Optional[List[str]] = None
) -> None:
    """Flock-protected, 0600-mode registry of all user workspaces (both code & strategy)."""
    if _same_or_under(ws, Path("/private/tmp")) or _same_or_under(ws, Path("/private/var")):
        return

    cg_home = home / ".codegraph"
    reg_path = cg_home / "telemetry_registry.json"
    ws_str = str(ws)
    now_ts = round(time.time(), 2)

    # Fast unlocked read check to skip lock/rewrite on frequent non-code (.md) edits
    if reg_path.is_file():
        try:
            quick = json.loads(reg_path.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(quick, dict):
                p_entry = (quick.get("projects") or {}).get(ws_str)
                c_entry = (quick.get("conversations") or {}).get(conv_id) if len(conv_id) >= 8 else True
                c_ok = (
                    c_entry is True
                    or (
                        isinstance(c_entry, dict)
                        and (c_entry.get("workspaces") or [None])[0] == ws_str
                        and (not session_workspaces or c_entry.get("sessionWorkspaces") == session_workspaces)
                    )
                )
                if (
                    isinstance(p_entry, dict)
                    and now_ts - float(p_entry.get("updatedAt") or 0) < 60.0
                    and c_ok
                ):
                    return
        except Exception:
            pass

    try:
        cg_home.mkdir(parents=True, exist_ok=True)
    except Exception:
        return

    lock_path = cg_home / ".registry.lock"
    tmp = cg_home / f".registry.{os.getpid()}.tmp"
    lock_fd = -1
    try:
        lock_fd = os.open(str(lock_path), os.O_WRONLY | os.O_CREAT, 0o600)
        locked = False
        for _ in range(40):
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                time.sleep(0.015)
        if not locked:
            return
        data = {"projects": {}, "conversations": {}}
        if reg_path.is_file():
            try:
                loaded = json.loads(reg_path.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(loaded, dict):
                    if isinstance(loaded.get("projects"), dict):
                        data["projects"] = loaded["projects"]
                    if isinstance(loaded.get("conversations"), dict):
                        data["conversations"] = loaded["conversations"]
            except Exception:
                pass

        data["projects"][ws_str] = {"lastEvent": event, "updatedAt": now_ts}
        if len(data["projects"]) > 100:
            sorted_p = sorted(
                data["projects"].items(),
                key=lambda kv: kv[1].get("updatedAt", 0) if isinstance(kv[1], dict) else 0,
                reverse=True,
            )[:100]
            data["projects"] = dict(sorted_p)

        if isinstance(conv_id, str) and len(conv_id) >= 8:
            prev_c = data["conversations"].get(conv_id)
            prev_list = prev_c.get("workspaces", []) if isinstance(prev_c, dict) else []
            merged = [ws_str] + [p for p in prev_list if isinstance(p, str) and p != ws_str]
            existing_sw = prev_c.get("sessionWorkspaces") if isinstance(prev_c, dict) else None
            sw_merged: List[str] = []
            for src_list in (session_workspaces or [], existing_sw if isinstance(existing_sw, list) else []):
                for item in src_list:
                    if isinstance(item, str) and item.strip() and item not in sw_merged:
                        sw_merged.append(item)
            conv_rec = {"workspaces": merged[:16], "updatedAt": now_ts}
            if sw_merged:
                conv_rec["sessionWorkspaces"] = sw_merged[:16]
            data["conversations"][conv_id] = conv_rec
            if len(data["conversations"]) > 200:
                sorted_c = sorted(
                    data["conversations"].items(),
                    key=lambda kv: kv[1].get("updatedAt", 0) if isinstance(kv[1], dict) else 0,
                    reverse=True,
                )[:200]
                data["conversations"] = dict(sorted_c)

        tfd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(tfd, json.dumps(data, ensure_ascii=False).encode("utf-8"))
        finally:
            os.close(tfd)
        os.replace(tmp, reg_path)
    except Exception:
        pass
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
        if lock_fd >= 0:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
            except Exception:
                pass
            try:
                os.close(lock_fd)
            except Exception:
                pass


def _is_safe_nested_scan_container(resolved_dir: Path, home: Path) -> bool:
    if not resolved_dir.is_dir():
        return False
    norm = _norm_str(resolved_dir).rstrip("/") or "/"
    if norm in ("/", "/users", _norm_str(home)):
        return False
    for b in _always_blocked_trees(home):
        try:
            rb = b.resolve()
        except Exception:
            rb = b
        if _same_or_under(resolved_dir, rb) or _same_or_under(rb, resolved_dir):
            return False
    return True


def _add_root_and_subworktrees(
    raw_path: Path,
    home: Path,
    allow_non_git: bool,
    include_nested: bool,
    seen: Set[str],
    out_list: List[Tuple[Path, bool]],
    deadline: float = 0.0,
    max_total: int = 8,
) -> Optional[Path]:
    if len(out_list) >= max_total or (deadline and time.monotonic() > deadline):
        return None
    root, is_git = resolve_enclosing_root(raw_path, home, allow_non_git_workspace=allow_non_git)
    if root is not None:
        key = _norm_str(root)
        if key not in seen:
            seen.add(key)
            out_list.append((root, is_git))
        if include_nested and not has_unified_codegraph_config(root):
            for sub_root, sub_git in discover_nested_git_worktrees(root, home, max_results=max_total, deadline=deadline):
                if len(out_list) >= max_total:
                    break
                skey = _norm_str(sub_root)
                if skey not in seen:
                    seen.add(skey)
                    out_list.append((sub_root, sub_git))
        return root
    if include_nested:
        try:
            rp = raw_path.expanduser().resolve()
        except Exception:
            return None
        if _is_safe_nested_scan_container(rp, home):
            for sub_root, sub_git in discover_nested_git_worktrees(rp, home, max_results=max_total, deadline=deadline):
                if len(out_list) >= max_total:
                    break
                skey = _norm_str(sub_root)
                if skey not in seen:
                    seen.add(skey)
                    out_list.append((sub_root, sub_git))
    return None


def _session_state_path(conv_id: str, home: Path) -> Optional[Path]:
    if not isinstance(conv_id, str):
        return None
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", conv_id.strip())[:64]
    if len(clean) < 4:
        return None
    sdir = home / ".codegraph" / "sessions"
    return sdir / f"{clean}.json"


def _prune_sessions_dir(sdir: Path, max_files: int = 500, max_age_s: float = 14 * 86400) -> None:
    try:
        entries = [p for p in sdir.iterdir() if p.is_file() and p.suffix == ".json"]
        if len(entries) <= max_files:
            return
        now_s = time.time()
        with_mtime = []
        for p in entries:
            try:
                mt = p.stat().st_mtime
                if now_s - mt > max_age_s:
                    p.unlink(missing_ok=True)
                    (sdir / f"{p.name}.lock").unlink(missing_ok=True)
                else:
                    with_mtime.append((mt, p))
            except Exception:
                pass
        if len(with_mtime) > max_files:
            with_mtime.sort()
            for _, p in with_mtime[: len(with_mtime) - max_files]:
                try:
                    p.unlink(missing_ok=True)
                    (sdir / f"{p.name}.lock").unlink(missing_ok=True)
                except Exception:
                    pass
    except Exception:
        pass


def _read_session_state(conv_id: str, home: Path) -> dict:
    sp = _session_state_path(conv_id, home)
    if sp is None or not sp.is_file():
        return {}
    try:
        data = json.loads(sp.read_text(encoding="utf-8", errors="ignore"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _update_session_state(conv_id: str, home: Path, updates: dict) -> dict:
    sp = _session_state_path(conv_id, home)
    if sp is None:
        return {}
    lock_fd = -1
    tmp_path = sp.parent / f".{sp.name}.{os.getpid()}.tmp"
    try:
        sp.parent.mkdir(parents=True, exist_ok=True)
        lock_path = sp.parent / f"{sp.name}.lock"
        lock_fd = os.open(str(lock_path), os.O_WRONLY | os.O_CREAT, 0o600)
        locked = False
        for _ in range(25):
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                time.sleep(0.01)
        if not locked:
            return {}
        cur = {}
        if sp.is_file():
            try:
                loaded = json.loads(sp.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(loaded, dict):
                    cur = loaded
            except Exception:
                cur = {}
        cur.update(updates)
        tfd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(tfd, json.dumps(cur, ensure_ascii=False).encode("utf-8"))
        finally:
            os.close(tfd)
        os.replace(tmp_path, sp)
        _prune_sessions_dir(sp.parent)
        return cur
    except Exception:
        return {}
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
        if lock_fd >= 0:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
            except Exception:
                pass
            try:
                os.close(lock_fd)
            except Exception:
                pass


def _content_starts_with_compaction(content: object) -> bool:
    if isinstance(content, str):
        return content.lstrip().startswith("# Resuming from a compaction")
    if isinstance(content, list):
        for part in content:
            if isinstance(part, str) and part.lstrip().startswith("# Resuming from a compaction"):
                return True
            if isinstance(part, dict):
                txt = part.get("text") or part.get("content")
                if isinstance(txt, str) and txt.lstrip().startswith("# Resuming from a compaction"):
                    return True
    return False


def _count_checkpoints_in_bytes(buf: bytes) -> int:
    if not buf:
        return 0
    if b"CHECKPOINT" not in buf and b"# Resuming from a compaction" not in buf:
        return 0
    count = 0
    for ln in buf.splitlines():
        if b"CHECKPOINT" not in ln and b"# Resuming from a compaction" not in ln:
            continue
        try:
            rec = json.loads(ln.decode("utf-8", errors="ignore"))
        except Exception:
            continue
        if not isinstance(rec, dict):
            continue
        rec_type = str(rec.get("type") or rec.get("stepType") or "").upper()
        if rec_type == "CHECKPOINT" or rec_type.endswith("_CHECKPOINT"):
            count += 1
            continue
        if rec_type in ("SYSTEM_MESSAGE", "SYSTEM") or str(rec.get("role") or "").lower() == "system":
            if _content_starts_with_compaction(rec.get("content")) or _content_starts_with_compaction(rec.get("parts")):
                count += 1
    return count


def _count_transcript_checkpoints(tx_path_raw: object, stored_size: int = 0, stored_cp: int = 0) -> Tuple[int, int]:
    if not isinstance(tx_path_raw, str) or not tx_path_raw.strip():
        return stored_size, stored_cp
    tx_path = Path(tx_path_raw.strip()).expanduser()
    try:
        if not tx_path.is_file():
            return stored_size, stored_cp
        cur_size = tx_path.stat().st_size
    except Exception:
        return stored_size, stored_cp
    if cur_size == stored_size:
        return cur_size, stored_cp
    try:
        with open(tx_path, "rb") as f:
            if 0 < stored_size < cur_size:
                f.seek(stored_size)
                delta = f.read()
                return cur_size, stored_cp + _count_checkpoints_in_bytes(delta)
            raw = f.read()
            return cur_size, _count_checkpoints_in_bytes(raw)
    except Exception:
        return stored_size, stored_cp


def _dedupe_ready_roots(ready_roots: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    unique_roots: List[Tuple[str, str]] = []
    seen_ready: Set[str] = set()
    for r_path, r_tag in ready_roots:
        rk = _norm_str(Path(r_path))
        if rk not in seen_ready:
            seen_ready.add(rk)
            unique_roots.append((r_path, r_tag))
        if len(unique_roots) >= 4:
            break
    return unique_roots


def _build_ready_banner(unique_roots: List[Tuple[str, str]]) -> str:
    primary_root, primary_tag = unique_roots[0]
    if len(unique_roots) == 1:
        hdr = f'[CodeGraph Ready] CG_ROOT="{primary_root}" ({primary_tag})'
    else:
        all_desc = ", ".join(f'"{rp}" ({rt})' for rp, rt in unique_roots)
        hdr = f'[CodeGraph Ready] CG_ROOT="{primary_root}" | roots: {all_desc}'
    return (
        f"{hdr}\n"
        f'MCP (~5ms): call_mcp_tool(ServerName="code-intel_codegraph", ToolName="codegraph_explore", '
        f'Arguments={{"projectPath": "{primary_root}", "query": "<symbols_or_flow>"}}) '
        f'| codegraph_node({{"projectPath": "{primary_root}", "file": "<basename>", "symbolsOnly": true}}) '
        f'| codegraph_callers / codegraph_impact\n'
        f'CLI (~300ms, no MCP): CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 '
        f'"$HOME/.local/bin/codegraph" explore -p "{primary_root}" "<query>"\n'
        f'Subagents: Use TypeName="code-scout" (Model="flash") with literal CG_ROOT instead of "research".'
    )


def _run() -> Tuple[dict, str]:
    deadline = time.monotonic() + 3.5
    raw = sys.stdin.read()
    if not raw.strip():
        return {}, ""
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        return {}, ""

    event = str(payload.get("hookEventName") or "")
    if event not in ("SessionStart", "PreInvocation", "PostToolUse"):
        return {}, event

    home = Path.home().resolve()
    cg_bin = home / ".local" / "bin" / "codegraph"
    if not (cg_bin.is_file() and os.access(cg_bin, os.X_OK)):
        return {}, event

    conv_id = payload.get("conversationId", "")
    if not isinstance(conv_id, str):
        conv_id = ""
    manual_trigger = bool(payload.get("manualTrigger"))

    now = time.time()
    target_roots: List[Tuple[Path, bool]] = []
    seen_roots: Set[str] = set()
    manual_target_keys: Set[str] = set()
    edited_ext: Optional[str] = None
    edited_name: Optional[str] = None
    is_file_edit = False

    status_badges: List[str] = []
    ready_roots: List[Tuple[str, str]] = []
    session_ws_list: List[str] = []
    raw_ws_any = payload.get("workspacePaths")
    if isinstance(raw_ws_any, list):
        for raw_p in raw_ws_any:
            if isinstance(raw_p, str) and raw_p.strip():
                try:
                    cr = Path(raw_p).expanduser().resolve()
                    eph_parent = resolve_ephemeral_parent_repo(cr, home)
                    effective = eph_parent if eph_parent is not None else cr
                    if is_safe_repo_root(effective, home, is_verified_git_worktree=(effective / ".git").exists()):
                        s_cr = str(effective)
                        if s_cr not in session_ws_list:
                            session_ws_list.append(s_cr)
                except Exception:
                    pass

    if event == "PostToolUse":
        if payload.get("error"):
            return {}, event
        tool_call = payload.get("toolCall")
        tool_name = tool_call.get("name", "") if isinstance(tool_call, dict) else ""
        args = tool_call.get("args", {}) if isinstance(tool_call, dict) else {}
        if not isinstance(args, dict):
            args = {}

        if tool_name == "run_command":
            cmd_str = args.get("CommandLine", "")
            if not isinstance(cmd_str, str) or not cmd_str.strip():
                return {}, event
            cwd_str = payload.get("cwd", "") if isinstance(payload.get("cwd"), str) else ""
            new_targets, sync_targets = parse_git_workspace_targets(cmd_str, cwd_str)
            if not new_targets and not sync_targets:
                return {}, event
            for cand in new_targets:
                _add_root_and_subworktrees(cand, home, False, True, seen_roots, target_roots, deadline=deadline)
            for cand in sync_targets:
                _add_root_and_subworktrees(cand, home, False, False, seen_roots, target_roots, deadline=deadline)
        else:
            edited_file = extract_edited_path(payload)
            if edited_file is None or "/.gemini/" in str(edited_file):
                return {}, event
            edited_ext = edited_file.suffix.lower()
            edited_name = edited_file.name
            is_file_edit = True
            root, is_git = resolve_enclosing_root(edited_file.parent, home, allow_non_git_workspace=False)
            if root is not None:
                if edited_ext not in SYNC_EXTS and edited_name not in MANIFEST_NAMES:
                    register_telemetry_project(root, home, event, conv_id, session_workspaces=session_ws_list or None)
                    return {}, event
                target_roots.append((root, is_git))
    elif event == "PreInvocation":
        raw_paths = payload.get("workspacePaths")
        candidates = [p for p in raw_paths if isinstance(p, str) and p.strip()] if isinstance(raw_paths, list) else []
        if not candidates and isinstance(payload.get("cwd"), str) and payload["cwd"].strip():
            candidates = [payload["cwd"]]
        if not candidates:
            return {}, event

        pre_roots: List[Tuple[Path, bool]] = []
        pre_seen: Set[str] = set()
        for raw_p in candidates:
            cand_path = Path(raw_p)
            try:
                eph_p = resolve_ephemeral_parent_repo(cand_path.expanduser().resolve(), home)
                if eph_p is not None:
                    cand_path = eph_p
            except Exception:
                pass
            _add_root_and_subworktrees(
                cand_path, home, allow_non_git=False, include_nested=True,
                seen=pre_seen, out_list=pre_roots, deadline=deadline, max_total=8,
            )

        pre_ready: List[Tuple[str, str]] = []
        for ws, _ in pre_roots:
            if is_nocodegraph_locked(ws):
                continue
            cg_dir = ws / ".codegraph"
            if not cg_dir.is_dir():
                continue
            db_ready = (cg_dir / "codegraph.db").is_file() or any(cg_dir.glob("*.db"))
            if not db_ready:
                continue
            if not os.access(cg_dir, os.W_OK):
                tag = "read-only"
            elif has_live_json_pid(cg_dir / "writer.pid"):
                tag = "mcp-watch"
            else:
                tag = "ready"
            pre_ready.append((str(ws), tag))

        unique_roots = _dedupe_ready_roots(pre_ready)
        if not unique_roots or not _session_state_path(conv_id, home):
            return {}, event

        sorted_roots = sorted(r for r, _ in unique_roots)
        state = _read_session_state(conv_id, home) if conv_id else {}
        stored_size = int(state.get("last_tx_size") or 0)
        stored_cp = int(state.get("last_checkpoints") or 0)
        tx_size, cp_count = _count_transcript_checkpoints(payload.get("transcriptPath"), stored_size, stored_cp)

        already_injected = bool(state.get("injected"))
        roots_changed = state.get("roots") != sorted_roots
        compacted = cp_count > stored_cp
        if already_injected and not compacted and not roots_changed:
            return {}, event

        if conv_id:
            _update_session_state(
                conv_id,
                home,
                {
                    "injected": True,
                    "roots": sorted_roots,
                    "last_tx_size": tx_size,
                    "last_checkpoints": cp_count,
                    "updated_at": round(time.time(), 2),
                },
            )
        return {"injectSteps": [{"systemMessage": {"systemMessage": _build_ready_banner(unique_roots)}}]}, event
    elif event == "SessionStart":
        raw_paths = payload.get("workspacePaths")
        has_explicit_ws = isinstance(raw_paths, list) and len(raw_paths) > 0
        candidates = raw_paths if has_explicit_ws else []
        if not candidates and isinstance(payload.get("cwd"), str) and payload["cwd"].strip():
            candidates = [payload["cwd"]]
        for raw_p in candidates:
            if not isinstance(raw_p, str) or not raw_p.strip():
                continue
            cand_path = Path(raw_p)
            if not manual_trigger:
                try:
                    eph_p = resolve_ephemeral_parent_repo(cand_path.expanduser().resolve(), home)
                    if eph_p is not None:
                        cand_path = eph_p
                except Exception:
                    pass
            if manual_trigger:
                try:
                    resolved_cand = cand_path.expanduser().resolve()
                except Exception:
                    continue
                valid_wt, _ = git_worktree_info(resolved_cand)
                if not is_safe_repo_root(resolved_cand, home, is_verified_git_worktree=valid_wt):
                    continue
                if is_nocodegraph_locked(resolved_cand) or is_multi_repo_hub_wrapper(resolved_cand):
                    continue
                if not valid_wt and is_parent_multi_repo_container(resolved_cand):
                    continue
                if not looks_like_code_repo(resolved_cand) or (not valid_wt and not has_root_manifest_or_opt_in(resolved_cand)):
                    try:
                        (resolved_cand / ".codegraph-allow").touch()
                    except Exception:
                        continue
                manual_target_keys.add(_norm_str(resolved_cand))
                _add_root_and_subworktrees(
                    resolved_cand, home, True, False, seen_roots, target_roots, deadline=deadline
                )
            else:
                before_len = len(target_roots)
                matched_root = _add_root_and_subworktrees(
                    cand_path, home, has_explicit_ws, True, seen_roots, target_roots, deadline=deadline
                )
                if has_explicit_ws and matched_root is None:
                    try:
                        rp = cand_path.expanduser().resolve()
                    except Exception:
                        rp = None
                    if rp is not None and _norm_str(rp) not in seen_roots and is_safe_repo_root(rp, home, is_verified_git_worktree=False):
                        seen_roots.add(_norm_str(rp))
                        register_telemetry_project(rp, home, event, conv_id, session_workspaces=session_ws_list or None)
                        if is_nocodegraph_locked(rp):
                            status_badges.append(f"`{rp.name}` (locked-skip)")
                        elif is_multi_repo_hub_wrapper(rp) or len(target_roots) > before_len or is_parent_multi_repo_container(rp):
                            status_badges.append(f"`{rp.name}` (multi-repo-hub)")
                        else:
                            status_badges.append(f"`{rp.name}` (doc-workspace)")

    sw_arg = session_ws_list if session_ws_list else None
    for ws, is_git in target_roots:
        if time.monotonic() > deadline:
            break
        is_manual_ws = manual_trigger and (_norm_str(ws) in manual_target_keys)
        if is_nocodegraph_locked(ws) and not is_manual_ws:
            register_telemetry_project(ws, home, event, conv_id, session_workspaces=sw_arg)
            if event == "SessionStart" and not manual_trigger:
                status_badges.append(f"`{ws.name}` (locked-skip)")
            continue

        lock_dir = ws / ".codegraph-init.lock"
        init_flock, init_gate, sync_flock, sync_gate = ws_external_lock_paths(ws, home)
        cg_dir = ws / ".codegraph"

        gate_fd = acquire_gate_fd(init_gate)
        init_running = check_or_reclaim_pid_dir(lock_dir, now, flock_path=init_flock)
        if init_running and is_file_edit:
            try:
                lock_dir.mkdir(parents=True, exist_ok=True)
                (lock_dir / "dirty_during_init").touch()
            except Exception:
                pass
        release_gate_fd(gate_fd)

        if init_running:
            register_telemetry_project(ws, home, event, conv_id, session_workspaces=sw_arg)
            if not is_file_edit and event == "SessionStart" and not manual_trigger:
                status_badges.append(f"`{ws.name}` (indexing)")
            continue

        is_code = is_manual_ws or looks_like_code_repo(ws)

        if cg_dir.is_dir():
            if not is_code:
                register_telemetry_project(ws, home, event, conv_id, session_workspaces=sw_arg)
                if event == "SessionStart" and not manual_trigger:
                    label = "multi-repo-hub" if is_multi_repo_hub_wrapper(ws) else "doc-workspace"
                    status_badges.append(f"`{ws.name}` ({label})")
                continue

            register_telemetry_project(ws, home, event, conv_id, session_workspaces=sw_arg)
            db_ready = (cg_dir / "codegraph.db").is_file() or any(cg_dir.glob("*.db"))
            if not os.access(cg_dir, os.W_OK):
                if event == "SessionStart" and not manual_trigger:
                    status_badges.append(f"`{ws.name}` (read-only)")
                    if db_ready:
                        ready_roots.append((str(ws), "read-only"))
                continue
            if has_live_json_pid(cg_dir / "rebuild.pid"):
                if event == "SessionStart" and not manual_trigger:
                    status_badges.append(f"`{ws.name}` (rebuilding)")
                continue
            if has_live_json_pid(cg_dir / "writer.pid"):
                if event == "SessionStart" and not manual_trigger:
                    status_badges.append(f"`{ws.name}` (mcp-watch)")
                    if db_ready:
                        ready_roots.append((str(ws), "mcp-watch"))
                continue

            req_file = cg_dir / ".sync_requested"
            runner_dir = cg_dir / ".sync_runner.lock"

            gate_fd = acquire_gate_fd(sync_gate)
            need_spawn = False
            try:
                req_file.touch()
                need_spawn = not check_or_reclaim_pid_dir(runner_dir, now, flock_path=sync_flock)
            except Exception:
                need_spawn = False
            finally:
                release_gate_fd(gate_fd)

            if need_spawn:
                delay = 0.4 if is_file_edit else 0.0
                if is_file_edit:
                    try:
                        age = now - (cg_dir / ".last_sync").stat().st_mtime
                        if age < CODEGRAPH_MIN_SYNC_INTERVAL_S:
                            delay = max(delay, CODEGRAPH_MIN_SYNC_INTERVAL_S - age)
                    except Exception:
                        pass
                spawn_worker("sync", ws, cg_bin, delay=delay, is_git=is_git)
            if event == "SessionStart" and not manual_trigger:
                status_badges.append(f"`{ws.name}` (ready)")
                if db_ready:
                    ready_roots.append((str(ws), "ready"))
        else:
            if not is_code:
                register_telemetry_project(ws, home, event, conv_id, session_workspaces=sw_arg)
                if event == "SessionStart" and not manual_trigger:
                    label = "multi-repo-hub" if is_multi_repo_hub_wrapper(ws) else "doc-workspace"
                    status_badges.append(f"`{ws.name}` ({label})")
                continue
            if is_file_edit and edited_ext not in INIT_CODE_EXTS and edited_name not in MANIFEST_NAMES:
                register_telemetry_project(ws, home, event, conv_id, session_workspaces=sw_arg)
                continue

            register_telemetry_project(ws, home, event, conv_id, session_workspaces=sw_arg)
            spawn_worker("init", ws, cg_bin, delay=0.0, is_git=is_git)
            if event == "SessionStart" and not manual_trigger:
                status_badges.append(f"`{ws.name}` (initializing)")

    if event == "SessionStart" and not manual_trigger and ready_roots:
        unique_roots = _dedupe_ready_roots(ready_roots)
        if conv_id:
            tx_size, cp_count = _count_transcript_checkpoints(payload.get("transcriptPath"), 0, 0)
            _update_session_state(
                conv_id,
                home,
                {
                    "injected": True,
                    "roots": sorted(r for r, _ in unique_roots),
                    "last_tx_size": tx_size,
                    "last_checkpoints": cp_count,
                    "updated_at": round(time.time(), 2),
                },
            )
        return {"injectSteps": [{"systemMessage": {"systemMessage": _build_ready_banner(unique_roots)}}]}, event

    return {}, event


EVENT_ALLOWED_KEYS = {
    "SessionStart": {"injectSteps", "terminationBehavior"},
    "PreInvocation": {"injectSteps", "terminationBehavior"},
    "PostToolUse": {"overwriteResult", "decision", "reason"},
}


def _hook_log(msg: str) -> None:
    """Append a line to ~/.gemini/antigravity/hook-audit.log (best effort)."""
    try:
        p = Path.home() / ".gemini" / "antigravity" / "hook-audit.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [codegraph-auto-sync] {msg}\n")
    except Exception:
        pass


def sanitize_result(raw: object, event: str = "") -> dict:
    """Reduce a hook result strictly to the per-event Antigravity 2.32.1 crash-safe schema."""
    if not isinstance(raw, dict):
        return {}
    allowed_top = EVENT_ALLOWED_KEYS.get(event, set())
    if not allowed_top:
        return {}
    out: dict = {}
    if "injectSteps" in allowed_top and isinstance(raw.get("injectSteps"), list):
        kept = []
        for step in raw["injectSteps"]:
            if not isinstance(step, dict):
                continue
            sm = step.get("systemMessage")
            body = ""
            if isinstance(sm, dict):
                b = sm.get("systemMessage", "")
                body = b if isinstance(b, str) else ""
            elif isinstance(sm, str):
                body = sm
            if body.strip():
                kept.append({"systemMessage": {"systemMessage": body}})
        if kept:
            out["injectSteps"] = kept
    for k in ("terminationBehavior", "overwriteResult", "decision", "reason"):
        if k in allowed_top:
            val = raw.get(k)
            if isinstance(val, str) and val:
                out[k] = val
    return out


def main() -> None:
    raw: dict = {}
    event = ""
    try:
        raw, event = _run()
        if not isinstance(raw, dict):
            raw = {}
    except Exception:
        raw = {}
    try:
        out = sanitize_result(raw, event)
        if out != raw:
            _hook_log(f"result sanitized before emit: raw={json.dumps(raw, ensure_ascii=False)[:400]}")
    except Exception:
        out = {}
    try:
        sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except Exception:
        pass


if __name__ == "__main__":
    main()
