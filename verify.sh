#!/usr/bin/env bash
set -euo pipefail

pick_python() {
  local cand
  for cand in \
    "$HOME/.local/bin/python3" \
    "/opt/homebrew/bin/python3" \
    "/usr/local/bin/python3" \
    "/Library/Developer/CommandLineTools/usr/bin/python3" \
    "/usr/bin/python3" \
    "$(command -v python3 2>/dev/null || true)"; do
    if [[ -n "$cand" && -x "$cand" ]] && "$cand" --version >/dev/null 2>&1; then
      printf '%s\n' "$cand"
      return 0
    fi
  done
  return 1
}

PY_BIN="$(pick_python || true)"
if [[ -z "$PY_BIN" ]]; then
  echo "FAIL: python3 not found" >&2
  exit 1
fi

"$PY_BIN" - "$HOME" <<'PY'
import json, os, re, stat, subprocess, sys
from pathlib import Path

home = Path(sys.argv[1])
gcfg = home / ".gemini" / "config"

cold_skills = [
    "typescript-best-practices", "principle-type-system-discipline",
    "principle-fix-root-causes", "principle-attack-the-premise",
    "principle-laziness-protocol", "principle-model-the-domain",
    "principle-boundary-discipline", "principle-subtract-before-you-add",
    "principle-prove-it-works",
    "tdd", "principle-test-behavior-not-implementation", "blast-radius",
    "no-comments", "principle-make-operations-idempotent",
    "principle-separate-before-serializing-shared-state", "statechart",
    "benchmark-checklist", "principle-explain-the-number",
    "how", "why", "teach", "architect",
    "technical-writing", "unslop", "principle-experience-first",
    "principle-redesign-from-first-principles",
]

# 0. Shared read-only core checks (always required)
official_skills = gcfg / "pstack-official" / "skills"
assert official_skills.is_dir(), "Missing pstack-official/skills"
for sk in cold_skills:
    assert (official_skills / sk / "SKILL.md").is_file(), f"Missing official skill {sk}"

assert not (gcfg / "skills" / "product-prd").exists(), "Deprecated top-level skills/product-prd still exists"
prd_dir = gcfg / "plugins" / "pstack" / "playbooks" / "product-prd"
assert (prd_dir / "PLAYBOOK.md").is_file(), "Missing plugins/pstack/playbooks/product-prd/PLAYBOOK.md"
for ref in ("brownfield-audit.md", "hardware-cloud.md", "agent-memory.md", "review-and-retro.md"):
    assert (prd_dir / "references" / ref).is_file(), f"Missing product-prd reference: {ref}"

ui_dir = gcfg / "skills" / "ui-director"
assert (ui_dir / "SKILL.md").is_file(), "Missing skills/ui-director/SKILL.md"
for uref in ("genre-profiles.md", "audit.md"):
    assert (ui_dir / "references" / uref).is_file(), f"Missing ui-director reference: {uref}"
assert (ui_dir / "scripts" / "ui-probe.js").is_file(), "Missing ui-director/scripts/ui-probe.js"
print(f"PASS shared core ({len(cold_skills)} cold craft skills + nested product-prd + ui-director)")

any_target = False

# 1. Antigravity checks (when installed)
if (gcfg / "GEMINI.md").is_file():
    any_target = True
    g_txt = (gcfg / "GEMINI.md").read_text(encoding="utf-8")
    g_bytes = len(g_txt.encode("utf-8"))
    g_lines = len(g_txt.splitlines())
    g_cjk = len(re.findall(r"[\u4e00-\u9fff]", g_txt))
    assert g_bytes <= 4600 and g_lines < 36 and g_cjk == 0, f"GEMINI.md invariant failed: {g_bytes}B {g_lines}L"
    print(f"PASS Antigravity GEMINI.md ({g_lines}L, {g_bytes}B, 0 CJK)")

    r_txt = (gcfg / "plugins" / "pstack" / "rules" / "pstack-router.md").read_text(encoding="utf-8")
    assert "trigger: always_on" in r_txt
    assert "claude" not in r_txt.lower()
    assert all(ord(c) <= 127 for c in r_txt)
    print("PASS Antigravity pstack-router.md (pure ASCII)")

    wlink = gcfg / "plugins" / "pstack" / "skills" / "poteto-mode" / "worker.md"
    assert wlink.is_symlink() and wlink.resolve().is_file(), f"Broken worker.md symlink: {wlink}"
    print("PASS Antigravity worker.md symlink")

    mcp_ci = json.loads((gcfg / "plugins" / "code-intel" / "mcp_config.json").read_text(encoding="utf-8"))
    cmd = mcp_ci["mcpServers"]["codegraph"]["command"]
    assert "__CODEGRAPH_BIN__" not in cmd, "Unrendered __CODEGRAPH_BIN__ placeholder"
    print(f"PASS code-intel mcp_config.json (command={cmd})")

    cfg_path = gcfg / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    for pname in ("core-harness", "pstack", "code-intel"):
        assert cfg["plugins"][pname]["enabled"] is True, f"Plugin {pname} not enabled"
    print(f"PASS config.json (mode={oct(stat.S_IMODE(cfg_path.stat().st_mode))})")

    plist = home / "Library" / "LaunchAgents" / "com.antigravity.hygiene.plist"
    if plist.is_file():
        ptxt = plist.read_text(encoding="utf-8")
        assert "__HOME__" not in ptxt and "__PYTHON3_BIN__" not in ptxt, "Unrendered plist placeholder"
        subprocess.run(["plutil", "-lint", str(plist)], check=True, stdout=subprocess.DEVNULL)
        print("PASS LaunchAgent plist lint")

