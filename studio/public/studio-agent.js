/**
 * Studio Agent - wired to real Cursor agent (local SDK or cloud API).
 */
(function () {
  const $ = (sel) => document.querySelector(sel);
  const STORAGE_KEY = "studio-agent-session-v5";
  const LEGACY_STORAGE_KEY = "studio-agent-session-v4";

  const state = {
    runs: [],
    fileChanges: [],
    cursorAgentId: null,
    contextScope: "system",
    settingSources: "all",
    contextMeta: null,
    engine: "auto",
    cursorAvailable: false,
    busy: false,
    pollTimer: null,
    activeRunId: null,
  };

  const DEFAULT_CONTEXTS = {
    default_scope: "system",
    default_setting_sources: "all",
    system_scopes: [
      { id: "system", label: "System - whole factory", description: "All sites, shared rules, scripts, studio, hosting." },
      { id: "studio", label: "Design Studio", description: "Shots, styles, Site DNA, deploy workflow." },
      { id: "scripts", label: "Build scripts & Elementor", description: "Hub builds, country guides, Rank Math." },
      { id: "hosting", label: "Hosting & Cloudflare", description: "Cloudflare worker, R2, deploy docs." },
    ],
    sites: [],
    setting_sources: [
      { id: "all", label: "All Cursor settings", hint: "Project rules, MCP, user + plugins" },
      { id: "project", label: "Project only", hint: ".cursor/rules, mcp.json, skills" },
      { id: "minimal", label: "Minimal", hint: "Inline MCP only" },
    ],
  };

  const EXAMPLES = [
    "Build a USA mail forwarding guide shot for thainexus",
    "Read studio/lib/deploy.py and explain publish flow",
    "Run SEO gate on bootycenter-contact-flat and fix issues",
    "Export Elementor page 30703 via MCP and summarize sections",
    "Edit preview.html on the latest thainexus shot",
  ];

  function migrateLegacyMessages(messages) {
    const runs = [];
    for (let i = 0; i < messages.length; i += 1) {
      const row = messages[i];
      if (row.role !== "user") continue;
      const assistant = messages[i + 1]?.role === "assistant" ? messages[i + 1] : null;
      if (assistant) i += 1;
      const rawReply = assistant?.reply || "";
      const isError = rawReply.startsWith("Error:");
      runs.push({
        id: `run-legacy-${runs.length}`,
        userMessage: row.content || "",
        status: isError ? "error" : assistant ? "complete" : "complete",
        reply: isError ? rawReply.replace(/^Error:\s*/, "") : rawReply,
        tool_trace: assistant?.tool_trace || [],
        activity: buildActivityFromTrace(assistant?.tool_trace || []),
        engine: assistant?.engine || "",
        cursor_url: assistant?.cursor_url || "",
        files_changed: [],
        statusMessage: "",
      });
    }
    return runs;
  }

  function loadSession() {
    try {
      let raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) {
        raw = localStorage.getItem(LEGACY_STORAGE_KEY);
      }
      if (!raw) return;
      const data = JSON.parse(raw);
      if (Array.isArray(data.runs)) {
        state.runs = data.runs;
      } else if (Array.isArray(data.messages)) {
        state.runs = migrateLegacyMessages(data.messages);
      }
      if (Array.isArray(data.fileChanges)) state.fileChanges = data.fileChanges;
      state.cursorAgentId = data.cursorAgentId || null;
      state.contextScope = data.contextScope || "system";
      state.settingSources = data.settingSources || "all";
    } catch (_) {
      /* ignore */
    }
  }

  function saveSession() {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        runs: state.runs.slice(-24),
        fileChanges: state.fileChanges.slice(-60),
        cursorAgentId: state.cursorAgentId,
        contextScope: state.contextScope,
        settingSources: state.settingSources,
      })
    );
  }

  function newRunId() {
    return `run-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
  }

  function friendlyAgentError(err) {
    const m = String(err?.message || err || "");
    const lower = m.toLowerCase();
    if (lower.includes("agent_busy")) {
      return "A previous Cursor run was still active. Send again - the studio waits or cancels the stuck run automatically.";
    }
    if (lower.includes("handshake") || lower.includes("timed out") || lower.includes("ssl")) {
      return "Network timeout while talking to Cursor or WordPress. Try again in a moment.";
    }
    if (lower.includes("urlopen error")) {
      return "Network error. Check your connection and API keys in Site secrets.";
    }
    if (lower.includes("cursor api")) {
      return m.replace(/^Cursor API \d+:\s*/, "Cursor API error: ");
    }
    return m || "Something went wrong";
  }

  function summarizeToolName(name, input) {
    const n = String(name || "tool");
    const inp = input && typeof input === "object" ? input : {};
    if (n.includes("read") || n === "read_file") {
      return `Read ${inp.path || inp.file || inp.template_id || "file"}`;
    }
    if (n.includes("write") || n === "write_file") {
      return `Updated ${inp.path || inp.file || inp.template_id || "file"}`;
    }
    if (n === "studio_brand_sync") return `Sync brand logos · ${inp.site_id || "site"}`;
    if (n === "studio_deploy_shot") return `Deploy shot · ${inp.template_id || "template"}`;
    if (n === "studio_rankmath_optimize") return `SEO optimize · post ${inp.post_id || "?"}`;
    if (n === "client_health") return `Health check · ${inp.site_id || "client"}`;
    if (n === "register_client") return `Register client · ${inp.site_id || inp.url || ""}`.trim();
    if (inp.site_id) return `${n.replace(/_/g, " ")} · ${inp.site_id}`;
    if (inp.template_id) return `${n.replace(/_/g, " ")} · ${inp.template_id}`;
    return n.replace(/_/g, " ");
  }

  function buildActivityFromTrace(trace) {
    return (trace || []).map((t, idx) => ({
      id: `step-${idx}-${t.tool || "tool"}`,
      label: summarizeToolName(t.tool, t.input),
      status: t.is_error ? "error" : "done",
      tool: t.tool || "tool",
    }));
  }

  function ingestStreamEvent(run, evt) {
    const t = evt.type;
    const d = evt.data || evt;
    if (t === "tool_call") {
      const tool = d.name || d.tool || "tool";
      const label = summarizeToolName(tool, d.args || d.input || {});
      let step = run.activity.find((s) => s.tool === tool && s.status === "running");
      if (!step) {
        step = { id: `live-${tool}-${run.activity.length}`, label, status: "running", tool };
        run.activity.push(step);
      }
      if (d.status && /complete|success|done/i.test(String(d.status))) {
        step.status = "done";
      }
      run.statusMessage = label;
      return;
    }
    if (t === "status") {
      run.statusMessage = d.status || run.statusMessage;
      return;
    }
    if (t === "assistant") {
      run.statusMessage = "Writing response…";
    }
  }

  function setAgentStatusBar(message, type = "info") {
    const bar = $("#studio-agent-status-bar");
    if (!bar) return;
    if (!message) {
      bar.classList.add("hidden");
      bar.textContent = "";
      bar.className = "agent-status-bar hidden";
      return;
    }
    bar.className = `agent-status-bar agent-status-${type}`;
    bar.textContent = message;
    bar.classList.remove("hidden");
  }

  function renderActivityList(activity, { emptyText } = {}) {
    const list = $("#studio-agent-activity");
    if (!list) return;
    if (!activity?.length) {
      list.innerHTML = `<li class="muted">${escapeHtml(emptyText || "Steps appear here while the agent works.")}</li>`;
      return;
    }
    list.innerHTML = activity
      .map((step) => {
        const icon =
          step.status === "running"
            ? '<span class="step-icon running" aria-hidden="true"></span>'
            : step.status === "error"
              ? '<span class="step-icon error" aria-hidden="true"></span>'
              : '<span class="step-icon done" aria-hidden="true"></span>';
        return `<li class="activity-step activity-${step.status}">${icon}<span>${escapeHtml(step.label)}</span></li>`;
      })
      .join("");
  }

  function runStatusLabel(status) {
    if (status === "running") return "Running";
    if (status === "error") return "Failed";
    if (status === "complete") return "Complete";
    return "Queued";
  }

  function renderActivityDetails(run) {
    const trace = run.tool_trace || [];
    if (!trace.length && !(run.activity || []).length) return "";
    const steps = (run.activity || []).length ? run.activity : buildActivityFromTrace(trace);
    const items = steps
      .map(
        (s) =>
          `<li class="activity-step activity-${s.status}"><span>${escapeHtml(s.label)}</span></li>`
      )
      .join("");
    return `<details class="run-activity">
      <summary>Activity · ${steps.length} step${steps.length === 1 ? "" : "s"}</summary>
      <ol class="run-activity-steps">${items}</ol>
    </details>`;
  }

  function renderRunCard(run) {
    const status = run.status || "complete";
    const meta = [run.engine, run.files_changed?.length ? `${run.files_changed.length} file(s)` : ""]
      .filter(Boolean)
      .join(" · ");
    const replyHtml = run.reply
      ? `<div class="run-reply">${renderMarkdownLite(run.reply)}</div>`
      : status === "running"
        ? `<p class="run-pending muted">Working on your request…</p>`
        : "";
    const errorHtml =
      status === "error" && run.reply
        ? `<div class="run-error">${renderMarkdownLite(friendlyAgentError(run.reply))}</div>`
        : "";
    const footer =
      run.cursor_url || meta
        ? `<div class="run-footer">
            ${meta ? `<span class="muted run-meta">${escapeHtml(meta)}</span>` : ""}
            ${run.cursor_url ? `<a href="${escapeHtml(run.cursor_url)}" target="_blank" rel="noopener" class="run-link">Open in Cursor</a>` : ""}
          </div>`
        : "";
    return `<article class="agent-run agent-run-${status}" data-run-id="${escapeHtml(run.id)}">
      <header class="run-header">
        <span class="run-status-pill run-pill-${status}">${runStatusLabel(status)}</span>
        <p class="run-prompt">${escapeHtml(run.userMessage)}</p>
      </header>
      ${status === "error" ? errorHtml : replyHtml}
      ${status !== "running" ? renderActivityDetails(run) : ""}
      ${footer}
    </article>`;
  }

  function renderRuns() {
    const box = $("#studio-agent-messages");
    if (!box) return;
    if (!state.runs.length) {
      const hint = state.cursorAvailable
        ? "Describe a task once. The agent runs tools in the background and returns a single structured answer."
        : "Add CURSOR_API_KEY to .env for the real Cursor agent (see .env.example).";
      box.innerHTML = `<div class="agent-welcome">
        <p>${hint}</p>
        <p class="muted">Tool steps and file edits appear in the sidebar - not as chat spam.</p>
      </div>`;
      renderActivityList([], { emptyText: "Steps appear here while the agent works." });
      return;
    }
    box.innerHTML = state.runs.map((run) => renderRunCard(run)).join("");
    box.scrollTop = box.scrollHeight;
    const active = state.runs.find((r) => r.id === state.activeRunId);
    renderActivityList(active?.activity || state.runs[state.runs.length - 1]?.activity || []);
  }

  function updateActiveRunUI(run) {
    const card = document.querySelector(`[data-run-id="${run.id}"]`);
    if (card) {
      const pending = card.querySelector(".run-pending");
      if (pending && run.statusMessage) pending.textContent = run.statusMessage;
    }
    if (run.id === state.activeRunId) {
      renderActivityList(run.activity || []);
      setAgentStatusBar(
        run.statusMessage || `Running · ${(run.activity || []).length} step(s)`,
        "info"
      );
    }
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderMarkdownLite(text) {
    return escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");
  }

  async function pollStream(streamKey, run) {
    let offset = 0;

    return new Promise((resolve, reject) => {
      const tick = async () => {
        try {
          const data = await api(`/api/cursor/stream/${encodeURIComponent(streamKey)}?offset=${offset}`);
          offset = data.next_offset || offset;
          for (const evt of data.events || []) {
            ingestStreamEvent(run, evt);
            updateActiveRunUI(run);
          }
          if (data.done && data.result) {
            clearInterval(state.pollTimer);
            state.pollTimer = null;
            resolve(data.result);
            return;
          }
          if (data.done && !data.result) {
            const errEvt = (data.events || []).find((e) => e.type === "error");
            clearInterval(state.pollTimer);
            reject(new Error(errEvt?.data?.message || "Cursor run failed"));
          }
        } catch (err) {
          clearInterval(state.pollTimer);
          reject(err);
        }
      };
      state.pollTimer = setInterval(tick, 900);
      tick();
    });
  }

  async function sendMessage(text, { continueTask = false } = {}) {
    if (state.busy) return;
    const msg = (text || "").trim() || (continueTask ? "Continue from where you left off." : "");
    if (!msg) return;

    state.busy = true;
    const btn = $("#studio-agent-send");
    const contBtn = $("#studio-agent-continue");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Working…";
    }
    if (contBtn) contBtn.disabled = true;

    const run = {
      id: newRunId(),
      userMessage: msg,
      status: "running",
      reply: "",
      tool_trace: [],
      activity: [],
      engine: "",
      cursor_url: "",
      files_changed: [],
      statusMessage: "Starting agent…",
    };
    state.runs.push(run);
    state.activeRunId = run.id;
    renderRuns();
    updateActiveRunUI(run);
    if (!continueTask) $("#studio-agent-input").value = "";
    saveSession();

    try {
      const context_scope = $("#studio-agent-context")?.value || state.contextScope || "system";
      const setting_sources = $("#studio-agent-settings")?.value || state.settingSources || "all";
      state.contextScope = context_scope;
      state.settingSources = setting_sources;

      const useStream = state.cursorAvailable;

      const body = {
        message: msg,
        context_scope,
        setting_sources,
        cursor_agent_id: state.cursorAgentId,
        engine: "auto",
        stream: useStream,
      };

      let result;
      if (useStream) {
        run.engine = "Cursor Agent";
        run.statusMessage = "Connected to Cursor…";
        updateActiveRunUI(run);
        const started = await api("/api/agent/chat", { method: "POST", body: JSON.stringify(body) });
        result = await pollStream(started.stream_key, run);
      } else {
        run.statusMessage = "Running tools…";
        updateActiveRunUI(run);
        result = await api("/api/agent/chat", { method: "POST", body: JSON.stringify(body) });
      }
      applyResult(run, result);
      run.status = "complete";
    } catch (err) {
      run.status = "error";
      run.reply = friendlyAgentError(err);
    } finally {
      state.busy = false;
      state.activeRunId = null;
      run.statusMessage = "";
      if (btn) {
        btn.disabled = false;
        btn.textContent = "Send";
      }
      if (contBtn) contBtn.disabled = false;
      setAgentStatusBar(
        run.status === "complete"
          ? run.files_changed?.length
            ? `Complete · ${run.files_changed.length} file(s) updated`
            : "Complete"
          : run.status === "error"
            ? "Run failed"
            : "",
        run.status === "error" ? "error" : "success"
      );
      setTimeout(() => setAgentStatusBar(""), run.status === "error" ? 6000 : 3500);
      renderRuns();
      saveSession();
      loadSecretsPanel().catch(console.error);
      if (window.refreshTemplates) await window.refreshTemplates();
    }
  }

  function applyResult(run, result) {
    run.reply = result.reply || "";
    run.tool_trace = result.tool_trace || [];
    if (!run.activity.length && run.tool_trace.length) {
      run.activity = buildActivityFromTrace(run.tool_trace);
    } else {
      run.activity.forEach((s) => {
        if (s.status === "running") s.status = "done";
      });
    }
    run.engine = [result.engine, result.context_scope, result.setting_sources].filter(Boolean).join(" · ");
    run.cursor_url = result.cursor_url;
    if (result.cursor_agent_id) state.cursorAgentId = result.cursor_agent_id;
    if (result.files_changed?.length) {
      run.files_changed = result.files_changed;
      for (const f of result.files_changed) {
        if (!state.fileChanges.includes(f)) state.fileChanges.push(f);
      }
      renderFileChanges();
      if (window.showToast) window.showToast(`Done · ${result.files_changed.length} file(s) changed`);
    }
  }

  async function clearChat() {
    const ok = window.showStudioModal
      ? await window.showStudioModal({
          title: "Clear agent history",
          body: "Start a fresh session? Current runs and the Cursor agent thread will be reset.",
          confirmLabel: "Clear history",
          cancelLabel: "Keep",
          danger: true,
        })
      : confirm("Clear chat and start a new Cursor agent session?");
    if (!ok) return;
    state.runs = [];
    state.cursorAgentId = null;
    setAgentStatusBar("");
    saveSession();
    renderRuns();
  }

  function renderFileChanges() {
    const list = $("#studio-agent-files");
    if (!list) return;
    list.innerHTML = state.fileChanges.length
      ? state.fileChanges
          .slice(-25)
          .reverse()
          .map((f) => `<li><code>${escapeHtml(f)}</code></li>`)
          .join("")
      : "<li>Changes appear after tool runs (local) or sync from GitHub (cloud).</li>";
  }

  function renderTools(cfg) {
    const list = $("#studio-agent-tools");
    if (!list) return;
    if (cfg?.cursor?.available) {
      list.innerHTML = `<li><strong>Cursor Agent</strong> - read/write files, terminal, MCP, subagents, rules</li>`;
      return;
    }
    list.innerHTML = (cfg?.studio_agent_tools || [])
      .slice(0, 12)
      .map((t) => `<li><code>${escapeHtml(t)}</code></li>`)
      .join("");
  }

  function renderChips() {
    const row = $("#studio-agent-chips");
    if (!row) return;
    row.innerHTML = "";
    for (const ex of EXAMPLES) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip";
      btn.textContent = ex;
      btn.addEventListener("click", () => {
        $("#studio-agent-input").value = ex;
        $("#studio-agent-input").focus();
      });
      row.appendChild(btn);
    }
  }

  async function api(path, options) {
    const fn = window.api;
    if (fn) return fn(path, options);
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
      ...options,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  }

  function updateContextHint() {
    const hint = $("#studio-agent-context-hint");
    if (!hint || !state.contextMeta) return;
    const scope = $("#studio-agent-context")?.value || state.contextScope;
    const sys = (state.contextMeta.system_scopes || []).find((s) => s.id === scope);
    const site = (state.contextMeta.sites || []).find((s) => s.id === scope);
    hint.textContent = sys?.description || (site ? `Site playbook, locations, and DNA for ${site.label}.` : "");
  }

  function renderContextSelects(meta) {
    state.contextMeta = meta;
    const ctxSel = $("#studio-agent-context");
    const setSel = $("#studio-agent-settings");
    if (!ctxSel) return;

    ctxSel.innerHTML = "";
    const sysGroup = document.createElement("optgroup");
    sysGroup.label = "System";
    for (const s of meta.system_scopes || []) {
      const o = document.createElement("option");
      o.value = s.id;
      o.textContent = s.label;
      sysGroup.appendChild(o);
    }
    ctxSel.appendChild(sysGroup);

    const siteGroup = document.createElement("optgroup");
    siteGroup.label = "Sites";
    for (const s of meta.sites || []) {
      const o = document.createElement("option");
      o.value = s.id;
      o.textContent = s.label;
      siteGroup.appendChild(o);
    }
    ctxSel.appendChild(siteGroup);
    ctxSel.value = state.contextScope || meta.default_scope || "system";

    if (setSel) {
      setSel.innerHTML = "";
      for (const s of meta.setting_sources || []) {
        const o = document.createElement("option");
        o.value = s.id;
        o.textContent = s.label;
        o.title = s.hint || "";
        setSel.appendChild(o);
      }
      setSel.value = state.settingSources || meta.default_setting_sources || "all";
    }
    updateContextHint();
  }

  function renderSecretsPanel(status) {
    const panel = $("#studio-secrets-panel");
    const saveBtn = $("#studio-secrets-save");
    if (!panel) return;

    const rows = [...(status?.global || []), ...(status?.sites || [])];
    if (!rows.length) {
      panel.innerHTML = "<p class='secrets-empty'>No secret fields configured.</p>";
      if (saveBtn) saveBtn.hidden = true;
      return;
    }

    const globalHtml = (status.global || [])
      .map((f) => renderSecretField(f))
      .join("");
    const siteHtml = (status.sites || [])
      .map((f) => renderSecretField(f))
      .join("");

    panel.innerHTML = `
      ${globalHtml ? `<div class="secrets-group"><h4>Studio</h4>${globalHtml}</div>` : ""}
      ${siteHtml ? `<div class="secrets-group"><h4>WordPress MCP</h4>${siteHtml}</div>` : ""}
    `;

    if (saveBtn) saveBtn.hidden = false;
  }

  function renderSecretField(field) {
    const configured = field.configured ? " configured" : "";
    const preview = field.preview ? ` · ${escapeHtml(field.preview)}` : "";
    return `
      <div class="secrets-field${configured}" data-key="${escapeHtml(field.key)}">
        <label for="secret-${escapeHtml(field.key)}">${escapeHtml(field.label)}${preview}</label>
        <input id="secret-${escapeHtml(field.key)}" type="password" autocomplete="off"
          placeholder="${field.configured ? "Leave blank to keep current" : "Paste value"}"
          data-key="${escapeHtml(field.key)}" />
        ${field.hint ? `<span class="hint">${escapeHtml(field.hint)}</span>` : ""}
      </div>`;
  }

  async function loadSecretsPanel() {
    try {
      const status = await api("/api/secrets/status");
      renderSecretsPanel(status);
    } catch (err) {
      const panel = $("#studio-secrets-panel");
      if (panel) panel.textContent = `Secrets unavailable: ${err.message}`;
    }
  }

  async function saveSecretsPanel() {
    const inputs = document.querySelectorAll("#studio-secrets-panel input[data-key]");
    const updates = {};
    inputs.forEach((input) => {
      const val = input.value.trim();
      if (val) updates[input.dataset.key] = val;
    });
    if (!Object.keys(updates).length) {
      if (window.showToast) window.showToast("Enter at least one secret to save");
      return;
    }
    const btn = $("#studio-secrets-save");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Saving…";
    }
    try {
      const result = await api("/api/secrets", { method: "POST", body: JSON.stringify({ secrets: updates }) });
      renderSecretsPanel(result.status);
      inputs.forEach((input) => {
        input.value = "";
      });
      if (window.showToast) window.showToast(`Saved ${result.saved?.length || 0} secret(s)`);
    } catch (err) {
      if (window.showToast) window.showToast(err.message);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = "Save secrets";
      }
    }
  }

  async function initStudioAgentView() {
    let cfg;
    let contexts = DEFAULT_CONTEXTS;
    try {
      cfg = await api("/api/agent/config");
      if (cfg.contexts) {
        contexts = cfg.contexts;
      } else {
        try {
          contexts = await api("/api/agent/contexts");
        } catch (_) {
          /* use DEFAULT_CONTEXTS */
        }
      }
    } catch (err) {
      console.error("Agent config load failed:", err);
      cfg = { has_api_key: false, cursor: { available: false } };
    }

    state.cursorAvailable = cfg.cursor?.available;
    state.engine = cfg.default_engine || "anthropic";
    renderContextSelects(contexts);

    const badge = $("#studio-agent-badge");
    if (badge) {
      if (cfg.cursor?.available) {
        const rt = cfg.cursor.runtime || "auto";
        const loc = cfg.cursor.local_sdk_installed ? "local+cloud" : "cloud API";
        const ref = cfg.cursor.github_ref ? ` · ${cfg.cursor.github_ref}` : "";
        badge.textContent = `Cursor Agent · ${rt} · ${loc}${ref}`;
        badge.className = "badge approved";
      } else {
        badge.textContent = cfg.has_api_key ? `${cfg.model_label} fallback` : "No API keys";
        badge.className = cfg.has_api_key ? "badge review" : "badge draft";
      }
    }

    renderTools(cfg);
    renderChips();
    renderFileChanges();
    renderRuns();
    loadSecretsPanel().catch(console.error);

    const disabled = !cfg.cursor?.available && !cfg.has_api_key;
    $("#studio-agent-send")?.toggleAttribute("disabled", disabled);
    $("#studio-agent-continue")?.toggleAttribute("disabled", disabled);
  }

  function bindContextControls() {
    if ($("#studio-agent-context")?.dataset.bound) return;
    renderContextSelects(DEFAULT_CONTEXTS);
    $("#studio-agent-context")?.addEventListener("change", () => {
      state.contextScope = $("#studio-agent-context")?.value || "system";
      updateContextHint();
      saveSession();
    });
    $("#studio-agent-settings")?.addEventListener("change", () => {
      state.settingSources = $("#studio-agent-settings")?.value || "all";
      saveSession();
    });
    if ($("#studio-agent-context")) $("#studio-agent-context").dataset.bound = "1";
  }

  async function refreshAgentContexts() {
    try {
      const contexts = await api("/api/agent/contexts");
      renderContextSelects(contexts);
    } catch (_) {
      /* ignore */
    }
  }

  function bindEvents() {
    $("#studio-agent-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      sendMessage($("#studio-agent-input")?.value || "").catch(console.error);
    });
    $("#studio-agent-continue")?.addEventListener("click", () => {
      sendMessage("", { continueTask: true }).catch(console.error);
    });
    $("#studio-agent-clear")?.addEventListener("click", () => clearChat().catch(console.error));
    $("#studio-secrets-save")?.addEventListener("click", () => saveSecretsPanel().catch(console.error));
    $("#studio-agent-input")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        sendMessage($("#studio-agent-input").value).catch(console.error);
      }
    });
  }

  function patchSetView() {
    const orig = window.setView;
    if (!orig || orig.__studioAgent) return;
    window.setView = function (view) {
      orig(view);
      if (view === "studio-agent") initStudioAgentView().catch(console.error);
    };
    window.setView.__studioAgent = true;
  }

  function init() {
    loadSession();
    bindEvents();
    bindContextControls();
    patchSetView();
    if (document.querySelector(".nav-btn[data-view='studio-agent']")?.classList.contains("active")) {
      initStudioAgentView().catch(console.error);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.loadSecretsPanel = loadSecretsPanel;
  window.refreshAgentContexts = refreshAgentContexts;
})();
