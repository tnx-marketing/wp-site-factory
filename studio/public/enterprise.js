/** Enterprise studio extensions (SEO gate, revisions, workflow save). */
(function () {
  const $ = (sel) => document.querySelector(sel);

  function updateCharCounts() {
    const title = ($("#deploy-seo-title")?.value || "").length;
    const desc = ($("#deploy-seo-desc")?.value || "").length;
    const tc = $("#seo-title-count");
    const dc = $("#seo-desc-count");
    if (tc) tc.textContent = title ? `(${title}/60)` : "";
    if (dc) dc.textContent = desc ? `(${desc}/160)` : "";
  }

  function setCanvasTab(tab) {
    document.querySelectorAll(".canvas-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.canvasTab === tab);
    });
    document.querySelectorAll(".canvas-panel").forEach((panel) => {
      panel.classList.add("hidden");
      panel.classList.remove("active");
    });
    const panel = $(`#canvas-panel-${tab}`);
    if (panel) {
      panel.classList.remove("hidden");
      panel.classList.add("active");
    }
  }

  async function saveDeployWorkflow() {
    if (!window.state?.activeTemplate) return;
    const deploy = window.collectDeployPayload();
    await window.api(`/api/templates/${window.state.activeTemplate.id}/save-deploy`, {
      method: "POST",
      body: JSON.stringify({ deploy }),
    });
    window.showToast("Workflow saved");
  }

  async function runSeoGate() {
    if (!window.state?.activeTemplate) return;
    const id = window.state.activeTemplate.id;
    await saveDeployWorkflow().catch(() => {});
    const report = await window.api(`/api/templates/${id}/seo-gate`);
    renderSeoGate(report);
    return report;
  }

  function renderSeoGate(report) {
    const scoreEl = $("#seo-gate-score");
    const list = $("#seo-gate-checks");
    if (!scoreEl || !list) return;
    const passed = report.passed;
    const label = report.estimated_score != null ? "Rank Math" : "SEO";
    let scoreLine = `<strong class="${passed ? "pass" : "fail"}">${report.estimated_score}/100</strong> (${label})`;
    if (report.rankmath_live_score) {
      const liveOk = report.rankmath_live_score >= 80;
      scoreLine += ` · live <strong class="${liveOk ? "pass" : "fail"}">${report.rankmath_live_score}/100</strong>`;
    }
    scoreLine += ` · ${report.word_count || 0} words`;
    scoreEl.innerHTML = scoreLine;
    list.innerHTML = "";
    const checks = report.checks || [];
    const rankmath = checks.filter((c) => String(c.name).startsWith("rankmath_"));
    const rows = rankmath.length ? rankmath : checks;
    for (const c of rows) {
      const li = document.createElement("li");
      li.className = `seo-check ${c.passed ? "pass" : "fail"}`;
      const name = String(c.name).replace(/^rankmath_/, "");
      li.textContent = `${c.passed ? "PASS" : "FAIL"} · ${name} - ${c.detail}`;
      list.appendChild(li);
    }
  }

  async function loadRevisions() {
    if (!window.state?.activeTemplate) return;
    const id = window.state.activeTemplate.id;
    const data = await window.api(`/api/templates/${id}/revisions`);
    const list = $("#revision-list");
    if (!list) return;
    list.innerHTML = "";
    const rows = data.revisions || [];
    if (!rows.length) {
      list.innerHTML = "<li class='muted'>No revisions yet.</li>";
      return;
    }
    for (const r of rows) {
      const li = document.createElement("li");
      li.className = "revision-item";
      li.innerHTML = `<div><strong>${window.escapeHtml(r.saved_at)}</strong><br><span class="muted">${window.escapeHtml(r.note || r.actor || "")}</span></div>`;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-sm";
      btn.textContent = "Restore";
      btn.addEventListener("click", async () => {
        if (!confirm("Restore this revision? Status returns to review if approved.")) return;
        await window.api(`/api/templates/${id}/revisions/restore`, {
          method: "POST",
          body: JSON.stringify({ revision_id: r.id }),
        });
        await window.openCanvas(id);
        window.showToast("Revision restored");
      });
      li.appendChild(btn);
      list.appendChild(li);
    }
  }

  async function previewElementor() {
    if (!window.state?.activeTemplate) return;
    const id = window.state.activeTemplate.id;
    const pre = $("#elementor-preview-json");
    if (pre) pre.textContent = "Loading Elementor data…";
    try {
      const outline = await window.api(`/api/templates/${id}/elementor-outline`);
      const deploy = await window.api(`/api/templates/${id}/deploy/preview`);
      if (pre) {
        pre.textContent = JSON.stringify(
          { outline, elementor_json_preview: { elements: deploy.elements } },
          null,
          2
        );
      }
    } catch (err) {
      if (pre) pre.textContent = String(err.message || err);
    }
  }

  async function rejectReview() {
    if (!window.state?.activeTemplate || !window.state.adminMode) return;
    const reason = prompt("Reason for request changes:");
    if (reason === null) return;
    const id = window.state.activeTemplate.id;
    await window.api(`/api/templates/${id}/reject-review`, {
      method: "POST",
      body: JSON.stringify({ reason, rejected_by: "Owner" }),
    });
    window.showToast("Sent back to draft");
    await window.openCanvas(id);
    await window.refreshTemplates();
  }

  function patchCollectDeployPayload() {
    const orig = window.collectDeployPayload;
    if (!orig || orig.__enterprise) return;
    window.collectDeployPayload = function () {
      const deploy = orig();
      deploy.page_type = $("#deploy-page-type")?.value || "standard";
      return deploy;
    };
    window.collectDeployPayload.__enterprise = true;
  }

  function patchFillDeployFields() {
    const orig = window.fillDeployFields;
    if (!orig || orig.__enterprise) return;
    window.fillDeployFields = function (data) {
      orig(data);
      const d = data.deploy || {};
      if ($("#deploy-page-type")) $("#deploy-page-type").value = d.page_type || "standard";
      updateCharCounts();
      loadRevisions().catch(() => {});
      runSeoGate().catch(() => {});
    };
    window.fillDeployFields.__enterprise = true;
  }

  function patchRenderComments() {
    const orig = window.renderComments;
    if (!orig || orig.__enterprise) return;
    window.renderComments = function (comments, listSel) {
      const list = $(listSel);
      if (!list) return;
      list.innerHTML = "";
      if (!comments.length) {
        list.innerHTML = '<li class="comment"><p>No comments yet.</p></li>';
        return;
      }
      for (const c of comments) {
        const li = document.createElement("li");
        li.className = `comment${c.resolved ? " resolved" : ""}`;
        li.innerHTML = `
          <div class="comment-top">
            <strong>${window.escapeHtml(c.author)}</strong>
            <span>${window.escapeHtml(c.section || "whole page")} · ${new Date(c.created_at).toLocaleString()}</span>
          </div>
          <p>${window.escapeHtml(c.text)}</p>`;
        if (!c.resolved && window.state?.activeTemplate) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "btn-sm";
          btn.textContent = "Resolve";
          btn.addEventListener("click", async () => {
            await window.api(
              `/api/templates/${window.state.activeTemplate.id}/comments/${c.id}/resolve`,
              { method: "PATCH", body: JSON.stringify({ resolved: true }) }
            );
            const fresh = await window.api(`/api/templates/${window.state.activeTemplate.id}`);
            window.state.activeTemplate = fresh;
            window.renderComments(fresh.comments || [], listSel);
            await window.refreshTemplates();
          });
          li.appendChild(btn);
        }
        list.appendChild(li);
      }
    };
    window.renderComments.__enterprise = true;
  }

  function patchRefreshPublishUi() {
    const orig = window.refreshPublishUi;
    if (!orig || orig.__enterprise) return;
    window.refreshPublishUi = function () {
      orig();
      const admin = window.state.adminMode;
      $("#deploy-reject-btn")?.classList.toggle("hidden", !admin);
    };
    window.refreshPublishUi.__enterprise = true;
  }

  function patchMountAiAssistant() {
    const orig = window.mountAiAssistant;
    if (!orig || orig.__enterprise) return;
    window.mountAiAssistant = function (container, opts) {
      orig(container, opts);
      const form = container.querySelector(".ai-assist-form");
      const btn = form?.querySelector("button[type=submit]");
      window.api("/api/agent/config").then((cfg) => {
        if (!cfg.has_api_key && btn) {
          btn.disabled = true;
          btn.textContent = "API key required";
        }
      }).catch(() => {});
    };
    window.mountAiAssistant.__enterprise = true;
  }

  function patchSubmitAndPublish() {
    const origSubmit = window.submitForReview;
    window.submitForReview = async function () {
      const report = await runSeoGate().catch(() => null);
      if (report && !report.passed) {
        alert("SEO gate must pass before submit. Open the SEO tab for details.");
        setCanvasTab("seo");
        return;
      }
      return origSubmit();
    };

    const origPublish = window.applyShotOnline;
    window.applyShotOnline = async function () {
      const report = await runSeoGate().catch(() => null);
      if (report && !report.passed) {
        const force = confirm(
          `SEO gate score is ${report.estimated_score}/100. Deploy draft anyway? (Owner override)`
        );
        if (!force) {
          setCanvasTab("seo");
          return;
        }
        if (!window.state.activeTemplate) return;
        const id = window.state.activeTemplate.id;
        const deploy = window.collectDeployPayload();
        const isNew = deploy.page_mode === "new";
        const wpStatus = window.state.activeTemplate?.deploy?.wp_status || "";
        const publishLive = !isNew && wpStatus === "publish";
        try {
          const result = await window.api(`/api/templates/${id}/deploy`, {
            method: "POST",
            body: JSON.stringify({
              post_id: deploy.post_id,
              deploy,
              publish: publishLive,
              force_publish: true,
              publish_key: window.state.publishKey,
              published_by: "Owner",
            }),
          });
          window.showToast(isNew || !publishLive ? "Draft saved (SEO override)" : "Published live (SEO override)");
          const openUrl = result.draft_url || result.live_url;
          if (openUrl) window.open(openUrl, "_blank");
          await window.openCanvas(id);
          await window.refreshTemplates();
        } catch (err) {
          alert(err.message || "Publish failed");
        }
        return;
      }
      return origPublish();
    };
  }

  function patchRenderTopbarFilters() {
    const orig = window.renderTopbarFilters;
    if (!orig || orig.__enterprise) return;
    window.renderTopbarFilters = function () {
      orig();
      $("#gallery-search-wrap")?.classList.remove("hidden");
      const input = $("#gallery-search");
      if (input && !input.__bound) {
        input.__bound = true;
        input.addEventListener("input", (e) => {
          window.state.searchQuery = e.target.value.trim().toLowerCase();
          window.renderTemplates();
        });
      }
    };
    window.renderTopbarFilters.__enterprise = true;
  }

  function patchRenderTemplates() {
    const orig = window.renderTemplates;
    if (!orig || orig.__enterprise) return;
    window.renderTemplates = function () {
      const q = window.state.searchQuery || "";
      if (q) {
        const saved = window.state.templates;
        window.state.templates = saved.filter(
          (t) =>
            (t.title || "").toLowerCase().includes(q) ||
            (t.site_id || "").toLowerCase().includes(q) ||
            (t.id || "").toLowerCase().includes(q)
        );
        orig();
        window.state.templates = saved;
        return;
      }
      orig();
    };
    window.renderTemplates.__enterprise = true;
  }

  function patchAgentForm() {
    const form = $("#agent-form");
    if (!form || form.__enterprise) return;
    form.__enterprise = true;
    form.addEventListener("submit", () => {
      const title = $("#agent-title")?.value.trim();
      if (title) form.dataset.title = title;
    }, true);
    const origHandler = form.onsubmit;
    form.addEventListener("submit", async (e) => {
      /* app.js handler runs; patch create body via fetch wrapper */
    });
  }

  function initEnterprise() {
    patchCollectDeployPayload();
    patchFillDeployFields();
    patchRenderComments();
    patchRefreshPublishUi();
    patchMountAiAssistant();
    patchSubmitAndPublish();
    patchRenderTopbarFilters();
    patchRenderTemplates();

    document.querySelectorAll(".canvas-tab").forEach((btn) => {
      btn.addEventListener("click", () => setCanvasTab(btn.dataset.canvasTab));
    });

    $("#deploy-save-btn")?.addEventListener("click", () => saveDeployWorkflow().catch((e) => alert(e.message)));
    $("#seo-gate-run")?.addEventListener("click", () => runSeoGate().catch((e) => alert(e.message)));
    $("#elementor-preview-btn")?.addEventListener("click", () => previewElementor().catch((e) => alert(e.message)));
    $("#deploy-reject-btn")?.addEventListener("click", () => rejectReview().catch((e) => alert(e.message)));
    $("#deploy-seo-title")?.addEventListener("input", updateCharCounts);
    $("#deploy-seo-desc")?.addEventListener("input", updateCharCounts);

    ["deploy-slug", "deploy-seo-title", "deploy-seo-keyword", "deploy-seo-desc", "deploy-canonical", "deploy-page-type"].forEach(
      (id) => {
        $(`#${id}`)?.addEventListener("change", () => {
          if (window.state?.activeTemplate) runSeoGate().catch(() => {});
        });
      }
    );
  }

  const originalBoot = window.boot;
  window.boot = async function () {
    await originalBoot();
    initEnterprise();
  };
  window.boot().catch(console.error);
})();
