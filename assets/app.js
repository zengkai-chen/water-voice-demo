const DATA = window.DEMO_DATA;
const CONDITION_ORDER = ["Clean", "20dB", "10dB", "5dB"];
const MODEL_ORDER = ["paraformer", "sensevoice"];
const state = {
  sampleId: DATA.samples[0].id,
  condition: "Clean",
  model: "paraformer",
};

const $ = (selector) => document.querySelector(selector);
const sampleSelect = $("#sampleSelect");
const conditionSelect = $("#conditionSelect");
const modelSelect = $("#modelSelect");

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function escapeRegex(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function highlightTokens(text, tokens) {
  const unique = [...new Set((tokens || []).filter(Boolean))].sort((a, b) => b.length - a.length);
  if (!unique.length) return escapeHtml(text);
  const matcher = new RegExp(unique.map(escapeRegex).join("|"), "g");
  let result = "";
  let cursor = 0;
  for (const match of text.matchAll(matcher)) {
    result += escapeHtml(text.slice(cursor, match.index));
    result += `<mark>${escapeHtml(match[0])}</mark>`;
    cursor = match.index + match[0].length;
  }
  return result + escapeHtml(text.slice(cursor));
}

function getSample() {
  return DATA.samples.find((sample) => sample.id === state.sampleId);
}

function getCondition() {
  return getSample().conditions[state.condition];
}

function getModelResult() {
  return getCondition().models[state.model];
}

function formatPercent(value) {
  return value === null || value === undefined ? "—" : `${(value * 100).toFixed(2)}%`;
}

function initSelectors() {
  sampleSelect.innerHTML = DATA.samples
    .map(
      (sample) =>
        `<option value="${sample.id}">${sample.id} · ${escapeHtml(sample.label)}</option>`
    )
    .join("");
  sampleSelect.value = state.sampleId;
  conditionSelect.value = state.condition;
  modelSelect.value = state.model;
}

function initTabs() {
  document.querySelectorAll(".module-tab").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".module-tab").forEach((item) => {
        item.classList.toggle("active", item === button);
        item.setAttribute("aria-selected", String(item === button));
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        const active = panel.dataset.panel === button.dataset.tab;
        panel.classList.toggle("active", active);
        panel.hidden = !active;
      });
    });
  });
}

function drawWaveform(canvas, values) {
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth || 220;
  const height = 74;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  ctx.fillStyle = "#f5f8fa";
  ctx.fillRect(0, 0, width, height);
  ctx.fillStyle = "#0a8580";
  const barGap = 1;
  const barWidth = Math.max(1, width / values.length - barGap);
  values.forEach((value, index) => {
    const h = Math.max(2, value * (height - 16));
    const x = index * (barWidth + barGap);
    ctx.fillRect(x, (height - h) / 2, barWidth, h);
  });
}

function renderContext() {
  const sample = getSample();
  $("#referenceText").textContent = sample.reference;
  $("#conditionSelect").value = state.condition;
  $("#modelSelect").value = state.model;
}

function renderOverview() {
  const d = DATA.dataset;
  const stats = [
    ["专业语音", d.professional_speech, "本地 Huihui TTS"],
    ["AISHELL-1", d.aishell, "通用普通话基线"],
    ["MIMII 噪声", d.mimii_segments, "泵机 2 · 风机 1"],
    ["四档音频", d.mixed_audio, "Clean / 20 / 10 / 5 dB"],
    ["开发集", d.dev_statements, "原始语句"],
    ["测试集", d.test_statements, "原始语句"],
  ];
  $("#statsGrid").innerHTML = stats
    .map(
      ([label, value, note]) =>
        `<article class="stat-card"><span>${label}</span><strong>${value}</strong><small>${note}</small></article>`
    )
    .join("");
  $("#datasetNote").textContent = d.note;
}

function renderAudio() {
  const sample = getSample();
  $("#audioGrid").innerHTML = CONDITION_ORDER.map((condition) => {
    const item = sample.conditions[condition];
    const snr =
      item.target_snr_db === null ? "原始参考" : `目标 ${item.target_snr_db} dB`;
    const noise = item.noise_id || "无附加噪声";
    return `
      <article class="audio-card ${condition === state.condition ? "selected" : ""}" data-condition="${condition}">
        <div class="audio-card-head">
          <strong>${condition}</strong>
          <span class="condition-badge">${snr}</span>
        </div>
        <div class="audio-meta"><span>${escapeHtml(noise)}</span><span>16 kHz · Mono</span></div>
        <canvas class="waveform" data-condition="${condition}" aria-label="${condition} 音频波形"></canvas>
        <audio controls preload="metadata" src="./${item.audio}"></audio>
      </article>`;
  }).join("");

  document.querySelectorAll(".audio-card").forEach((card) => {
    card.addEventListener("click", (event) => {
      if (event.target.closest("audio")) return;
      state.condition = card.dataset.condition;
      conditionSelect.value = state.condition;
      renderAll();
    });
  });
  document.querySelectorAll(".waveform").forEach((canvas) => {
    drawWaveform(canvas, sample.conditions[canvas.dataset.condition].waveform);
  });
}

