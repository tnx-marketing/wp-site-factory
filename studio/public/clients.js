/**
 * Clients hub - multi-site WordPress client management.
 */
(function () {
  const $ = (sel) => document.querySelector(sel);

  const state = {
    clients: [],
    activeId: null,
    detail: null,
    health: null,
    wordpress: null,
  };

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function phaseBadge(phase) {
    const labels = { active: "Active", onboarding: "Setup", new: "New" };
    const cls = phase === "active" ? "approved" : phase === "onboarding" ? "review" : "draft";
    return `<span class="badge ${cls}">${escapeHtml(labels[phase] || phase || "new")}</span>`;
  }

  function authLabel(source) {
    if (source === "cursor_mcp") return "Cursor MCP (.cursor/mcp.json)";
    if (source === "env") return "MCP credentials (.env)";
    return "MCP";
  }

  function connectionPill(c) {
    if (!c.secrets_configured) {
      return `<span class="conn-pill conn-needs">Needs WordPress password</span>`;
    }
    return `<span class="conn-pill conn-ok">${escapeHtml(authLabel(c.auth_source))} connected</span>`;
  }

  function connectionSummary(c) {
    if (c.secrets_configured) {
      return `${c.shot_count || 0} shots · ${authLabel(c.auth_source)}`;
    }
    return `${c.shot_count || 0} shots · Paste app password in Site secrets`;
  }

  function renderClientList() {
    const list = $("#clients-list");
    if (!list) return;
    list.innerHTML = "";
    for (const c of state.clients) {
      const item = document.createElement("button");
      item.type = "button";
      item.className = `client-row${state.activeId === c.id ? " active" : ""}`;
      item.innerHTML = `
        <div class="client-row-head">
          <strong>${escapeHtml(c.name)}</strong>
          ${phaseBadge(c.phase)}
        </div>
        <p class="client-row-url">${escapeHtml(c.url || c.id)}</p>
        <div class="client-row-foot">
          ${connectionPill(c)}
          <span class="client-row-meta">${escapeHtml(connectionSummary(c))}</span>
        </div>`;
      item.addEventListener("click", () => selectClient(c.id));
      list.appendChild(item);
    }
  }

  function renderOnboardingSteps(steps) {
    if (!steps?.length) return "";
    return `<ul class="onboard-steps">${steps
      .map((s) => {
        const cls = s.done ? "done" : "pending";
        const mark = s.done ? "done" : "pending";
        return `<li class="${cls}"><span class="step-mark ${mark}" aria-hidden="true"></span><span class="step-label">${escapeHtml(s.label)}</span></li>`;
      })
      .join("")}</ul>`;
  }

  function renderHealth(health) {
    if (!health?.checks?.length) {
      return "<p class='client-hint'>Run health check to verify WordPress REST and MCP.</p>";
    }
    return `<ul class="health-checks">${health.checks
      .map((c) => {
        const cls = c.ok ? "ok" : "fail";
        return `<li class="${cls}"><span class="health-mark ${cls}" aria-hidden="true"></span><span><strong>${escapeHtml(c.label)}</strong><span class="health-detail">${escapeHtml(c.detail || "")}</span></span></li>`;
      })
      .join("")}</ul>`;
  }

  function renderWordPressStack(wp) {
    if (!wp?.live) {
      return `<p class="client-hint">${escapeHtml(wp?.error || "Connect WordPress credentials to load the live stack.")}</p>`;
    }
    const theme = wp.live.active_theme;
    const plugins = wp.live.plugins || [];
    const local = wp.local_plugins || [];
    return `
      <div class="wp-stack">
        <p class="wp-stack-line"><strong>Active theme</strong> ${escapeHtml(theme?.name || theme?.stylesheet || "unknown")}</p>
        <p class="wp-stack-line"><strong>Plugins</strong> ${plugins.length} installed</p>
        <ul class="compact-list">${plugins
          .slice(0, 12)
          .map((p) => `<li><code>${escapeHtml(p.slug)}</code> <span class="health-detail">${escapeHtml(p.status || "")}</span></li>`)
          .join("")}</ul>
        <p class="wp-stack-line"><strong>Local workspace</strong></p>
        <ul class="compact-list">${local.length ? local.map((p) => `<li><code>${escapeHtml(p.path)}</code></li>`).join("") : "<li class='client-hint'>Scaffold plugins to create a local plugin folder.</li>"}</ul>
      </div>`;
  }

  function connectionBanner(ob) {
    if (!ob.secrets_configured) {
      return `<div class="client-banner client-banner-warn">
        <strong>Not connected yet.</strong> Create a WordPress application password, then paste it in
        <button type="button" class="link-btn" id="client-secrets-inline">Site secrets</button> (Cursor Agent tab).
      </div>`;
    }
    const via = ob.auth_source === "cursor_mcp"
      ? "Loaded from <code>.cursor/mcp.json</code> - the same MCP config Cursor uses."
      : "Loaded from MCP credentials in <code>.env</code> (synced from Cursor MCP or Site secrets).";
    return `<div class="client-banner client-banner-ok"><strong>MCP connected.</strong> ${via}</div>`;
  }

  function renderDetail() {
    const panel = $("#clients-detail");
    if (!panel) return;
    const d = state.detail;
    if (!d) {
      panel.innerHTML = "<p class='client-hint'>Select a client or register a new WordPress site.</p>";
      return;
    }
    const ob = d.onboarding || {};
    const caps = (d.capabilities || [])
      .map((c) => `<span class="cap-chip">${escapeHtml(c.replace(/_/g, " "))}</span>`)
      .join("");

    panel.innerHTML = `
      ${connectionBanner(ob)}
      <div class="client-detail-head">
        <div>
          <h2>${escapeHtml(ob.name || d.site?.name)} ${phaseBadge(ob.phase)}</h2>
          <p class="client-subline"><a href="${escapeHtml(d.site?.url)}" target="_blank" rel="noopener">${escapeHtml(d.site?.url)}</a></p>
          <p class="client-subline">MCP server: <code>${escapeHtml(d.site?.mcp_server || "")}</code> · Style: <code>${escapeHtml(ob.style_id || "not assigned")}</code></p>
        </div>
        <div class="client-actions">
          <button type="button" class="btn-sm" id="client-secrets-btn">Site secrets</button>
          <button type="button" class="btn-sm" id="client-health-btn">Health check</button>
          <button type="button" class="btn-sm" id="client-scaffold-btn">Scaffold plugins</button>
          <button type="button" class="btn-sm btn-create" id="client-agent-btn">Open in Cursor Agent</button>
        </div>
      </div>

      <div class="client-panels">
        <section class="client-panel">
          <h3>Setup checklist</h3>
          ${renderOnboardingSteps(ob.steps)}
        </section>

        <section class="client-panel">
          <h3>Connection health</h3>
          <div id="client-health-out">${renderHealth(state.health)}</div>
        </section>

        <section class="client-panel client-panel-wide">
          <h3>WordPress stack</h3>
          <div id="client-wp-out">${renderWordPressStack(state.wordpress)}</div>
          <form id="client-new-plugin-form" class="inline-form">
            <input type="text" id="client-plugin-slug" placeholder="plugin-slug" required />
            <input type="text" id="client-plugin-name" placeholder="Plugin name (optional)" />
            <button type="submit" class="btn-sm">New plugin stub</button>
          </form>
        </section>

        <section class="client-panel client-panel-wide">
          <h3>What you can build</h3>
          <div class="cap-chip-row">${caps}</div>
          <ul class="capabilities-list">
            <li>Design full pages in Shots, deploy to Elementor</li>
            <li>Custom plugins in <code>sites/${escapeHtml(d.site?.id)}/wordpress/plugins/</code></li>
            <li>Mu-plugin REST via <code>${escapeHtml(d.site?.mu_plugin_namespace || "thainexus/v1")}</code></li>
            <li>Rank Math SEO, redirects, llms.txt via REST + Cursor Agent</li>
          </ul>
        </section>
      </div>`;

    $("#client-health-btn")?.addEventListener("click", () => runHealth(state.activeId));
    $("#client-secrets-btn")?.addEventListener("click", openSecrets);
    $("#client-secrets-inline")?.addEventListener("click", openSecrets);
    $("#client-scaffold-btn")?.addEventListener("click", () => scaffoldClient(state.activeId));
    $("#client-agent-btn")?.addEventListener("click", () => openInAgent(state.activeId));
    $("#client-new-plugin-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      createPlugin(state.activeId);
    });
  }

  function openSecrets() {
    if (window.setView) window.setView("studio-agent");
    if (window.loadSecretsPanel) window.loadSecretsPanel().catch(console.error);
  }

  async function loadClients() {
    const data = await api("/api/clients");
    state.clients = data.clients || [];
    renderClientList();
  }

  async function selectClient(id) {
    state.activeId = id;
    state.health = null;
    renderClientList();
    state.detail = await api(`/api/clients/${encodeURIComponent(id)}`);
    try {
      state.wordpress = await api(`/api/clients/${encodeURIComponent(id)}/wordpress`);
    } catch {
      state.wordpress = null;
    }
    renderDetail();
    const client = state.clients.find((c) => c.id === id);
    if (client?.secrets_configured) {
      await runHealth(id, { quiet: true });
    }
  }

  async function runHealth(id, { quiet = false } = {}) {
    if (!id) return;
    const out = $("#client-health-out");
    if (out) out.innerHTML = "<p class='client-hint'>Checking WordPress and MCP…</p>";
    try {
      state.health = await api(`/api/clients/${encodeURIComponent(id)}/health`);
      if (out) out.innerHTML = renderHealth(state.health);
      await loadClients();
      if (!quiet && window.showToast) {
        window.showToast(state.health.ok ? "All checks passed" : `Status: ${state.health.status}`);
      }
    } catch (err) {
      if (out) out.innerHTML = `<p class="client-hint">${escapeHtml(err.message)}</p>`;
    }
  }

  async function scaffoldClient(id) {
    if (!id) return;
    try {
      await api(`/api/clients/${encodeURIComponent(id)}/scaffold`, { method: "POST", body: "{}" });
      if (window.showToast) window.showToast("WordPress workspace scaffolded");
      await selectClient(id);
    } catch (err) {
      alert(err.message);
    }
  }

  async function createPlugin(id) {
    const slug = $("#client-plugin-slug")?.value?.trim();
    const name = $("#client-plugin-name")?.value?.trim();
    if (!slug) return;
    try {
      await api(`/api/clients/${encodeURIComponent(id)}/plugins`, {
        method: "POST",
        body: JSON.stringify({ slug, name: name || undefined }),
      });
      if (window.showToast) window.showToast(`Plugin ${slug} created`);
      await selectClient(id);
    } catch (err) {
      alert(err.message);
    }
  }

  function openInAgent(siteId) {
    if (window.setView) window.setView("studio-agent");
    const ctx = document.querySelector("#studio-agent-context");
    if (ctx) {
      ctx.value = siteId;
      ctx.dispatchEvent(new Event("change"));
    }
    const input = document.querySelector("#studio-agent-input");
    if (input) {
      input.value = `Work on client ${siteId}: audit WordPress stack, build pages, and extend custom plugins as needed.`;
      input.focus();
    }
  }

  async function registerClient(e) {
    e.preventDefault();
    const url = $("#client-register-url")?.value?.trim();
    const name = $("#client-register-name")?.value?.trim();
    const siteId = $("#client-register-id")?.value?.trim();
    if (!url) return;
    const btn = $("#client-register-btn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Registering…";
    }
    try {
      const result = await api("/api/sites/register", {
        method: "POST",
        body: JSON.stringify({ url, name: name || undefined, site_id: siteId || undefined }),
      });
      if (window.showToast) window.showToast(result.created ? `Registered ${result.site_id}` : result.message);
      $("#client-register-form")?.reset();
      await loadClients();
      if (result.site_id) await selectClient(result.site_id);
      if (window.refreshAgentContexts) window.refreshAgentContexts();
      if (window.loadSecretsPanel) window.loadSecretsPanel().catch(console.error);
    } catch (err) {
      alert(err.message);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = "Register client";
      }
    }
  }

  function bindRegisterForm() {
    $("#client-register-form")?.addEventListener("submit", (e) => registerClient(e).catch(console.error));
  }

  async function initClientsView() {
    bindRegisterForm();
    await loadClients();
    if (state.clients.length && !state.activeId) {
      await selectClient(state.clients[0].id);
    } else {
      renderDetail();
    }
  }

  window.initClientsView = initClientsView;
  window.refreshClients = loadClients;
})();
