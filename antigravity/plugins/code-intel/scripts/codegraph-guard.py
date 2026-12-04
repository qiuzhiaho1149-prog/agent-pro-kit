#!/usr/bin/env python3
"""Lightweight workspace-scope guard for CodeGraph MCP and CLI calls.

Purpose:
- Prevent accidental cross-project index pollution caused by omitting `projectPath` / `-p`
  (which otherwise falls back to the global MCP server's sticky default project) or passing
  an unrelated sibling repository path.
- Authorize `Swarm` / subagent `share` & `branch` worktrees to query their parent repo's
  shared `.codegraph` index at full speed (`~5 ms`) without rebuilding duplicate indexes.
- Stay out of the way of normal commands, scripting, benchmarks, and tool evolution.
"""

import fcntl
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

IS_DARWIN = sys.platform == "darwin"
F_GETPATH = 50  # macOS fcntl F_GETPATH

QUERY_SUBCMDS = {
    "explore", "query", "search", "node", "callers", "callees", "impact", "files",
    "context", "affected", "implementations",
}
DIR_SUBCMDS = {"init", "uninit", "index", "sync", "status", "recreate", "unlock", "ui", "serve", "daemon", "cycles"}
SAFE_SUBCMDS = {"version", "help", "telemetry", "daemons"}

PATH_VALUE_FLAGS = {"-p", "--project", "--path"}
QUERY_VALUE_FLAGS = {
    "-f", "--file", "--format", "-l", "--limit", "--max-files",
    "--offset", "-d", "--depth", "-k", "--kind", "-n", "--max-nodes",
}
READONLY_SEARCH_BINS = {"grep", "rg", "egrep", "fgrep", "echo", "printf", "cat", "ls", "head", "tail"}

INDEXED_SOURCE_EXTS = {
    ".ts", ".tsx", ".mts", ".cts",
    ".js", ".jsx", ".mjs", ".cjs",
    ".py", ".go", ".rs", ".java", ".kt", ".kts", ".swift",
    ".c", ".cpp", ".cc", ".cxx", ".h", ".hpp", ".cs",
    ".vue", ".svelte", ".rb", ".php",
}
SKIP_READ_GUARD_PARTS = {
    "tests", "test", "__tests__", "scripts", "docs",
    "repos", "reports", "research", "audits", "notes", "sources",
    "_tmp", ".agents", ".agent", ".git", "node_modules", "dist", "build", "target",
}
GENERIC_BASENAMES = {
    "lib.rs", "mod.rs", "main.rs",
    "index.ts", "index.tsx", "index.js", "index.jsx", "index.mjs", "index.cjs",
    "__init__.py", "main.py", "main.go",
}
CODE_TOKEN_RE = re.compile(
    r"\b([A-Za-z0-9_.-]+\.(?:ts|tsx|mts|cts|js|jsx|mjs|cjs|py|go|rs|java|kt|kts|swift|c|cpp|cc|cxx|h|hpp|cs|vue|svelte|rb|php))\b"
)


def emit(decision: str, reason: str = "") -> None:
    out: Dict[str, str] = {"decision": decision}
    if reason:
        out["reason"] = reason
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _darwin_getpath(existing: str) -> str:
    if not IS_DARWIN:
        return existing
    fd = -1
    try:
        fd = os.open(existing, os.O_RDONLY)
        buf = fcntl.fcntl(fd, F_GETPATH, b"\x00" * 4096)
        nul = buf.find(b"\x00")
        raw = buf[:nul] if nul >= 0 else buf
        decoded = raw.decode("utf-8", errors="surrogateescape")
        return decoded if decoded else existing
    except Exception:
        return existing
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except Exception:
                pass


def canonical_path(p: Path) -> Path:
    try:
        expanded = os.path.abspath(os.path.expanduser(str(p)))
    except Exception:
        expanded = str(p)
    real = os.path.realpath(expanded)
    if not IS_DARWIN:
        return Path(real)
    cur = real
    tail: List[str] = []
    while cur and cur != "/" and not os.path.exists(cur):
        cur, name = os.path.split(cur)
        if name:
            tail.append(name)
    if os.path.exists(cur):
        cur = _darwin_getpath(cur)
    for comp in reversed(tail):
        cur = os.path.join(cur, comp)
    return Path(cur)


def path_key(p: Path) -> str:
    s = str(canonical_path(p)).rstrip("/") or "/"
    return s.lower() if IS_DARWIN else s


def is_same_or_under_key(child_key: str, parent_key: str) -> bool:
    if parent_key == "/":
        return True
    return child_key == parent_key or child_key.startswith(parent_key + "/")


