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
  searchQuery: "",
  hasApiKey: false,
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

let wpPageSearchTimer = null;

async function searchWpPages(siteId, query, limit = 20) {
  const qs = new URLSearchParams({ q: query || "", limit: String(limit) });
  const data = await api(`/api/sites/${encodeURIComponent(siteId)}/pages/search?${qs}`);
  return data.pages || [];
}

function renderWpPageResults(container, pages, onSelect) {
  if (!container) return;
  if (!pages.length) {
    container.innerHTML = '<li class="muted">No pages found</li>';
    container.classList.remove("hidden");
    return;
  }
  container.innerHTML = pages
    .map(
      (p) =>
        `<li><button type="button" class="wp-page-hit" data-id="${p.post_id}" data-slug="${escapeHtml(p.slug)}" data-url="${escapeHtml(p.link)}">
          <strong>${escapeHtml(p.title)}</strong>
          <span class="muted">#${p.post_id} · ${escapeHtml(p.status)}</span>
        </button></li>`
    )
    .join("");
  container.classList.remove("hidden");
  container.querySelectorAll(".wp-page-hit").forEach((btn) => {
    btn.addEventListener("click", () => {
      onSelect({
        post_id: Number(btn.dataset.id),
        slug: btn.dataset.slug,
        link: btn.dataset.url,
        title: btn.querySelector("strong")?.textContent || "",
      });
      container.classList.add("hidden");
    });
  });
}

function wireWpPageSearch({ siteIdFn, inputEl, resultsEl, onSelect }) {
  if (!inputEl || inputEl.__wpSearch) return;
  inputEl.__wpSearch = true;
  const runSearch = () => {
    clearTimeout(wpPageSearchTimer);
    const siteId = siteIdFn();
    if (!siteId) return;
    const q = inputEl.value.trim();
    wpPageSearchTimer = setTimeout(async () => {
      try {
        const pages = await searchWpPages(siteId, q);
        renderWpPageResults(resultsEl, pages, (page) => {
          onSelect(page);
          inputEl.value = page.title;
        });
      } catch (err) {
        if (String(err.message || "").includes("Not Found")) {
          showToast("Page search unavailable - restart studio server");
        }
        console.error(err);
      }
    }, 280);
  };
  inputEl.addEventListener("input", runSearch);
  inputEl.addEventListener("focus", runSearch);
}

function updateDeployButtonLabels() {
  const isNew = $("#deploy-page-mode")?.value === "new";
  const wpStatus = state.activeTemplate?.deploy?.wp_status || "";
  const btn = $("#deploy-apply-btn");
  if (!btn) return;
  if (isNew) {
    btn.textContent = "Save as WordPress draft";
    return;
  }
  btn.textContent = wpStatus === "publish" ? "Publish changes live" : "Save draft to WordPress";
}

function statusBadge(status) {
  const label = status || "draft";
  return `<span class="badge ${label}">${label}</span>`;
}

/* ---------- Gallery ---------- */

function initShotImportPanel() {
  const siteSel = $("#shot-import-site");
  if (!siteSel || siteSel.__wired) return;
  siteSel.__wired = true;
  siteSel.innerHTML = (state.sites || [])
    .map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.name)}</option>`)
    .join("");

  wireWpPageSearch({
    siteIdFn: () => $("#shot-import-site")?.value,
    inputEl: $("#shot-import-page-search"),
    resultsEl: $("#shot-import-page-results"),
    onSelect: (page) => {
      $("#shot-import-post-id").value = page.post_id;
      $("#shot-import-url").value = page.link || "";
      $("#shot-import-page-search").value = page.title;
    },
  });

  $("#shot-import-btn")?.addEventListener("click", () => importShotFromWordPress().catch(console.error));
}

async function importShotFromWordPress() {
  const siteId = $("#shot-import-site")?.value;
  const postIdRaw = $("#shot-import-post-id")?.value.trim();
  const url = $("#shot-import-url")?.value.trim();
  if (!siteId) return showToast("Choose a website");
  if (!postIdRaw && !url) return showToast("Search for a page, or enter post ID / URL");

  const btn = $("#shot-import-btn");
  btn.disabled = true;
  btn.textContent = "Importing page…";
  try {
    const body = { site_id: siteId };
    if (postIdRaw) body.post_id = Number(postIdRaw);
    if (url) body.url = url;
    const result = await api("/api/templates/import-from-page", {
      method: "POST",
      body: JSON.stringify(body),
    });
    showToast(result.message || "Page imported as shot");
    await refreshTemplates();
    if (result.template_id) await openCanvas(result.template_id);
  } catch (err) {
    alert(err.message || "Import failed");
  } finally {
    btn.disabled = false;
    btn.textContent = "Import page as shot";
  }
}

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
          <span>${escapeHtml(t.site_id)}${t.style_id ? ` · ${t.style_id}` : ""}${t.deploy?.post_id ? ` · WP #${t.deploy.post_id}` : ""}</span>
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

