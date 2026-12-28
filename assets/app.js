const DATA = window.DEMO_DATA;
const KNOWLEDGE = window.DOMAIN_KNOWLEDGE;
const CONDITION_ORDER = ["Clean", "20dB", "10dB", "5dB"];
const MODEL_ORDER = ["paraformer", "sensevoice"];
const state = {
  sampleId: DATA.samples[0].id,
  condition: "Clean",
  model: "paraformer",
  upload: null,
  contractText: "",
};

const $ = (selector) => document.querySelector(selector);
const sampleSelect = $("#sampleSelect");
const conditionSelect = $("#conditionSelect");
const modelSelect = $("#modelSelect");
const offlineAudioInput = $("#offlineAudioInput");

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

function formatBytes(value) {
  if (!Number.isFinite(value)) return "—";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / 1024 / 1024).toFixed(2)} MB`;
}

function getKnowledgeEntry(term) {
  return KNOWLEDGE.entries.find((entry) => entry.term === term);
}

function getRelevantKnowledgeEntries(sample, result) {
  const requested = new Set([
    ...sample.target_terms,
    ...result.correction_log.map((item) => item.target),
  ]);
  const matched = KNOWLEDGE.entries.filter((entry) => requested.has(entry.term));
  return matched.length ? matched : KNOWLEDGE.entries.slice(0, 3);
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

function isSupportedAudioFile(file) {
  return file.type.startsWith("audio/") || /\.(wav|mp3|m4a|flac|ogg)$/i.test(file.name);
}

async function decodeWaveform(file) {
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) return null;
  const context = new AudioContextClass();
  try {
    const buffer = await file.arrayBuffer();
    const decoded = await context.decodeAudioData(buffer.slice(0));
    const channel = decoded.getChannelData(0);
    const bins = 84;
    const size = Math.max(1, Math.floor(channel.length / bins));
    const peaks = [];
    for (let bin = 0; bin < bins; bin += 1) {
      const start = bin * size;
      const end = Math.min(channel.length, start + size);
      let peak = 0;
      for (let index = start; index < end; index += 1) {
        peak = Math.max(peak, Math.abs(channel[index]));
      }
      peaks.push(peak);
    }
    const maximum = Math.max(...peaks) || 1;
    return peaks.map((value) => Number((value / maximum).toFixed(3)));
  } finally {
    await context.close().catch(() => {});
  }
}

function renderUploadedAudioState() {
  const container = $("#uploadedAudioState");
  if (!state.upload) {
    container.innerHTML =
      '<div class="empty-state">尚未选择本机音频；右侧仍可使用预置开发集案例。</div>';
    return;
  }
  const item = state.upload;
  container.innerHTML = `
    <div class="uploaded-file">
      <div class="uploaded-file-head">
        <div>
          <strong>${escapeHtml(item.name)}</strong>
          <span>${formatBytes(item.size)} · 仅本地试听</span>
        </div>
        <button class="file-remove" id="removeUploadedAudio" type="button">移除</button>
      </div>
      <audio controls preload="metadata" src="${item.url}"></audio>
      ${
        item.waveform
          ? '<canvas class="uploaded-waveform" id="uploadedWaveform" aria-label="本机音频波形"></canvas>'
          : '<p class="interface-note">若浏览器不支持该音频编码，可能只能试听或无法解析波形。</p>'
      }
    </div>`;
  const removeButton = $("#removeUploadedAudio");
  if (removeButton) {
    removeButton.addEventListener("click", () => {
      URL.revokeObjectURL(state.upload.url);
      state.upload = null;
      offlineAudioInput.value = "";
      renderAudio();
      renderIntegration();
    });
  }
  if (item.waveform) {
    drawWaveform($("#uploadedWaveform"), item.waveform);
  }
}

function renderPipelineStatus() {
  const usingUpload = Boolean(state.upload);
  const sample = getSample();
  const condition = getCondition();
  const items = usingUpload
    ? [
        ["离线音频输入", state.upload.name, "done", "本地完成"],
        ["噪声混合", "本机音频不自动混入 MIMII 噪声", "waiting", "未处理"],
        ["去噪", "等待第七组平台接口", "waiting", "待接入"],
        ["预训练 ASR", "需由本地 Python 服务推理", "waiting", "待接入"],
        ["术语纠错与规范化", "需接收 ASR 文本后处理", "waiting", "待接入"],
        ["人工复核标记", "关键数值仍需人工确认", "waiting", "待生成"],
      ]
    : [
        [
          "离线音频输入",
          `${sample.id} · ${sample.label}`,
          "done",
          "本地试听",
        ],
        [
          "噪声混合",
          condition.target_snr_db === null
            ? "Clean 原始条件"
            : `目标 ${condition.target_snr_db} dB · ${condition.noise_type || "MIMII 噪声"}`,
          "done",
          "已生成",
        ],
        ["去噪", "等待第七组平台接口", "waiting", "待接入"],
        ["预训练 ASR", `${DATA.models[state.model].label} 预计算结果`, "done", "演示数据"],
        ["术语纠错", `${getModelResult().correction_log.length} 条规则记录`, "done", "演示数据"],
        [
          "人工复核标记",
          getModelResult().review_required ? "当前案例需要复核" : "当前案例未触发关键复核",
          "done",
          "已生成",
        ],
      ];
  $("#pipelineMode").textContent = usingUpload ? "本机离线音频" : "预置案例";
  $("#pipelineStatus").innerHTML = items
    .map(
      ([label, detail, status, badge]) => `
        <li class="${status}">
          <strong>${escapeHtml(label)}</strong>
          <span>${escapeHtml(detail)}</span>
          <em>${escapeHtml(badge)}</em>
        </li>`
    )
    .join("");
}

async function handleOfflineAudio(file) {
  if (!file) return;
  if (!isSupportedAudioFile(file)) {
    $("#uploadedAudioState").innerHTML =
      '<div class="upload-error">请选择 WAV、MP3、M4A、FLAC 或 OGG 音频文件。</div>';
    return;
  }
  if (state.upload?.url) URL.revokeObjectURL(state.upload.url);
  const url = URL.createObjectURL(file);
  state.upload = {
    name: file.name,
    size: file.size,
    type: file.type,
    url,
    waveform: null,
  };
  renderAudio();
  renderIntegration();
  try {
    const waveform = await decodeWaveform(file);
    if (state.upload?.url === url && waveform) {
      state.upload.waveform = waveform;
      renderUploadedAudioState();
    }
  } catch (error) {
    console.info("当前浏览器无法解析该文件的波形：", error);
  }
}

function initOfflineAudioInput() {
  const card = $("#uploadCard");
  const dropzone = card.querySelector(".upload-dropzone");
  offlineAudioInput.addEventListener("change", () => {
    handleOfflineAudio(offlineAudioInput.files[0]);
  });
  ["dragenter", "dragover"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.add("dragging");
    });
  });
  ["dragleave", "drop"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.remove("dragging");
    });
  });
  dropzone.addEventListener("drop", (event) => {
    handleOfflineAudio(event.dataTransfer.files[0]);
  });
}

function renderAudio() {
  const sample = getSample();
  renderUploadedAudioState();
  renderPipelineStatus();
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
  $("#knowledgeSourceName").textContent = `${KNOWLEDGE.name} · ${KNOWLEDGE.entries.length} 条`;
  $("#knowledgeSourceNote").textContent = `${KNOWLEDGE.status} ${KNOWLEDGE.boundary}`;
  const knowledgeEntries = getRelevantKnowledgeEntries(sample, result);
  $("#knowledgeEntries").innerHTML = knowledgeEntries
    .map(
      (entry) => `
        <div class="kb-entry">
          <div>
            <strong>${escapeHtml(entry.term)} · ${escapeHtml(entry.pinyin)}</strong>
            <small>${escapeHtml(entry.source)} · 混淆变体 ${entry.variants.length} 个 · ${escapeHtml(entry.note)}</small>
          </div>
          <em>${entry.context.length} 个上下文词</em>
        </div>`
    )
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
        .map((item) => {
          const knowledge = getKnowledgeEntry(item.target);
          const sourceNote = knowledge
            ? `<small class="log-source">术语源：${escapeHtml(knowledge.source)}</small>`
            : '<small class="log-source">术语源：受限模糊规则</small>';
          return `<tr><td><span class="level-pill ${item.level}">${item.level}</span></td><td>${escapeHtml(item.source)}</td><td><strong>${escapeHtml(item.target)}</strong></td><td>${sourceNote}${escapeHtml(item.reason)}</td></tr>`;
        })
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

function buildContract() {
  const sample = getSample();
  const condition = getCondition();
  const result = getModelResult();
  const model = DATA.models[state.model];
  const reviewReasons = [
    ...result.review_flags.map((item) => `${item.token} → ${item.candidate}：${item.reason}`),
    ...result.normalization_log.map(
      (item) => `${item.source} → ${item.target}：关键数值需要人工确认`
    ),
  ];
  return {
    contract_version: "0.2",
    processing_mode: "precomputed_demo",
    sample_id: sample.id,
    reference_text: sample.reference,
    audio: {
      condition: state.condition,
      reference_audio: `./${condition.audio}`,
      denoised_audio: null,
      target_snr_db: condition.target_snr_db,
      noise_type: condition.noise_type || null,
    },
    uploaded_input: state.upload
      ? {
          filename: state.upload.name,
          size_bytes: state.upload.size,
          stage: "local_preview_only",
          uploaded_to_server: false,
        }
      : null,
    asr: {
      model: model.label,
      model_id: model.exact_id,
      raw_text: result.raw_text,
      cer_demo: result.cer,
      matched_terms: result.matched_terms,
    },
    correction: {
      target_terms: sample.target_terms,
      knowledge_source: {
        name: KNOWLEDGE.name,
        version: KNOWLEDGE.version,
        file: KNOWLEDGE.source_file,
        status: KNOWLEDGE.status,
      },
      corrections: result.correction_log,
      corrected_text: result.corrected_text,
    },
    normalization: {
      rules: result.normalization_log,
      normalized_text: result.normalized_text,
    },
    review: {
      required: result.review_required,
      flags: result.review_flags,
      reasons: reviewReasons,
      manual_confirmation_required: true,
    },
    stage_status: {
      offline_input: "ready",
      noise_mixing: state.upload ? "not_performed" : "precomputed",
      denoise: "awaiting_team_interface",
      asr: state.upload ? "awaiting_local_service" : "precomputed_demo",
      correction: state.upload ? "awaiting_local_service" : "precomputed_demo",
      normalization: state.upload ? "awaiting_local_service" : "precomputed_demo",
    },
    downstream: {
      intent_recognition: {
        owner: "李鸿斌",
        status: "not_connected",
        result: null,
      },
      natural_language_clarification: {
        owner: "刘佳祁",
        status: "not_connected",
        result: null,
        llm_api_used_by_core_pipeline: false,
      },
    },
  };
}

function renderIntegration() {
  state.contractText = JSON.stringify(buildContract(), null, 2);
  $("#contractOutput").textContent = state.contractText;
}

async function copyContract() {
  const feedback = $("#copyFeedback");
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(state.contractText);
    } else {
      const helper = document.createElement("textarea");
      helper.value = state.contractText;
      helper.style.position = "fixed";
      helper.style.opacity = "0";
      document.body.appendChild(helper);
      helper.select();
      document.execCommand("copy");
      helper.remove();
    }
    feedback.textContent = "当前案例 JSON 已复制。";
  } catch (error) {
    feedback.textContent = "浏览器未允许自动复制，请选中上方 JSON 后手动复制。";
  }
}

function downloadContract() {
  const blob = new Blob([state.contractText], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `water-voice-${state.sampleId}-${state.condition}-${state.model}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  $("#copyFeedback").textContent = "当前案例 JSON 已下载。";
}

function renderAll() {
  renderContext();
  renderOverview();
  renderAudio();
  renderAsr();
  renderCorrection();
  renderNormalize();
  renderIntegration();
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
$("#copyContractButton").addEventListener("click", copyContract);
$("#downloadContractButton").addEventListener("click", downloadContract);
window.addEventListener("resize", () => {
  if (!$("#panel-audio").hidden) renderAudio();
});

initSelectors();
initTabs();
initOfflineAudioInput();
renderAll();
$("#footerMeta").textContent = `原型 v0.2 · 更新日期：${DATA.updated_at} · 数据为 TTS 合成专业语音与公开 MIMII 噪声`;
