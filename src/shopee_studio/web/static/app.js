const state = {
  overview: null,
  projects: [],
  folders: [],
  agents: [],
  providers: [],
  selectedSlug: null,
  projectDetail: null,
  activeVideoKind: "slideshow",
  pollTimer: null,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showToast(msg, ms = 3200) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), ms);
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = { detail: text }; }
  if (!res.ok) {
    throw new Error(data?.detail || `HTTP ${res.status}`);
  }
  return data;
}

function statusBadgeClass(status) {
  if (status === "Installed and verified" || status === "approved" || status === "EXPORT_READY") return "badge-ok";
  if (status === "Installed but not verified" || status === "Requires authentication" || status === "revision_requested") return "badge-warn";
  if (status === "Requires paid API access" || status === "rejected" || status === "blocked_approval") return "badge-err";
  return "badge-info";
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function switchTab(tabName) {
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
}

async function loadHealth() {
  const pill = $("#healthPill");
  const txt = $("#healthText");
  try {
    const h = await api("/api/health");
    pill.classList.add("ok");
    pill.classList.remove("err");
    txt.textContent = `Online :${h.port} · FFmpeg ${h.ffmpeg_ready ? "OK" : "Missing"}`;
  } catch {
    pill.classList.add("err");
    pill.classList.remove("ok");
    txt.textContent = "Server offline";
  }
}

async function loadGlobalData(keepSlug = true) {
  const [overview, agents, providers] = await Promise.all([
    api("/api/overview"),
    api("/api/agents"),
    api("/api/providers"),
  ]);
  state.overview = overview;
  state.projects = overview.projects || [];
  state.folders = overview.product_folders || [];
  state.agents = agents || [];
  state.providers = providers || [];

  renderKPIs();
  renderProjectList();
  renderFolderSelect();
  renderAgentsTable();
  renderProvidersTable();
  renderGraphStats();

  if (!keepSlug || !state.selectedSlug) {
    const preferred = state.projects.find((p) => p.slug === "mng-rompi") || state.projects[0];
    if (preferred) {
      await selectProject(preferred.slug);
    }
  } else if (state.projects.some((p) => p.slug === state.selectedSlug)) {
    await selectProject(state.selectedSlug);
  }
}

function renderKPIs() {
  const c = state.overview?.counts || {};
  $("#kpiGrid").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Agents Aktif</div><div class="kpi-val">${esc(c.agents ?? 0)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Providers Terdaftar</div><div class="kpi-val">${esc(c.providers ?? 0)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Provider Verified</div><div class="kpi-val">${esc(c.verified_providers ?? 0)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Workflow Stages</div><div class="kpi-val">${esc(c.workflow_stages ?? 16)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Marketing Skills</div><div class="kpi-val">${esc(c.marketing_skills ?? 0)}</div></div>
  `;
}

function renderProjectList() {
  const el = $("#projectList");
  if (!state.projects.length) {
    el.innerHTML = `<div class="muted small">Belum ada proyek. Klik "+ Proyek Baru".</div>`;
    return;
  }
  el.innerHTML = state.projects
    .map((p) => `
      <button class="project-item ${p.slug === state.selectedSlug ? "active" : ""}" data-slug="${esc(p.slug)}" type="button">
        <strong>${esc(p.slug)}</strong>
        <span>${esc(p.current_stage)}</span>
      </button>
    `).join("");
  $$(".project-item").forEach((btn) =>
    btn.addEventListener("click", () => selectProject(btn.dataset.slug))
  );
}

function renderFolderSelect() {
  const sel = $("#folderSelect");
  if (!state.folders.length) {
    sel.innerHTML = `<option value="">(Tidak ada folder di products/)</option>`;
    return;
  }
  sel.innerHTML = state.folders
    .map((f) => `<option value="${esc(f.name)}">${esc(f.name)} (${f.photo_count} foto, ${f.video_count} video)</option>`)
    .join("");
}

async function selectProject(slug) {
  state.selectedSlug = slug;
  renderProjectList();
  try {
    const detail = await api(`/api/projects/${encodeURIComponent(slug)}`);
    state.projectDetail = detail;
    $("#pageTitle").textContent = detail.product_input?.product_title || slug;
    const urlText = detail.product_input?.shopee_url || "Tanpa link afiliasi";
    $("#pageSubtitle").textContent = `${slug} · ${urlText}`;
    const stage = detail.state?.current_stage || "INPUT_RECEIVED";
    const badge = $("#currentStageBadge");
    badge.textContent = stage;
    badge.className = `badge ${stage === "EXPORT_READY" ? "badge-ok" : "badge-info"}`;

    renderCockpit();
    renderPreview();
    renderContentTab();
  } catch (err) {
    showToast(`Gagal memuat proyek: ${err.message}`);
  }
}

function renderCockpit() {
  const d = state.projectDetail;
  if (!d) return;
  const order = d.workflow_order || [];
  const curStage = d.state?.current_stage;
  const curIdx = order.indexOf(curStage);
  const approvals = d.state?.approvals || {};
  const gateStages = ["SCRIPT_APPROVAL", "STORYBOARD_APPROVAL", "FINAL_APPROVAL"];

  const awaitingGate = gateStages.find(
    (g) => curStage === g && approvals[g]?.status !== "approved"
  );

  const gateHtml = awaitingGate
    ? `
      <div class="gate-box">
        <div>
          <strong>Menunggu Persetujuan Manusia: ${esc(awaitingGate)}</strong>
          <div class="muted small">Pipeline sengaja berhenti agar operator memverifikasi klaim, naskah, visual, atau hasil render.</div>
        </div>
        <div class="row-wrap">
          <button class="btn btn-ok" data-approve-stage="${esc(awaitingGate)}" data-approve-dec="approved" type="button">Setujui (${esc(awaitingGate)})</button>
          <button class="btn btn-warn" data-approve-stage="${esc(awaitingGate)}" data-approve-dec="revision_requested" type="button">Minta Revisi</button>
        </div>
      </div>`
    : "";

  const stageChips = order
    .map((s, idx) => {
      const cls = idx < curIdx || curStage === "EXPORT_READY" ? "done" : idx === curIdx ? "current" : "";
      const app = approvals[s]?.status ? ` · ${approvals[s].status}` : "";
      return `<div class="stage-chip ${cls}"><strong>${idx + 1}. ${esc(s)}</strong><small>${esc(cls === "done" ? "selesai" : idx === curIdx ? "aktif" : "menunggu")}${esc(app)}</small></div>`;
    })
    .join("");

  $("#cockpitContent").innerHTML = `
    ${gateHtml}
    <div class="card">
      <div class="card-header">
        <h2>Kontrol Pipeline Resumable</h2>
        <span class="badge ${d.export_manifest?.auto_published ? "badge-err" : "badge-ok"}">auto_published: false</span>
      </div>
      <div class="row-wrap">
        <button class="btn btn-primary" id="btnRunE2E" type="button">Jalankan / Lanjutkan Pipeline (Run E2E)</button>
        <button class="btn" id="btnRenderSlideshow" type="button">Render HD Photo Slideshow (1080x1920)</button>
        <button class="btn btn-ghost" id="btnGoPreview" type="button">Lihat Preview Video</button>
      </div>
      <div class="muted small" style="margin-top:10px;">
        Foto asli: ${esc((d.product_input?.photo_paths || []).length)} · Video mentah: ${esc((d.product_input?.footage_paths || []).length)} · Voiceover: ${esc(d.voiceover_metadata?.provider || "belum ada")} (${esc(d.voiceover_metadata?.model_id || "-")})
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h2>State Machine (16 Stages)</h2>
        <span class="badge">${esc(curStage)}</span>
      </div>
      <div class="stage-strip">${stageChips}</div>
    </div>
  `;

  $$("[data-approve-stage]").forEach((btn) =>
    btn.addEventListener("click", () => handleApprove(btn.dataset.approveStage, btn.dataset.approveDec))
  );
  $("#btnRunE2E")?.addEventListener("click", handleRunE2E);
  $("#btnRenderSlideshow")?.addEventListener("click", handleRenderSlideshow);
  $("#btnGoPreview")?.addEventListener("click", () => switchTab("preview"));
}

function renderPreview() {
  const d = state.projectDetail;
  if (!d) return;
  const m = d.media_urls || {};
  const hasSS = Boolean(m.final_slideshow_hd_mp4);
  const hasVid = Boolean(m.final_mp4);
  if (state.activeVideoKind === "slideshow" && !hasSS && hasVid) state.activeVideoKind = "multi";
  if (state.activeVideoKind === "multi" && !hasVid && hasSS) state.activeVideoKind = "slideshow";

  const activeUrl = state.activeVideoKind === "slideshow" ? m.final_slideshow_hd_mp4 : m.final_mp4;
  const activeQA = state.activeVideoKind === "slideshow"
    ? (d.slideshow_quality_report || d.quality_report)
    : d.quality_report;

  const videoBlock = activeUrl
    ? `<div class="phone-frame"><video controls preload="metadata" src="${esc(activeUrl)}"></video></div>`
    : `<div class="card empty-state">Video belum dirender untuk proyek ini.</div>`;

  const downloads = [];
  if (m.final_slideshow_hd_mp4) downloads.push(`<a class="btn btn-sm btn-primary" href="${esc(m.final_slideshow_hd_mp4)}" download>Unduh HD Slideshow MP4</a>`);
  if (m.final_mp4) downloads.push(`<a class="btn btn-sm" href="${esc(m.final_mp4)}" download>Unduh Multi-Angle MP4</a>`);
  if (m.voiceover_wav) downloads.push(`<a class="btn btn-sm" href="${esc(m.voiceover_wav)}" download>Unduh voiceover.wav</a>`);
  if (m.captions_ass) downloads.push(`<a class="btn btn-sm" href="${esc(m.captions_ass)}" download>Unduh captions.ass</a>`);

  const voMeta = d.voiceover_metadata;
  const audioQa = d.audio_quality_report;
  const qaHtml = activeQA
    ? `
      <div class="card">
        <div class="card-header">
          <h2>Laporan QA Otomatis</h2>
          <span class="badge ${activeQA.export_ready ? "badge-ok" : "badge-err"}">export_ready: ${esc(activeQA.export_ready)}</span>
        </div>
        <div class="two-col-tight small">
          <div class="subcard">
            <h3>Video</h3>
            <div>Resolusi: <strong>${esc(activeQA.video?.width)}x${esc(activeQA.video?.height)}</strong></div>
            <div>FPS: <strong>${esc(activeQA.video?.fps)}</strong> · Codec: <strong>${esc(activeQA.video?.video_codec)}/${esc(activeQA.video?.audio_codec)}</strong></div>
            <div>Durasi: <strong>${esc(activeQA.video?.duration_sec)}s</strong></div>
            <div>Black frame: <strong>${esc(activeQA.video?.black_frames_detected)}</strong> · Corrupt: <strong>${esc(activeQA.video?.corrupt_media)}</strong></div>
          </div>
          <div class="subcard">
            <h3>Audio &amp; Konten</h3>
            <div>Loudness: <strong>${esc(activeQA.audio?.integrated_lufs ?? "-")} LUFS</strong></div>
            <div>Clipping: <strong>${esc(activeQA.audio?.clipping_detected)}</strong> · Silence: <strong>${esc(activeQA.audio?.excessive_silence)}</strong></div>
            <div>Fakta verified: <strong>${esc(activeQA.content?.product_facts_verified)}</strong></div>
            <div>Disclosure afiliasi: <strong>${esc(activeQA.content?.affiliate_disclosure_present)}</strong></div>
          </div>
        </div>
        <div class="muted small" style="margin-top:8px;">Critical failures: ${esc((activeQA.critical_failures || []).length)} · Warnings: ${esc((activeQA.warnings || []).length)}</div>
      </div>`
    : "";

  const audioHtml = m.voiceover_wav
    ? `
      <div class="card">
        <div class="card-header">
          <h2>Voiceover Master</h2>
          <span class="badge badge-info">${esc(voMeta?.provider || "-")} / ${esc(voMeta?.model_id || "-")}</span>
        </div>
        <audio controls style="width:100%;" src="${esc(m.voiceover_wav)}"></audio>
        <div class="muted small" style="margin-top:6px;">
          Durasi: ${esc(voMeta?.duration_sec ?? "-")}s · Peak: ${esc(audioQa?.peak_dbfs ?? "-")} dBFS · Loudness: ${esc(audioQa?.integrated_lufs ?? "-")} LUFS
        </div>
      </div>`
    : "";

  const framesHtml = (m.preview_frames || []).length
    ? `<div class="card"><h2>Preview Frames</h2><div class="photo-grid">${m.preview_frames.map((f) => `<a href="${esc(f.url)}" target="_blank" title="${esc(f.name)}"><img class="photo-thumb" src="${esc(f.url)}" alt="${esc(f.name)}"></a>`).join("")}</div></div>`
    : "";

  const photosHtml = (m.photos || []).length
    ? `<div class="card"><h2>Foto Produk Asli (${m.photos.length})</h2><div class="photo-grid">${m.photos.map((f) => `<a href="${esc(f.url)}" target="_blank" title="${esc(f.name)}"><img class="photo-thumb" src="${esc(f.url)}" alt="${esc(f.name)}"></a>`).join("")}</div></div>`
    : "";

  const csHtml = m.contact_sheet
    ? `<div class="card"><h2>Contact Sheet Multi-Angle</h2><img class="contact-sheet" src="${esc(m.contact_sheet)}" alt="Contact Sheet"></div>`
    : "";

  $("#previewContent").innerHTML = `
    <div class="preview-layout">
      <div class="stack-sm">
        <div class="row-wrap">
          <button class="btn btn-sm ${state.activeVideoKind === "slideshow" ? "btn-primary" : ""}" id="switchSS" type="button" ${hasSS ? "" : "disabled"}>HD Slideshow</button>
          <button class="btn btn-sm ${state.activeVideoKind === "multi" ? "btn-primary" : ""}" id="switchMulti" type="button" ${hasVid ? "" : "disabled"}>Multi-Angle</button>
        </div>
        ${videoBlock}
        <div class="row-wrap">${downloads.join("")}</div>
      </div>
      <div>
        ${audioHtml}
        ${qaHtml}
        ${framesHtml}
        ${csHtml}
        ${photosHtml}
      </div>
    </div>
  `;

  $("#switchSS")?.addEventListener("click", () => { state.activeVideoKind = "slideshow"; renderPreview(); });
  $("#switchMulti")?.addEventListener("click", () => { state.activeVideoKind = "multi"; renderPreview(); });
}

function renderContentTab() {
  const d = state.projectDetail;
  if (!d) return;
  const pi = d.product_intelligence;
  const ms = d.marketing_strategy;
  const sc = d.video_script;
  const sp = d.social_packaging;
  const genMeta = d.generation_metadata || [];

  const factsRows = (pi?.verified_facts || [])
    .map((f) => `<tr><td><span class="badge badge-ok">Verified</span></td><td>${esc(f.label || f.key || "-")}</td><td>${esc(f.value || f.statement || "")}</td></tr>`)
    .join("");
  const assumpRows = (pi?.assumptions_requiring_confirmation || [])
    .map((a) => `<tr><td><span class="badge badge-warn">Asumsi</span></td><td>Perlu Konfirmasi</td><td>${esc(typeof a === "string" ? a : a.statement || JSON.stringify(a))}</td></tr>`)
    .join("");

  const anglesHtml = (ms?.creative_angles || [])
    .map((a) => `
      <div class="subcard">
        <h3>${esc(a.angle_name || a.title || a.angle_id)}</h3>
        <div class="small muted">${esc(a.core_message || a.hook_idea || a.rationale || "")}</div>
      </div>`)
    .join("");

  const scenesHtml = (sc?.scenes || [])
    .map((s) => `<tr><td>#${esc(s.scene_number)}</td><td>${esc(s.beat_label)}<br><small class="muted">${esc(s.duration_sec)}s</small></td><td>${esc(s.voiceover_text)}</td><td>${esc(s.on_screen_text)}</td></tr>`)
    .join("");

  const socialHtml = (sp?.posts || [])
    .map((p, idx) => {
      const fullCopy = `${p.opening_line}\n\n${p.description}\n\n${(p.benefits || []).map((b) => "• " + b).join("\n")}\n\n${p.cta}\n\n${(p.hashtags || []).join(" ")}\n\n${p.affiliate_disclosure}`;
      return `
        <div class="subcard stack-sm">
          <div class="card-header" style="margin-bottom:0;">
            <h3>${esc(p.platform)}</h3>
            <button class="btn btn-sm" data-copy-idx="${idx}" type="button">Salin Caption</button>
          </div>
          <pre class="code-box" style="margin:0;">${esc(fullCopy)}</pre>
        </div>`;
    })
    .join("");

  const genHtml = Array.isArray(genMeta) && genMeta.length
    ? `<pre class="code-box">${esc(JSON.stringify(genMeta, null, 2))}</pre>`
    : `<div class="muted small">Belum ada rencana B-roll sintetis.</div>`;

  $("#contentTabBody").innerHTML = `
    <div class="card">
      <h2>Product Intelligence (Fakta Terverifikasi vs Asumsi)</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Status</th><th>Label</th><th>Detail</th></tr></thead>
          <tbody>${factsRows || assumpRows ? factsRows + assumpRows : `<tr><td colspan="3" class="muted">Belum ada analisis produk.</td></tr>`}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h2>Marketing Angles (${esc((ms?.creative_angles || []).length)})</h2>
      <div class="angle-grid">${anglesHtml || `<div class="muted small">Belum ada strategi marketing.</div>`}</div>
    </div>

    <div class="card">
      <div class="card-header">
        <h2>Video Script Scene-by-Scene</h2>
        <span class="badge">${esc(sc ? `v${sc.version} · ${sc.estimated_duration_sec}s` : "-")}</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Scene</th><th>Beat</th><th>Voiceover</th><th>Teks Layar</th></tr></thead>
          <tbody>${scenesHtml || `<tr><td colspan="4" class="muted">Belum ada script.</td></tr>`}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h2>Social Packaging (Distinct Per Platform + Disclosure)</h2>
      <div class="social-grid">${socialHtml || `<div class="muted small">Belum ada social packaging.</div>`}</div>
    </div>

    <div class="card">
      <div class="card-header">
        <h2>Planner B-Roll AI Opsional (Phase 6)</h2>
        <span class="badge badge-warn">synthetic_ai_media</span>
      </div>
      <form id="brollForm" class="stack-sm">
        <label class="field">
          <span>Prompt Visual B-Roll</span>
          <input name="prompt" type="text" required placeholder="Contoh: Atmospheric misty mountain trail background B-roll">
        </label>
        <div class="two-col-tight">
          <label class="field">
            <span>Preferred Provider</span>
            <select name="preferred_provider">
              <option value="">Otomatis (fallback chain)</option>
              <option value="dreamina">dreamina (verified MCP)</option>
              <option value="kling_ai">kling_ai (verified MCP)</option>
              <option value="invideo">invideo (verified MCP, free edits)</option>
              <option value="heygen">heygen (test fallback)</option>
              <option value="gemini_omni">gemini_omni</option>
            </select>
          </label>
          <label class="field">
            <span>Modalitas</span>
            <select name="modality">
              <option value="video">video</option>
              <option value="image">image</option>
            </select>
          </label>
        </div>
        <div class="row-wrap">
          <label class="checkbox-field"><input type="checkbox" name="spend_approved"> Spend Approved (biaya/kredit)</label>
          <label class="checkbox-field"><input type="checkbox" name="depicts_product"> Menampilkan Produk</label>
          <label class="checkbox-field"><input type="checkbox" name="storyboard_approved"> Storyboard Approved</label>
        </div>
        <button class="btn btn-primary" type="submit" style="width:fit-content;">Rencanakan B-Roll</button>
      </form>
      <div id="brollHistory" style="margin-top:10px;">${genHtml}</div>
    </div>
  `;

  $$("[data-copy-idx]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const p = sp.posts[Number(btn.dataset.copyIdx)];
      const txt = `${p.opening_line}\n\n${p.description}\n\n${(p.benefits || []).map((b) => "• " + b).join("\n")}\n\n${p.cta}\n\n${(p.hashtags || []).join(" ")}\n\n${p.affiliate_disclosure}`;
      try {
        await navigator.clipboard.writeText(txt);
        showToast(`Caption ${p.platform} disalin!`);
      } catch {
        showToast("Clipboard tidak tersedia di browser ini.");
      }
    });
  });

  $("#brollForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const rec = await api(`/api/projects/${encodeURIComponent(state.selectedSlug)}/plan-broll`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: fd.get("prompt"),
          modality: fd.get("modality"),
          preferred_provider: fd.get("preferred_provider") || null,
          depicts_product: fd.get("depicts_product") === "on",
          spend_approved: fd.get("spend_approved") === "on",
          storyboard_approved: fd.get("storyboard_approved") === "on",
        }),
      });
      showToast(`Status B-roll: ${rec.status} (${rec.provider_id})`);
      await selectProject(state.selectedSlug);
    } catch (err) {
      showToast(`Gagal merencanakan B-roll: ${err.message}`);
    }
  });
}