def forbidden_root_keys(home: Path) -> Set[str]:
    roots = [
        Path("/"),
        Path("/Users"),
        home,
        home / "Documents",
        home / "Desktop",
        home / "Downloads",
        home / "Documents" / "Antigravity",
        home / ".gemini",
        home / ".gemini" / "config",
        home / ".gemini" / "antigravity",
        home / ".gemini" / "antigravity" / "workspaces",
        Path("/tmp"),
        Path("/private/tmp"),
        Path("/var"),
        Path("/private/var"),
        Path("/private/var/folders"),
    ]
    return {path_key(r) for r in roots}


def is_nocodegraph_locked(ws: Path) -> bool:
    return (ws / ".nocodegraph").exists() and not (ws / ".codegraph-allow").exists()


def has_unified_codegraph_config(ws: Path) -> bool:
    if is_nocodegraph_locked(ws):
        return False
    cfg = ws / "codegraph.json"
    if not cfg.is_file():
        return False
    try:
        data = json.loads(cfg.read_text(encoding="utf-8", errors="ignore"))
        if not isinstance(data, dict):
            return False
        for key in ("include", "includeIgnored"):
            val = data.get(key)
            if isinstance(val, list) and any(isinstance(x, str) and x.strip() for x in val):
                return True
    except Exception:
        return False
    return False


def is_ephemeral_clone_location(p: Path, home: Path) -> bool:
    pk = path_key(p)
    ephemeral_bases = [
        Path("/private/tmp"),
        Path("/private/var/folders"),
        home / ".gemini" / "antigravity" / "workspaces",
    ]
    return any(is_same_or_under_key(pk, path_key(b)) and pk != path_key(b) for b in ephemeral_bases)


def _add_verified_git_repo_and_unified_ancestors(
    gd_norm: Path, fb_keys: Set[str], found: List[Path]
) -> None:
    parts = gd_norm.parts
    if ".git" not in parts:
        return
    g_idx = parts.index(".git")
    if g_idx <= 1:
        return
    repo_root = canonical_path(Path(*parts[:g_idx]))
    if repo_root.is_dir() and path_key(repo_root) not in fb_keys:
        found.append(repo_root)
        for anc in repo_root.parents:
            if path_key(anc) in fb_keys:
                break
            if has_unified_codegraph_config(anc):
                found.append(canonical_path(anc))


def enclosing_project_from_worktree(p: Path, home: Path, fb_keys: Set[str]) -> List[Path]:
    found: List[Path] = []
    cp = canonical_path(p)
    cur = cp if cp.is_dir() else cp.parent
    for anc in [cur, *cur.parents]:
        if path_key(anc) in fb_keys:
            break
        git_entry = anc / ".git"
        if git_entry.is_file():
            # If this worktree maintains its own live .codegraph/*.db (e.g., a persistent
            # feature-branch worktree), stop here and NEVER authorize the parent repo's
            # index, preventing cross-branch stale-symbol queries even when cwd is a subdir.
            anc_cg = anc / ".codegraph"
            if anc_cg.is_dir() and any(anc_cg.glob("*.db")):
                break
            try:
                raw = git_entry.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r"^gitdir:\s*(.+)$", raw, re.MULTILINE)
                if m:
                    gd = Path(m.group(1).strip())
                    if not gd.is_absolute():
                        gd = anc / gd
                    _add_verified_git_repo_and_unified_ancestors(canonical_path(gd), fb_keys, found)
            except Exception:
                pass
            break
        elif git_entry.is_dir() and is_ephemeral_clone_location(anc, home):
            anc_cg = anc / ".codegraph"
            if anc_cg.is_dir() and any(anc_cg.glob("*.db")):
                break
            alt_file = git_entry / "objects" / "info" / "alternates"
            if alt_file.is_file():
                try:
                    for ln in alt_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                        ln = ln.strip()
                        if ln and not ln.startswith("#"):
                            alt_p = Path(ln) if Path(ln).is_absolute() else (git_entry / "objects" / ln)
                            _add_verified_git_repo_and_unified_ancestors(canonical_path(alt_p), fb_keys, found)
                except Exception:
                    pass
            cfg_file = git_entry / "config"
            if cfg_file.is_file():
                try:
                    cfg_txt = cfg_file.read_text(encoding="utf-8", errors="ignore")
                    for m in re.finditer(r"^\s*url\s*=\s*(.+)$", cfg_txt, re.MULTILINE):
                        u = m.group(1).strip().strip('"').strip("'")
                        if u.startswith("file://"):
                            u = u[len("file://"):]
                        if u.startswith("/"):
                            up = canonical_path(Path(u))
                            if up.name == ".git":
                                _add_verified_git_repo_and_unified_ancestors(up, fb_keys, found)
                            elif up.is_dir() and path_key(up) not in fb_keys:
                                found.append(up)
                                _add_verified_git_repo_and_unified_ancestors(up / ".git", fb_keys, found)
                except Exception:
                    pass
    return found