function renderAsr() {
  const sample = getSample();
  const item = getCondition();
  $("#asrGrid").innerHTML = MODEL_ORDER.map((modelKey) => {
    const model = DATA.models[modelKey];
    const result = item.models[modelKey];
    const targetTerms = sample.target_terms;
    const matched = new Set(result.matched_terms);
    const termHtml = targetTerms
      .map(
        (term) =>
          `<span class="${matched.has(term) ? "hit" : "miss"}">${escapeHtml(term)} · ${matched.has(term) ? "命中" : "未命中"}</span>`
      )
      .join("");
    return `
      <article class="model-card ${modelKey === state.model ? "active" : ""}" data-model="${modelKey}">
        <div class="model-card-head">
          <div><h3>${escapeHtml(model.label)}</h3><div class="model-id">${escapeHtml(model.exact_id)}</div></div>
          <span class="condition-badge">${state.condition}</span>
        </div>
        <div class="metric-row">
          <div class="metric-box"><span>CER</span><strong>${formatPercent(result.cer)}</strong></div>
          <div class="metric-box"><span>术语命中</span><strong>${result.matched_terms.length}/${targetTerms.length}</strong></div>
          <div class="metric-box"><span>模型角色</span><strong>${modelKey === "paraformer" ? "主模型" : "对照"}</strong></div>
        </div>
        <div class="raw-output">${escapeHtml(result.raw_text)}</div>
        <div class="term-mini-row">${termHtml}</div>
      </article>`;
  }).join("");
  document.querySelectorAll(".model-card").forEach((card) => {
    card.addEventListener("click", () => {
      state.model = card.dataset.model;
      modelSelect.value = state.model;
      renderAll();
    });
  });
}

function renderCorrection() {
  const sample = getSample();
  const result = getModelResult();
  const model = DATA.models[state.model];
  const sources = result.correction_log.map((item) => item.source);
  const targets = result.correction_log.map((item) => item.target);

  $("#correctionSummary").innerHTML = `
    <div class="summary-box"><span>识别模型</span><strong>${escapeHtml(model.label)}</strong></div>
    <div class="summary-box"><span>自动修改</span><strong>${result.correction_log.length} 条</strong></div>
    <div class="summary-box"><span>人工复核标记</span><strong>${result.review_flags.length} 条</strong></div>`;
  $("#rawText").innerHTML = highlightTokens(result.raw_text, sources);
  $("#correctedText").innerHTML = highlightTokens(result.corrected_text, targets);
  $("#termCount").textContent = `${sample.target_terms.length} 个目标词`;
  $("#termChips").innerHTML = sample.target_terms
    .map((term) => `<span>${escapeHtml(term)}</span>`)
    .join("");
  $("#reviewFlags").innerHTML = result.review_flags.length
    ? result.review_flags
        .map(
          (flag) =>
            `<div class="review-item"><strong>${escapeHtml(flag.token)} → 候选“${escapeHtml(flag.candidate)}”</strong><p>${escapeHtml(flag.reason)}</p></div>`
        )
        .join("")
    : '<div class="empty-state">当前文本未触发 L3 拒改项。</div>';
  $("#logCount").textContent = `${result.correction_log.length} 条记录`;
  $("#correctionLogBody").innerHTML = result.correction_log.length
    ? result.correction_log
        .map(
          (item) =>
            `<tr><td><span class="level-pill ${item.level}">${item.level}</span></td><td>${escapeHtml(item.source)}</td><td><strong>${escapeHtml(item.target)}</strong></td><td>${escapeHtml(item.reason)}</td></tr>`
        )
        .join("")
    : '<tr><td colspan="4"><div class="empty-state">当前条件下未命中可自动执行的词典或受限模糊规则。</div></td></tr>';
}

function renderNormalize() {
  const result = getModelResult();
  const targets = result.normalization_log.map((item) => item.target);
  $("#normalizedFlow").innerHTML = `
    <article class="output-flow">
      <span>CORRECTED TEXT</span>
      <p>${escapeHtml(result.corrected_text)}</p>
    </article>
    <i>→</i>
    <article class="output-flow final">
      <span>NORMALIZED TEXT</span>
      <p>${highlightTokens(result.normalized_text, targets)}</p>
    </article>`;
  $("#normalizeCount").textContent = `${result.normalization_log.length} 条规则`;
  $("#normalizationLog").innerHTML = result.normalization_log.length
    ? result.normalization_log
        .map(
          (item) =>
            `<div class="rule-item"><strong>${escapeHtml(item.source)}</strong><span>→ ${escapeHtml(item.target)}</span><strong>${escapeHtml(item.type)} · ${escapeHtml(item.reason)}</strong></div>`
        )
        .join("")
    : '<div class="empty-state">本句没有命中当前 3—5 类数字单位书写规则。</div>';
  const badge = $("#reviewBadge");
  badge.className = `review-status ${result.review_required ? "required" : "safe"}`;
  badge.textContent = result.review_required ? "需要人工复核" : "未触发关键复核";
  const numericNote = result.normalization_log.length
    ? "本句包含数字或计量单位，规范化结果必须由人工确认。"
    : "本句没有命中单位规范化规则。";
  const l3Note = result.review_flags.length
    ? `另有 ${result.review_flags.length} 个 L3 候选项保留原文，等待人工判断。`
    : "没有 L3 拒改项。";
  $("#finalReview").innerHTML = `<p class="review-summary"><strong>${numericNote}</strong><br>${l3Note}<br>系统不提供设备控制指令，识别与纠错结果只作为离线记录参考。</p>`;
}

function renderAll() {
  renderContext();
  renderOverview();
  renderAudio();
  renderAsr();
  renderCorrection();
  renderNormalize();
}

sampleSelect.addEventListener("change", () => {
  state.sampleId = sampleSelect.value;
  renderAll();
});
conditionSelect.addEventListener("change", () => {
  state.condition = conditionSelect.value;
  renderAll();
});
modelSelect.addEventListener("change", () => {
  state.model = modelSelect.value;
  renderAll();
});
window.addEventListener("resize", () => {
  if (!$("#panel-audio").hidden) renderAudio();
});

initSelectors();
initTabs();
renderAll();
$("#footerMeta").textContent = `更新日期：${DATA.updated_at} · 数据为 TTS 合成专业语音与公开 MIMII 噪声`;