function renderAgentsTable() {
  const rows = state.agents
    .map((a, i) => `
      <tr>
        <td>${i + 1}</td>
        <td class="mono"><strong>${esc(a.agent_id)}</strong></td>
        <td>${esc(a.role)}</td>
        <td class="mono small">${esc((a.owned_stages || []).join(", ") || "(parallel bundle)")}</td>
        <td class="small">${esc(a.human_gate || "—")}</td>
      </tr>`)
    .join("");
  $("#agentsTableWrap").innerHTML = `
    <table>
      <thead><tr><th>#</th><th>Agent ID</th><th>Peran</th><th>Owned Stage(s)</th><th>Human Gate</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>`;
}

function renderProvidersTable() {
  const rows = state.providers
    .map((p) => `
      <tr>
        <td class="mono"><strong>${esc(p.provider_id)}</strong></td>
        <td>${esc(p.category)}</td>
        <td><span class="badge ${statusBadgeClass(p.status)}">${esc(p.status)}</span></td>
        <td class="small">${esc(p.license)}${p.isolated_out_of_process ? " · isolated" : ""}</td>
        <td class="small muted">${esc(p.detail)}</td>
        <td><button class="btn btn-sm" data-verify-provider="${esc(p.provider_id)}" type="button">Uji / Cek</button></td>
      </tr>`)
    .join("");
  $("#providersTableWrap").innerHTML = `
    <table>
      <thead><tr><th>Provider</th><th>Kategori</th><th>Status</th><th>Lisensi</th><th>Detail</th><th>Probe Live</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
    <pre class="code-box hidden" id="providerVerifyOutput"></pre>`;

  $$("[data-verify-provider]").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const pid = btn.dataset.verifyProvider;
      const out = $("#providerVerifyOutput");
      btn.disabled = true;
      btn.textContent = "Mengecek...";
      try {
        const res = await api(`/api/providers/${encodeURIComponent(pid)}/verify`, { method: "POST" });
        out.classList.remove("hidden");
        out.textContent = JSON.stringify(res, null, 2);
        showToast(`${pid}: ${res.verified_live ? "Terverifikasi live" : res.status}`);
      } catch (err) {
        out.classList.remove("hidden");
        out.textContent = `Error: ${err.message}`;
        showToast(`Gagal cek ${pid}: ${err.message}`);
      } finally {
        btn.disabled = false;
        btn.textContent = "Uji / Cek";
      }
    })
  );
}