function canvasPreviewSrc(data, modeOverride) {
  const preview = data.preview || {};
  const d = data.deploy || {};
  const mode = modeOverride || state.canvasPreviewMode || preview.mode || "static";
  if (mode === "live") {
    return preview.live_url || d.live_url || preview.url;
  }
  const base = preview.static_url || preview.url || `/preview/${data.id}`;
  const bust = d.preview_dirty ? `?t=${Date.now()}` : "";
  return `${base}${bust}`;
}

function updateCanvasPreviewBadge(data) {
  const el = $("#canvas-preview-badge");
  if (!el) return;
  const preview = data.preview || {};
  const isLive = (state.canvasPreviewMode || preview.mode) === "live";
  el.textContent = isLive ? "Live WordPress" : "Studio design";
  el.className = `badge ${isLive ? "approved" : "review"}`;
}

function setCanvasPreviewMode(mode, data) {
  state.canvasPreviewMode = mode;
  document.querySelectorAll("[data-preview-mode]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.previewMode === mode);
  });
  if (data) {
    $("#canvas-frame").src = canvasPreviewSrc(data, mode);
    updateCanvasPreviewBadge(data);
  }
}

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
  const d = data.deploy || {};
  const dirty = Boolean(d.preview_dirty);
  const studioSource =
    d.preview_mode === "studio" || d.redesigned_from_elementor || data.agent_engine === "opus";
  state.canvasPreviewMode = dirty || studioSource ? "static" : data.preview?.mode || "static";
  $("#canvas-overlay").classList.remove("hidden");
  $("#canvas-title").textContent = data.title;
  $("#canvas-site").textContent = `${data.site_id}${data.style_id ? ` · ${data.style_id}` : ""}`;
  $("#canvas-status").value = data.status || "draft";
  setCanvasPreviewMode(state.canvasPreviewMode, data);
  const switcher = $("#canvas-preview-mode-switcher");
  const isImport = Boolean(data.deploy?.post_id || data.deploy?.source === "wordpress_import");
  switcher?.classList.toggle("hidden", !isImport);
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
    elementor_mode: $("#deploy-elementor-mode")?.value || "studio",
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

function updateDeployReadiness(data) {
  const el = $("#deploy-readiness-hint");
  if (!el || !data) return;
  const d = data.deploy || {};
  const postId = parseInt($("#deploy-post-id")?.value, 10) || d.post_id;
  const isNew = ($("#deploy-page-mode")?.value || d.page_mode) === "new";
  const lines = [];
  if (!state.adminMode) {
    lines.push("Unlock deploy in the sidebar footer (owner publish key).");
  } else if (data.status !== "approved") {
    lines.push("Owner mode: status will auto-approve when you publish.");
  }
  if (!isNew && !postId) {
    lines.push("Enter or search for the WordPress post ID above.");
  }
  if (d.preview_dirty) {
    lines.push("Studio preview has changes not yet on WordPress.");
  }
  if (!lines.length && state.adminMode) {
    el.innerHTML = '<span class="pass">Ready to publish.</span> Click the button below.';
    return;
  }
  el.innerHTML = lines.map((t) => escapeHtml(t)).join("<br>");
}

function refreshPublishUi() {
  const admin = state.adminMode;
  $("#deploy-submit-btn")?.classList.toggle("hidden", admin);
  $("#deploy-apply-btn")?.classList.toggle("hidden", !admin);
  $("#deploy-admin-hint")?.classList.toggle("hidden", admin);
  const approvedOpt = $("#canvas-status")?.querySelector('option[value="approved"]');
  if (approvedOpt) approvedOpt.disabled = !admin;
  updateDeployButtonLabels();
  if (state.activeTemplate) updateDeployReadiness(state.activeTemplate);
}

