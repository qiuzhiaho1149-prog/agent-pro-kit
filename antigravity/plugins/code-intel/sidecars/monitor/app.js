(() => {
  const POLL_MS = 2500;
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);

  let workspaceUris = [];
  let lastConvHtml = null;
  let lastActHtml = null;
  let pollTimer = null;
  let pollInFlight = false;
  const clickCooldownUntil = new Map();

  if (window.sidecar?.onWorkspaceChange) {
    window.sidecar.onWorkspaceChange((uris) => {
      if (Array.isArray(uris)) workspaceUris = uris;
    });
  } else if (window.sidecar?.getWorkspaceUris) {
    window.sidecar.getWorkspaceUris().then((uris) => {
      if (Array.isArray(uris)) workspaceUris = uris;
    }).catch(() => {});
  }

  function currentConv() {
    return window.sidecar?.conversationId || params.get('conversationId') || '';
  }

  async function apiPost(path, bodyObj) {
    const f = window.sidecar?.fetch ? window.sidecar.fetch.bind(window.sidecar) : fetch;
    const res = await f(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(bodyObj || {}),
    });
    if (!res.ok) throw new Error(`${res.status}`);
    return res.json();
  }

  function syncTheme() {
    const probe = document.createElement('span');
    probe.style.cssText = 'position:absolute;visibility:hidden;background-color:var(--background, #f7f7f8)';
    document.documentElement.appendChild(probe);
    const c = (getComputedStyle(probe).backgroundColor || '').trim();
    probe.remove();
    const nums = (c.match(/[\d.]+/g) || []).map(Number);
    if (c.startsWith('oklch(') && nums.length >= 1) {
      const l = c.includes('%') ? nums[0] / 100 : nums[0];
      document.documentElement.dataset.theme = l < 0.55 ? 'dark' : 'light';
    } else if (c.startsWith('lab(') && nums.length >= 1) {
      document.documentElement.dataset.theme = nums[0] < 50 ? 'dark' : 'light';
    } else if (nums.length >= 3) {
      const scale = c.startsWith('color(') ? 1 : 255;
      const lum = (0.2126 * nums[0] + 0.7152 * nums[1] + 0.0722 * nums[2]) / scale;
      document.documentElement.dataset.theme = lum < 0.5 ? 'dark' : 'light';
    }
  }

  function esc(s) {
    return String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function hasSelectionInside(el) {
    const sel = window.getSelection?.();
    if (!sel || sel.isCollapsed || !sel.anchorNode) return false;
    return el.contains(sel.anchorNode);
  }

  function fmtAgo(ms) {
    if (ms == null || !Number.isFinite(ms)) return '—';
    const sec = Math.max(0, Math.round(ms / 1000));
    if (sec < 60) return `${sec}s 前`;
    const min = Math.floor(sec / 60);
    if (min < 60) return `${min}m ${sec % 60}s 前`;
    const hr = Math.floor(min / 60);
    return `${hr}h ${min % 60}m 前`;
  }

  function fmtDur(ms) {
    const sec = Math.max(0, Math.round((ms || 0) / 1000));
    if (sec < 60) return `${sec}s`;
    return `${Math.floor(sec / 60)}m ${sec % 60}s`;
  }

  function fmtMB(bytes) {
    if (!bytes || bytes <= 0) return '0 MB';
    const mb = bytes / (1024 * 1024);
    return mb < 0.1 ? `${Math.round(bytes / 1024)} KB` : `${mb.toFixed(2)} MB`;
  }

  function fmtNum(n) {
    return n == null ? '—' : Number(n).toLocaleString();
  }

  function renderConversation(conv, convId) {
    const badge = $('conv-badge');
    const body = $('conv-body');
    if (!conv) {
      badge.className = 'badge badge-neutral';
      badge.textContent = convId ? '等待首条消息' : '未绑定会话';
      const emptyHtml = `<div class="muted-note">当前面板尚未读取到运行轨迹（发送消息后自动实时追踪主线程、Swarm Worker 与子代理进度）。</div>`;
      if (lastConvHtml !== emptyHtml && !hasSelectionInside(body)) {
        body.innerHTML = emptyHtml;
        lastConvHtml = emptyHtml;
      }
      return;
    }

    const clsMap = {
      idle: 'badge-ok',
      working: 'badge-run',
      subagent: 'badge-watch',
      stalled: 'badge-warn',
      error: 'badge-err',
    };
    const spinning = conv.stateCode === 'working' || conv.stateCode === 'subagent';
    badge.className = `badge ${clsMap[conv.stateCode] || 'badge-neutral'}`;
    badge.innerHTML = `${spinning ? '<span class="spin-dot"></span>' : ''}${esc(conv.stateLabel)}`;

    let html = `<div class="conv-box">`;
    if (conv.swarmTitle) {
      html += `<div class="conv-meta-row"><span>Swarm 团队: <strong>${esc(conv.swarmTitle)}</strong></span></div>`;
    }
    html += `<div class="conv-activity">${esc(conv.activity)}</div>`;
    html += `<div class="conv-meta-row">`;
    html += `<span>主线程步数: <strong>${fmtNum(conv.steps)}</strong></span>`;
    html += `<span>全链路图谱查询: <strong>${fmtNum(conv.totalCgCalls || 0)} 次</strong></span>`;
    if (!conv.idle && conv.elapsedTurnMs > 0) {
      html += `<span>本轮耗时: <strong>${fmtDur(conv.elapsedTurnMs)}</strong></span>`;
    }
    html += `<span>最后心跳: <strong>${fmtAgo(conv.silenceMs)}</strong></span>`;
    html += `</div>`;

    if (conv.stateCode === 'stalled') {
      html += `<div class="alert-banner">当前执行链路（含 Swarm / 子代理）已连续 ${fmtDur(conv.silenceMs)} 无新日志写入，疑似等待慢接口或卡住。</div>`;
    } else if (conv.errorText) {
      html += `<div class="alert-banner">步骤异常: ${esc(conv.errorText)}</div>`;
    }

    if (Array.isArray(conv.subagents) && conv.subagents.length > 0) {
      html += `<div class="subagent-list">`;
      for (const s of conv.subagents) {
        const cgTag = s.cgCalls > 0
          ? `<span class="badge badge-ok">图谱 ×${s.cgCalls}</span>`
          : '';
        const sBadge = s.hasError
          ? `<span class="badge badge-err">报错</span>`
          : s.stalled
            ? `<span class="badge badge-warn">疑似卡顿 (${fmtDur(s.lastActiveAgoMs)})</span>`
            : s.idle
              ? `<span class="badge badge-neutral">${s.parkedOnBoard ? '看板待命' : '已完成'} (${s.steps}步)</span>`
              : `<span class="badge badge-run"><span class="spin-dot"></span>运行中 · Step #${s.steps}</span>`;
        html += `
          <div class="subagent-item">
            <div class="subagent-top">
              <span>${esc(s.typeName)}${s.role ? ` · ${esc(s.role)}` : ''}</span>
              <span>${cgTag} ${sBadge}</span>
            </div>
            <div class="subagent-act">${esc(s.activity)} (${fmtAgo(s.lastActiveAgoMs)})</div>
          </div>`;
      }
      html += `</div>`;
    }

    html += `</div>`;
    if (lastConvHtml !== html && !hasSelectionInside(body)) {
      body.innerHTML = html;
      lastConvHtml = html;
    }
  }

  function statusMeta(p) {
    switch (p.status) {
      case 'initializing':
      case 'rebuilding':
      case 'syncing':
        return { cls: 'badge-run', spin: true };
      case 'watching':
        return { cls: 'badge-watch', spin: false };
      case 'ready':
        return { cls: 'badge-ok', spin: false };
      case 'stalled':
        return { cls: 'badge-warn', spin: false };
      case 'error':
        return { cls: 'badge-err', spin: false };
      default:
        return { cls: 'badge-neutral', spin: false };
    }
  }

  function createProjectCard(path) {
    const card = document.createElement('div');
    card.className = 'proj-card';
    card.dataset.projPath = path;
    card.innerHTML = `
      <div class="proj-top">
        <div class="proj-name-wrap">
          <span class="proj-name" data-role="name"></span>
          <span class="cur-tag" data-role="cur-tag" style="display:none">当前会话项目</span>
        </div>
        <span class="badge badge-neutral" data-role="badge"></span>
      </div>
      <div class="proj-path" data-role="path"></div>
      <div class="progress-bar-wrap" data-role="progress" style="display:none"><div class="progress-bar-fill"></div></div>
      <div class="alert-banner" data-role="alert" style="display:none"></div>
      <div class="metrics-grid" data-role="metrics-grid">
        <div class="metric"><span class="metric-label">源码文件</span><span class="metric-val" data-role="m-files">—</span></div>
        <div class="metric"><span class="metric-label">符号节点</span><span class="metric-val" data-role="m-nodes">—</span></div>
        <div class="metric"><span class="metric-label">调用边数</span><span class="metric-val" data-role="m-edges">—</span></div>
        <div class="metric"><span class="metric-label">独立库体积</span><span class="metric-val" data-role="m-size">0 MB</span></div>
      </div>
      <div class="proj-foot">
        <span data-role="io-text"></span>
        <button type="button" class="btn-sm" data-role="sync-btn"></button>
      </div>
    `;
    return card;
  }

  function patchProjectCard(card, p, now) {
    card.classList.toggle('current', Boolean(p.isCurrent));
    card.querySelector('[data-role="name"]').textContent = p.name;
    card.querySelector('[data-role="cur-tag"]').style.display = p.isCurrent ? '' : 'none';

    const m = statusMeta(p);
    const badgeEl = card.querySelector('[data-role="badge"]');
    const nextBadgeClass = `badge ${m.cls}`;
    const nextBadgeHtml = `${m.spin ? '<span class="spin-dot"></span>' : ''}${esc(p.statusLabel)}`;
    if (badgeEl.className !== nextBadgeClass) badgeEl.className = nextBadgeClass;
    if (badgeEl.innerHTML !== nextBadgeHtml) badgeEl.innerHTML = nextBadgeHtml;

    const pathEl = card.querySelector('[data-role="path"]');
    pathEl.textContent = p.path;
    pathEl.title = p.path;

    const busy = p.status === 'initializing' || p.status === 'rebuilding' || p.status === 'syncing';
    card.querySelector('[data-role="progress"]').style.display = busy ? '' : 'none';

    const alertEl = card.querySelector('[data-role="alert"]');
    if (p.status === 'stalled') {
      alertEl.style.display = '';
      alertEl.textContent = `PID ${p.activePid} 已连续 ${fmtDur(p.diskSilentMs)} 无数据库字节推进，疑似阻塞！`;
    } else {
      alertEl.style.display = 'none';
    }

    const showMetrics = p.status !== 'strategy' || p.dbBytes > 0;
    card.querySelector('[data-role="metrics-grid"]').style.display = showMetrics ? '' : 'none';
    if (showMetrics) {
      card.querySelector('[data-role="m-files"]').textContent = fmtNum(p.files);
      card.querySelector('[data-role="m-nodes"]').textContent = fmtNum(p.nodes);
      card.querySelector('[data-role="m-edges"]').textContent = fmtNum(p.edges);
      card.querySelector('[data-role="m-size"]').textContent = fmtMB(p.dbBytes);
    }

    const ioText = busy
      ? `PID ${p.activePid} · 已运行 ${fmtDur(p.elapsedMs)}${p.rateKBps > 0 ? ` · 写入 +${p.rateKBps} KB/s` : ''}`
      : p.ioHint
        ? p.ioHint
        : p.lastUpdatedMs != null
          ? `最近更新: ${fmtAgo(p.lastUpdatedMs)}${p.mcpWatcherPid ? ` · Watcher PID ${p.mcpWatcherPid}` : ''}`
          : '等待自动建库';
    card.querySelector('[data-role="io-text"]').textContent = ioText;

    const btn = card.querySelector('[data-role="sync-btn"]');
    btn.dataset.syncPath = p.path;
    if (p.isHub) {
      btn.style.display = 'none';
      return;
    }
    btn.style.display = '';
    const cooldown = clickCooldownUntil.get(p.path) || 0;
    if (p.hasNoCodeGraph) {
      btn.disabled = true;
      btn.textContent = '已锁定免建库';
    } else if (now < cooldown) {
      btn.disabled = true;
      btn.textContent = '已触发…';
    } else {
      btn.disabled = busy;
      btn.textContent = p.status === 'strategy'
        ? '强制建库'
        : (p.status === 'unindexed' ? '立即建库' : '立即同步');
    }
  }

  function renderProjects(projects) {
    const activeSet = new Set(['ready', 'watching', 'syncing', 'initializing', 'rebuilding']);
    const indexedCount = projects.filter((p) => activeSet.has(p.status)).length;
    $('proj-count').textContent = `共 ${projects.length} 个项目 (${indexedCount} 个启用索引)`;
    const list = $('projects-list');
    if (!projects.length) {
      if (!list.querySelector('.muted-note')) {
        list.innerHTML = `<div class="muted-note">尚未发现工作区项目。在左侧添加或打开任何项目后将自动汇总显示。</div>`;
      }
      return;
    }

    const placeholder = list.querySelector('.muted-note');
    if (placeholder) placeholder.remove();

    const existing = new Map();
    for (const child of list.querySelectorAll('.proj-card')) {
      existing.set(child.dataset.projPath, child);
    }

    const now = Date.now();
    const seen = new Set();
    projects.forEach((p, idx) => {
      seen.add(p.path);
      let card = existing.get(p.path);
      if (!card) {
        card = createProjectCard(p.path);
      }
      patchProjectCard(card, p, now);
      const currentAtIdx = list.children[idx];
      if (currentAtIdx !== card) {
        list.insertBefore(card, currentAtIdx || null);
      }
    });

    for (const [path, card] of existing.entries()) {
      if (!seen.has(path)) card.remove();
    }
  }

  function renderActivity(items) {
    const list = $('activity-list');
    $('act-count').textContent = `${items.length} 条记录`;
    const html = !items.length
      ? `<div class="muted-note">暂无钩子触发记录（打开代码项目、拉取 Worktree 或修改源码时将实时记录）。</div>`
      : items.map((it) => `
          <div class="act-row">
            <span class="act-time">${esc(it.time || '')}</span>
            <span class="act-proj">[${esc(it.project || '—')}]</span>
            <span class="act-msg" title="${esc(it.detail || '')}">${esc(it.action || '')} ${esc(it.detail || '')}</span>
          </div>
        `).join('');
    if (lastActHtml !== html && !hasSelectionInside(list)) {
      list.innerHTML = html;
      lastActHtml = html;
    }
  }

  document.addEventListener('click', async (ev) => {
    const btn = ev.target.closest('button[data-sync-path]');
    if (!btn || btn.disabled) return;
    const p = btn.dataset.syncPath;
    clickCooldownUntil.set(p, Date.now() + 2500);
    btn.disabled = true;
    btn.textContent = '已触发…';
    try {
      const resp = await apiPost('/api/sync', {
        path: p,
        conversationId: currentConv(),
        workspaceUris,
      });
      if (!resp?.ok) throw new Error(resp?.error || 'rejected');
    } catch {
      clickCooldownUntil.delete(p);
      btn.disabled = false;
      btn.textContent = '重试';
    }
  });

  function schedulePoll(delayMs = POLL_MS) {
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
    if (document.hidden) return;
    pollTimer = setTimeout(pollLoop, delayMs);
  }

  async function pollLoop() {
    pollTimer = null;
    if (document.hidden || pollInFlight) return;
    pollInFlight = true;
    const convId = currentConv();
    try {
      const snap = await apiPost('/api/status', {
        conversationId: convId,
        workspaceUris,
      });
      $('conn-pill').classList.remove('offline');
      $('conn-label').textContent = '实时在线';

      const mcpText = snap.mcpServerPids?.length
        ? `MCP 服务在线 (PID ${snap.mcpServerPids.join(', ')})`
        : 'MCP 服务按需待命 (Lazy)';
      $('daemon-bar').textContent = `${mcpText} · CodeGraph CLI ${snap.codegraphInstalled ? '已就绪' : '未找到'}`;

      renderConversation(snap.conversation, convId);
      renderProjects(snap.projects || []);
      renderActivity(snap.activity || []);
    } catch {
      $('conn-pill').classList.add('offline');
      $('conn-label').textContent = '连接断开';
    } finally {
      pollInFlight = false;
      schedulePoll(POLL_MS);
    }
  }

  function applyVisibilityState() {
    const hidden = Boolean(document.hidden);
    document.documentElement.dataset.hidden = hidden ? '1' : '0';
    if (hidden) {
      if (pollTimer) {
        clearTimeout(pollTimer);
        pollTimer = null;
      }
    } else {
      syncTheme();
      schedulePoll(0);
    }
  }

  document.addEventListener('visibilitychange', applyVisibilityState);

  syncTheme();
  const mo = new MutationObserver(() => {
    if (!document.hidden) syncTheme();
  });
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['style', 'class'] });

  applyVisibilityState();
})();
