const state = {
  templates: [],
  sites: [],
  styles: [],
  registry: {},
  activeTemplate: null,
  activeStyle: null,
  activeSite: null,
  styleTab: "assist",
  viewport: "desktop",
  siteFilter: "",
  statusFilter: "",
  studioConfig: null,
  adminMode: false,
  publishKey: localStorage.getItem("studio_publish_key") || "",
};

const VIEWPORTS = {
  desktop: { width: 1440, label: "Desktop" },
  tablet: { width: 768, label: "Tablet" },
  mobile: { width: 390, label: "Mobile" },
};

const $ = (sel) => document.querySelector(sel);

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
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function statusBadge(status) {
  const label = status || "draft";
  return `<span class="badge ${label}">${label}</span>`;
}

/* ---------- Gallery ---------- */

function renderTemplates() {
  const grid = $("#template-grid");
  const empty = $("#empty-state");
  let rows = [...state.templates];
  if (state.siteFilter) rows = rows.filter((t) => t.site_id === state.siteFilter);
  if (state.statusFilter) rows = rows.filter((t) => (t.status || "draft") === state.statusFilter);

  grid.innerHTML = "";
  if (!rows.length) {
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");

  for (const t of rows) {
    const card = document.createElement("article");
    card.className = "card";
    card.innerHTML = `
      <div class="card-thumb">
        <div class="card-thumb-scaler">
          <iframe src="/preview/${t.id}" loading="lazy" title="${escapeHtml(t.title)}"></iframe>
        </div>
      </div>
      <div class="card-body">
        <h3>${escapeHtml(t.title)}</h3>
        <div class="meta-row">
          <span>${escapeHtml(t.site_id)}${t.style_id ? ` · ${t.style_id}` : ""}</span>
          ${statusBadge(t.status)}
        </div>
        <div class="meta-row" style="margin-top:8px">
          <span>${t.open_comments || 0} open comments</span>
          <button type="button" class="card-delete btn-danger-text" data-delete="${escapeHtml(t.id)}" title="Delete shot">Delete</button>
        </div>
      </div>`;
    card.addEventListener("click", () => openCanvas(t.id));
    card.querySelector("[data-delete]")?.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteTemplate(t.id, t.title);
    });
    grid.appendChild(card);
  }
}

function renderTopbarFilters() {
  const el = $("#topbar-actions");
  el.innerHTML = `
    <label class="filter">
      <span>Site</span>
      <select id="site-filter"><option value="">All sites</option></select>
    </label>
    <label class="filter">
      <span>Status</span>
      <select id="status-filter">
        <option value="">Any</option>
        <option value="draft">Draft</option>
        <option value="review">In review</option>
        <option value="approved">Approved</option>
      </select>
    </label>`;
  const filter = $("#site-filter");
  for (const site of state.sites) {
    const opt = document.createElement("option");
    opt.value = site.id;
    opt.textContent = site.name;
    filter.appendChild(opt);
  }
  filter.value = state.siteFilter;
  $("#status-filter").value = state.statusFilter;
  filter.addEventListener("change", (e) => {
    state.siteFilter = e.target.value;
    renderTemplates();
  });
  $("#status-filter").addEventListener("change", (e) => {
    state.statusFilter = e.target.value;
    renderTemplates();
  });
}

/* ---------- Canvas preview ---------- */

function setViewport(vp) {
  state.viewport = vp;
  $("#device-shell").dataset.viewport = vp;
  document.querySelectorAll(".vp-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.viewport === vp);
  });
}

async function openCanvas(id) {
  const data = await api(`/api/templates/${id}`);
  state.activeTemplate = data;
  $("#canvas-overlay").classList.remove("hidden");
  $("#canvas-title").textContent = data.title;
  $("#canvas-site").textContent = `${data.site_id}${data.style_id ? ` · ${data.style_id}` : ""}`;
  $("#canvas-status").value = data.status || "draft";
  $("#canvas-frame").src = `/preview/${id}?t=${Date.now()}`;
  setViewport("desktop");
  fillSectionSelect(data.sections, "#canvas-comment-section");
  renderComments(data.comments || [], "#canvas-comment-list");
  fillDeployFields(data);
  mountCanvasRedesign(data);
  document.body.style.overflow = "hidden";
}

function collectDeployPayload() {
  const pageMode = $("#deploy-page-mode")?.value || "existing";
  const postId = parseInt($("#deploy-post-id")?.value, 10);
  const deploy = {
    page_mode: pageMode,
    slug: $("#deploy-slug")?.value.trim() || undefined,
    canonical_path: $("#deploy-canonical")?.value.trim() || undefined,
    seo: {
      title: $("#deploy-seo-title")?.value.trim(),
      description: $("#deploy-seo-desc")?.value.trim(),
      focus_keyword: $("#deploy-seo-keyword")?.value.trim(),
    },
  };
  if (pageMode === "existing" && postId) deploy.post_id = postId;
  if (pageMode === "new") {
    deploy.new_page = {
      title: $("#deploy-new-title")?.value.trim() || undefined,
      slug: deploy.slug,
    };
  }
  Object.keys(deploy.seo).forEach((k) => {
    if (!deploy.seo[k]) delete deploy.seo[k];
  });
  if (!Object.keys(deploy.seo).length) delete deploy.seo;
  return deploy;
}

function refreshPublishUi() {
  const admin = state.adminMode;
  $("#deploy-submit-btn")?.classList.toggle("hidden", admin);
  $("#deploy-apply-btn")?.classList.toggle("hidden", !admin);
  $("#deploy-admin-hint")?.classList.toggle("hidden", admin);
  const approvedOpt = $("#canvas-status")?.querySelector('option[value="approved"]');
  if (approvedOpt) approvedOpt.disabled = !admin;
}