def load_session_workspaces(conv_id: str, home: Path) -> List[str]:
    if not conv_id:
        return []
    reg = home / ".codegraph" / "telemetry_registry.json"
    if not reg.is_file():
        return []
    try:
        data = json.loads(reg.read_text(encoding="utf-8", errors="ignore"))
        c = (data.get("conversations") or {}).get(conv_id)
        if isinstance(c, dict):
            out: List[str] = []
            for key in ("sessionWorkspaces", "workspaces"):
                vals = c.get(key)
                if isinstance(vals, list):
                    for s in vals:
                        if isinstance(s, str) and s.strip() and s not in out:
                            out.append(s)
            return out
    except Exception:
        pass
    return []


def collect_authorized_roots(payload: dict, home: Path, fb_keys: Set[str]) -> List[Path]:
    candidates: List[str] = []
    ws_paths = payload.get("workspacePaths")
    if isinstance(ws_paths, list):
        candidates.extend(p for p in ws_paths if isinstance(p, str) and p.strip())
    cwd_val = payload.get("cwd")
    if isinstance(cwd_val, str) and cwd_val.strip():
        candidates.append(cwd_val)
    conv_id = payload.get("conversationId")
    if isinstance(conv_id, str) and conv_id.strip():
        candidates.extend(load_session_workspaces(conv_id.strip(), home))

    roots: List[Path] = []
    seen: Set[str] = set()

    def add_root(rp: Path) -> None:
        cp = canonical_path(rp)
        key = path_key(cp)
        if key in fb_keys or key in seen:
            return
        seen.add(key)
        roots.append(cp)

    for raw in candidates:
        rp = canonical_path(Path(raw))
        add_root(rp)
        for anc in [rp, *rp.parents]:
            if path_key(anc) in fb_keys:
                break
            if has_unified_codegraph_config(anc):
                add_root(anc)
        for wt_outer in enclosing_project_from_worktree(rp, home, fb_keys):
            add_root(wt_outer)

    return roots


def has_indexed_codegraph_root(auth_roots: List[Path], fb_keys: Set[str]) -> Optional[Path]:
    for r in auth_roots:
        cur = r if r.is_dir() else r.parent
        for anc in [cur, *cur.parents]:
            if path_key(anc) in fb_keys:
                break
            if is_nocodegraph_locked(anc):
                break
            cg_dir = anc / ".codegraph"
            if cg_dir.is_dir() and any(cg_dir.glob("*.db")):
                return anc
            if has_unified_codegraph_config(anc) and cg_dir.is_dir():
                return anc
    return None


def is_target_authorized(target: Path, auth_roots: List[Path], fb_keys: Set[str]) -> Tuple[bool, str]:
    ct = canonical_path(target)
    tk = path_key(ct)
    if tk in fb_keys:
        return False, f"'{ct}' is a broad container root rather than a single project"
    if not auth_roots:
        return False, "no active workspace root in session context"
    for auth in auth_roots:
        ak = path_key(auth)
        if is_same_or_under_key(tk, ak):
            return True, ""
        if is_same_or_under_key(ak, tk) and (
            (ct / ".codegraph").is_dir() or has_unified_codegraph_config(ct)
        ):
            return True, ""
    active_hint = ", ".join(str(a) for a in auth_roots[:3])
    return (
        False,
        f"'{ct}' is outside active workspace ({active_hint}). Pass projectPath/-p pointing to the active workspace "
        "(or if the user explicitly asked to reference another project, read targeted files there directly via read_file/rg)",
    )


def expand_shell_vars(tok: str, env_vars: Dict[str, str], home: Path, cwd: Optional[Path] = None) -> str:
    val = tok.replace("${HOME}", str(home)).replace("$HOME", str(home))
    if cwd is not None:
        val = val.replace("${PWD}", str(cwd)).replace("$PWD", str(cwd))
    for k, v in env_vars.items():
        val = val.replace(f"${{{k}}}", v).replace(f"${k}", v)
    return val