function fillDeployFields(data) {
  const d = data.deploy || {};
  const approval = data.approval || {};
  if ($("#deploy-page-mode")) $("#deploy-page-mode").value = d.page_mode || "existing";
  if ($("#deploy-elementor-mode")) {
    $("#deploy-elementor-mode").value = d.elementor_mode || "studio";
  }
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
  if (d.draft_url || d.live_url) {
    const url = d.draft_url || d.live_url;
    const label = d.wp_status === "publish" ? "Live" : "Draft";
    html += `${label}: <a href="${escapeHtml(url)}" target="_blank" rel="noopener">${escapeHtml(url)}</a><br>`;
  }
  if (d.last_deployed_at) html += `Last deployed ${escapeHtml(d.last_deployed_at)}${d.wp_status ? ` (${escapeHtml(d.wp_status)})` : ""}`;
  linkEl.innerHTML = html || "Not deployed to WordPress yet";
  refreshPublishUi();
}

function mountCanvasRedesign(data) {
  const mount = document.getElementById("canvas-redesign-mount");
  mount.innerHTML =
    '<p class="muted" style="font-size:12px;margin-bottom:10px"><strong>Edits keep your layout.</strong> Pricing sync, SEO, contrast, and copy changes patch the current page. Only prompts with <em>full redesign</em> or <em>rebuild the page</em> replace the layout. Revisions are saved automatically.</p>';
  mountAiAssistant(mount, {
    title: "Edit this shot",
    endpoint: "/api/agent/edit-shot",
    bodyFn: (prompt) => ({ template_id: data.id, prompt }),
    suggestions: [
      "Ensure pricing matches app.thainexus.co.th/pricing and the monthly/annual switch works",
      "Increase SEO to 100 and fix contrast on light and dark sections",
      "Fix headings and meta without changing layout (Elementor text only)",
      "Change the hero intro to focus on Hua Hin and Bangkok branches - keep layout",
      "Full redesign - rebuild the page creatively with Opus",
      "full rebuild from widgets (compose from widget library only)",
    ],
    onSuccess: async (result) => {
      state.canvasPreviewMode = "static";
      await openCanvas(data.id);
      setCanvasPreviewMode("static", state.activeTemplate);
      await refreshTemplates();
      const score = result?.seo_gate_after?.estimated_score;
      const engine = result?.engine || "targeted-fix";
      const extra = score != null ? ` · SEO ${score}/100` : "";
      const label =
        engine === "opus"
          ? "Opus redesign"
          : engine === "targeted-fix"
            ? "Targeted fix"
            : engine.replace(/-/g, " ");
      if (result?.summary) showToast(`${label}${extra}`);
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
    alert("Deploy is owner-only. Click Unlock deploy in the sidebar footer and enter your publish key.");
    return;
  }
  const id = state.activeTemplate.id;
  const deploy = collectDeployPayload();
  const postId = deploy.post_id;
  const isNew = deploy.page_mode === "new";
  const wpStatus = state.activeTemplate.deploy?.wp_status || "";
  const publishLive = !isNew && wpStatus === "publish";
  if (deploy.page_mode === "existing" && !postId) {
    alert("Enter or search for the WordPress post ID in Deploy workflow, then try again.");
    return;
  }
  if (state.activeTemplate.status !== "approved") {
    await api(`/api/templates/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "approved" }),
    });
    state.activeTemplate.status = "approved";
    $("#canvas-status").value = "approved";
  }
  const target = isNew
    ? `new draft page "${deploy.new_page?.title}"`
    : publishLive
      ? `live page ${postId}`
      : `draft page ${postId}`;
  const confirmMsg = isNew
    ? `Save this shot as a new WordPress draft (${target})? It will not go live until you publish in wp-admin.`
    : publishLive
      ? `Publish Elementor + Rank Math changes live to ${target}? This updates the live page immediately.`
      : `Save Elementor + Rank Math changes to ${target}? The page stays a draft in WordPress.`;
  if (!confirm(confirmMsg)) return;

  let forcePublish = false;
  try {
    const seoReport = await api(`/api/templates/${id}/seo-gate`);
    if (seoReport && !seoReport.passed) {
      const minHint = seoReport.checks?.find((c) => c.name === "estimated_score")?.detail || "";
      forcePublish = confirm(
        `SEO gate score is ${seoReport.estimated_score}/100${minHint ? ` (${minHint})` : ""}. Publish anyway?`
      );
      if (!forcePublish) {
        setCanvasTab?.("seo");
        return;
      }
    }
  } catch {
    /* seo-gate optional if server busy */
  }

  const btn = $("#deploy-apply-btn");
  btn.disabled = true;
  btn.textContent = isNew || !publishLive ? "Saving draft…" : "Publishing…";
  try {
    const result = await api(`/api/templates/${id}/deploy`, {
      method: "POST",
      body: JSON.stringify({
        post_id: postId,
        deploy,
        publish: publishLive,
        force_publish: forcePublish,
        publish_key: state.publishKey,
        published_by: "Owner",
      }),
    });
    showToast(isNew || !publishLive ? "Draft saved to WordPress" : "Changes published live");
    state.canvasPreviewMode = "static";
    const openUrl = result.live_url || result.draft_url;
    if (openUrl) window.open(openUrl, "_blank");
    await openCanvas(id);
    await refreshTemplates();
    } catch (err) {
    const msg = err.message || "Deploy failed";
    if (msg.includes("SEO gate failed")) {
      alert(
        `${msg}\n\nSEO fields were synced from your preview HTML. Open the SEO tab, run the check, fill any gaps, then publish again.`
      );
      setCanvasTab?.("seo");
    } else if (msg.includes("deploy key") || msg.includes("403")) {
      alert(`${msg}\n\nUse Unlock deploy in the sidebar footer.`);
    } else if (msg.includes("SEO gate")) {
      alert(`${msg}\n\nOpen the SEO tab to see failing checks, or fix fields in Deploy workflow.`);
    } else {
      alert(msg);
    }
  } finally {
    btn.disabled = false;
    updateDeployButtonLabels();
  }
}

async function pullPageIntoShot() {
  if (!state.activeTemplate) return;
  const postId = parseInt($("#deploy-post-id")?.value, 10);
  if (!postId) {
    alert("Search for a page or enter a post ID first.");
    return;
  }
  if (
    !confirm(
      `Load live content from page ${postId} into this shot? Current preview HTML will be replaced (saved as a revision).`
    )
  )
    return;
  const btn = $("#deploy-pull-btn");
  btn.disabled = true;
  btn.textContent = "Loading…";
  try {
    const result = await api(`/api/templates/${state.activeTemplate.id}/pull-page`, {
      method: "POST",
      body: JSON.stringify({ site_id: state.activeTemplate.site_id, post_id: postId }),
    });
    showToast(result.message || "Page loaded into shot");
    await openCanvas(state.activeTemplate.id);
    await refreshTemplates();
  } catch (err) {
    alert(err.message || "Could not load page");
  } finally {
    btn.disabled = false;
    btn.textContent = "Re-import live page";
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

  const previews = $("#style-previews");
  if (previews) {
    previews.innerHTML = `
      <div class="style-previews-head">
        <h3>Style previews</h3>
        <p class="muted" style="font-size:12px">Live widget catalog for each design system. Click to open.</p>
      </div>
      <div class="style-preview-grid">
        ${state.styles
          .map(
            (s) => `
          <div class="style-preview-card${state.activeStyle === s.id ? " active" : ""}" data-style-id="${escapeHtml(s.id)}">
            <div class="style-preview-thumb">
              <iframe src="/preview/style/${encodeURIComponent(s.id)}?t=${Date.now()}" loading="lazy" title="${escapeHtml(s.name)} preview"></iframe>
            </div>
            <div class="style-preview-meta">
              <strong>${escapeHtml(s.name)}</strong>
              <span class="muted">${s.widget_count || 0} widgets</span>
            </div>
          </div>`
          )
          .join("")}
      </div>`;
    previews.querySelectorAll(".style-preview-card").forEach((card) => {
      card.addEventListener("click", () => selectStyle(card.dataset.styleId, { tab: "preview" }));
    });
  }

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

function showStudioModal({ title, body, confirmLabel = "Confirm", cancelLabel = "Cancel", danger = false }) {
  return new Promise((resolve) => {
    const modal = $("#studio-modal");
    if (!modal) {
      resolve(window.confirm(body));
      return;
    }
    const titleEl = $("#studio-modal-title");
    const bodyEl = $("#studio-modal-body");
    const confirmBtn = $("#studio-modal-confirm");
    const cancelBtn = $("#studio-modal-cancel");
    titleEl.textContent = title;
    bodyEl.textContent = body;
    confirmBtn.textContent = confirmLabel;
    cancelBtn.textContent = cancelLabel;
    confirmBtn.className = danger ? "btn-danger" : "btn-save";
    modal.classList.remove("hidden");

    const close = (result) => {
      modal.classList.add("hidden");
      confirmBtn.removeEventListener("click", onConfirm);
      cancelBtn.removeEventListener("click", onCancel);
      modal.querySelectorAll("[data-modal-dismiss]").forEach((el) => el.removeEventListener("click", onCancel));
      document.removeEventListener("keydown", onKey);
      resolve(result);
    };
    const onConfirm = () => close(true);
    const onCancel = () => close(false);
    const onKey = (e) => {
      if (e.key === "Escape") onCancel();
    };
    confirmBtn.addEventListener("click", onConfirm);
    cancelBtn.addEventListener("click", onCancel);
    modal.querySelectorAll("[data-modal-dismiss]").forEach((el) => el.addEventListener("click", onCancel));
    document.addEventListener("keydown", onKey);
    cancelBtn.focus();
  });
}

function setBrandStatus(type, message) {
  const el = $("#brand-status");
  if (!el) return;
  if (!message) {
    el.classList.add("hidden");
    el.textContent = "";
    el.className = "brand-status hidden";
    return;
  }
  el.className = `brand-status brand-status-${type}`;
  el.textContent = message;
}

function friendlyBrandError(err) {
  const m = String(err?.message || err || "");
  const lower = m.toLowerCase();
  if (lower.includes("handshake") || lower.includes("timed out") || lower.includes("ssl")) {
    return "Could not reach the WordPress media server. Try again in a moment, or upload logos manually.";
  }
  if (lower.includes("urlopen error")) {
    return "Network error while fetching logos. Check your connection or upload manually.";
  }
  return m || "Something went wrong";
}

function sourceLabel(source) {
  return source === "upload" ? "Uploaded" : "Synced from site";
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
        <button type="submit">Apply edit</button>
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
    btn.textContent = "Applying edit…";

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
      const parts = [result.summary || "Done."];
      if (result.intent) parts.push(`Route: ${result.intent}.`);
      if (result.programmatic_fixes?.length) {
        parts.push(`Programmatic: ${result.programmatic_fixes.join("; ")}.`);
      }
      if (result.replacements_applied) parts.push(`${result.replacements_applied} text edit(s).`);
      if (result.design_css_sections) parts.push(`${result.design_css_sections} section styles updated.`);
      if (result.widget_updates_applied) parts.push(`${result.widget_updates_applied} widgets updated.`);
      if (result.warnings?.length) parts.push(result.warnings[0]);
      agentMsg.textContent = parts.join(" ");
      msgs.appendChild(agentMsg);
      msgs.scrollTop = msgs.scrollHeight;
      input.value = "";
      const toastLabel = result.warnings?.length ? "Edit finished (see notes)" : "Updated";
      showToast(toastLabel);
      if (onSuccess) await onSuccess(result);
    } catch (err) {
      const errMsg = document.createElement("div");
      errMsg.className = "ai-assist-msg agent";
      errMsg.textContent = `Could not apply: ${err.message}`;
      msgs.appendChild(errMsg);
    } finally {
      btn.disabled = false;
      btn.textContent = "Apply edit";
    }
  });
}

/* ---------- Style editor ---------- */

async function selectStyle(styleId, { tab } = {}) {
  state.activeStyle = styleId;
  if (tab) state.styleTab = tab;
  else if (!state.styleTab) state.styleTab = "preview";
  await renderStylesView();
  const style = await api(`/api/styles/${styleId}`);
  renderStyleEditor(style);
}

function renderStyleEditor(style) {
  const detail = $("#style-detail");
  const tab = state.styleTab;
  const colors = style.tokens?.color || {};
  const colorLabels = style.tokens?.color_labels || {};

  const colorChipHtml = (k, hex) =>
    `<div class="token-chip"><div class="swatch" style="background:${escapeHtml(hex)}"></div><span>${escapeHtml(colorLabels[k] || k)}</span><span class="muted token-key">${escapeHtml(k)}</span></div>`;

  let tabBody = "";
  if (tab === "preview") {
    tabBody = `
      <p class="muted" style="margin-bottom:12px">Full widget showcase for this design style. New pages and redesigns compose from these sections.</p>
      <div class="style-full-preview">
        <iframe src="/preview/style/${encodeURIComponent(style.id)}?t=${Date.now()}" title="${escapeHtml(style.name)} preview"></iframe>
      </div>`;
  } else if (tab === "assist") {
    tabBody = `
      <p class="muted" style="margin-bottom:12px">Tell Claude what to change. No JSON or code needed.</p>
      <div class="token-grid" style="margin-bottom:8px">
        ${Object.entries(colors).map(([k, hex]) => colorChipHtml(k, hex)).join("") || "<p class='muted'>No colors yet</p>"}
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
        <input type="text" class="color-label-input" value="${escapeHtml(colorLabels[k] || k)}" data-color-label placeholder="Display name" />
        <code class="color-token-key">${escapeHtml(k)}</code>
        <input type="color" value="${escapeHtml(hex)}" data-color-picker />
        <input type="text" value="${escapeHtml(hex)}" data-color-hex />
      </div>`
      )
      .join("");
    tabBody += `<p class="muted" style="margin-top:12px">Edit display names and hex values, then Save colors.</p>`;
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

  const refs = (style.reference_pages || [])
    .map(
      (r) =>
        `<li><strong>${escapeHtml(r.title || r.post_id)}</strong> · post ${r.post_id} · ${escapeHtml(r.imported_at || "")}</li>`
    )
    .join("");

  detail.innerHTML = `
    ${refs ? `<ul class="compact-list" style="margin-bottom:16px">${refs}</ul>` : ""}
    <div class="editor-tabs">
      <button class="editor-tab${tab === "preview" ? " active" : ""}" data-stab="preview">Preview</button>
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
        "Give every color a friendly display name",
        "Make the main brand color brighter",
        "Use softer body text for readability",
        "Describe this style as premium and minimal",
      ],
      onSuccess: async (result) => {
        await loadStyles();
        const fresh = result.style || (await api(`/api/styles/${style.id}`));
        state.styleTab = "assist";
        renderStyleEditor(fresh);
      },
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
    const tokens = {
      ...(style.tokens || {}),
      color: { ...(style.tokens?.color || {}) },
      color_labels: { ...(style.tokens?.color_labels || {}) },
    };
    detail.querySelectorAll(".color-row").forEach((row) => {
      const key = row.dataset.tokenKey;
      tokens.color[key] = row.querySelector("[data-color-hex]").value;
      const label = row.querySelector("[data-color-label]")?.value.trim();
      if (label && label !== key) tokens.color_labels[key] = label;
      else delete tokens.color_labels[key];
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
  const dna = await api(`/api/sites/${siteId}/dna`);
  renderDnaEditor(dna);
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
          const sourceClass = v.source === "upload" ? "upload" : "sync";
          return `<article class="logo-variant-card" data-variant-id="${escapeHtml(v.id)}">
            <div class="logo-variant-previews">${swatchLight}${swatchDark}</div>
            <div class="logo-variant-meta">
              <div class="logo-variant-head">
                <strong>${escapeHtml(v.label || v.id)}</strong>
                <span class="logo-source-badge ${sourceClass}">${escapeHtml(sourceLabel(v.source))}</span>
              </div>
              <span class="logo-badge">${escapeHtml(bestOnLabel(v.best_on))}</span>
              <span class="muted logo-contrast">Contrast white ${v.contrast_on_white ?? "?"} · dark ${v.contrast_on_dark ?? "?"}</span>
              <button type="button" class="btn-danger-text logo-variant-delete" data-variant-id="${escapeHtml(v.id)}" data-variant-label="${escapeHtml(v.label || v.id)}">Remove</button>
            </div>
          </article>`;
        })
        .join("")
    : `<div class="brand-empty">
        <p>No logos in the brand library yet.</p>
        <p class="muted">Sync from your live WordPress site or upload PNG, SVG, or WebP files. The studio picks the best contrast per section background.</p>
      </div>`;

  return `
    <section class="dna-brand-block">
      <div class="dna-brand-head">
        <div>
          <h3>Brand library</h3>
          <p class="muted brand-subtitle">Manage logos here. Changes apply to previews and exports for this site.</p>
        </div>
        <div class="dna-brand-actions">
          <button type="button" class="btn-muted" id="sync-brand-btn">Sync from WordPress</button>
          <label class="btn-muted upload-label">
            Upload logo
            <input type="file" id="logo-upload-input" accept="image/png,image/jpeg,image/webp,image/svg+xml" hidden />
          </label>
        </div>
      </div>
      <div id="brand-status" class="brand-status hidden" role="status" aria-live="polite"></div>
      <p class="muted brand-sync-meta">${escapeHtml(synced)}</p>
      <div class="field brand-upload-label">
        <label for="logo-upload-label">Label for next upload (optional)</label>
        <input id="logo-upload-label" type="text" placeholder="e.g. White logo for dark footer" />
      </div>
      <div class="logo-variant-grid">${variantCards}</div>
      ${brand.logo_for_light_bg ? `<p class="muted brand-auto-pick">Auto-pick light nav: <code>${escapeHtml(brand.logo_for_light_bg)}</code></p>` : ""}
      ${brand.logo_for_dark_bg && brand.logo_for_dark_bg !== brand.logo_for_light_bg ? `<p class="muted brand-auto-pick">Auto-pick dark bands: <code>${escapeHtml(brand.logo_for_dark_bg)}</code></p>` : ""}
    </section>`;
}

async function runBrandSync(siteId) {
  const syncBtn = $("#sync-brand-btn");
  if (syncBtn) {
    syncBtn.disabled = true;
    syncBtn.textContent = "Syncing…";
  }
  setBrandStatus("info", "Fetching logos from WordPress…");
  try {
    const data = await api(`/api/sites/${siteId}/brand/sync`, { method: "POST", body: "{}" });
    const summary = data.summary || {};
    if (summary.ok) {
      setBrandStatus("success", `Sync complete. ${summary.variant_count || 0} logo variant(s) in library.`);
      showToast("Brand sync complete");
    } else if (summary.partial) {
      const errLines = (summary.errors || []).map((e) => e.message).join(" ");
      setBrandStatus(
        "warn",
        `Partial sync: ${(summary.downloaded || []).join(", ")} downloaded. ${errLines || "Some assets failed."}`
      );
      showToast("Brand sync finished with warnings");
    } else if ((summary.errors || []).length) {
      setBrandStatus("error", (summary.errors[0] && summary.errors[0].message) || "Sync failed");
    } else {
      setBrandStatus("success", "Sync complete.");
      showToast("Brand sync complete");
    }
    await selectSite(siteId);
  } catch (err) {
    const msg =
      String(err.message || "").includes("404") || String(err.message || "").toLowerCase().includes("not found")
        ? "Brand sync API not found. Restart the studio server: python3 studio/server.py --port 8765"
        : friendlyBrandError(err);
    setBrandStatus("error", msg);
  } finally {
    if (syncBtn) {
      syncBtn.disabled = false;
      syncBtn.textContent = "Sync from WordPress";
    }
  }
}

async function runBrandDelete(siteId, variantId, variantLabel) {
  const ok = await showStudioModal({
    title: "Remove logo",
    body: `Remove "${variantLabel}" from this site's brand library? It will stay hidden after future syncs until you upload it again.`,
    confirmLabel: "Remove logo",
    cancelLabel: "Keep",
    danger: true,
  });
  if (!ok) return;

  setBrandStatus("info", "Removing logo…");
  try {
    await api(`/api/sites/${siteId}/brand/variants/${variantId}`, { method: "DELETE" });
    setBrandStatus("success", `"${variantLabel}" removed from brand library.`);
    showToast("Logo removed");
    await selectSite(siteId);
  } catch (err) {
    setBrandStatus("error", friendlyBrandError(err));
  }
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
    syncBtn.addEventListener("click", () => runBrandSync(dna.site_id));
  }

  const uploadInput = $("#logo-upload-input");
  if (uploadInput) {
    uploadInput.addEventListener("change", async () => {
      const file = uploadInput.files?.[0];
      if (!file) return;
      setBrandStatus("info", `Uploading ${file.name}…`);
      try {
        await uploadLogoFile(dna.site_id, file, $("#logo-upload-label")?.value.trim());
        setBrandStatus("success", `${file.name} added to brand library.`);
        showToast("Logo uploaded");
        await selectSite(dna.site_id);
      } catch (err) {
        setBrandStatus("error", friendlyBrandError(err));
      } finally {
        uploadInput.value = "";
      }
    });
  }

  document.querySelectorAll(".logo-variant-delete").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const variantId = btn.dataset.variantId;
      const variantLabel = btn.dataset.variantLabel || "this logo";
      if (!variantId) return;
      await runBrandDelete(dna.site_id, variantId, variantLabel);
    });
  });
}