function fillDeployFields(data) {
  const d = data.deploy || {};
  const approval = data.approval || {};
  if ($("#deploy-page-mode")) $("#deploy-page-mode").value = d.page_mode || "existing";
  $("#deploy-post-id").value = d.post_id || "";
  $("#deploy-new-title").value = d.new_page?.title || data.title || "";
  $("#deploy-slug").value = d.slug || "";
  $("#deploy-canonical").value = d.canonical_path || "";
  $("#deploy-seo-title").value = d.seo?.title || "";
  $("#deploy-seo-keyword").value = d.seo?.focus_keyword || "";
  $("#deploy-seo-desc").value = d.seo?.description || "";
  $("#deploy-review-note").value = approval.note || "";
  const isNew = (d.page_mode || "") === "new";
  $("#deploy-existing-fields")?.classList.toggle("hidden", isNew);
  $("#deploy-new-fields")?.classList.toggle("hidden", !isNew);
  const linkEl = $("#deploy-live-link");
  let html = "";
  if (approval.submitted_at) html += `Submitted ${escapeHtml(approval.submitted_at)} by ${escapeHtml(approval.submitted_by || "Staff")}<br>`;
  if (d.live_url) html += `Live: <a href="${escapeHtml(d.live_url)}" target="_blank" rel="noopener">${escapeHtml(d.live_url)}</a><br>`;
  if (d.last_deployed_at) html += `Last published ${escapeHtml(d.last_deployed_at)}`;
  linkEl.innerHTML = html || "Not published yet";
  refreshPublishUi();
}

function mountCanvasRedesign(data) {
  mountAiAssistant(document.getElementById("canvas-redesign-mount"), {
    title: "Redesign this shot",
    endpoint: "/api/agent/edit-shot",
    bodyFn: (prompt) => ({ template_id: data.id, prompt }),
    suggestions: [
      "Make the hero headline stronger and more specific",
      "Add a FAQ section before the footer",
      "Tighten copy for mobile readers",
      "Use more mint background bands like Booty Center contact",
    ],
    onSuccess: async () => {
      await openCanvas(data.id);
      await refreshTemplates();
    },
  });
}

async function submitForReview() {
  if (!state.activeTemplate) return;
  const id = state.activeTemplate.id;
  const deploy = collectDeployPayload();
  if (deploy.page_mode === "existing" && !deploy.post_id) {
    alert("Enter the target WordPress post ID, or switch to New page.");
    return;
  }
  if (deploy.page_mode === "new" && !deploy.new_page?.title) {
    alert("Enter a title for the new page.");
    return;
  }
  const btn = $("#deploy-submit-btn");
  btn.disabled = true;
  btn.textContent = "Submitting…";
  try {
    await api(`/api/templates/${id}/submit-review`, {
      method: "POST",
      body: JSON.stringify({
        deploy,
        submitted_by: "Staff",
        note: $("#deploy-review-note")?.value.trim() || "",
      }),
    });
    showToast("Submitted for your approval");
    await openCanvas(id);
    await refreshTemplates();
  } catch (err) {
    alert(err.message || "Submit failed");
  } finally {
    btn.disabled = false;
    btn.textContent = "Submit for approval";
  }
}

async function applyShotOnline() {
  if (!state.activeTemplate) return;
  if (!state.adminMode) {
    alert("Publish is owner-only. Unlock publish in the sidebar footer.");
    return;
  }
  const id = state.activeTemplate.id;
  if (state.activeTemplate.status !== "approved") {
    alert("Set shot status to Approved before publishing.");
    return;
  }
  const deploy = collectDeployPayload();
  const postId = deploy.post_id;
  const target = deploy.page_mode === "new" ? `new page "${deploy.new_page?.title}"` : `page ${postId}`;
  if (deploy.page_mode === "existing" && !postId) {
    alert("Enter the WordPress post ID.");
    return;
  }
  if (!confirm(`Publish this shot to ${target}? This replaces live Elementor content.`)) return;

  const btn = $("#deploy-apply-btn");
  btn.disabled = true;
  btn.textContent = "Publishing…";
  try {
    const result = await api(`/api/templates/${id}/deploy`, {
      method: "POST",
      body: JSON.stringify({
        post_id: postId,
        deploy,
        publish: true,
        publish_key: state.publishKey,
        published_by: "Owner",
      }),
    });
    showToast("Published to WordPress");
    if (result.live_url) window.open(result.live_url, "_blank");
    await openCanvas(id);
    await refreshTemplates();
  } catch (err) {
    alert(err.message || "Publish failed");
  } finally {
    btn.disabled = false;
    btn.textContent = "Publish to WordPress";
  }
}

function closeCanvas() {
  $("#canvas-overlay").classList.add("hidden");
  state.activeTemplate = null;
  document.body.style.overflow = "";
}

async function deleteTemplate(id, title) {
  const label = title || id;
  if (!confirm(`Delete shot "${label}"? This cannot be undone.`)) return;
  await api(`/api/templates/${id}`, { method: "DELETE" });
  if (state.activeTemplate?.id === id) closeCanvas();
  await refreshTemplates();
  showToast("Shot deleted");
}

function fillSectionSelect(sections, sel) {
  const select = $(sel);
  select.innerHTML = '<option value="">Whole page</option>';
  for (const section of sections || []) {
    const opt = document.createElement("option");
    opt.value = section;
    opt.textContent = section;
    select.appendChild(opt);
  }
}

function renderComments(comments, listSel) {
  const list = $(listSel);
  list.innerHTML = "";
  if (!comments.length) {
    list.innerHTML = '<li class="comment"><p>No comments yet.</p></li>';
    return;
  }
  for (const c of comments) {
    const li = document.createElement("li");
    li.className = "comment";
    li.innerHTML = `
      <div class="comment-top">
        <strong>${escapeHtml(c.author)}</strong>
        <span>${escapeHtml(c.section || "whole page")} · ${new Date(c.created_at).toLocaleString()}</span>
      </div>
      <p>${escapeHtml(c.text)}</p>`;
    list.appendChild(li);
  }
}

