/**
 * Code Intelligence Live Monitor Sidecar Backend.
 *
 * Security & Runtime Invariants:
 * - All data/action API routes (`/api/status`, `/api/sync`) use `POST`, enforcing
 *   `SidecarApp`'s `X-Sidecar-Token` authentication and rejecting cross-origin preflights.
 * - Never enumerates `~/Desktop` or `~/Documents` top-level roots (discovers all past,
 *   present, and future projects from Antigravity's `conversation_summaries.db`,
 *   host-bound workspace URIs, and `telemetry_registry.json`).
 * - Displays EVERY user project with explicit archetype/index status (Code Indexed,
 *   Code Pending, Strategy/Doc Skipped, or Multi-Repo Hub + isolated sub-worktrees).
 */
import { execFile, spawn } from 'node:child_process';
import { closeSync, existsSync, openSync, readFileSync, readSync, readdirSync, realpathSync, statSync } from 'node:fs';
import { homedir } from 'node:os';
import { basename, dirname, extname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SidecarApp, Response } from 'sidecar_sdk';

const __dirname = dirname(fileURLToPath(import.meta.url));
const HOME = homedir();
const IS_DARWIN = process.platform === 'darwin';
const CG_HOME = join(HOME, '.codegraph');
const REGISTRY_PATH = join(CG_HOME, 'telemetry_registry.json');
const ACTIVITY_PATH = join(CG_HOME, 'activity.jsonl');
const CG_BIN = join(HOME, '.local', 'bin', 'codegraph');
const PYTHON_BIN = existsSync('/usr/bin/python3') ? '/usr/bin/python3' : 'python3';