def split_shell_commands(cmd: str) -> Optional[List[List[str]]]:
    """Quote-aware POSIX shell splitter preserving CJK/Unicode, colons, '+', and multiline quotes."""
    clean = re.sub(r"<<-?\s*(['\"]?)([A-Za-z0-9_]+)\1\r?\n.*?\r?\n\t*\2(?=\r?\n|$)", "", cmd, flags=re.S)
    normalized = re.sub(r"\\\r?\n", " ", clean)
    raw_segs: List[str] = []
    buf: List[str] = []
    in_sq = in_dq = esc = in_comment = False
    for ch in normalized:
        if in_comment:
            if ch in ("\n", "\r"):
                in_comment = False
                seg_s = "".join(buf).strip()
                if seg_s:
                    raw_segs.append(seg_s)
                buf = []
            continue
        if esc:
            buf.append(ch)
            esc = False
            continue
        if ch == "\\" and not in_sq:
            buf.append(ch)
            esc = True
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            buf.append(ch)
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            buf.append(ch)
            continue
        if not in_sq and not in_dq:
            if ch == "#" and (not buf or buf[-1] in (" ", "\t")):
                in_comment = True
                continue
            if ch in (";", "&", "|", "(", ")", "\n", "\r"):
                seg_s = "".join(buf).strip()
                if seg_s:
                    raw_segs.append(seg_s)
                buf = []
                continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        raw_segs.append(tail)

    segments: List[List[str]] = []
    for seg_s in raw_segs:
        try:
            toks = shlex.split(seg_s, posix=True, comments=False)
        except Exception:
            return None
        if toks:
            segments.append(toks)
    return segments


def check_mcp_call(
    tool_name: str, args: dict, auth_roots: List[Path], cwd_path: Optional[Path], fb_keys: Set[str]
) -> Optional[str]:
    mcp_args: dict = {}
    if tool_name == "call_mcp_tool":
        srv = str(args.get("ServerName") or "").lower()
        tname = str(args.get("ToolName") or "").lower()
        if "codegraph" not in srv and not tname.startswith("codegraph"):
            return None
        raw_args = args.get("Arguments")
        if isinstance(raw_args, str):
            try:
                parsed = json.loads(raw_args)
            except Exception:
                return "CodeGraph Scope Guard: Malformed JSON string in MCP 'Arguments'."
            if not isinstance(parsed, dict):
                return "CodeGraph Scope Guard: MCP 'Arguments' must be a JSON object."
            mcp_args = parsed
        elif isinstance(raw_args, dict):
            mcp_args = raw_args
        else:
            return "CodeGraph Scope Guard: Explicit 'Arguments.projectPath' object is required."
    elif tool_name.startswith("mcp_") and "codegraph" in tool_name.lower():
        mcp_args = args
    else:
        return None

    proj = mcp_args.get("projectPath")
    if not isinstance(proj, str) or not proj.strip():
        hint = str(auth_roots[0]) if auth_roots else "<active_workspace>"
        return (
            f"CodeGraph Scope Guard: Explicit 'projectPath' (e.g. '{hint}') is required on CodeGraph MCP calls "
            "so queries never fall back to another window's default index."
        )

    p = Path(proj.strip()).expanduser()
    if not p.is_absolute():
        if cwd_path is None:
            return "CodeGraph Scope Guard: Pass an absolute 'projectPath'."
        p = cwd_path / p
    ok, reason = is_target_authorized(p, auth_roots, fb_keys)
    if not ok:
        return f"CodeGraph Scope Guard: {reason}."
    return ""


def _validate_cli_target(
    raw_val: str,
    subcmd: str,
    env_vars: Dict[str, str],
    seg_cwd: Optional[Path],
    auth_roots: List[Path],
    home: Path,
    fb_keys: Set[str],
) -> Optional[str]:
    expanded = expand_shell_vars(raw_val, env_vars, home, seg_cwd)
    if "$" in expanded or "`" in expanded:
        hint = str(auth_roots[0]) if auth_roots else "<active_workspace>"
        return f"CodeGraph Scope Guard: Pass literal workspace path '-p {hint}' instead of '{raw_val}'."
    tp = Path(expanded).expanduser()
    if not tp.is_absolute():
        if seg_cwd is None:
            return f"CodeGraph Scope Guard: Pass an absolute path for 'codegraph {subcmd}'."
        tp = seg_cwd / tp
    ok, reason = is_target_authorized(tp, auth_roots, fb_keys)
    if not ok:
        return f"CodeGraph Scope Guard: {reason}."
    return None