function renderGraphStats() {
  const g = state.overview?.graph_summary;
  if (!g) {
    $("#graphStatsWrap").innerHTML = `<div class="muted small">DEPENDENCY_MAP.json belum ditemukan.</div>`;
    return;
  }
  $("#graphStatsWrap").innerHTML = `
    <div class="subcard">Python Modules: <strong>${esc(g.python_modules)}</strong></div>
    <div class="subcard">Extracted Import Edges: <strong>${esc(g.extracted_import_edges)}</strong></div>
    <div class="subcard">Agent ↔ Stage Edges: <strong>${esc(g.extracted_agent_stage_edges)}</strong> · MCP Edges: <strong>${esc(g.extracted_mcp_edges)}</strong></div>
    <div class="subcard">Duplicate Stage Owners: <strong>${esc(Object.keys(g.duplicate_stage_owners || {}).length)}</strong> · Mismatches: <strong>${esc((g.stage_owner_mismatches || []).length)}</strong></div>
  `;
}

function startJobPolling(jobId, label) {
  const banner = $("#jobBanner");
  const msg = $("#jobMessage");
  const spin = $("#jobSpinner");
  banner.classList.remove("hidden");
  spin.classList.remove("hidden");
  msg.textContent = `${label} sedang berjalan (job ${jobId})...`;

  clearInterval(state.pollTimer);
  state.pollTimer = setInterval(async () => {
    try {
      const job = await api(`/api/jobs/${encodeURIComponent(jobId)}`);
      if (job.status === "completed") {
        clearInterval(state.pollTimer);
        spin.classList.add("hidden");
        msg.textContent = `${label} selesai!`;
        showToast(`${label} selesai.`);
        await loadGlobalData(true);
      } else if (job.status === "failed") {
        clearInterval(state.pollTimer);
        spin.classList.add("hidden");
        msg.textContent = `${label} gagal: ${job.error}`;
        showToast(`${label} gagal.`);
      }
    } catch {
      clearInterval(state.pollTimer);
    }
  }, 1500);
}