const ID_RE = /^[0-9a-f-]{8,}$/i;
const OBSERVER_WORKER_RE = /^(?:narrator|monitor)(?:-\d+)?$/i;
const CG_CLI_QUERY_RE = /(?:^|[\s/&|;()"'])codegraph(?:\.js)?\s+(?:explore|callers|callees|impact|implementations|cycles|node|query|search|files|affected|context|status)\b/i;
const TAIL_BYTES = 512 * 1024;
const TURN_STALL_MS = 90 * 1000;
const DISK_STALL_MS = 55 * 1000;

const MANIFEST_NAMES = new Set([
  'package.json', 'pyproject.toml', 'Cargo.toml', 'go.mod',
  'requirements.txt', 'setup.py', 'tsconfig.json', 'jsconfig.json',
  'CMakeLists.txt', 'pom.xml', 'build.gradle', 'build.gradle.kts',
  'Gemfile', 'composer.json', 'pubspec.yaml', 'flake.nix',
]);

const CODE_EXTS = new Set([
  '.ts', '.tsx', '.mts', '.cts', '.ets',
  '.js', '.mjs', '.cjs', '.xsjs', '.xsjslib', '.jsx',
  '.py', '.pyw', '.go', '.rs', '.java',
  '.c', '.h', '.cpp', '.cc', '.cxx', '.hpp', '.hxx', '.metal', '.cu', '.cuh',
  '.cs', '.cshtml', '.razor',
  '.php', '.rb', '.rake', '.swift', '.kt', '.kts', '.dart',
  '.svelte', '.vue', '.astro', '.r',
  '.pas', '.dpr', '.scala', '.sc', '.lua', '.luau',
  '.m', '.mm', '.sol', '.cfc', '.cfm', '.cfs',
  '.nix', '.cbl', '.cob', '.cobol', '.vb', '.erl', '.hrl', '.escript',
  '.tf', '.tfvars', '.tofu',
]);

const NON_PROD_SCAN_DIRS = new Set([
  '.git', '.agents', '.agent', '_agents', '_agent', '.codegraph',
  'node_modules', '.venv', 'venv', '__pycache__', 'dist', 'build',
  'target', '.next', '.turbo', 'vendor', 'data', 'sources',
  'experiments', 'logs', 'artifacts', 'audits', 'notes',
  'prototypes', 'docs', 'strategy', 'architecture', 'reports', 'scratch', 'tmp', '_tmp',
  'repos', 'worktrees', '.worktrees', '.cache', 'coverage', 'out', '.gradle',
]);

const STATIC = {
  '/styles.css': ['styles.css', 'text/css; charset=utf-8'],
  '/app.js': ['app.js', 'application/javascript; charset=utf-8'],
};

// ---------------------------------------------------------------------------
// Helpers & Path Normalization
// ---------------------------------------------------------------------------

function normPath(p) {
  const s = String(p || '').replace(/\/+$/, '') || '/';
  return IS_DARWIN ? s.toLowerCase() : s;
}

function sameOrUnder(child, parent) {
  const c = normPath(child);
  const p = normPath(parent);
  if (p === '/') return true;
  return c === p || c.startsWith(`${p}/`);
}

function statOf(p) {
  try {
    const s = statSync(p);
    return { size: s.size, mtime: s.mtimeMs, isDir: s.isDirectory(), isFile: s.isFile() };
  } catch {
    return { size: -1, mtime: 0, isDir: false, isFile: false };
  }
}

function safeRealpath(p) {
  try {
    return realpathSync(p);
  } catch {
    return '';
  }
}

function isPidAlive(pid) {
  const n = Number(pid);
  if (!Number.isInteger(n) || n <= 0) return false;
  try {
    process.kill(n, 0);
    return true;
  } catch (err) {
    return err?.code === 'EPERM';
  }
}

function readPidFile(p) {
  try {
    const n = parseInt(readFileSync(p, 'utf-8').trim(), 10);
    return Number.isInteger(n) && n > 0 ? n : 0;
  } catch {
    return 0;
  }
}

function readJsonPidFile(p) {
  try {
    const d = JSON.parse(readFileSync(p, 'utf-8'));
    if (d && typeof d === 'object' && Number.isInteger(d.pid) && d.pid > 0) {
      return { pid: d.pid, mode: String(d.mode || ''), startedAt: Number(d.startedAt || 0) };
    }
  } catch {}
  return null;
}

function findAppDataDir() {
  const dataDir = process.env.ANTIGRAVITY_EXECUTABLE_DATA_DIR;
  if (dataDir) {
    for (let d = dataDir; d !== dirname(d); d = dirname(d)) {
      if (basename(d) === 'sidecar_data') {
        const appData = dirname(d);
        return existsSync(join(appData, 'brain')) ? appData : null;
      }
    }
    return null;
  }
  const fallback = join(HOME, '.gemini', 'antigravity');
  return existsSync(join(fallback, 'brain')) ? fallback : null;
}

let cachedCgNode = '';
function getCodeGraphNode() {
  if (cachedCgNode && existsSync(cachedCgNode)) return cachedCgNode;
  try {
    const realBin = realpathSync(CG_BIN);
    const candidate = join(dirname(dirname(realBin)), 'node');
    if (existsSync(candidate)) {
      cachedCgNode = candidate;
      return candidate;
    }
  } catch {}
  try {
    const vers = readdirSync(join(CG_HOME, 'versions')).sort().reverse();
    for (const v of vers) {
      const candidate = join(CG_HOME, 'versions', v, 'node');
      if (existsSync(candidate)) {
        cachedCgNode = candidate;
        return candidate;
      }
    }
  } catch {}
  if (existsSync(process.execPath)) {
    cachedCgNode = process.execPath;
    return cachedCgNode;
  }
  cachedCgNode = '';
  return '';
}

function parseWorkspaceUris(uris) {
  if (!Array.isArray(uris)) return [];
  const out = [];
  const seen = new Set();
  for (const u of uris.slice(0, 80)) {
    if (typeof u !== 'string' || !u) continue;
    try {
      const p = u.startsWith('file://') ? fileURLToPath(u) : (u.startsWith('/') ? u : '');
      const real = p ? safeRealpath(p) : '';
      const key = real ? normPath(real) : '';
      if (real && !seen.has(key)) {
        seen.add(key);
        out.push(real);
      }
    } catch {}
  }
  return out;
}

// ---------------------------------------------------------------------------
// Global Antigravity Sidebar Projects Discovery (`conversation_summaries.db`)
// ---------------------------------------------------------------------------

const agyProjectsCache = { mtimeKey: '', at: 0, loaded: false, inflight: false, paths: [] };

const SUMMARIES_PROBE_SCRIPT = `
const { DatabaseSync } = require("node:sqlite");
const db = new DatabaseSync(process.argv[1], { readOnly: true, timeout: 1200 });
try {
  const rows = db.prepare(
    "SELECT workspace_uris, MAX(last_modified_time) AS lm FROM conversation_summaries WHERE workspace_uris != '' GROUP BY workspace_uris ORDER BY lm DESC LIMIT 80"
  ).all();
  const seen = new Set();
  const uris = [];
  for (const r of rows) {
    try {
      const arr = JSON.parse(r.workspace_uris);
      if (Array.isArray(arr)) {
        for (const u of arr) {
          if (typeof u === "string" && u && !seen.has(u)) {
            seen.add(u);
            uris.push(u);
          }
        }
      }
    } catch {}
  }
  console.log(JSON.stringify(uris.slice(0, 60)));
} finally {
  db.close();
}
`;

function refreshAntigravityProjectsAsync(appData) {
  if (!appData || agyProjectsCache.inflight) return;
  const now = Date.now();
  if (agyProjectsCache.loaded && now - agyProjectsCache.at < 5000) return;

  const dbPath = join(appData, 'conversation_summaries.db');
  const dbSt = statOf(dbPath);
  if (!dbSt.isFile) {
    agyProjectsCache.loaded = true;
    agyProjectsCache.at = now;
    return;
  }
  const walSt = statOf(`${dbPath}-wal`);
  const mtimeKey = `${dbSt.mtime}:${dbSt.size}:${walSt.mtime}:${walSt.size}`;
  if (agyProjectsCache.loaded && mtimeKey === agyProjectsCache.mtimeKey) {
    agyProjectsCache.at = now;
    return;
  }

  const nodeBin = getCodeGraphNode();
  if (!nodeBin) {
    agyProjectsCache.loaded = true;
    agyProjectsCache.at = now;
    return;
  }

  agyProjectsCache.inflight = true;
  agyProjectsCache.at = now;
  execFile(
    nodeBin,
    ['--disable-warning=ExperimentalWarning', '-e', SUMMARIES_PROBE_SCRIPT, dbPath],
    { timeout: 3000 },
    (err, stdout) => {
      agyProjectsCache.inflight = false;
      agyProjectsCache.loaded = true;
      agyProjectsCache.at = Date.now();
      if (!err && stdout) {
        try {
          const rawUris = JSON.parse(stdout.trim());
          agyProjectsCache.paths = parseWorkspaceUris(rawUris);
          agyProjectsCache.mtimeKey = mtimeKey;
        } catch {}
      }
    }
  );
}

function isNoCodeGraphLocked(ws) {
  return existsSync(join(ws, '.nocodegraph')) && !existsSync(join(ws, '.codegraph-allow'));
}

const unifiedCfgCache = new Map();
function hasUnifiedCodeGraphConfig(ws) {
  if (isNoCodeGraphLocked(ws)) return false;
  const cfgPath = join(ws, 'codegraph.json');
  const st = statOf(cfgPath);
  if (!st.isFile) return false;
  const cached = unifiedCfgCache.get(cfgPath);
  if (cached && cached.mtime === st.mtime && cached.size === st.size) {
    return cached.ok;
  }
  let ok = false;
  try {
    const d = JSON.parse(readFileSync(cfgPath, 'utf-8'));
    if (d && typeof d === 'object') {
      for (const k of ['include', 'includeIgnored']) {
        if (Array.isArray(d[k]) && d[k].some((x) => typeof x === 'string' && x.trim())) {
          ok = true;
          break;
        }
      }
    }
  } catch {}
  if (unifiedCfgCache.size > 120) unifiedCfgCache.clear();
  unifiedCfgCache.set(cfgPath, { mtime: st.mtime, size: st.size, ok });
  return ok;
}

const repoEligibilityCache = new Map();
function isEligibleCodeProject(ws) {
  if (isNoCodeGraphLocked(ws)) return false;
  if (hasUnifiedCodeGraphConfig(ws)) return true;
  if (existsSync(join(ws, '.codegraph-allow'))) return true;
  const st = statOf(ws);
  const now = Date.now();
  const cached = repoEligibilityCache.get(ws);
  if (cached && cached.mtime === st.mtime && now - cached.at < 180000) {
    return cached.ok;
  }

  let ok = false;
  let scanned = 0;
  const walk = (dir, depth) => {
    if (ok || depth >= 4 || scanned >= 2000) return;
    if (depth > 0 && existsSync(join(dir, '.git'))) return;
    let entries;
    try { entries = readdirSync(dir, { withFileTypes: true }); } catch { return; }
    for (const ent of entries) {
      scanned++;
      if (scanned > 2000) return;
      if (ent.isFile()) {
        if (MANIFEST_NAMES.has(ent.name) || CODE_EXTS.has(extname(ent.name).toLowerCase())) {
          ok = true;
          return;
        }
      } else if (ent.isDirectory() && !NON_PROD_SCAN_DIRS.has(ent.name) && !ent.name.startsWith('.codegraph')) {
        walk(join(dir, ent.name), depth + 1);
        if (ok) return;
      }
    }
  };
  walk(ws, 0);
  if (repoEligibilityCache.size > 120) repoEligibilityCache.clear();
  repoEligibilityCache.set(ws, { mtime: st.mtime, at: now, ok });
  return ok;
}

function readTailText(filePath, size) {
  if (size <= 0) return { text: '', truncatedHead: false, tailStart: 0 };
  if (size <= TAIL_BYTES) {
    try {
      return { text: readFileSync(filePath, 'utf-8'), truncatedHead: false, tailStart: 0 };
    } catch {
      return { text: '', truncatedHead: false, tailStart: 0 };
    }
  }
  let fd = -1;
  try {
    fd = openSync(filePath, 'r');
    const offset = Math.max(0, size - TAIL_BYTES);
    const buf = Buffer.allocUnsafe(size - offset);
    const bytesRead = readSync(fd, buf, 0, buf.length, offset);
    const slice = buf.subarray(0, bytesRead);
    const nlByte = slice.indexOf(0x0a);
    let tailSlice = slice;
    let tailStart = offset;
    if (nlByte >= 0) {
      tailSlice = slice.subarray(nlByte + 1);
      tailStart = offset + nlByte + 1;
    }
    return { text: tailSlice.toString('utf-8'), truncatedHead: true, tailStart };
  } catch {
    return { text: '', truncatedHead: false, tailStart: 0 };
  } finally {
    if (fd >= 0) {
      try { closeSync(fd); } catch {}
    }
  }
}

const cgPrefixCache = new Map();
const PREFIX_CHUNK_BYTES = 256 * 1024;
const PLANNER_MARKER_BUF = Buffer.from('PLANNER_RESPONSE', 'utf8');

function countPrefixCgCalls(filePath, prefixEnd) {
  if (prefixEnd <= 0) return 0;
  let cached = cgPrefixCache.get(filePath);
  if (cached && cached.offset === prefixEnd) return cached.count;
  if (!cached || prefixEnd < cached.offset) {
    cached = { offset: 0, count: 0, leftover: Buffer.alloc(0) };
  }
  let pos = cached.offset;
  let count = cached.count;
  let leftover = cached.leftover;
  let fd = -1;
  try {
    fd = openSync(filePath, 'r');
    const chunkBuf = Buffer.allocUnsafe(PREFIX_CHUNK_BYTES);
    while (pos < prefixEnd) {
      const toRead = Math.min(PREFIX_CHUNK_BYTES, prefixEnd - pos);
      const bytesRead = readSync(fd, chunkBuf, 0, toRead, pos);
      if (bytesRead <= 0) break;
      const chunk = chunkBuf.subarray(0, bytesRead);
      const work = leftover.length ? Buffer.concat([leftover, chunk]) : chunk;
      let lineStart = 0;
      while (lineStart < work.length) {
        const nl = work.indexOf(0x0a, lineStart);
        if (nl < 0) break;
        const lineBuf = work.subarray(lineStart, nl);
        if (lineBuf.includes(PLANNER_MARKER_BUF)) {
          const lineStr = lineBuf.toString('utf-8');
          if (lineStr.toLowerCase().includes('codegraph')) {
            try {
              const step = JSON.parse(lineStr);
              if (step?.type === 'PLANNER_RESPONSE' && Array.isArray(step.tool_calls)) {
                for (const tc of step.tool_calls) {
                  if (isCodeGraphToolCall(tc)) count++;
                }
              }
            } catch {}
          }
        }
        lineStart = nl + 1;
      }
      leftover = lineStart < work.length ? Buffer.from(work.subarray(lineStart)) : Buffer.alloc(0);
      pos += bytesRead;
    }
  } catch {
    return count;
  } finally {
    if (fd >= 0) {
      try { closeSync(fd); } catch {}
    }
  }
  if (!cgPrefixCache.has(filePath) && cgPrefixCache.size >= 240) {
    const oldestKey = cgPrefixCache.keys().next().value;
    if (oldestKey !== undefined) cgPrefixCache.delete(oldestKey);
  }
  cgPrefixCache.set(filePath, { offset: pos, count, leftover });
  return count;
}

// ---------------------------------------------------------------------------
// Active Conversation, Swarm Workers & Subagents Live Execution Parser
// ---------------------------------------------------------------------------

function unquote(v) {
  if (typeof v !== 'string') return v == null ? '' : String(v);
  const s = v.trim();
  if (s.length >= 2 && s.startsWith('"') && s.endsWith('"')) {
    try { return String(JSON.parse(s)); } catch { return s.slice(1, -1); }
  }
  return s;
}

function oneLine(s, maxLen = 110) {
  const out = String(s || '')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
  return out.length > maxLen ? `${out.slice(0, maxLen - 1).trimEnd()}…` : out;
}

function parseMcpInnerArgs(rawArgs) {
  if (rawArgs && typeof rawArgs === 'object') return rawArgs;
  if (typeof rawArgs === 'string') {
    try {
      const p = JSON.parse(rawArgs);
      if (p && typeof p === 'object') return p;
    } catch {}
  }
  return {};
}

function isCodeGraphToolCall(tc) {
  const name = tc?.name || '';
  const nameLow = name.toLowerCase();
  const args = tc?.args && typeof tc.args === 'object' ? tc.args : {};
  if (nameLow.startsWith('mcp_') && nameLow.includes('codegraph')) return true;
  if (name === 'call_mcp_tool') {
    const toolName = unquote(args.ToolName).toLowerCase();
    const srvName = unquote(args.ServerName).toLowerCase();
    return toolName.startsWith('codegraph') || srvName.includes('codegraph');
  }
  if (name === 'run_command') {
    const cmd = unquote(args.CommandLine);
    return CG_CLI_QUERY_RE.test(cmd);
  }
  return false;
}

function describeToolCall(tc) {
  const name = tc?.name || '';
  if (!name) return '';
  const args = tc.args && typeof tc.args === 'object' ? tc.args : {};
  if (name === 'invoke_subagent') {
    const typeName = unquote(args.TypeName) || 'subagent';
    const role = unquote(args.Role);
    return oneLine(`派发子代理 ${typeName}${role ? ` (${role})` : ''}`);
  }
  if (name === 'swarm') {
    const act = unquote(args.action) || 'status';
    const target = unquote(args.name);
    return oneLine(`Swarm ${act}${target ? ` @${target}` : ''}`);
  }
  if (name === 'swarm_wait') {
    return '看板待命 (swarm_wait)';
  }
  if (name === 'post_message') {
    return oneLine(`看板发帖: ${unquote(args.text) || '…'}`, 80);
  }
  if (isCodeGraphToolCall(tc)) {
    if (name === 'call_mcp_tool' || name.toLowerCase().startsWith('mcp_')) {
      const inner = name === 'call_mcp_tool' ? parseMcpInnerArgs(args.Arguments) : args;
      const q = unquote(inner.query || inner.symbol || inner.name || '');
      return oneLine(`CodeGraph MCP${q ? `: ${q}` : ''}`);
    }
    const summary = unquote(args.toolSummary);
    return oneLine(`CodeGraph CLI${summary ? `: ${summary}` : ''}`);
  }
  const summary = unquote(args.toolSummary) || unquote(args.toolAction);
  if (summary) return oneLine(`${name}: ${summary}`);
  const p = unquote(args.Path || args.AbsolutePath || args.TargetFile);
  if (p) {
    const verb = { read_file: '读取', write_file: '写入', edit_file: '修改' }[name] || name;
    const range = args.StartLine ? `#L${unquote(args.StartLine)}${args.EndLine ? `-${unquote(args.EndLine)}` : ''}` : '';
    return `${verb} ${basename(p)}${range}`;
  }
  if (name === 'call_mcp_tool' && args.ToolName) {
    return oneLine(`MCP: ${unquote(args.ToolName)}`);
  }
  return name;
}

function thinkingHeading(thinking) {
  if (typeof thinking !== 'string' || !thinking.trim()) return '';
  const hs = [...thinking.matchAll(/(?:^|\n)\s*\*\*([^*\n]{3,90})\*\*\s*(?=\n|$)/g)];
  return hs.length ? oneLine(hs[hs.length - 1][1]) : '';
}

function turnEnded(lines, hasAnyTurnStep) {
  if (!hasAnyTurnStep) return true;
  const results = [];
  for (let i = lines.length - 1; i >= 0; i--) {
    let step;
    try { step = JSON.parse(lines[i]); } catch { return false; }
    if (!step || typeof step !== 'object') return false;
    if (step.type === 'GENERIC') {
      results.unshift(step);
      continue;
    }
    if (step.type !== 'PLANNER_RESPONSE') return false;
    const calls = Array.isArray(step.tool_calls) ? step.tool_calls : [];
    if (calls.length === 0) return results.length === 0;
    const wait = calls.findIndex((c) => c?.name === 'swarm_wait');
    return wait >= 0 && results.length >= calls.length && results[wait]?.status === 'DONE';
  }
  return false;
}

function collectToolPaths(args, outSet) {
  if (!args || typeof args !== 'object') return;
  for (const k of ['Path', 'AbsolutePath', 'TargetFile', 'SearchPath', 'SearchDirectory', 'DirectoryPath', 'projectPath', 'Cwd']) {
    const fp = unquote(args[k] || '');
    if (fp.startsWith('/') && !fp.includes('/.gemini/')) outSet.add(fp);
  }
  if (args.Arguments != null) {
    const inner = parseMcpInnerArgs(args.Arguments);
    if (Object.keys(inner).length > 0) collectToolPaths(inner, outSet);
  }
}

function readSwarmMembersManifest(appData, convId) {
  const mPath = join(appData, 'brain', convId, '.system_generated', 'swarm', 'members.json');
  try {
    if (!existsSync(mPath)) return { title: '', workers: [], killedWorkerIds: [] };
    const raw = JSON.parse(readFileSync(mPath, 'utf-8'));
    const membersObj = raw && typeof raw.members === 'object' ? raw.members : {};
    const workers = [];
    const killedWorkerIds = [];
    for (const [name, info] of Object.entries(membersObj)) {
      if (!info || typeof info !== 'object') continue;
      const cid = String(info.conversation_id || '');
      if (!cid || !ID_RE.test(cid) || cid === convId || name === 'coordinator') continue;
      const roleStr = String(info.role || 'worker');
      const isObserver = OBSERVER_WORKER_RE.test(name) || (roleStr !== 'worker' && roleStr !== 'coordinator');
      if (info.killed || info.desired_state === 'KILLED' || info.phase === 'KILLED') {
        if (!isObserver) killedWorkerIds.push(cid);
        continue;
      }
      workers.push({
        name,
        convId: cid,
        isSwarm: true,
        isObserver,
        wakeMode: String(info.wake_mode || ''),
        model: String(info.applied_model || info.model || ''),
        workspaceMode: String(info.workspace_mode || 'inherit'),
      });
    }
    return { title: String(raw?.title || ''), workers, killedWorkerIds };
  } catch {
    return { title: '', workers: [], killedWorkerIds: [] };
  }
}

const subManifestCache = new Map();
function readSubagentManifests(appData, convId) {
  const dir = join(appData, 'brain', convId, '.system_generated', 'subagents');
  const dirSt = statOf(dir);
  if (!dirSt.isDir) return { descriptors: [], workspacePaths: [] };
  const now = Date.now();
  const cached = subManifestCache.get(dir);
  if (cached && cached.dirMtime === dirSt.mtime && now - cached.at < 3000) {
    return cached.value;
  }
  const descriptors = [];
  const workspacePaths = [];
  try {
    const files = readdirSync(dir)
      .filter((f) => f.endsWith('.json'))
      .map((fn) => {
        const fp = join(dir, fn);
        return { fn, fp, mtime: statOf(fp).mtime };
      })
      .sort((a, b) => b.mtime - a.mtime)
      .slice(0, 40);

    for (const item of files) {
      try {
        const d = JSON.parse(readFileSync(item.fp, 'utf-8'));
        const cid = String(d?.conversationId || '');
        if (!cid || !ID_RE.test(cid)) continue;
        for (const p of parseWorkspaceUris(d?.workspaceUris)) {
          workspacePaths.push(p);
        }
        const typeName = String(d?.subagentDescriptor?.typeName || 'subagent');
        const role = String(d?.subagentDescriptor?.role || '');
        const spawnStepIndex = Number.isFinite(d?.spawnStepIndex) ? d.spawnStepIndex : 0;
        const alive = String(d?.state || '') === 'SUBAGENT_STATE_ALIVE';
        descriptors.push({ convId: cid, typeName, role, spawnStepIndex, alive });
      } catch {}
    }
  } catch {}
  const value = { descriptors, workspacePaths };
  if (subManifestCache.size > 80) subManifestCache.clear();
  subManifestCache.set(dir, { dirMtime: dirSt.mtime, at: now, value });
  return value;
}

const transcriptCache = new Map();

function inspectConversation(appData, convId, includeChildren = true) {
  if (!appData || !convId || !ID_RE.test(convId)) return null;
  const tPath = join(appData, 'brain', convId, '.system_generated', 'logs', 'transcript.jsonl');
  const st = statOf(tPath);
  if (st.size < 0) return null;

  const cacheKey = `${st.mtime}:${st.size}:${includeChildren ? 1 : 0}`;
  const cached = transcriptCache.get(tPath);
  let parsed;
  if (cached && cached.key === cacheKey) {
    parsed = cached.data;
  } else {
    const { text, truncatedHead, tailStart } = readTailText(tPath, st.size);
    const prefixCgCalls = truncatedHead ? countPrefixCgCalls(tPath, tailStart) : 0;
    const lines = text.split('\n').filter((l) => l.trim());
    let steps = truncatedHead ? 0 : lines.length;
    let activity = '';
    let activityKind = '';
    let turnStartedAt = 0;
    let lastUserIdx = -1;
    let hasTurnStep = truncatedHead;
    let lastStep = null;
    let cgCalls = 0;
    const inferredPaths = new Set();

    for (let i = lines.length - 1; i >= 0; i--) {
      let step;
      try { step = JSON.parse(lines[i]); } catch { continue; }
      if (!step || typeof step !== 'object') continue;
      if (Number.isFinite(step.step_index) && step.step_index + 1 > steps) {
        steps = step.step_index + 1;
      }
      if (!lastStep) {
        lastStep = {
          type: String(step.type || ''),
          status: String(step.status || ''),
          error: typeof step.error === 'string' ? oneLine(step.error, 200) : '',
        };
      }
      if (step.type === 'USER_INPUT' || step.type === 'PLANNER_RESPONSE') {
        hasTurnStep = true;
      }
      if (step.type === 'USER_INPUT' && lastUserIdx < 0) {
        lastUserIdx = i;
        if (step.created_at) {
          const ts = Date.parse(step.created_at);
          if (Number.isFinite(ts)) turnStartedAt = ts;
        }
      }
      if (step.type === 'PLANNER_RESPONSE') {
        const calls = Array.isArray(step.tool_calls) ? step.tool_calls : [];
        for (const tc of calls) {
          collectToolPaths(tc?.args, inferredPaths);
          if (isCodeGraphToolCall(tc)) cgCalls++;
        }
        if (!activity && (lastUserIdx < 0 || i >= lastUserIdx)) {
          const lastCall = calls.length ? describeToolCall(calls[calls.length - 1]) : '';
          const heading = thinkingHeading(step.thinking);
          if (lastCall) {
            activity = lastCall;
            activityKind = 'tool';
          } else if (heading) {
            activity = heading;
            activityKind = 'thinking';
          }
        }
      }
    }

    const transcriptSubRefs = [];
    if (includeChildren) {
      const scanFrom = lastUserIdx >= 0 ? lastUserIdx : Math.max(0, lines.length - 80);
      for (let i = scanFrom; i < lines.length; i++) {
        let step;
        try { step = JSON.parse(lines[i]); } catch { continue; }
        if (!step || typeof step !== 'object') continue;
        if (step.type === 'PLANNER_RESPONSE' && Array.isArray(step.tool_calls)) {
          for (const tc of step.tool_calls) {
            if (tc?.name === 'invoke_subagent') {
              const args = tc.args || {};
              transcriptSubRefs.push({
                stepIdx: i,
                typeName: unquote(args.TypeName) || 'subagent',
                role: unquote(args.Role) || '',
                convId: null,
              });
            }
          }
        }
        if (typeof step.content === 'string' && step.content.includes('"conversationId"')) {
          const m = /"conversationId"\s*:\s*"([0-9a-f-]{20,})"/i.exec(step.content);
          if (m) {
            const pending = transcriptSubRefs.find((r) => !r.convId && i > r.stepIdx && i - r.stepIdx <= 8);
            if (pending) pending.convId = m[1];
          }
        }
      }
    }

    const idle = turnEnded(lines, hasTurnStep);
    const finalActivity = !hasTurnStep
      ? '等待首条消息…'
      : (idle && activityKind !== 'tool')
        ? '已完成回复'
        : (activity || (idle ? '已完成回复' : '正在推理与准备工具调用…'));
    parsed = {
      convId,
      steps,
      cgCalls: prefixCgCalls + cgCalls,
      hasTurnStep,
      idle,
      activity: finalActivity,
      activityKind,
      turnStartedAt,
      mtime: st.mtime,
      lastStep,
      transcriptSubRefs: transcriptSubRefs.filter((r) => r.convId).slice(-6),
      inferredPaths: [...inferredPaths],
    };
    if (transcriptCache.size > 240) transcriptCache.clear();
    transcriptCache.set(tPath, { key: cacheKey, data: parsed });
  }

  const now = Date.now();
  const swarmEntries = [];
  const subagentEntries = [];
  const mergedPaths = new Set(parsed.inferredPaths);
  const childWorkspacePaths = [];
  let latestHeartbeat = parsed.mtime;
  let swarmTitle = '';
  let totalCgCalls = parsed.cgCalls;

  if (includeChildren) {
    const swarmInfo = readSwarmMembersManifest(appData, convId);
    swarmTitle = swarmInfo.title;
    const subManifest = readSubagentManifests(appData, convId);
    for (const wp of subManifest.workspacePaths) childWorkspacePaths.push(wp);

    const seenChildIds = new Set();

    for (const w of swarmInfo.workers) {
      seenChildIds.add(w.convId);
      const sub = inspectConversation(appData, w.convId, false);
      if (!sub) continue;
      const lastActiveAgoMs = Math.max(0, now - sub.mtime);
      const workerRunning = sub.hasTurnStep ? !sub.idle : w.wakeMode === 'working';
      const hasErr = sub.lastStep?.status === 'ERROR' || sub.lastStep?.type === 'ERROR_MESSAGE';
      if (w.isObserver && !hasErr) continue;
      for (const p of sub.inferredPaths) mergedPaths.add(p);
      totalCgCalls += sub.cgCalls;
      if (workerRunning && sub.mtime > latestHeartbeat) latestHeartbeat = sub.mtime;
      const subStalled = workerRunning && sub.hasTurnStep && lastActiveAgoMs > TURN_STALL_MS;
      swarmEntries.push({
        convId: w.convId,
        isSwarm: true,
        typeName: `Swarm @${w.name}`,
        role: w.workspaceMode !== 'inherit' ? w.workspaceMode : '',
        steps: sub.steps,
        cgCalls: sub.cgCalls,
        idle: !workerRunning,
        parkedOnBoard: !workerRunning && sub.idle,
        stalled: subStalled,
        activity: sub.activity,
        lastActiveAgoMs,
        mtime: sub.mtime,
        hasError: hasErr,
      });
    }

    for (const kcid of swarmInfo.killedWorkerIds || []) {
      if (seenChildIds.has(kcid)) continue;
      seenChildIds.add(kcid);
      const ksub = inspectConversation(appData, kcid, false);
      if (ksub) totalCgCalls += ksub.cgCalls;
    }

    const nonSwarmSubs = subManifest.descriptors
      .filter((d) => !seenChildIds.has(d.convId) && d.typeName !== 'worker')
      .sort((a, b) => b.spawnStepIndex - a.spawnStepIndex);

    for (const ref of parsed.transcriptSubRefs) {
      if (!seenChildIds.has(ref.convId) && !nonSwarmSubs.some((d) => d.convId === ref.convId)) {
        nonSwarmSubs.unshift({
          convId: ref.convId,
          typeName: ref.typeName,
          role: ref.role,
          spawnStepIndex: 999999,
          alive: true,
        });
      }
    }

    for (const d of nonSwarmSubs) {
      seenChildIds.add(d.convId);
      const sub = inspectConversation(appData, d.convId, false);
      if (!sub) continue;
      if (!sub.idle && sub.mtime > latestHeartbeat) latestHeartbeat = sub.mtime;
      for (const p of sub.inferredPaths) mergedPaths.add(p);
      totalCgCalls += sub.cgCalls;
      if (subagentEntries.length >= 6) continue;
      const lastActiveAgoMs = Math.max(0, now - sub.mtime);
      const subStalled = !sub.idle && sub.hasTurnStep && lastActiveAgoMs > TURN_STALL_MS;
      subagentEntries.push({
        convId: d.convId,
        isSwarm: false,
        typeName: d.typeName,
        role: d.role,
        steps: sub.steps,
        cgCalls: sub.cgCalls,
        idle: sub.idle,
        parkedOnBoard: false,
        stalled: subStalled,
        activity: sub.activity,
        lastActiveAgoMs,
        mtime: sub.mtime,
        hasError: sub.lastStep?.status === 'ERROR' || sub.lastStep?.type === 'ERROR_MESSAGE',
      });
    }
  }

  const sortActiveRecent = (a, b) => {
    if (a.idle !== b.idle) return a.idle ? 1 : -1;
    return (b.mtime || 0) - (a.mtime || 0);
  };
  swarmEntries.sort(sortActiveRecent);
  subagentEntries.sort(sortActiveRecent);

  const combinedChildren = [
    ...swarmEntries.slice(0, 10),
    ...subagentEntries.slice(0, 4),
  ].sort(sortActiveRecent);

  const allChildren = [...swarmEntries, ...subagentEntries];
  const activeSubs = allChildren.filter(
    (s) => !s.idle && !(parsed.idle && !s.isSwarm && s.lastActiveAgoMs > 15 * 60 * 1000)
  );
  const anyRunning = (!parsed.idle && parsed.hasTurnStep) || activeSubs.length > 0;
  const silenceMs = Math.max(0, now - latestHeartbeat);
  const elapsedTurnMs = anyRunning && parsed.turnStartedAt > 0 ? Math.max(0, now - parsed.turnStartedAt) : 0;
  const hasError = !parsed.idle && (parsed.lastStep?.status === 'ERROR' || parsed.lastStep?.type === 'ERROR_MESSAGE') && silenceMs > 15000;
  const stalled = anyRunning && silenceMs > TURN_STALL_MS;

  let stateCode = 'idle';
  let stateLabel = parsed.hasTurnStep ? '空闲待命' : '等待首条消息';
  if (hasError) {
    stateCode = 'error';
    stateLabel = '步骤报错中断';
  } else if (stalled) {
    stateCode = 'stalled';
    stateLabel = `疑似卡顿 (${Math.round(silenceMs / 1000)}s 无进展)`;
  } else if (activeSubs.length > 0) {
    const anySwarm = activeSubs.some((s) => s.isSwarm);
    stateCode = 'subagent';
    const names = activeSubs.slice(0, 3).map((s) => s.typeName.replace(/^Swarm /, '')).join(', ');
    const more = activeSubs.length > 3 ? ` 等${activeSubs.length}个` : '';
    stateLabel = `${anySwarm ? 'Swarm 协作中' : '子代理执行中'} (${names}${more})`;
  } else if (!parsed.idle && parsed.hasTurnStep) {
    stateCode = 'working';
    stateLabel = '主线程执行中';
  }

  const displayActivity = activeSubs.length > 0 && parsed.idle
    ? `并行执行中: ${activeSubs[0].typeName} → ${activeSubs[0].activity}`
    : parsed.activity;

  return {
    convId: parsed.convId,
    swarmTitle,
    hasTurnStep: parsed.hasTurnStep,
    mtime: parsed.mtime,
    lastStep: parsed.lastStep,
    stateCode,
    stateLabel,
    idle: !anyRunning,
    steps: parsed.steps,
    cgCalls: parsed.cgCalls,
    totalCgCalls,
    activity: displayActivity,
    activityKind: parsed.activityKind,
    elapsedTurnMs,
    silenceMs,
    errorText: hasError ? (parsed.lastStep?.error || 'Last step returned ERROR') : '',
    subagents: combinedChildren,
    inferredPaths: [...mergedPaths],
    childWorkspacePaths,
  };
}

// ---------------------------------------------------------------------------
// Bounded Read-Only SQLite Stats Queue & Stall Detector
// ---------------------------------------------------------------------------

const dbStatsCache = new Map();
const ioProgressCache = new Map();
const sqliteQueue = [];
let sqliteActiveCount = 0;
const MAX_SQLITE_CONCURRENCY = 2;

const SQLITE_PROBE_SCRIPT = `
const { DatabaseSync } = require("node:sqlite");
const db = new DatabaseSync(process.argv[1], { readOnly: true, timeout: 1500 });
try {
  const files = db.prepare("SELECT COUNT(*) AS c FROM files").get()?.c ?? 0;
  const nodes = db.prepare("SELECT COUNT(*) AS c FROM nodes").get()?.c ?? 0;
  const edges = db.prepare("SELECT COUNT(*) AS c FROM edges").get()?.c ?? 0;
  let state = "complete";
  try {
    const row = db.prepare("SELECT value FROM project_metadata WHERE key = 'index_state'").get();
    if (row && row.value) state = String(row.value);
  } catch {}
  console.log(JSON.stringify({ files, nodes, edges, indexState: state }));
} finally {
  db.close();
}
`;

function pumpSqliteQueue() {
  while (sqliteActiveCount < MAX_SQLITE_CONCURRENCY && sqliteQueue.length > 0) {
    const job = sqliteQueue.shift();
    const nodeBin = getCodeGraphNode();
    if (!nodeBin) {
      const prev = dbStatsCache.get(job.dbPath);
      setBoundedMap(dbStatsCache, job.dbPath, {
        mtimeKey: '',
        stats: prev?.stats || null,
        inflight: false,
        retryAfter: Date.now() + 5000,
      });
      continue;
    }
    sqliteActiveCount++;
    execFile(
      nodeBin,
      ['--disable-warning=ExperimentalWarning', '-e', SQLITE_PROBE_SCRIPT, job.dbPath],
      { timeout: 3500 },
      (err, stdout) => {
        sqliteActiveCount--;
        const prev = dbStatsCache.get(job.dbPath);
        let parsed = null;
        if (!err && stdout) {
          try { parsed = JSON.parse(stdout.trim()); } catch {}
        }
        if (parsed) {
          setBoundedMap(dbStatsCache, job.dbPath, {
            mtimeKey: job.mtimeKey,
            stats: parsed,
            inflight: false,
            retryAfter: 0,
          });
        } else {
          setBoundedMap(dbStatsCache, job.dbPath, {
            mtimeKey: prev?.stats ? prev.mtimeKey : '',
            stats: prev?.stats || null,
            inflight: false,
            retryAfter: Date.now() + 3000,
          });
        }
        pumpSqliteQueue();
      }
    );
  }
}

function setBoundedMap(map, key, val, maxEntries = 120) {
  if (map.has(key)) map.delete(key);
  map.set(key, val);
  while (map.size > maxEntries) {
    const oldest = map.keys().next().value;
    if (oldest === undefined) break;
    map.delete(oldest);
  }
}

function enqueueSqliteStats(dbPath, mtimeKey) {
  const cur = dbStatsCache.get(dbPath);
  if (cur?.inflight) return;
  if (cur?.retryAfter && Date.now() < cur.retryAfter) return;
  setBoundedMap(dbStatsCache, dbPath, {
    mtimeKey: cur?.mtimeKey || '',
    stats: cur?.stats || null,
    inflight: true,
    retryAfter: 0,
  });
  sqliteQueue.push({ dbPath, mtimeKey });
  pumpSqliteQueue();
}

// ---------------------------------------------------------------------------
// All-Projects Discovery (Sidebar DB + Registry + Sub-Worktrees + Scratch)
// ---------------------------------------------------------------------------

let scratchScanCache = { at: 0, roots: [] };

const EXACT_BLOCKED_PATHS = new Set(
  [
    '/', '/Users', HOME,
    join(HOME, 'Desktop'), join(HOME, 'Documents'), join(HOME, 'Downloads'),
    join(HOME, 'Movies'), join(HOME, 'Music'), join(HOME, 'Pictures'), join(HOME, 'Public'),
    join(HOME, 'Documents', 'Antigravity'),
    join(HOME, '.gemini'),
    join(HOME, '.gemini', 'antigravity'),
    join(HOME, '.gemini', 'antigravity', 'scratch'),
    join(HOME, '.gemini', 'antigravity', 'workspaces'),
    '/tmp', '/private/tmp', '/etc', '/private/etc', '/var', '/private/var', '/private/var/folders', '/opt',
  ].map(normPath)
);

const BLOCKED_TREES = [
  join(HOME, '.config'),
  join(HOME, '.ssh'),
  join(HOME, '.gnupg'),
  join(HOME, '.aws'),
  join(HOME, '.kube'),
  join(HOME, '.local'),
  join(HOME, 'Library'),
  join(HOME, '.gemini', 'config'),
  join(HOME, '.gemini', 'jetski'),
  join(HOME, '.gemini', 'antigravity', 'brain'),
  join(HOME, '.gemini', 'antigravity', 'builtin'),
  join(HOME, '.gemini', 'antigravity', 'daemon'),
  join(HOME, '.gemini', 'antigravity', 'mcp'),
  join(HOME, '.gemini', 'antigravity', 'plugin_data'),
  join(HOME, '.gemini', 'antigravity', 'sidecar_data'),
  '/etc',
  '/private/etc',
  '/opt',
  '/tmp',
  '/private/tmp',
  '/private/var',
];

const RESOLVED_BLOCKED_TREES = BLOCKED_TREES.map((b) => safeRealpath(b) || b);

let registryCache = { mtime: 0, size: -1, value: { projects: {}, conversations: {} } };
function readRegistry() {
  try {
    const st = statOf(REGISTRY_PATH);
    if (!st.isFile) return { projects: {}, conversations: {} };
    if (st.mtime === registryCache.mtime && st.size === registryCache.size) {
      return registryCache.value;
    }
    const reg = JSON.parse(readFileSync(REGISTRY_PATH, 'utf-8'));
    const value = {
      projects: reg && typeof reg.projects === 'object' ? reg.projects : {},
      conversations: reg && typeof reg.conversations === 'object' ? reg.conversations : {},
    };
    registryCache = { mtime: st.mtime, size: st.size, value };
    return value;
  } catch {
    return { projects: {}, conversations: {} };
  }
}

function isBlockedSystemPath(real) {
  if (!real) return true;
  const n = normPath(real);
  if (EXACT_BLOCKED_PATHS.has(n)) return true;
  for (const rb of RESOLVED_BLOCKED_TREES) {
    if (sameOrUnder(real, rb) || sameOrUnder(rb, real)) return true;
  }
  return false;
}

function resolveUnifiedParent(dir) {
  let cur = dir;
  let outer = '';
  for (let depth = 0; depth < 6 && cur && cur !== '/' && cur !== HOME; depth++) {
    if (hasUnifiedCodeGraphConfig(cur) && !isBlockedSystemPath(cur)) {
      outer = cur;
    }
    cur = dirname(cur);
  }
  return outer;
}

function discoverProjectRoots({ convId, hostWorkspaces, childWorkspaces, inferredFilePaths }) {
  const now = Date.now();
  const roots = new Map();
  const reg = readRegistry();

  const addCandidate = (p, isCurrent, requireExistingIndex = false) => {
    const real = safeRealpath(p);
    if (!real || isBlockedSystemPath(real)) return;
    if (!statOf(real).isDir) return;
    const unifiedOuter = resolveUnifiedParent(real);
    if (
      unifiedOuter &&
      normPath(unifiedOuter) !== normPath(real) &&
      !existsSync(join(real, '.codegraph')) &&
      !existsSync(join(real, '.codegraph-init.lock'))
    ) {
      addCandidate(unifiedOuter, isCurrent, false);
      return;
    }
    if (requireExistingIndex && !existsSync(join(real, '.codegraph')) && !existsSync(join(real, '.codegraph-init.lock'))) {
      return;
    }
    const key = normPath(real);
    const existing = roots.get(key);
    if (existing) {
      if (isCurrent) existing.isCurrent = true;
    } else {
      roots.set(key, { path: real, isCurrent: Boolean(isCurrent) });
    }
  };

  const scannedSubRoots = new Map();
  const scanSubWorktrees = (wsRoot, isCurrent) => {
    const realRoot = safeRealpath(wsRoot);
    if (!realRoot) return;
    const rootKey = normPath(realRoot);
    const prevCurrent = scannedSubRoots.get(rootKey);
    if (prevCurrent === true || (prevCurrent === false && !isCurrent)) return;
    scannedSubRoots.set(rootKey, Boolean(isCurrent));
    if (hasUnifiedCodeGraphConfig(realRoot)) return;
    let foundActiveWorktree = false;
    for (const subContainer of ['worktrees', '.worktrees']) {
      const base = join(wsRoot, subContainer);
      if (!existsSync(base)) continue;
      let entries;
      try { entries = readdirSync(base, { withFileTypes: true }); } catch { continue; }
      for (const ent of entries.slice(0, 16)) {
        if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
        const child = join(base, ent.name);
        if (existsSync(join(child, '.codegraph')) || existsSync(join(child, '.codegraph-init.lock')) || existsSync(join(child, '.git'))) {
          foundActiveWorktree = true;
          addCandidate(child, isCurrent, false);
        }
      }
    }
    const reposBase = join(wsRoot, 'repos');
    if (existsSync(reposBase)) {
      let entries;
      try { entries = readdirSync(reposBase, { withFileTypes: true }); } catch { entries = []; }
      for (const ent of entries.slice(0, 16)) {
        if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
        const child = join(reposBase, ent.name);
        if (existsSync(join(child, '.codegraph')) || existsSync(join(child, '.codegraph-init.lock')) || (!foundActiveWorktree && existsSync(join(child, '.git')))) {
          addCandidate(child, isCurrent, foundActiveWorktree);
        }
      }
    }
  };

  for (const ws of [...hostWorkspaces, ...(childWorkspaces || [])]) {
    scanSubWorktrees(ws, true);
    let cur = ws;
    let matched = false;
    for (let depth = 0; depth < 6 && cur && cur !== '/' && cur !== HOME; depth++) {
      if (existsSync(join(cur, '.codegraph')) || existsSync(join(cur, '.codegraph-init.lock')) || existsSync(join(cur, '.git'))) {
        addCandidate(cur, true, false);
        matched = true;
        break;
      }
      cur = dirname(cur);
    }
    if (!matched) addCandidate(ws, true, false);
  }

  const convEntry = convId ? reg.conversations?.[convId] : null;
  if (convEntry && Array.isArray(convEntry.workspaces)) {
    for (const p of convEntry.workspaces) {
      if (typeof p === 'string' && existsSync(p)) {
        scanSubWorktrees(p, true);
        addCandidate(p, true, false);
      }
    }
  }

  for (const fp of inferredFilePaths) {
    const realFp = safeRealpath(fp) || fp;
    let d = dirname(realFp);
    for (let depth = 0; depth < 8 && d && d !== '/' && d !== HOME; depth++) {
      if (existsSync(join(d, '.codegraph')) || existsSync(join(d, '.codegraph-init.lock')) || existsSync(join(d, '.git'))) {
        addCandidate(d, true, false);
        break;
      }
      d = dirname(d);
    }
  }

  for (const p of agyProjectsCache.paths) {
    scanSubWorktrees(p, false);
    addCandidate(p, false, false);
  }

  for (const p of Object.keys(reg.projects)) {
    if (existsSync(p)) {
      scanSubWorktrees(p, false);
      addCandidate(p, false, false);
    }
  }

  if (now - scratchScanCache.at > 10000) {
    const found = [];
    const nonTccDirs = [
      join(HOME, '.gemini', 'antigravity', 'scratch'),
      join(HOME, 'Projects'),
      join(HOME, 'Code'),
      join(HOME, 'Developer'),
    ];
    for (const parent of nonTccDirs) {
      let entries;
      try { entries = readdirSync(parent, { withFileTypes: true }); } catch { continue; }
      for (const ent of entries.slice(0, 60)) {
        if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
        const child = join(parent, ent.name);
        if (existsSync(join(child, '.codegraph')) || existsSync(join(child, '.codegraph-init.lock')) || existsSync(join(child, '.git'))) {
          found.push(child);
        }
      }
    }
    scratchScanCache = { at: now, roots: found };
  }
  for (const p of scratchScanCache.roots) addCandidate(p, false, false);

  return [...roots.values()];
}

function formatDisplayProjectName(ws) {
  const parentName = basename(dirname(ws));
  if (parentName === 'worktrees' || parentName === '.worktrees' || parentName === 'repos') {
    const grand = basename(dirname(dirname(ws)));
    if (grand && grand !== 'Antigravity') {
      return `${grand} / ${basename(ws)}`;
    }
  }
  return basename(ws);
}

function inspectProject(entry) {
  const ws = entry.path;
  const now = Date.now();
  const cgDir = join(ws, '.codegraph');
  const initLockDir = join(ws, '.codegraph-init.lock');
  const syncRunnerDir = join(cgDir, '.sync_runner.lock');
  const dbPath = join(cgDir, 'codegraph.db');
  const walPath = join(cgDir, 'codegraph.db-wal');

  const unifiedCfg = hasUnifiedCodeGraphConfig(ws);
  const hasNoCodeGraph = isNoCodeGraphLocked(ws);
  const eligibleCode = isEligibleCodeProject(ws);
  const hasSubRepoHub = !unifiedCfg && (existsSync(join(ws, 'worktrees')) || existsSync(join(ws, '.worktrees')) || existsSync(join(ws, 'repos')));
  const isHub = !eligibleCode && hasSubRepoHub;

  const initLockStat = statOf(initLockDir);
  const initPid = initLockStat.isDir ? readPidFile(join(initLockDir, 'pid')) : 0;
  const initAlive = initPid > 0 && isPidAlive(initPid);
  const initQueued = initAlive && existsSync(join(initLockDir, 'queued'));
  const initDeadLock = initLockStat.isDir && !initAlive && (now - initLockStat.mtime > 10000);

  const rebuildInfo = readJsonPidFile(join(cgDir, 'rebuild.pid'));
  const rebuildAlive = Boolean(rebuildInfo && isPidAlive(rebuildInfo.pid));

  const writerInfo = readJsonPidFile(join(cgDir, 'writer.pid'));
  const writerAlive = Boolean(writerInfo && isPidAlive(writerInfo.pid));

  const syncRunnerStat = statOf(syncRunnerDir);
  const syncPid = syncRunnerStat.isDir ? readPidFile(join(syncRunnerDir, 'pid')) : 0;
  const syncAlive = syncPid > 0 && isPidAlive(syncPid);

  const busy = initAlive || rebuildAlive || syncAlive;
  const activePid = initAlive ? initPid : (rebuildAlive ? rebuildInfo.pid : (syncAlive ? syncPid : (writerAlive ? writerInfo.pid : 0)));
  const elapsedMs = initAlive
    ? Math.max(0, now - initLockStat.mtime)
    : rebuildAlive
      ? (rebuildInfo.startedAt ? Math.max(0, now - rebuildInfo.startedAt) : 0)
      : syncAlive
        ? Math.max(0, now - syncRunnerStat.mtime)
        : 0;

  const dbStat = statOf(dbPath);
  const walStat = statOf(walPath);
  const totalBytes = Math.max(0, dbStat.size) + Math.max(0, walStat.size);
  const latestDbMtime = Math.max(dbStat.mtime || 0, walStat.mtime || 0);

  const prevIo = ioProgressCache.get(ws);
  let rateKBps = 0;
  let lastMoveAt = now;
  if (prevIo && prevIo.busy && busy && prevIo.activePid === activePid) {
    if (totalBytes !== prevIo.bytes || latestDbMtime !== prevIo.dbMtime) {
      const dtSec = Math.max(0.25, (now - prevIo.prevAt) / 1000);
      rateKBps = Math.max(0, Math.round(((totalBytes - prevIo.bytes) / 1024) / dtSec));
      lastMoveAt = now;
    } else {
      lastMoveAt = prevIo.lastMoveAt;
    }
  }
  setBoundedMap(ioProgressCache, ws, { bytes: totalBytes, dbMtime: latestDbMtime, lastMoveAt, prevAt: now, busy, activePid });

  const rawSilentMs = (busy && !initQueued) ? Math.max(0, now - lastMoveAt) : 0;
  const diskSilentMs = (busy && !initQueued) && elapsedMs > 0 ? Math.min(elapsedMs, rawSilentMs) : rawSilentMs;
  const diskStalled = ((initAlive && !initQueued) || rebuildAlive) && diskSilentMs > DISK_STALL_MS;

  let stats = dbStatsCache.get(dbPath)?.stats || null;
  if (dbStat.isFile && !busy) {
    const mtimeKey = `${dbStat.mtime}:${dbStat.size}:${walStat.size}`;
    const cached = dbStatsCache.get(dbPath);
    if (cached && cached.mtimeKey === mtimeKey && cached.stats) {
      stats = cached.stats;
    } else {
      enqueueSqliteStats(dbPath, mtimeKey);
    }
  }

  let status = 'unindexed';
  let statusLabel = '代码仓 · 待建库';
  let ioHint = '';

  if (diskStalled) {
    status = 'stalled';
    statusLabel = `疑似卡住 (${Math.round(diskSilentMs / 1000)}s 无磁盘写入)`;
  } else if (initQueued) {
    status = 'initializing';
    statusLabel = '排队等待建库槽位…';
  } else if (initAlive) {
    status = 'initializing';
    statusLabel = '首次建库中…';
  } else if (rebuildAlive) {
    status = 'rebuilding';
    statusLabel = '全量重建中…';
  } else if (syncAlive) {
    status = 'syncing';
    statusLabel = '增量热同步中…';
  } else if (initDeadLock) {
    status = 'error';
    statusLabel = '上次建库中断 (点同步可自动恢复)';
  } else if (!eligibleCode) {
    status = 'strategy';
    if (isHub) {
      statusLabel = '多仓总控仓 · 子仓独立建库';
      ioHint = '外层仅存规格文档；worktrees/ 子仓拉取后自动独立索引';
    } else if (hasNoCodeGraph) {
      statusLabel = '已锁定免建库 (.nocodegraph)';
      ioHint = '工作区含 .nocodegraph 标记，强制跳过索引';
    } else if (dbStat.isFile) {
      statusLabel = '纯策略/文档仓 · 已停热更';
      ioHint = '策略/文档仓默认免索引，旧静态库已停用自动同步';
    } else {
      statusLabel = '纯策略/文档仓 · 自动免建库';
      ioHint = '仅含文档/离线验证脚本，自动跳过建库';
    }
  } else if (dbStat.isFile) {
    if (stats?.indexState && stats.indexState !== 'complete') {
      status = 'error';
      statusLabel = `索引未完成 (${stats.indexState})`;
    } else if (writerAlive) {
      status = 'watching';
      statusLabel = 'MCP 实时监听中';
    } else {
      status = 'ready';
      statusLabel = '已就绪 (自动热更)';
    }
  } else {
    ioHint = '进入该项目对话或修改源码时自动后台建库';
  }

  return {
    name: formatDisplayProjectName(ws),
    path: ws,
    isCurrent: entry.isCurrent,
    eligibleCode,
    isHub,
    hasNoCodeGraph,
    hasGit: existsSync(join(ws, '.git')),
    status,
    statusLabel,
    ioHint,
    activePid,
    elapsedMs,
    dbBytes: totalBytes,
    rateKBps,
    diskSilentMs,
    lastUpdatedMs: latestDbMtime > 0 ? Math.max(0, now - latestDbMtime) : null,
    files: stats?.files ?? null,
    nodes: stats?.nodes ?? null,
    edges: stats?.edges ?? null,
    mcpWatcherPid: writerAlive ? writerInfo.pid : 0,
  };
}

// ---------------------------------------------------------------------------
// Global MCP Server Process & Recent Activity Feed
// ---------------------------------------------------------------------------

let mcpProcCache = { at: 0, pids: [] };
function refreshMcpProcsAsync() {
  const now = Date.now();
  if (now - mcpProcCache.at < 15000) return;
  mcpProcCache.at = now;
  execFile('/bin/ps', ['-axo', 'pid=,command='], { timeout: 2000 }, (err, stdout) => {
    if (err || !stdout) return;
    const pids = [];
    for (const line of stdout.split('\n')) {
      if (/(?:codegraph\.js|\/codegraph)\s+serve\s+--mcp\b/.test(line)) {
        const m = /^\s*(\d+)/.exec(line);
        if (m) pids.push(Number(m[1]));
      }
    }
    mcpProcCache = { at: Date.now(), pids };
  });
}

let activityCache = { mtime: 0, size: -1, items: [] };
function readRecentActivity(limit = 12) {
  try {
    const st = statOf(ACTIVITY_PATH);
    if (!st.isFile) return [];
    if (st.mtime === activityCache.mtime && st.size === activityCache.size) {
      return activityCache.items.slice(0, limit);
    }
    const { text } = readTailText(ACTIVITY_PATH, st.size);
    const lines = text.split('\n').filter((l) => l.trim());
    const out = [];
    for (let i = lines.length - 1; i >= 0 && out.length < Math.max(limit, 24); i--) {
      try { out.push(JSON.parse(lines[i])); } catch {}
    }
    activityCache = { mtime: st.mtime, size: st.size, items: out };
    return out.slice(0, limit);
  } catch {
    return [];
  }
}

refreshAntigravityProjectsAsync(findAppDataDir());

// ---------------------------------------------------------------------------
// Authenticated SidecarApp Routes (`POST` enforces X-Sidecar-Token)
// ---------------------------------------------------------------------------

const app = new SidecarApp();

app.page('/', () => readFileSync(join(__dirname, 'index.html'), 'utf-8'));

for (const [route, [file, type]] of Object.entries(STATIC)) {
  app.api(route, () => new Response(readFileSync(join(__dirname, file), 'utf-8'), { contentType: type }), 'GET');
}

app.api('/api/status', (data) => {
  const appData = findAppDataDir();
  refreshMcpProcsAsync();
  refreshAntigravityProjectsAsync(appData);

  const convId = String(data?.conversationId || app.config?.conversationId || '');
  const hostWorkspaces = parseWorkspaceUris(data?.workspaceUris);
  const fullConv = convId ? inspectConversation(appData, convId, true) : null;

  const discovered = discoverProjectRoots({
    convId,
    hostWorkspaces,
    childWorkspaces: fullConv?.childWorkspacePaths || [],
    inferredFilePaths: fullConv?.inferredPaths || [],
  });

  const rankOf = (s) => {
    if (s === 'initializing' || s === 'rebuilding' || s === 'syncing' || s === 'stalled' || s === 'error') return 0;
    if (s === 'watching' || s === 'ready') return 1;
    if (s === 'unindexed') return 2;
    return 3;
  };

  const projects = discovered
    .map((entry) => inspectProject(entry))
    .sort((a, b) => {
      if (a.isCurrent !== b.isCurrent) return a.isCurrent ? -1 : 1;
      const ra = rankOf(a.status);
      const rb = rankOf(b.status);
      if (ra !== rb) return ra - rb;
      return a.name.localeCompare(b.name, 'zh-CN');
    });

  const convOut = fullConv
    ? {
        convId: fullConv.convId,
        swarmTitle: fullConv.swarmTitle,
        stateCode: fullConv.stateCode,
        stateLabel: fullConv.stateLabel,
        idle: fullConv.idle,
        steps: fullConv.steps,
        cgCalls: fullConv.cgCalls,
        totalCgCalls: fullConv.totalCgCalls,
        activity: fullConv.activity,
        elapsedTurnMs: fullConv.elapsedTurnMs,
        silenceMs: fullConv.silenceMs,
        errorText: fullConv.errorText,
        subagents: fullConv.subagents,
      }
    : null;

  return {
    now: Date.now(),
    conversationId: convId || null,
    conversation: convOut,
    mcpServerPids: mcpProcCache.pids,
    codegraphInstalled: existsSync(CG_BIN),
    projects,
    activity: readRecentActivity(12),
  };
}, 'POST');

app.api('/api/sync', (data) => {
  const target = typeof data?.path === 'string' ? safeRealpath(data.path) : '';
  if (!target || !existsSync(CG_BIN)) return { ok: false, error: 'invalid path or missing binary' };
  if (isNoCodeGraphLocked(target)) {
    return { ok: false, error: '.nocodegraph marker present' };
  }
  const unifiedTarget = hasUnifiedCodeGraphConfig(target);
  const hasHubDirs = !unifiedTarget && (existsSync(join(target, 'worktrees')) || existsSync(join(target, '.worktrees')) || existsSync(join(target, 'repos')));
  if (!isEligibleCodeProject(target) && hasHubDirs) {
    return { ok: false, error: 'multi-repo hub indexes sub-worktrees individually' };
  }

  const appData = findAppDataDir();
  const convId = String(data?.conversationId || app.config?.conversationId || '');
  const hostWorkspaces = parseWorkspaceUris(data?.workspaceUris);
  const fullConv = convId ? inspectConversation(appData, convId, true) : null;
  const allowed = discoverProjectRoots({
    convId,
    hostWorkspaces,
    childWorkspaces: fullConv?.childWorkspacePaths || [],
    inferredFilePaths: fullConv?.inferredPaths || [],
  }).some((r) => normPath(r.path) === normPath(target));

  if (!allowed) return { ok: false, error: 'project not in discovered workspace list' };

  const hookScript = join(__dirname, '..', '..', 'scripts', 'codegraph-lifecycle.py');
  try {
    const child = spawn(PYTHON_BIN, [hookScript], {
      stdio: ['pipe', 'ignore', 'ignore'],
    });
    child.on('error', () => {});
    if (child.stdin) {
      child.stdin.on('error', () => {});
      child.stdin.end(JSON.stringify({
        hookEventName: 'SessionStart',
        conversationId: convId,
        workspacePaths: [target],
        manualTrigger: true,
      }));
    }
    child.unref();
    repoEligibilityCache.delete(target);
    return { ok: true, action: 'triggered' };
  } catch (err) {
    return { ok: false, error: String(err?.message || err) };
  }
}, 'POST');

app.run();