def check_cli_command(
    cmd: str, auth_roots: List[Path], cwd_path: Optional[Path], home: Path, fb_keys: Set[str]
) -> str:
    if "codegraph" not in cmd.lower():
        return ""
    parsed_segments = split_shell_commands(cmd)
    if parsed_segments is None:
        return ""

    seg_cwd = canonical_path(cwd_path) if cwd_path is not None else None
    env_vars: Dict[str, str] = {}

    for tokens in parsed_segments:
        idx = 0
        while idx < len(tokens):
            t = tokens[idx]
            if t in ("env", "export", "do", "then", "else", "if", "elif", "while", "{", "}", "!", "time", "command", "nohup"):
                idx += 1
                continue
            if "=" in t and not t.startswith("-") and not t.startswith("/"):
                k, v = t.split("=", 1)
                if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k):
                    env_vars[k] = expand_shell_vars(v, env_vars, home, seg_cwd)
                    idx += 1
                    continue
            break
        if idx >= len(tokens):
            continue

        prog_tok = expand_shell_vars(tokens[idx], env_vars, home, seg_cwd)
        prog_low = Path(prog_tok).name.lower()

        if prog_low == "cd":
            if idx + 1 < len(tokens) and tokens[idx + 1] != "-":
                dest = Path(expand_shell_vars(tokens[idx + 1], env_vars, home, seg_cwd)).expanduser()
                seg_cwd = canonical_path(dest if dest.is_absolute() or seg_cwd is None else seg_cwd / dest)
            continue
        if prog_low in READONLY_SEARCH_BINS:
            continue

        rest: List[str] = []
        if prog_low in ("codegraph", "codegraph.js"):
            rest = tokens[idx + 1:]
        elif prog_low in ("node", "nodejs"):
            for j in range(idx + 1, len(tokens)):
                if not tokens[j].startswith("-") and Path(tokens[j]).name.lower() in ("codegraph", "codegraph.js"):
                    rest = tokens[j + 1:]
                    break
            if not rest:
                continue
        else:
            continue

        if not rest or any(flag in rest for flag in ("--help", "-h", "--version", "-V")):
            continue

        subcmd = None
        sub_idx = 0
        for i, tok in enumerate(rest):
            if not tok.startswith("-"):
                subcmd = tok.lower()
                sub_idx = i
                break
        if subcmd is None or subcmd in SAFE_SUBCMDS:
            continue
        if subcmd in ("install", "uninstall"):
            return f"CodeGraph Scope Guard: 'codegraph {subcmd}' modifies global agent configuration; run manually if needed."

        is_query_sub = subcmd in QUERY_SUBCMDS
        is_dir_sub = subcmd in DIR_SUBCMDS
        if not is_query_sub and not is_dir_sub:
            continue

        explicit_targets: List[str] = []
        positional: List[str] = []
        i = sub_idx + 1
        while i < len(rest):
            tok = rest[i]
            if tok == "--":
                positional.extend(rest[i + 1:])
                break
            if tok in PATH_VALUE_FLAGS and i + 1 < len(rest):
                explicit_targets.append(rest[i + 1])
                i += 2
                continue
            matched_eq = False
            for pf in PATH_VALUE_FLAGS:
                if tok.startswith(pf + "="):
                    explicit_targets.append(tok.split("=", 1)[1])
                    matched_eq = True
                    break
            if matched_eq:
                i += 1
                continue
            if tok.startswith("-p") and len(tok) > 2 and not tok.startswith("--"):
                explicit_targets.append(tok[2:])
                i += 1
                continue
            if is_query_sub and tok in QUERY_VALUE_FLAGS and i + 1 < len(rest):
                i += 2
                continue
            if tok.startswith("-"):
                i += 1
                continue
            positional.append(tok)
            i += 1

        if is_query_sub:
            if not explicit_targets:
                hint = str(auth_roots[0]) if auth_roots else "<active_workspace>"
                return f"CodeGraph Scope Guard: 'codegraph {subcmd}' requires explicit '-p \"{hint}\"' to prevent cross-project fallback."
            for raw_t in explicit_targets:
                err = _validate_cli_target(raw_t, subcmd, env_vars, seg_cwd, auth_roots, home, fb_keys)
                if err:
                    return err
        elif is_dir_sub:
            # For `codegraph daemon start/stop <path>`, skip the action verb in positional[0]
            pos_paths = positional[1:] if (subcmd == "daemon" and positional and positional[0] in ("start", "stop", "restart", "status")) else positional
            to_check = list(explicit_targets) + list(pos_paths)
            if not to_check:
                if seg_cwd is None:
                    continue
                to_check = [str(seg_cwd)]
            for raw_t in to_check:
                err = _validate_cli_target(raw_t, subcmd, env_vars, seg_cwd, auth_roots, home, fb_keys)
                if err:
                    return err

    return ""


def _session_state_path(conv_id: object, home: Path) -> Optional[Path]:
    if not isinstance(conv_id, str):
        return None
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", conv_id.strip())[:64]
    if len(clean) < 4:
        return None
    return home / ".codegraph" / "sessions" / f"{clean}.json"