function renderDnaEditor(dna) {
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
    <section class="dna-refs-block" style="margin-top:16px">
      <h3>Reference pages</h3>
      <p class="muted" style="font-size:12px">Use these post IDs when exporting or cloning sections.</p>
      <ul class="ref-page-list">
        ${(dna.reference_pages || [])
          .map(
            (p) =>
              `<li><strong>${escapeHtml(p.title || p.slug || String(p.post_id))}</strong> · ID ${p.post_id}${p.topic ? ` · ${escapeHtml(p.topic)}` : ""}</li>`
          )
          .join("") || "<li class='muted'>No reference pages in site DNA.</li>"}
      </ul>
    </section>`;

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
      <p>Style: ${reg[site.id] || "none"} · ${escapeHtml(site.url || site.id)}</p>`;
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
  $("#clients-view")?.classList.toggle("active", view === "clients");
  $("#agent-view").classList.toggle("active", view === "agent");
  $("#studio-agent-view")?.classList.toggle("active", view === "studio-agent");
  $("#sites-view").classList.toggle("active", view === "sites");

  const titles = {
    gallery: ["Shots", "Import live pages or create new shots with AI"],
    styles: ["Design Styles", "Ask Claude to edit colors and look - no technical knowledge needed"],
    clients: ["Clients", "Register WordPress sites, connect MCP, build pages and plugins"],
    agent: ["Create with AI", "Describe a page - Opus builds it using your design style"],
    "studio-agent": ["Cursor Agent", "Same agent as Cursor IDE - full repo, MCP, deploy"],
    sites: ["Site DNA", "Ask Claude to edit brand voice, colors, and typography"],
  };
  const [t, sub] = titles[view] || titles.gallery;
  $("#view-title").textContent = t;
  $("#view-subtitle").textContent = sub;

  if (view === "styles") renderStylesView();
  if (view === "clients" && window.initClientsView) initClientsView().catch(console.error);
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
  showToast("Deploy unlocked");
}