async function handleApprove(stage, decision) {
  try {
    await api(`/api/projects/${encodeURIComponent(state.selectedSlug)}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stage, decision }),
    });
    showToast(`${stage}: ${decision}`);
    await loadGlobalData(true);
  } catch (err) {
    showToast(`Gagal approval: ${err.message}`);
  }
}

async function handleRunE2E() {
  try {
    const job = await api(`/api/projects/${encodeURIComponent(state.selectedSlug)}/run-e2e`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ render_slideshow: true }),
    });
    startJobPolling(job.job_id, `Run E2E (${state.selectedSlug})`);
  } catch (err) {
    showToast(`Gagal memulai E2E: ${err.message}`);
  }
}

async function handleRenderSlideshow() {
  try {
    const job = await api(`/api/projects/${encodeURIComponent(state.selectedSlug)}/render-slideshow`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ width: 1080, height: 1920, fps: 30 }),
    });
    startJobPolling(job.job_id, `Render HD Slideshow (${state.selectedSlug})`);
  } catch (err) {
    showToast(`Gagal memulai render: ${err.message}`);
  }
}

function wireEvents() {
  $$(".nav-item").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  $("#refreshBtn").addEventListener("click", () => { loadHealth(); loadGlobalData(true); });
  $("#dismissJobBtn").addEventListener("click", () => $("#jobBanner").classList.add("hidden"));

  // Modal controls
  const modal = $("#newProjectModal");
  $("#openNewProjectBtn").addEventListener("click", () => modal.classList.remove("hidden"));
  $("#closeModalBtn").addEventListener("click", () => modal.classList.add("hidden"));
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.add("hidden"); });

  $$(".seg-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      $$(".seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      const isUpload = btn.dataset.mode === "upload";
      $("#uploadForm").classList.toggle("hidden", !isUpload);
      $("#folderForm").classList.toggle("hidden", isUpload);
    })
  );

  // Direct Upload Form
  $("#uploadForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    fd.set("run_phase2", e.target.run_phase2.checked ? "true" : "false");
    try {
      const res = await api("/api/projects/upload", { method: "POST", body: fd });
      modal.classList.add("hidden");
      e.target.reset();
      showToast(`Proyek '${res.project_slug}' berhasil dibuat (${res.saved_files.length} aset).`);
      await loadGlobalData(false);
      await selectProject(res.project_slug);
      switchTab("cockpit");
    } catch (err) {
      showToast(`Upload gagal: ${err.message}`);
    }
  });

  // Ingest Folder Form
  $("#folderForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api("/api/projects/from-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          folder_name: fd.get("folder_name"),
          slug: fd.get("slug") || null,
          shopee_url: fd.get("shopee_url") || null,
          price_display: fd.get("price_display") || null,
          run_phase2: e.target.run_phase2.checked,
        }),
      });
      modal.classList.add("hidden");
      showToast(`Folder berhasil di-ingest ke proyek '${res.project_slug}'.`);
      await loadGlobalData(false);
      await selectProject(res.project_slug);
      switchTab("cockpit");
    } catch (err) {
      showToast(`Ingest gagal: ${err.message}`);
    }
  });

  // Model Router Tester
  $$(".chip").forEach((c) =>
    c.addEventListener("click", () => {
      $("#routeProfile").value = c.dataset.profile;
      $("#routePreferred").value = c.dataset.model;
    })
  );
  $("#routeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const profile = $("#routeProfile").value;
    const pref = $("#routePreferred").value.trim();
    const qs = new URLSearchParams({ task_profile: profile });
    if (pref) qs.set("preferred", pref);
    try {
      const res = await api(`/api/models/route?${qs.toString()}`);
      $("#routeResult").textContent = JSON.stringify(res, null, 2);
    } catch (err) {
      $("#routeResult").textContent = `Error: ${err.message}`;
    }
  });
}

(async function init() {
  wireEvents();
  await loadHealth();
  await loadGlobalData(false);
})();