def _read_session_state(conv_id: object, home: Path) -> dict:
    sp = _session_state_path(conv_id, home)
    if sp is None or not sp.is_file():
        return {}
    try:
        data = json.loads(sp.read_text(encoding="utf-8", errors="ignore"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _mutate_session_state(conv_id: object, home: Path, mutator) -> None:
    sp = _session_state_path(conv_id, home)
    if sp is None:
        return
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
            return
        cur = {}
        if sp.is_file():
            try:
                loaded = json.loads(sp.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(loaded, dict):
                    cur = loaded
            except Exception:
                cur = {}
        mutator(cur)
        tfd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(tfd, json.dumps(cur, ensure_ascii=False).encode("utf-8"))
        finally:
            os.close(tfd)
        os.replace(tmp_path, sp)
    except Exception:
        pass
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


def _normalize_file_hint(raw_hint: str, project_root: Optional[str] = None) -> str:
    clean = raw_hint.strip().replace("\\", "/")
    if not clean:
        return ""
    if project_root and clean.startswith("/"):
        try:
            cp_hint = canonical_path(Path(clean))
            cp_root = canonical_path(Path(project_root))
            rel_hint = cp_hint.relative_to(cp_root).as_posix()
            clean = rel_hint
        except Exception:
            pass
    while clean.startswith("./"):
        clean = clean[2:]
    clean = clean.lstrip("/")
    if not clean:
        return ""
    if "/" in clean:
        parts = [seg for seg in clean.split("/") if seg and seg != "."]
        if len(parts) >= 2:
            # Keep trailing up to 3 path segments for unambiguous suffix matching across monorepos/crates
            return "/".join(parts[-3:]).lower()
    return Path(clean).name.lower()


def _record_cg_usage(conv_id: object, home: Path, file_hints: List[str], project_root: Optional[str] = None) -> None:
    def _apply(cur: dict) -> None:
        cur["last_cg_ts"] = round(time.time(), 2)
        cur["cg_calls"] = int(cur.get("cg_calls") or 0) + 1
        qf = cur.get("queried_files")
        qlist = [str(x).lower() for x in qf if isinstance(x, str)] if isinstance(qf, list) else []
        for h in file_hints:
            norm = _normalize_file_hint(h, project_root=project_root)
            if not norm:
                continue
            # Never store bare generic basenames (lib.rs/mod.rs/index.ts/__init__.py) globally across crates
            if "/" not in norm and norm in GENERIC_BASENAMES:
                continue
            if norm not in qlist:
                qlist.append(norm)
        if qlist:
            cur["queried_files"] = qlist[-64:]

    _mutate_session_state(conv_id, home, _apply)


def _extract_mcp_codegraph_args(tool_name: str, args: dict) -> dict:
    if tool_name == "call_mcp_tool":
        raw_args = args.get("Arguments")
        if isinstance(raw_args, str):
            try:
                parsed = json.loads(raw_args)
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return raw_args if isinstance(raw_args, dict) else {}
    return args if isinstance(args, dict) else {}


def _extract_mcp_file_hints(mcp_args: dict) -> List[str]:
    hints: List[str] = []
    fval = mcp_args.get("file")
    if isinstance(fval, str) and fval.strip():
        hints.append(fval.strip())
    qval = mcp_args.get("query")
    if isinstance(qval, str) and qval.strip():
        hints.extend(CODE_TOKEN_RE.findall(qval))
    return hints


def _extract_cli_file_hints(cmd: str) -> Tuple[bool, List[str]]:
    if "codegraph" not in cmd.lower():
        return False, []
    parsed = split_shell_commands(cmd)
    if not parsed:
        return False, []
    is_query = False
    hints: List[str] = []
    for toks in parsed:
        has_cg = any(Path(t).name.lower() in ("codegraph", "codegraph.js") for t in toks)
        if not has_cg:
            continue
        for i, tok in enumerate(toks):
            tl = tok.lower()
            if tl in QUERY_SUBCMDS:
                is_query = True
            if tl in ("-f", "--file") and i + 1 < len(toks):
                hints.append(toks[i + 1])
            elif tl.startswith("--file="):
                hints.append(tok.split("=", 1)[1])
    if is_query:
        hints.extend(CODE_TOKEN_RE.findall(cmd))
    return is_query, hints


def _find_indexed_root_for_file(file_path: Path, auth_roots: List[Path], fb_keys: Set[str]) -> Optional[Path]:
    if not auth_roots:
        return None
    cp = canonical_path(file_path)
    fpk = path_key(cp)
    for anc in [cp.parent, *cp.parent.parents]:
        ak = path_key(anc)
        if ak in fb_keys:
            break
        if is_nocodegraph_locked(anc):
            return None
        cg_dir = anc / ".codegraph"
        has_db = cg_dir.is_dir() and any(cg_dir.glob("*.db"))
        has_cfg = has_unified_codegraph_config(anc) and cg_dir.is_dir()
        if has_db or has_cfg:
            authorized = any(
                is_same_or_under_key(fpk, path_key(r)) or is_same_or_under_key(path_key(r), ak)
                for r in auth_roots
            )
            return anc if authorized else None
    return None


def _parse_pos_int(val: object) -> Optional[int]:
    if isinstance(val, bool) or val is None:
        return None
    try:
        n = int(str(val).strip())
        return n if n > 0 else None
    except Exception:
        return None


def check_read_file_guard(
    args: dict, conv_id: object, auth_roots: List[Path], cwd_path: Optional[Path], home: Path, fb_keys: Set[str]
) -> str:
    if not _session_state_path(conv_id, home):
        return ""
    if args.get("ByteOffset") is not None:
        return ""
    raw_path = args.get("Path") or args.get("path") or ""
    if not isinstance(raw_path, str) or not raw_path.strip():
        return ""

    tp = Path(raw_path.strip()).expanduser()
    if not tp.is_absolute():
        if cwd_path is None:
            return ""
        tp = cwd_path / tp
    if not tp.is_file():
        return ""

    cp = canonical_path(tp)
    if cp.suffix.lower() not in INDEXED_SOURCE_EXTS:
        return ""

    cg_root = _find_indexed_root_for_file(cp, auth_roots, fb_keys)
    if cg_root is None:
        return ""

    try:
        rel = cp.relative_to(cg_root)
    except ValueError:
        return ""
    if any(part.lower() in SKIP_READ_GUARD_PARTS for part in rel.parts[:-1]):
        return ""
    bname_low = cp.name.lower()
    if ".test." in bname_low or ".spec." in bname_low or bname_low.startswith("test_") or bname_low.endswith("_test.go") or bname_low.endswith("_test.py"):
        return ""

    start_line = _parse_pos_int(args.get("StartLine"))
    end_line = _parse_pos_int(args.get("EndLine"))
    if start_line is not None and end_line is not None and (end_line - start_line) <= 250:
        return ""
    if start_line is None and end_line is not None and end_line <= 250:
        return ""

    line_count = 0
    try:
        with open(cp, "rb") as f:
            for _ in f:
                line_count += 1
                if line_count > 200:
                    break
    except Exception:
        return ""
    if line_count <= 200:
        return ""

    state = _read_session_state(conv_id, home)
    qraw = state.get("queried_files")
    queried = {str(x).lower() for x in qraw if isinstance(x, str)} if isinstance(qraw, list) else set()
    rel_low = rel.as_posix().lower()
    abs_low = cp.as_posix().lower()
    if rel_low in queried:
        return ""
    if bname_low not in GENERIC_BASENAMES and bname_low in queried:
        return ""
    if any(
        "/" in q
        and (
            rel_low == q
            or rel_low.endswith("/" + q)
            or abs_low.endswith("/" + q)
        )
        for q in queried
    ):
        return ""

    fkey = path_key(cp)
    nraw = state.get("nudged_files")
    nudged = nraw if isinstance(nraw, dict) else {}
    now_s = time.time()
    prev_ts = nudged.get(fkey)
    if isinstance(prev_ts, (int, float)) and (now_s - float(prev_ts)) < 600.0:
        return ""

    def _record_nudge(cur: dict) -> None:
        nmap = cur.get("nudged_files")
        if not isinstance(nmap, dict):
            nmap = {}
        nmap[fkey] = round(now_s, 2)
        if len(nmap) > 64:
            items = sorted(
                ((k, float(v)) for k, v in nmap.items() if isinstance(v, (int, float))),
                key=lambda kv: kv[1],
                reverse=True,
            )[:64]
            nmap = dict(items)
        cur["nudged_files"] = nmap

    _mutate_session_state(conv_id, home, _record_nudge)
    hint_file = rel.as_posix() if bname_low in GENERIC_BASENAMES else cp.name
    return (
        f"[CodeGraph First] '{rel}' (>200 lines) is indexed in '{cg_root}'. "
        f"Query CodeGraph FIRST (~5ms) instead of dumping the full file: "
        f"call_mcp_tool(ServerName='code-intel_codegraph', ToolName='codegraph_node', "
        f"Arguments={{'projectPath': '{cg_root}', 'file': '{hint_file}', 'symbolsOnly': true}}) "
        f"or ToolName='codegraph_explore' with {{'projectPath': '{cg_root}', 'query': '<symbols>'}} "
        f"(CLI fallback: '$HOME/.local/bin/codegraph' node -p '{cg_root}' -f '{hint_file}' --symbols-only). "
        f"Then call read_file only on the exact <=250L StartLine..EndLine slice needed."
    )


def main() -> None:
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            emit("allow")
            return
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            emit("deny", "CodeGraph Scope Guard: Hook payload is not a JSON object.")
            return
    except Exception:
        emit("deny", "CodeGraph Scope Guard: Malformed hook JSON.")
        return

    try:
        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            emit("allow")
            return
        tool_name = str(tool_call.get("name") or "")
        args = tool_call.get("args")
        if not isinstance(args, dict):
            args = {}

        home = canonical_path(Path.home())
        fb_keys = forbidden_root_keys(home)
        auth_roots = collect_authorized_roots(payload, home, fb_keys)
        cwd_raw = payload.get("cwd")
        cwd_path = canonical_path(Path(cwd_raw)) if isinstance(cwd_raw, str) and cwd_raw.strip() else None
        conv_id = payload.get("conversationId")

        if tool_name == "call_mcp_tool":
            srv = str(args.get("ServerName") or "").lower()
            tname = str(args.get("ToolName") or "").lower()
            if "codegraph" not in srv and not tname.startswith("codegraph"):
                emit("allow")
                return
            mcp_res = check_mcp_call(tool_name, args, auth_roots, cwd_path, fb_keys)
            if mcp_res:
                emit("deny", mcp_res)
                return
            mcp_parsed = _extract_mcp_codegraph_args(tool_name, args)
            proj_hint = mcp_parsed.get("projectPath") if isinstance(mcp_parsed.get("projectPath"), str) else None
            _record_cg_usage(conv_id, home, _extract_mcp_file_hints(mcp_parsed), project_root=proj_hint)
            emit("allow")
            return
        elif tool_name.startswith("mcp_") and "codegraph" in tool_name.lower():
            mcp_res = check_mcp_call(tool_name, args, auth_roots, cwd_path, fb_keys)
            if mcp_res:
                emit("deny", mcp_res)
                return
            mcp_parsed = _extract_mcp_codegraph_args(tool_name, args)
            proj_hint = mcp_parsed.get("projectPath") if isinstance(mcp_parsed.get("projectPath"), str) else None
            _record_cg_usage(conv_id, home, _extract_mcp_file_hints(mcp_parsed), project_root=proj_hint)
            emit("allow")
            return
        elif tool_name == "run_command":
            cmd_str = args.get("CommandLine")
            if not isinstance(cmd_str, str) or "codegraph" not in cmd_str.lower():
                emit("allow")
                return
            cli_res = check_cli_command(cmd_str, auth_roots, cwd_path, home, fb_keys)
            if cli_res:
                emit("deny", cli_res)
                return
            is_q, cli_hints = _extract_cli_file_hints(cmd_str)
            if is_q:
                _record_cg_usage(conv_id, home, cli_hints)
            emit("allow")
            return
        elif tool_name == "define_subagent":
            cg_root = has_indexed_codegraph_root(auth_roots, fb_keys)
            if cg_root is None:
                emit("allow")
                return
            em = args.get("EnableMCPTools")
            enabled = (em is True) or (isinstance(em, str) and em.strip().lower() == "true")
            if not enabled:
                emit(
                    "deny",
                    f"CodeGraph Scope Guard: Active workspace '{cg_root}' has a CodeGraph index. "
                    "Pass EnableMCPTools: true on define_subagent (or use built-in 'code-scout' / "
                    "'independent-evaluator') so the subagent can query CodeGraph.",
                )
                return
            emit("allow")
            return
        elif tool_name == "invoke_subagent":
            sub_type = str(args.get("TypeName") or "").strip().lower()
            if sub_type != "research":
                emit("allow")
                return
            cg_root = has_indexed_codegraph_root(auth_roots, fb_keys)
            if cg_root is None:
                emit("allow")
                return
            emit(
                "deny",
                f"CodeGraph Scope Guard: Active workspace '{cg_root}' has a live CodeGraph index. "
                "Built-in 'research' lacks CodeGraph MCP/CLI access. Use "
                f"invoke_subagent(TypeName='code-scout', Model='flash', Prompt='CG_ROOT={cg_root} ...') "
                "for codebase reconnaissance (or search_web directly for web-only queries).",
            )
            return
        elif tool_name == "read_file":
            rf_res = check_read_file_guard(args, conv_id, auth_roots, cwd_path, home, fb_keys)
            emit("deny", rf_res) if rf_res else emit("allow")
            return
        else:
            emit("allow")
            return
    except Exception:
        emit("allow")


if __name__ == "__main__":
    main()
