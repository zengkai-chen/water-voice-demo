# 水厂工业语音识别与术语纠错演示

这是一个独立的组内静态演示页面，暂不接入老师提供的 `aiops6-react` 平台。

## 本地打开

直接双击 `index.html`，或在当前目录运行：

```powershell
python -m http.server 8080
```

然后打开：

`http://127.0.0.1:8080/`

## 演示模块

1. 数据总览。
2. 本机离线音频选择与试听、预置原始语音→20/10/5 dB 加噪语音试听与波形，以及去噪接口状态。
3. Paraformer-zh 与 SenseVoiceSmall 原始识别对比。
4. 知识库术语来源、热词与三级术语纠错、修改日志和 L3 人工复核。
5. 数字单位规范化、规则日志和最终复核提示。
6. 第七组接口与责任边界、当前案例标准 JSON 输出和复制功能。

## 离线音频输入与去噪边界

- 页面可以读取本机 WAV、MP3、M4A、FLAC、OGG 文件并在浏览器本地试听、解析波形。
- 文件不会上传到服务器，静态页面不会在浏览器内运行 ASR 模型。
- 当前没有真实的去噪算法输出。去噪步骤明确显示为“等待第七组平台接口”，不会用 Clean 音频冒充去噪结果。
- 意图识别和大模型澄清属于第七组下游平台模块，不是陈增凯个人论文核心系统的运行依赖。

## 如何修改

- 页面结构：`index.html`
- 样式：`assets/style.css`
- 交互：`assets/app.js`
- 演示数据：`data/demo-data.js`
- 知识库术语源：`data/domain-knowledge.js`
- 示例音频：`assets/audio/`

修改 `data/demo-data.js` 中的文本、模型输出、纠错日志或复核标记后刷新页面即可看到变化。
修改 `data/domain-knowledge.js` 中的术语、拼音、混淆变体和上下文关键词后刷新页面即可更新知识库展示。

## 数据口径

- 30 条专业语音为本地 Huihui TTS 合成数据。
- 50 条 AISHELL-1 为公开普通话基线。
- 3 段噪声来自 MIMII 官方数据。
- 120 条 Clean、20、10、5 dB 音频由专业语音与 MIMII 噪声混合生成。
- 当前页面不训练、不微调模型，不调用 LLM API，不提供设备控制接口。
- 当前页面属于可运行原型，ASR 与纠错结果来自预计算演示数据；正式结论仍以完整测试集实验为准。

## 后续接入老师的平台

接入时不直接修改当前演示仓库，而是将本页面作为独立模块或标签页接入。建议保持以下 JSON 数据契约：

```json
{
  "contract_version": "0.2",
  "processing_mode": "precomputed_demo",
  "sample_id": "001",
  "reference_text": "……",
  "audio": {
    "condition": "5dB",
    "reference_audio": "./assets/audio/.../5db.wav",
    "denoised_audio": null,
    "target_snr_db": 5,
    "noise_type": "pump"
  },
  "asr": {
    "model": "Paraformer-zh",
    "raw_text": "……",
    "cer_demo": 0.09,
    "matched_terms": ["排泥周期"]
  },
  "correction": {
    "knowledge_source": {},
    "corrections": [],
    "corrected_text": "……"
  },
  "normalization": {
    "rules": [],
    "normalized_text": "……"
  },
  "review": {
    "required": true,
    "flags": [],
    "reasons": [],
    "manual_confirmation_required": true
  },
  "stage_status": {
    "denoise": "awaiting_team_interface",
    "asr": "precomputed_demo"
  },
  "downstream": {
    "intent_recognition": {"owner": "李鸿斌", "status": "not_connected"},
    "natural_language_clarification": {
      "owner": "刘佳祁",
      "status": "not_connected",
      "llm_api_used_by_core_pipeline": false
    }
  }
}
```