/* ---------- Design styles ---------- */

async function loadStyles() {
  const data = await api("/api/styles");
  state.styles = data.styles || [];
}

async function renderStylesView() {
  await loadStyles();
  const list = $("#styles-list");
  list.innerHTML = "";
  for (const s of state.styles) {
    const item = document.createElement("div");
    item.className = `style-item${state.activeStyle === s.id ? " active" : ""}`;
    item.innerHTML = `
      <h4>${escapeHtml(s.name)}</h4>
      <p>${s.widget_count} widgets · ${(s.assigned_sites || []).join(", ") || "unassigned"}</p>`;
    item.addEventListener("click", () => selectStyle(s.id));
    list.appendChild(item);
  }

  const assignSite = $("#assign-site");
  const assignStyle = $("#assign-style");
  assignSite.innerHTML = "";
  assignStyle.innerHTML = "";
  for (const site of state.sites) {
    const o = document.createElement("option");
    o.value = site.id;
    o.textContent = site.name;
    assignSite.appendChild(o);
  }
  for (const s of state.styles) {
    const o = document.createElement("option");
    o.value = s.id;
    o.textContent = s.name;
    assignStyle.appendChild(o);
  }

  const reg = await api("/api/registry");
  state.registry = reg;
  const ul = $("#assignments-list");
  ul.innerHTML = "";
  const assignments = reg.site_assignments || {};
  for (const [siteId, styleId] of Object.entries(assignments)) {
    const li = document.createElement("li");
    li.textContent = `${siteId} → ${styleId}`;
    ul.appendChild(li);
  }
}

function showToast(msg) {
  const el = document.createElement("div");
  el.className = "save-toast";
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 2500);
}

function parseJsonSafe(text, fallback) {
  try {
    return JSON.parse(text);
  } catch {
    return fallback;
  }
}

function mountAiAssistant(container, { title, endpoint, bodyFn, suggestions, onSuccess }) {
  const uid = `ai-${Math.random().toString(36).slice(2, 8)}`;
  container.insertAdjacentHTML(
    "afterbegin",
    `
    <div class="ai-assist" id="${uid}">
      <div class="ai-assist-head">
        <h3>${escapeHtml(title)}</h3>
        <span class="badge approved" id="${uid}-badge">Claude Opus 4.8</span>
      </div>
      <div class="ai-assist-messages" id="${uid}-msgs"></div>
      <div class="chips" id="${uid}-chips"></div>
      <form class="ai-assist-form" id="${uid}-form">
        <textarea id="${uid}-input" placeholder="Describe what you want in plain English. Example: Make the main color a brighter pink and soften the body text."></textarea>
        <button type="submit">Apply with Claude</button>
      </form>
    </div>`
  );

  api("/api/agent/config").then((cfg) => {
    const badge = document.getElementById(`${uid}-badge`);
    if (!cfg.has_api_key) {
      badge.textContent = "API key missing";
      badge.className = "badge review";
    } else {
      badge.textContent = cfg.model_label || "Claude Opus 4.8";
    }
  }).catch(() => {});

  const chips = document.getElementById(`${uid}-chips`);
  for (const s of suggestions) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip";
    chip.textContent = s;
    chip.addEventListener("click", () => {
      document.getElementById(`${uid}-input`).value = s;
    });
    chips.appendChild(chip);
  }

  const msgs = document.getElementById(`${uid}-msgs`);
  const form = document.getElementById(`${uid}-form`);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById(`${uid}-input`);
    const prompt = input.value.trim();
    if (!prompt) return;
    const btn = form.querySelector("button");
    btn.disabled = true;
    btn.textContent = "Claude is updating...";

    const userMsg = document.createElement("div");
    userMsg.className = "ai-assist-msg user";
    userMsg.textContent = prompt;
    msgs.appendChild(userMsg);

    try {
      const result = await api(endpoint, {
        method: "POST",
        body: JSON.stringify(bodyFn(prompt)),
      });
      const agentMsg = document.createElement("div");
      agentMsg.className = "ai-assist-msg agent";
      agentMsg.textContent = result.summary || "Done.";
      msgs.appendChild(agentMsg);
      msgs.scrollTop = msgs.scrollHeight;
      input.value = "";
      showToast("Updated");
      if (onSuccess) await onSuccess(result);
    } catch (err) {
      const errMsg = document.createElement("div");
      errMsg.className = "ai-assist-msg agent";
      errMsg.textContent = `Could not apply: ${err.message}`;
      msgs.appendChild(errMsg);
    } finally {
      btn.disabled = false;
      btn.textContent = "Apply with Claude";
    }
  });
}

/* ---------- Style editor ---------- */

async function selectStyle(styleId) {
  state.activeStyle = styleId;
  state.styleTab = state.styleTab || "overview";
  await renderStylesView();
  const style = await api(`/api/styles/${styleId}`);
  renderStyleEditor(style);
}