# 2. Codex checks (when installed)
agents = home / ".codex" / "AGENTS.md"
if agents.is_file():
    any_target = True
    a_txt = agents.read_text(encoding="utf-8")
    assert all(ord(c) <= 127 for c in a_txt), "Non-ASCII found in ~/.codex/AGENTS.md"
    assert "claude" not in a_txt.lower(), "Forbidden legacy string in ~/.codex/AGENTS.md"
    codex_skills = home / ".codex" / "skills"
    pstack_links = [
        p for p in codex_skills.iterdir()
        if p.is_symlink() and "pstack-official/skills" in os.readlink(p)
    ]
    assert len(pstack_links) >= 59, f"Expected >=59 codex skill links, got {len(pstack_links)}"
    for lk in pstack_links:
        assert (lk / "SKILL.md").is_file(), f"Broken codex skill symlink: {lk}"
    assert not (codex_skills / "product-prd").exists(), "Deprecated ~/.codex/skills/product-prd link still exists"
    for extra in ("ui-director", "optical-sdf-ui", "protagonist-story-site"):
        assert (codex_skills / extra / "SKILL.md").is_file(), f"Missing codex skill: {extra}"
    print(f"PASS Codex alignment (AGENTS.md pure ASCII, {len(pstack_links)} pstack + 3 UI links)")

# 3. Claude Code checks (when installed)
claude_md = home / ".claude" / "CLAUDE.md"
if claude_md.is_file():
    any_target = True
    c_txt = claude_md.read_text(encoding="utf-8")
    assert len(c_txt.encode("utf-8")) <= 4600 and len(c_txt.splitlines()) < 36
    assert all(ord(ch) <= 127 for ch in c_txt), "Non-ASCII found in ~/.claude/CLAUDE.md"

    cr_txt = (home / ".claude" / "rules" / "pstack-router.md").read_text(encoding="utf-8")
    assert all(ord(ch) <= 127 for ch in cr_txt), "Non-ASCII found in ~/.claude/rules/pstack-router.md"
    assert "claude-code.md" in cr_txt and "product-prd/PLAYBOOK.md" in cr_txt

    cm_txt = (home / ".claude" / "rules" / "pstack-models.md").read_text(encoding="utf-8")
    assert not cm_txt.lstrip().startswith("---"), "pstack-models.md must NOT contain YAML frontmatter"
    assert "claude-opus-" not in cm_txt, "Cursor slug found in Claude pstack-models.md"

    for ag in ("independent-evaluator.md", "comment-sicko.md"):
        assert (home / ".claude" / "agents" / ag).is_file(), f"Missing Claude agent: {ag}"

    claude_skills = home / ".claude" / "skills"
    pstack_links = [
        p for p in claude_skills.iterdir()
        if p.is_symlink() and "pstack-official/skills" in os.readlink(p)
    ]
    assert len(pstack_links) >= 59, f"Expected >=59 claude skill links, got {len(pstack_links)}"
    for lk in pstack_links:
        assert (lk / "SKILL.md").is_file(), f"Broken claude skill symlink: {lk}"
    for extra in ("ui-director", "optical-sdf-ui", "protagonist-story-site"):
        assert (claude_skills / extra / "SKILL.md").is_file(), f"Missing claude skill: {extra}"
    assert not (claude_skills / "product-prd").exists(), "Deprecated ~/.claude/skills/product-prd still exists"
    print(f"PASS Claude Code alignment (CLAUDE.md + rules + 2 agents + {len(pstack_links)} pstack + 3 UI skills)")

assert any_target, "No installed target (Antigravity, Codex, or Claude Code) found under HOME"
PY

if [[ -f "$HOME/.gemini/config/GEMINI.md" ]]; then
  "$HOME/.local/bin/antigravity-hook-check"
fi
echo "ALL_VERIFICATIONS_PASSED"