function updateAdminStatus() {
  const el = $("#admin-status");
  if (!el) return;
  if (state.adminMode) el.textContent = "Owner mode: deploy new pages as drafts or publish updates to existing pages.";
  else if (state.studioConfig?.publish_locked) el.textContent = "Staff mode: submit for approval. Only the owner can deploy to WordPress.";
  else el.textContent = "Dev mode: deploy unlocked. New pages still save as drafts.";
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
    const feats = health.features || {};
    if (!feats.brand_sync || !feats.page_search || !feats.shot_import) {
      const msg =
        "Studio server is outdated. Restart: python3 studio/server.py --port 8765 (then hard refresh)";
      if (document.getElementById("agent-messages")) addAgentMessage(msg, "system");
      console.warn(msg);
    }
  } catch {
    /* health optional */
  }

  const sitesData = await api("/api/sites");
  state.sites = sitesData.sites || [];
  state.registry = await api("/api/registry");
  renderTopbarFilters();
  initShotImportPanel();
  await refreshTemplates();
  await loadStyles();

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  });

  document.querySelectorAll(".vp-btn[data-viewport]").forEach((btn) => {
    btn.addEventListener("click", () => setViewport(btn.dataset.viewport));
  });
  document.querySelectorAll("[data-preview-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (state.activeTemplate) setCanvasPreviewMode(btn.dataset.previewMode, state.activeTemplate);
    });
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
  $("#deploy-pull-btn")?.addEventListener("click", () => pullPageIntoShot().catch(console.error));
  $("#deploy-submit-btn")?.addEventListener("click", () => submitForReview().catch(console.error));
  $("#deploy-page-mode")?.addEventListener("change", (e) => {
    const isNew = e.target.value === "new";
    $("#deploy-existing-fields")?.classList.toggle("hidden", isNew);
    $("#deploy-new-fields")?.classList.toggle("hidden", !isNew);
    updateDeployButtonLabels();
  });
  wireWpPageSearch({
    siteIdFn: () => state.activeTemplate?.site_id,
    inputEl: $("#deploy-page-search"),
    resultsEl: $("#deploy-page-results"),
    onSelect: (page) => {
      $("#deploy-post-id").value = page.post_id;
      if (page.slug) $("#deploy-slug").value = page.slug;
      try {
        const u = new URL(page.link);
        $("#deploy-canonical").value = u.pathname;
      } catch (_) {
        /* ignore */
      }
    },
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
        body: JSON.stringify({
          prompt,
          site_id,
          style_id,
          title: $("#agent-title")?.value.trim() || undefined,
        }),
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

Object.assign(window, {
  state,
  api,
  escapeHtml,
  collectDeployPayload,
  fillDeployFields,
  renderComments,
  refreshPublishUi,
  mountAiAssistant,
  submitForReview,
  applyShotOnline,
  openCanvas,
  refreshTemplates,
  renderTemplates,
  renderTopbarFilters,
  showToast,
  showStudioModal,
  boot,
  setView,
});
