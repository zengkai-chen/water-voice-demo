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
2. 原始语音→20/10/5 dB 加噪语音试听与波形。
3. Paraformer-zh 与 SenseVoiceSmall 原始识别对比。
4. 热词与三级术语纠错、修改日志和 L3 人工复核。
5. 数字单位规范化、规则日志和最终复核提示。

## 如何修改

- 页面结构：`index.html`
- 样式：`assets/style.css`
- 交互：`assets/app.js`
- 演示数据：`data/demo-data.js`
- 示例音频：`assets/audio/`

修改 `data/demo-data.js` 中的文本、模型输出、纠错日志或复核标记后刷新页面即可看到变化。

## 数据口径

- 30 条专业语音为本地 Huihui TTS 合成数据。
- 50 条 AISHELL-1 为公开普通话基线。
- 3 段噪声来自 MIMII 官方数据。
- 120 条 Clean、20、10、5 dB 音频由专业语音与 MIMII 噪声混合生成。
- 当前页面不训练、不微调模型，不调用 LLM API，不提供设备控制接口。

## 后续接入老师的平台

接入时不直接修改当前演示仓库，而是将本页面作为独立模块或标签页接入。建议保持以下 JSON 数据契约：

```json
{
  "sample_id": "001",
  "reference_text": "……",
  "clean_audio": "clean.wav",
  "noisy_audio": "5dB.wav",
  "snr_db": 5,
  "asr_raw": "……",
  "hotwords": ["泥位", "排泥周期"],
  "correction_log": [],
  "corrected_text": "……",
  "normalized_text": "……",
  "review_required": true
}
```
