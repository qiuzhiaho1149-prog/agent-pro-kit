#!/usr/bin/env python3
"""PreInvocation context-headroom guard (visible 80% / 88% /compact end-of-reply reminder + optional hard stop).

Resets cleanly across compaction checkpoints so stale pre-compact token counts
never false-alarm on Turn 1 after compaction. Strictly fail-open ({} exit 0);
AGY_CONTEXT_HARD_STOP_PCT defaults to 0 (disabled).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile


def emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def read_live_context_tokens(tx_path: str) -> int:
    sz = os.path.getsize(tx_path)
    chunk_bytes = 524288
    with open(tx_path, "rb") as f:
        offset = max(0, sz - chunk_bytes)
        if offset > 0:
            f.seek(offset)
            f.readline()  # discard partial first line
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    for raw in reversed(lines):
        s = raw.strip()
        if not s:
            continue
        is_cp = '"CHECKPOINT"' in s
        is_pr = '"PLANNER_RESPONSE"' in s
        if not (is_cp or is_pr):
            continue
        try:
            obj = json.loads(s)
        except Exception:
            continue
        typ = obj.get("type")
        if typ == "CHECKPOINT":
            return 0
        if typ == "PLANNER_RESPONSE":
            inp = int(obj.get("input_tokens") or 0)
            cch = int(obj.get("cache_read_tokens") or 0)
            return inp + cch
    return 0


def count_checkpoints(tx_path: str) -> int:
    cnt = 0
    with open(tx_path, "rb") as f:
        for line in f:
            if b'"CHECKPOINT"' not in line:
                continue
            try:
                if json.loads(line).get("type") == "CHECKPOINT":
                    cnt += 1
            except Exception:
                pass
    return cnt


def main() -> int:
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            emit({})
            return 0
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            emit({})
            return 0
    except Exception:
        emit({})
        return 0

    tx_path = payload.get("transcriptPath") or ""
    if not isinstance(tx_path, str) or not tx_path or not os.path.isfile(tx_path):
        emit({})
        return 0

    try:
        if os.path.getsize(tx_path) < 16384:
            emit({})
            return 0
        ceiling = int(os.environ.get("AGY_CONTEXT_CEILING_TOKENS", "512000"))
        headroom_pct = int(os.environ.get("AGY_CONTEXT_HEADROOM_PCT", "20"))
        urgent_pct = int(os.environ.get("AGY_CONTEXT_URGENT_PCT", "88"))
        hard_stop_pct = int(os.environ.get("AGY_CONTEXT_HARD_STOP_PCT", "0"))
        if ceiling <= 0 or not (0 < headroom_pct < 100):
            emit({})
            return 0

        warn_pct = 100 - headroom_pct
        warn_threshold = int(ceiling * warn_pct / 100)
        urgent_threshold = int(ceiling * urgent_pct / 100) if warn_pct < urgent_pct < 100 else 0
        hard_stop_threshold = int(ceiling * hard_stop_pct / 100) if 0 < hard_stop_pct < 100 else 0

        live_ctx = read_live_context_tokens(tx_path)
        stage = 0
        if hard_stop_threshold > 0 and live_ctx >= hard_stop_threshold:
            stage = 3
        elif urgent_threshold > 0 and live_ctx >= urgent_threshold:
            stage = 2
        elif live_ctx >= warn_threshold:
            stage = 1

        if stage == 0:
            emit({})
            return 0

        cp_count = count_checkpoints(tx_path)
        conv_id = str(payload.get("conversationId") or tx_path)
        key = hashlib.sha256(conv_id.encode("utf-8")).hexdigest()[:16]
        state_path = os.path.join(tempfile.gettempdir(), f"agy-ctx-headroom-{key}.json")

        warned_cp = -1
        warned_stage = 0
        if os.path.isfile(state_path):
            try:
                st = json.loads(open(state_path, "r", encoding="utf-8").read())
                if isinstance(st, dict) and isinstance(st.get("warned_cp"), int):
                    warned_cp = st["warned_cp"]
                    if warned_cp == cp_count and isinstance(st.get("warned_stage"), int):
                        warned_stage = st["warned_stage"]
            except Exception:
                warned_cp = -1
                warned_stage = 0

        if warned_cp != cp_count:
            warned_stage = 0

        if stage < 3 and stage <= warned_stage:
            emit({})
            return 0

        tmp_state = f"{state_path}.{os.getpid()}.tmp"
        with open(tmp_state, "w", encoding="utf-8") as f:
            json.dump({"warned_cp": cp_count, "warned_stage": stage}, f)
        os.replace(tmp_state, state_path)

        if stage == 3:
            msg = (
                f"[CONTEXT HARD CIRCUIT-BREAKER — >= {hard_stop_pct}% USED: "
                f"~{live_ctx:,} / {ceiling:,} tokens] Run /compact or open a fresh session "
                f"before continuing (forced auto-compaction triggers near ~{ceiling // 1000}K)."
            )
            emit({
                "injectSteps": [{"errorMessage": {"userMessage": msg}}],
                "terminationBehavior": "terminate",
            })
            return 0

        used_pct = urgent_pct if stage == 2 else warn_pct
        left_pct = 100 - used_pct
        live_pct = int(round((live_ctx / ceiling) * 100))
        live_k = live_ctx // 1000
        ceil_k = ceiling // 1000
        if stage == 2:
            msg = (
                f"[PRE-COMPACT FINAL FLUSH — >= {used_pct}% USED (<= {left_pct}% HEADROOM LEFT): "
                f"~{live_ctx:,} / {ceiling:,} tokens (~{live_pct}%)] "
                "Finish the current atomic step cleanly without dropping work, flush tracked disk state "
                "(STATE.md / task logs, if present), avoid dumping large outputs into main context, and "
                "APPEND this exact 1-line visible reminder at the very end of your reply to the user:\n"
                f"> 上下文已达 ~{live_pct}%（{live_k}K / {ceil_k}K），即将触顶，建议立刻发 `/compact 继续下一步` 原地压缩以防丢失细节。"
            )
        else:
            msg = (
                f"[PRE-COMPACT CHECKPOINT — >= {used_pct}% USED (<= {left_pct}% HEADROOM LEFT): "
                f"~{live_ctx:,} / {ceiling:,} tokens (~{live_pct}%)] "
                "Finish the current atomic step cleanly, silently flush verified progress, decisions, and next "
                "actions to STATE.md or local handoff notes (only if the workspace tracks them), route bulky "
                "reads to subagents, and APPEND this exact 1-line visible reminder at the very end of your reply to the user:\n"
                f"> 上下文已达 ~{live_pct}%（{live_k}K / {ceil_k}K），建议下一句直接发 `/compact 继续下一步` 原地压缩。"
            )
        emit({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]})
        return 0
    except Exception:
        emit({})
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