function renderStyleEditor(style) {
  const detail = $("#style-detail");
  const tab = state.styleTab;
  const colors = style.tokens?.color || {};

  let tabBody = "";
  if (tab === "assist") {
    tabBody = `
      <p class="muted" style="margin-bottom:12px">Tell Claude what to change. No JSON or code needed.</p>
      <div class="token-grid" style="margin-bottom:8px">
        ${Object.entries(colors).map(([k, hex]) =>
          `<div class="token-chip"><div class="swatch" style="background:${hex}"></div>${escapeHtml(k)}</div>`).join("") || "<p class='muted'>No colors yet</p>"}
      </div>
      <div id="style-ai-mount"></div>`;
  } else if (tab === "overview") {
    tabBody = `
      <div class="field"><label>Name</label><input id="style-name" type="text" value="${escapeHtml(style.name || "")}" /></div>
      <div class="field"><label>Description</label><textarea id="style-desc" rows="3">${escapeHtml(style.description || "")}</textarea></div>
      <div class="field"><label>Full tokens (JSON)</label><textarea id="style-tokens-json" class="code" rows="12">${escapeHtml(JSON.stringify(style.tokens || {}, null, 2))}</textarea></div>`;
  } else if (tab === "colors") {
    tabBody = Object.entries(colors)
      .map(
        ([k, hex]) => `
      <div class="color-row" data-token-key="${escapeHtml(k)}">
        <span>${escapeHtml(k)}</span>
        <input type="color" value="${escapeHtml(hex)}" data-color-picker />
        <input type="text" value="${escapeHtml(hex)}" data-color-hex />
      </div>`
      )
      .join("");
    tabBody += `<p class="muted" style="margin-top:12px">Edit hex values, then Save colors.</p>`;
  } else if (tab === "widgets") {
    const widgetEntries = Object.entries(style.widgets || {});
    tabBody = widgetEntries
      .map(
        ([id, w]) => `
      <div class="widget-edit-item" data-widget-id="${escapeHtml(id)}">
        <strong>${escapeHtml(w.name || id)}</strong>
        <span class="muted"> · ${escapeHtml(w.type || "widget")}</span>
        <p class="muted" style="font-size:12px;margin-top:4px">${escapeHtml(w.description || "")}</p>
      </div>`
      )
      .join("");
    tabBody += `
      <div id="widget-editor" class="field" style="margin-top:16px;display:none">
        <label>Widget JSON</label>
        <textarea id="widget-json" class="code" rows="14"></textarea>
        <input type="hidden" id="widget-edit-id" />
        <div class="editor-actions">
          <button type="button" class="btn-save" id="save-widget-btn">Save widget</button>
          <button type="button" class="btn-muted" id="delete-widget-btn">Delete</button>
        </div>
      </div>
      <div class="editor-actions" style="margin-top:12px">
        <button type="button" class="btn-muted" id="add-widget-btn">Add widget</button>
      </div>`;
  }

  detail.innerHTML = `
    <div class="editor-tabs">
      <button class="editor-tab${tab === "assist" ? " active" : ""}" data-stab="assist">Ask Claude</button>
      <button class="editor-tab${tab === "colors" ? " active" : ""}" data-stab="colors">Colors</button>
      <button class="editor-tab${tab === "widgets" ? " active" : ""}" data-stab="widgets">Widgets (${Object.keys(style.widgets || {}).length})</button>
      <button class="editor-tab${tab === "overview" ? " active" : ""}" data-stab="overview">Advanced</button>
    </div>
    <h2 style="margin-bottom:12px">${escapeHtml(style.name)}</h2>
    ${tabBody}
    <div class="editor-actions">
      ${tab === "overview" ? '<button type="button" class="btn-save" id="save-style-btn">Save style</button>' : ""}
      ${tab === "colors" ? '<button type="button" class="btn-save" id="save-colors-btn">Save colors</button>' : ""}
    </div>`;

  if (tab === "assist") {
    const mount = document.getElementById("style-ai-mount");
    mountAiAssistant(mount, {
      title: "Edit this design style",
      endpoint: "/api/agent/edit-style",
      bodyFn: (prompt) => ({ style_id: style.id, prompt }),
      suggestions: [
        "Make the main brand color brighter",
        "Use softer body text for readability",
        "Describe this style as premium and minimal",
        "Make buttons feel more bold and confident",
      ],
      onSuccess: async () => selectStyle(style.id),
    });
  }

  detail.querySelectorAll(".editor-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.styleTab = btn.dataset.stab;
      renderStyleEditor(style);
    });
  });

  detail.querySelectorAll("[data-color-picker]").forEach((picker) => {
    picker.addEventListener("input", (e) => {
      e.target.closest(".color-row").querySelector("[data-color-hex]").value = e.target.value;
    });
  });
  detail.querySelectorAll("[data-color-hex]").forEach((input) => {
    input.addEventListener("input", (e) => {
      const v = e.target.value;
      if (/^#[0-9A-Fa-f]{6}$/.test(v)) {
        e.target.closest(".color-row").querySelector("[data-color-picker]").value = v;
      }
    });
  });

  $("#save-style-btn")?.addEventListener("click", async () => {
    const tokens = parseJsonSafe($("#style-tokens-json").value, style.tokens);
    await api(`/api/styles/${style.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        name: $("#style-name").value.trim(),
        description: $("#style-desc").value.trim(),
        tokens,
      }),
    });
    showToast("Style saved");
    await loadStyles();
    await renderStylesView();
    selectStyle(style.id);
  });

  $("#save-colors-btn")?.addEventListener("click", async () => {
    const tokens = { ...(style.tokens || {}), color: { ...(style.tokens?.color || {}) } };
    detail.querySelectorAll(".color-row").forEach((row) => {
      tokens.color[row.dataset.tokenKey] = row.querySelector("[data-color-hex]").value;
    });
    await api(`/api/styles/${style.id}`, { method: "PATCH", body: JSON.stringify({ tokens }) });
    showToast("Colors saved");
    selectStyle(style.id);
  });

  detail.querySelectorAll(".widget-edit-item").forEach((item) => {
    item.addEventListener("click", () => {
      const wid = item.dataset.widgetId;
      const w = style.widgets[wid];
      detail.querySelectorAll(".widget-edit-item").forEach((el) => el.classList.remove("active"));
      item.classList.add("active");
      const editor = $("#widget-editor");
      editor.style.display = "block";
      $("#widget-edit-id").value = wid;
      $("#widget-json").value = JSON.stringify(w, null, 2);
    });
  });

  $("#save-widget-btn")?.addEventListener("click", async () => {
    const wid = $("#widget-edit-id").value;
    const widget = parseJsonSafe($("#widget-json").value, null);
    if (!widget) return showToast("Invalid widget JSON");
    await api(`/api/styles/${style.id}/widgets/${wid}`, {
      method: "PATCH",
      body: JSON.stringify({ widget }),
    });
    showToast("Widget saved");
    selectStyle(style.id);
  });

  $("#delete-widget-btn")?.addEventListener("click", async () => {
    const wid = $("#widget-edit-id").value;
    if (!wid || !confirm(`Delete widget ${wid}?`)) return;
    await api(`/api/styles/${style.id}/widgets/${wid}`, {
      method: "PATCH",
      body: JSON.stringify({ delete: true }),
    });
    showToast("Widget deleted");
    selectStyle(style.id);
  });

  $("#add-widget-btn")?.addEventListener("click", () => {
    const wid = prompt("Widget id (e.g. button-primary):");
    if (!wid) return;
    const template = {
      type: "misc",
      name: wid,
      description: "",
      html: "<div data-widget=\"" + wid + "\">New widget</div>",
      css: "",
    };
    $("#widget-editor").style.display = "block";
    $("#widget-edit-id").value = wid;
    $("#widget-json").value = JSON.stringify(template, null, 2);
  });
}

/* ---------- Agent ---------- */

function addAgentMessage(text, role = "agent") {
  const box = $("#agent-messages");
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.innerHTML = role === "user" ? escapeHtml(text) : text;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

async function initAgent() {
  const cfg = await api("/api/agent/config");
  const badge = $("#agent-model-badge");
  badge.textContent = cfg.has_api_key ? cfg.model_label : "Compose fallback";
  badge.className = cfg.has_api_key ? "badge approved" : "badge review";
  $("#agent-status-foot").textContent = cfg.has_api_key
    ? `Agent uses ${cfg.model_label} for page builds.`
    : "Add ANTHROPIC_API_KEY to .env for Claude Opus page generation.";

  const siteSel = $("#agent-site");
  const styleSel = $("#agent-style");
  siteSel.innerHTML = "";
  styleSel.innerHTML = "";
  for (const site of state.sites) {
    const o = document.createElement("option");
    o.value = site.id;
    o.textContent = site.name;
    siteSel.appendChild(o);
  }
  await loadStyles();
  for (const s of state.styles) {
    const o = document.createElement("option");
    o.value = s.id;
    o.textContent = s.name;
    styleSel.appendChild(o);
  }
  syncAgentStyleFromSite();
}

function syncAgentStyleFromSite() {
  const siteId = $("#agent-site").value;
  const assigned = (state.registry.site_assignments || {})[siteId];
  if (assigned) $("#agent-style").value = assigned;
}

/* ---------- Site DNA editor ---------- */

async function selectSite(siteId) {
  state.activeSite = siteId;
  await renderSitesView();
  const [dna, secrets] = await Promise.all([
    api(`/api/sites/${siteId}/dna`),
    api(`/api/sites/${siteId}/secrets`),
  ]);
  renderDnaEditor(dna, secrets);
}

function bestOnLabel(bestOn) {
  if (bestOn === "light") return "Best on light bg";
  if (bestOn === "dark") return "Best on dark bg";
  return "Versatile";
}

function renderBrandAssets(dna) {
  const brand = dna.brand || {};
  const manifest = dna.brand_assets || {};
  const variants = manifest.variants || [];
  const synced = manifest.synced_at ? `Last synced ${manifest.synced_at}` : "Not synced yet";

  const variantCards = variants.length
    ? variants
        .map((v) => {
          const swatchLight = v.studio_path
            ? `<span class="logo-swatch light"><img src="${v.studio_path}" alt="" /></span>`
            : "";
          const swatchDark = v.studio_path
            ? `<span class="logo-swatch dark"><img src="${v.studio_path}" alt="" /></span>`
            : "";
          return `<article class="logo-variant-card" data-variant-id="${escapeHtml(v.id)}">
            <div class="logo-variant-previews">${swatchLight}${swatchDark}</div>
            <div class="logo-variant-meta">
              <strong>${escapeHtml(v.label || v.id)}</strong>
              <span class="logo-badge">${escapeHtml(bestOnLabel(v.best_on))}</span>
              <span class="muted" style="font-size:11px">Contrast white ${v.contrast_on_white ?? "?"} · dark ${v.contrast_on_dark ?? "?"}</span>
              ${v.source === "upload" ? `<button type="button" class="btn-danger-text logo-variant-delete" data-variant-id="${escapeHtml(v.id)}">Remove</button>` : ""}
            </div>
          </article>`;
        })
        .join("")
    : `<p class="muted">Upload logo variants (dark logo for light nav, white logo for dark footer). AI picks the best contrast per section.</p>`;

  return `
    <section class="dna-brand-block">
      <div class="dna-brand-head">
        <h3>Brand logos</h3>
        <div class="dna-brand-actions">
          <button type="button" class="btn-muted" id="sync-brand-btn">Sync from site</button>
          <label class="btn-muted upload-label">
            Upload logo
            <input type="file" id="logo-upload-input" accept="image/png,image/jpeg,image/webp,image/svg+xml" hidden />
          </label>
        </div>
      </div>
      <p class="muted" style="font-size:12px;margin-bottom:12px">${escapeHtml(synced)} · AI uses contrast scores to choose logos per section background.</p>
      <div class="field" style="margin-bottom:12px">
        <label for="logo-upload-label">Label for next upload (optional)</label>
        <input id="logo-upload-label" type="text" placeholder="e.g. White logo for dark footer" />
      </div>
      <div class="logo-variant-grid">${variantCards}</div>
      ${brand.logo_for_light_bg ? `<p class="muted" style="font-size:11px;margin-top:10px">Auto-pick light nav: <code>${escapeHtml(brand.logo_for_light_bg)}</code></p>` : ""}
      ${brand.logo_for_dark_bg && brand.logo_for_dark_bg !== brand.logo_for_light_bg ? `<p class="muted" style="font-size:11px">Auto-pick dark bands: <code>${escapeHtml(brand.logo_for_dark_bg)}</code></p>` : ""}
    </section>`;
}

async function uploadLogoFile(siteId, file, label) {
  const dataUrl = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
  await api(`/api/sites/${siteId}/brand/upload`, {
    method: "POST",
    body: JSON.stringify({ filename: file.name, label: label || file.name, data: dataUrl }),
  });
}

function wireBrandAssetEvents(dna) {
  const syncBtn = $("#sync-brand-btn");
  if (syncBtn) {
    syncBtn.addEventListener("click", async () => {
      syncBtn.disabled = true;
      syncBtn.textContent = "Syncing…";
      try {
        await api(`/api/sites/${dna.site_id}/brand/sync`, { method: "POST", body: "{}" });
        await selectSite(dna.site_id);
      } catch (err) {
        const msg =
          String(err.message || "").includes("404") || String(err.message || "").toLowerCase().includes("not found")
            ? "Logo sync API not found. Restart the studio server: python3 studio/server.py --port 8765"
            : err.message || "Logo sync failed";
        alert(msg);
        syncBtn.disabled = false;
        syncBtn.textContent = "Sync from site";
      }
    });
  }

  const uploadInput = $("#logo-upload-input");
  if (uploadInput) {
    uploadInput.addEventListener("change", async () => {
      const file = uploadInput.files?.[0];
      if (!file) return;
      try {
        await uploadLogoFile(dna.site_id, file, $("#logo-upload-label")?.value.trim());
        await selectSite(dna.site_id);
        showToast("Logo uploaded");
      } catch (err) {
        alert(err.message || "Upload failed");
      } finally {
        uploadInput.value = "";
      }
    });
  }

  document.querySelectorAll(".logo-variant-delete").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const variantId = btn.dataset.variantId;
      if (!variantId || !confirm("Remove this uploaded logo?")) return;
      try {
        await api(`/api/sites/${dna.site_id}/brand/variants/${variantId}`, { method: "DELETE" });
        await selectSite(dna.site_id);
        showToast("Logo removed");
      } catch (err) {
        alert(err.message || "Delete failed");
      }
    });
  });
}

function renderSecretsPanel(secrets) {
  const wired = secrets.fully_wired;
  const badge = wired
    ? `<span class="badge approved">Connected</span>`
    : `<span class="badge review">Needs secrets</span>`;

  const fieldRows = (secrets.fields || [])
    .map((f) => {
      const inputType = f.sensitive ? "password" : "text";
      const val = f.configured && !f.sensitive ? f.preview : "";
      return `<div class="field">
        <label for="secret-${f.key}">${escapeHtml(f.label)}</label>
        <input id="secret-${f.key}" type="${inputType}" placeholder="${escapeHtml(f.hint)}" value="${escapeHtml(val)}" autocomplete="off" />
      </div>`;
    })
    .join("");

  const statusBits = [
    secrets.env_configured ? "`.env` set" : "`.env` missing",
    secrets.mcp_configured ? "MCP configured" : "MCP missing",
  ].join(" · ");

  return `
    <section class="dna-secrets-block">
      <div class="dna-brand-head">
        <h3>Site secrets ${badge}</h3>
      </div>
      <p class="muted" style="font-size:12px;margin-bottom:12px">
        WordPress Application Password for Elementor MCP. ${escapeHtml(statusBits)}
      </p>
      ${fieldRows}
      <div class="editor-actions" style="margin-top:12px">
        <button type="button" class="btn-save" id="save-secrets-btn">Save and wire MCP</button>
        <button type="button" class="btn-muted" id="test-secrets-btn">Test connection</button>
      </div>
      <p id="secrets-status-msg" class="muted" style="font-size:12px;margin-top:10px"></p>
    </section>`;
}

function wireSecretsEvents(secrets) {
  $("#save-secrets-btn")?.addEventListener("click", async () => {
    const payload = { site_id: secrets.site_id, apply: true };
    for (const field of secrets.fields || []) {
      const el = document.getElementById(`secret-${field.key}`);
      if (el?.value.trim()) payload[field.key] = el.value.trim();
    }
    try {
      const res = await api("/api/secrets", { method: "POST", body: JSON.stringify(payload) });
      showToast("Secrets saved");
      const msg = $("#secrets-status-msg");
      if (msg) {
        msg.textContent = res.status?.fully_wired
          ? `Connected via ${res.applied?.mcp_server || secrets.mcp_server}`
          : "Saved - complete all fields to wire MCP";
      }
      await selectSite(secrets.site_id);
    } catch (err) {
      alert(err.message || "Save failed");
    }
  });

  $("#test-secrets-btn")?.addEventListener("click", async () => {
    try {
      const res = await api(`/api/sites/${secrets.site_id}/secrets/test`, { method: "POST", body: "{}" });
      const msg = $("#secrets-status-msg");
      if (msg) msg.textContent = res.message || (res.ok ? "OK" : "Failed");
      showToast(res.ok ? "Connection OK" : "Connection failed");
    } catch (err) {
      alert(err.message || "Test failed");
    }
  });
}

function renderDnaEditor(dna, secrets) {
  const panel = $("#dna-editor");
  const ed = dna.editable || {};
  const swatches = Object.entries(dna.palette || {})
    .slice(0, 10)
    .map(([, hex]) => `<span class="swatch" style="background:${hex}" title="${hex}"></span>`)
    .join("");

  panel.innerHTML = `
    <h2>${escapeHtml(dna.name)}</h2>
    <p class="muted" style="margin:8px 0 12px">${escapeHtml(dna.url || "")}</p>
    <div class="palette" style="margin-bottom:16px">${swatches}</div>
    ${secrets ? renderSecretsPanel(secrets) : ""}
    ${renderBrandAssets(dna)}
    <div id="dna-ai-mount"></div>
    <details class="advanced-toggle">
      <summary>Advanced manual settings (optional)</summary>
      <div class="advanced-block">
        <div class="field"><label>Brand voice</label><textarea id="dna-brand-voice" rows="3">${escapeHtml(ed.brand_voice || "")}</textarea></div>
        <div class="field"><label>Container width (px)</label><input id="dna-container-width" type="number" value="${ed.container_width_px || 1400}" /></div>
        <div class="field"><label>Studio notes</label><textarea id="dna-studio-notes" rows="2">${escapeHtml(ed.studio_notes || "")}</textarea></div>
        <div class="field"><label>System colors (JSON)</label><textarea id="dna-system-colors" class="code" rows="6">${escapeHtml(JSON.stringify(ed.system_colors || [], null, 2))}</textarea></div>
        <div class="field"><label>Custom colors (JSON)</label><textarea id="dna-custom-colors" class="code" rows="6">${escapeHtml(JSON.stringify(ed.custom_colors || [], null, 2))}</textarea></div>
        <div class="field"><label>Surfaces (JSON)</label><textarea id="dna-surfaces" class="code" rows="4">${escapeHtml(JSON.stringify(ed.hardcoded_surfaces || {}, null, 2))}</textarea></div>
        <div class="field"><label>Typography (JSON)</label><textarea id="dna-typography" class="code" rows="6">${escapeHtml(JSON.stringify(ed.typography || {}, null, 2))}</textarea></div>
        <div class="editor-actions">
          <button type="button" class="btn-save" id="save-dna-btn">Save DNA to site files</button>
          <button type="button" class="btn-muted" id="save-dna-local-btn">Save studio copy only</button>
        </div>
      </div>
    </details>
    <p class="muted" style="margin-top:12px;font-size:12px"><strong>${(dna.reference_pages || []).length}</strong> reference pages</p>`;

  mountAiAssistant(document.getElementById("dna-ai-mount"), {
    title: "Edit site DNA",
    endpoint: "/api/agent/edit-dna",
    bodyFn: (prompt) => ({ site_id: dna.site_id, prompt, sync_to_site_files: true }),
    suggestions: [
      "Make brand voice sound more B2B and professional",
      "Use a calmer, softer background color for sections",
      "Make headings feel more premium and confident",
      "Widen the page layout for desktop",
    ],
    onSuccess: async () => selectSite(dna.site_id),
  });

  $("#save-dna-btn").addEventListener("click", () => saveDna(dna.site_id, true));
  $("#save-dna-local-btn").addEventListener("click", () => saveDna(dna.site_id, false));
  wireBrandAssetEvents(dna);
  if (secrets) wireSecretsEvents(secrets);
}

async function saveDna(siteId, syncToSiteFiles) {
  const payload = {
    brand_voice: $("#dna-brand-voice").value.trim(),
    container_width_px: parseInt($("#dna-container-width").value, 10) || 1400,
    studio_notes: $("#dna-studio-notes").value.trim(),
    system_colors: parseJsonSafe($("#dna-system-colors").value, []),
    custom_colors: parseJsonSafe($("#dna-custom-colors").value, []),
    hardcoded_surfaces: parseJsonSafe($("#dna-surfaces").value, {}),
    typography: parseJsonSafe($("#dna-typography").value, {}),
    sync_to_site_files: syncToSiteFiles,
  };
  if (!Array.isArray(payload.system_colors)) return showToast("Invalid system colors JSON");
  await api(`/api/sites/${siteId}/dna`, { method: "PATCH", body: JSON.stringify(payload) });
  showToast(syncToSiteFiles ? "DNA saved to site files" : "DNA saved (studio copy)");
  selectSite(siteId);
}

async function renderSitesView() {
  const list = $("#sites-list");
  list.innerHTML = "";
  const reg = state.registry.site_assignments || {};
  for (const site of state.sites) {
    const item = document.createElement("div");
    item.className = `style-item${state.activeSite === site.id ? " active" : ""}`;
    item.innerHTML = `
      <h4>${escapeHtml(site.name)}</h4>
      <p>Style: ${reg[site.id] || "none"} · ${site.secrets_wired ? "connected" : "needs secrets"}</p>`;
    item.addEventListener("click", () => selectSite(site.id));
    list.appendChild(item);
  }
}

/* ---------- Navigation ---------- */

function setView(view) {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });
  $("#gallery-view").classList.toggle("active", view === "gallery");
  $("#styles-view").classList.toggle("active", view === "styles");
  $("#agent-view").classList.toggle("active", view === "agent");
  $("#sites-view").classList.toggle("active", view === "sites");

  const titles = {
    gallery: ["Templates", "Desktop-first shots - click to preview all viewports"],
    styles: ["Design Styles", "Ask Claude to edit colors and look - no technical knowledge needed"],
    agent: ["Create with AI", "Describe a page - Opus builds it using your design style"],
    sites: ["Site DNA", "Ask Claude to edit brand voice, colors, and typography"],
  };
  const [t, sub] = titles[view] || titles.gallery;
  $("#view-title").textContent = t;
  $("#view-subtitle").textContent = sub;

  if (view === "styles") renderStylesView();
  if (view === "sites") renderSitesView();
  if (view === "agent") initAgent();
  if (view === "gallery") renderTopbarFilters();
}

async function refreshTemplates() {
  const data = await api("/api/templates");
  state.templates = data.templates || [];
  renderTemplates();
}

async function tryAdminUnlock() {
  const key = prompt("Enter owner publish key:");
  if (!key) return;
  const res = await api("/api/studio/verify-key", {
    method: "POST",
    body: JSON.stringify({ publish_key: key }),
  });
  if (!res.admin) {
    alert("Invalid publish key.");
    return;
  }
  state.publishKey = key;
  state.adminMode = true;
  localStorage.setItem("studio_publish_key", key);
  updateAdminStatus();
  refreshPublishUi();
  showToast("Publish unlocked");
}

function updateAdminStatus() {
  const el = $("#admin-status");
  if (!el) return;
  if (state.adminMode) el.textContent = "Owner mode: you can approve and publish.";
  else if (state.studioConfig?.publish_locked) el.textContent = "Staff mode: submit for approval only.";
  else el.textContent = "Publish key not set on server (dev mode).";
}

async function boot() {
  try {
    state.studioConfig = await api("/api/studio/config");
    if (state.publishKey && state.studioConfig?.publish_locked) {
      const res = await api("/api/studio/verify-key", {
        method: "POST",
        body: JSON.stringify({ publish_key: state.publishKey }),
      });
      state.adminMode = !!res.admin;
    } else if (!state.studioConfig?.publish_locked) {
      state.adminMode = true;
    }
    updateAdminStatus();
  } catch {
    /* optional */
  }

  try {
    const health = await api("/api/health");
    if (!health.features?.brand_sync) {
      addAgentMessage(
        "Studio server is outdated. Restart it to enable logo sync: python3 studio/server.py --port 8765",
        "system",
      );
    }
  } catch {
    /* health optional */
  }

  const sitesData = await api("/api/sites");
  state.sites = sitesData.sites || [];
  state.registry = await api("/api/registry");
  renderTopbarFilters();
  await refreshTemplates();
  await loadStyles();

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  });

  document.querySelectorAll(".vp-btn").forEach((btn) => {
    btn.addEventListener("click", () => setViewport(btn.dataset.viewport));
  });

  $("#canvas-close").addEventListener("click", closeCanvas);
  $("#canvas-delete").addEventListener("click", async () => {
    if (!state.activeTemplate) return;
    try {
      await deleteTemplate(state.activeTemplate.id, state.activeTemplate.title);
    } catch (err) {
      alert(err.message || "Delete failed");
    }
  });
  $("#deploy-apply-btn").addEventListener("click", () => applyShotOnline().catch(console.error));
  $("#deploy-submit-btn")?.addEventListener("click", () => submitForReview().catch(console.error));
  $("#deploy-page-mode")?.addEventListener("change", (e) => {
    const isNew = e.target.value === "new";
    $("#deploy-existing-fields")?.classList.toggle("hidden", isNew);
    $("#deploy-new-fields")?.classList.toggle("hidden", !isNew);
  });
  $("#canvas-status").addEventListener("change", async (e) => {
    if (!state.activeTemplate) return;
    await api(`/api/templates/${state.activeTemplate.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: e.target.value }),
    });
    await refreshTemplates();
  });

  $("#canvas-comment-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.activeTemplate) return;
    const author = $("#canvas-comment-author").value.trim();
    const text = $("#canvas-comment-text").value.trim();
    const section = $("#canvas-comment-section").value || null;
    if (!text) return;
    await api(`/api/templates/${state.activeTemplate.id}/comments`, {
      method: "POST",
      body: JSON.stringify({ author, text, section }),
    });
    $("#canvas-comment-text").value = "";
    const fresh = await api(`/api/templates/${state.activeTemplate.id}`);
    state.activeTemplate = fresh;
    renderComments(fresh.comments || [], "#canvas-comment-list");
    await refreshTemplates();
  });

  $("#assign-btn").addEventListener("click", async () => {
    await api("/api/registry/assignments", {
      method: "PATCH",
      body: JSON.stringify({
        site_id: $("#assign-site").value,
        style_id: $("#assign-style").value,
      }),
    });
    state.registry = await api("/api/registry");
    await renderStylesView();
    addAgentMessage("Site assignment updated.", "system");
  });

  $("#agent-site").addEventListener("change", syncAgentStyleFromSite);
  $("#admin-unlock-btn")?.addEventListener("click", () => tryAdminUnlock().catch(console.error));

  $("#agent-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const prompt = $("#agent-prompt").value.trim();
    const site_id = $("#agent-site").value;
    const style_id = $("#agent-style").value || null;
    if (!prompt) return;

    addAgentMessage(prompt, "user");
    const btn = e.target.querySelector(".btn-create");
    btn.disabled = true;
    btn.textContent = "Creating...";

    try {
      const result = await api("/api/agent/create", {
        method: "POST",
        body: JSON.stringify({ prompt, site_id, style_id }),
      });
      addAgentMessage(
        `<strong>Created:</strong> ${escapeHtml(result.template_id)}<br>${escapeHtml(result.message)}<br><a href="#" data-open="${result.template_id}" style="color:#ea4c89">Open preview →</a>`,
        "agent"
      );
      $("#agent-prompt").value = "";
      await refreshTemplates();
      setTimeout(() => {
        document.querySelector(`[data-open="${result.template_id}"]`)?.addEventListener("click", (ev) => {
          ev.preventDefault();
          openCanvas(result.template_id);
        });
      }, 0);
    } catch (err) {
      addAgentMessage(`Error: ${escapeHtml(err.message)}`, "agent");
    } finally {
      btn.disabled = false;
      btn.textContent = "Create page";
    }
  });

  $("#new-style-btn").addEventListener("click", async () => {
    const name = prompt("Style name:");
    if (!name) return;
    await api("/api/styles", {
      method: "POST",
      body: JSON.stringify({ name, description: "Custom design style", tokens: {} }),
    });
    await renderStylesView();
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeCanvas();
  });

  const params = new URLSearchParams(window.location.search);
  if (params.get("template")) openCanvas(params.get("template")).catch(console.error);
  if (params.get("view")) setView(params.get("view"));
}

boot().catch(console.error);
