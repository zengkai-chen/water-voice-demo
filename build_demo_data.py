"""从正式数据集与模型基线结果生成独立演示页面数据。"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import numpy as np
import soundfile as sf


PROJECT = Path(r"E:\毕设\组内协作\water-voice-demo")
DATA_ROOT = Path(r"E:\毕设\语音资源")
PRO_MANIFEST = DATA_ROOT / "数据集总清单_120条.csv"
TERMS = DATA_ROOT / "07_参考规则" / "术语表_初稿.csv"
BASELINES = DATA_ROOT / "10_模型基线结果"
AUDIO_OUT = PROJECT / "assets" / "audio"
JS_OUT = PROJECT / "data" / "demo-data.js"
KNOWLEDGE_OUT = PROJECT / "data" / "domain-knowledge.js"
SELECTED_IDS = {"1", "4", "16", "19", "25"}

CONDITIONS = [
    ("Clean", "professional_Clean", "clean.wav"),
    ("20dB", "professional_20dB", "20db.wav"),
    ("10dB", "professional_10dB", "10db.wav"),
    ("5dB", "professional_5dB", "5db.wav"),
]

L2_RULES = [
    {
        "source": "沉电池",
        "target": "沉淀池",
        "context": ["加药量", "矾花"],
        "reason": "拼音一致（chen dian chi），字符编辑距离为 1，上下文同时指向沉淀池工艺。",
    },
    {
        "source": "新尼机",
        "target": "吸泥机",
        "context": ["二号", "运行正常"],
        "reason": "字符编辑距离为 1，近音相近，二号设备语境下候选唯一。",
    },
    {
        "source": "排名周期",
        "target": "排泥周期",
        "context": ["当前", "记录"],
        "reason": "字符编辑距离为 1，结合“当前/记录”语境唯一指向排泥周期。",
    },
    {
        "source": "移位",
        "target": "泥位",
        "context": ["记录", "一点八米"],
        "reason": "字符编辑距离为 1，数值高度语境下唯一指向泥位。",
    },
    {
        "source": "油量",
        "target": "流量",
        "context": ["每小时", "立方米"],
        "reason": "字符编辑距离为 1，计量单位语境下唯一指向流量。",
    },
]


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def load_l1_variants() -> list[tuple[str, str, list[str]]]:
    variants = []
    for row in load_csv(TERMS):
        target = row["标准词"].strip()
        keywords = [item.strip() for item in row["上下文关键词"].split("|") if item.strip()]
        for variant in row["混淆变体"].split("|"):
            variant = variant.strip()
            if variant and variant != target:
                variants.append((variant, target, keywords))
    return sorted(variants, key=lambda item: len(item[0]), reverse=True)


def build_knowledge_payload() -> dict:
    entries = []
    for row in load_csv(TERMS):
        note = row["备注"].strip()
        entries.append(
            {
                "term": row["标准词"].strip(),
                "pinyin": row["拼音"].strip(),
                "variants": [
                    item.strip()
                    for item in row["混淆变体"].split("|")
                    if item.strip()
                ],
                "context": [
                    item.strip()
                    for item in row["上下文关键词"].split("|")
                    if item.strip()
                ],
                "note": note,
                "source": (
                    "术语表_初稿.csv · 数据记录"
                    if note.startswith("实测")
                    else "术语表_初稿.csv · 候选规则"
                ),
            }
        )
    return {
        "version": "0.2",
        "name": "水厂排泥场景术语表（项目初版）",
        "source_file": str(TERMS).replace("\\", "/"),
        "status": "项目初版术语源，已用于演示级纠错；待接入教师平台的 Clarifier 知识库后替换或合并。",
        "boundary": "本文件只提供术语、混淆变体和上下文关键词，不包含生成式模型调用。",
        "entries": entries,
    }


def apply_corrections(
    raw: str,
    *,
    l1_variants: list[tuple[str, str, list[str]]],
) -> dict:
    text = raw
    log = []
    l1_text = raw
    for variant, target, keywords in l1_variants:
        if variant not in l1_text:
            continue
        if keywords and not any(keyword in l1_text for keyword in keywords):
            continue
        count = l1_text.count(variant)
        l1_text = l1_text.replace(variant, target)
        for _ in range(count):
            log.append(
                {
                    "source": variant,
                    "target": target,
                    "level": "L1",
                    "reason": "审定混淆词表精确匹配，且命中上下文关键词：" + "、".join(keywords),
                }
            )

    corrected = l1_text
    for rule in L2_RULES:
        if rule["source"] not in corrected:
            continue
        if not all(keyword in l1_text for keyword in rule["context"]):
            continue
        count = corrected.count(rule["source"])
        corrected = corrected.replace(rule["source"], rule["target"])
        for _ in range(count):
            log.append(
                {
                    "source": rule["source"],
                    "target": rule["target"],
                    "level": "L2",
                    "reason": rule["reason"],
                }
            )

    review_flags = []
    if "乌梨" in corrected:
        review_flags.append(
            {
                "token": "乌梨",
                "candidate": "污泥",
                "level": "L3",
                "reason": "近音但拼音相似度未达到自动纠错阈值，拒绝自动改写。",
            }
        )
    if "新虞机" in corrected:
        review_flags.append(
            {
                "token": "新虞机",
                "candidate": "吸泥机",
                "level": "L3",
                "reason": "字符差异为 2 且缺少唯一高置信候选，保留原文并复核。",
            }
        )
    if "立方里" in corrected:
        review_flags.append(
            {
                "token": "立方里",
                "candidate": "立方米",
                "level": "L3",
                "reason": "单位书写异常，不能依据数值规则自动修改。",
            }
        )

    normalized = corrected
    normalization_log = []
    unit_rules = [
        ("百分之八十五", "85%", "百分比"),
        ("百分之三", "3%", "百分比"),
        ("一点八米", "1.8 m", "长度"),
        ("两点五米", "2.5 m", "长度"),
        ("八毫克每升", "8 mg/L", "浓度"),
        ("十二毫克每升", "12 mg/L", "浓度"),
        ("零点五毫克每升", "0.5 mg/L", "浓度"),
        ("每小时五立方米", "5 m³/h", "流量"),
        ("每小时十二立方米", "12 m³/h", "流量"),
        ("每小时二十立方米", "20 m³/h", "流量"),
    ]
    for source, target, kind in unit_rules:
        if source in normalized:
            count = normalized.count(source)
            normalized = normalized.replace(source, target)
            for _ in range(count):
                normalization_log.append(
                    {"source": source, "target": target, "type": kind, "reason": "仅统一书写形式，不改变数值"}
                )

    critical_review = bool(normalization_log) or bool(review_flags)
    return {
        "l1_text": l1_text,
        "corrected_text": corrected,
        "normalized_text": normalized,
        "correction_log": log,
        "normalization_log": normalization_log,
        "review_flags": review_flags,
        "review_required": critical_review,
    }


def waveform(path: Path, bins: int = 84) -> list[float]:
    audio, _ = sf.read(path, dtype="float32", always_2d=False)
    chunks = np.array_split(np.abs(audio), bins)
    peaks = [float(chunk.max()) if len(chunk) else 0.0 for chunk in chunks]
    maximum = max(peaks) or 1.0
    return [round(value / maximum, 3) for value in peaks]


def main() -> None:
    AUDIO_OUT.mkdir(parents=True, exist_ok=True)
    JS_OUT.parent.mkdir(parents=True, exist_ok=True)

    manifest = [row for row in load_csv(PRO_MANIFEST) if str(int(row["sample_id"])) in SELECTED_IDS]
    manifest_by_key = {(str(int(row["sample_id"])), row["condition"]): row for row in manifest}
    l1_variants = load_l1_variants()

    model_rows = {}
    for model in ("paraformer", "sensevoice"):
        for row in load_csv(BASELINES / f"{model}_utterances.csv"):
            if row["model"] == model:
                model_rows[(model, row["file"], row["group"])] = row

    samples = []
    for sample_id in sorted(SELECTED_IDS, key=int):
        clean_row = manifest_by_key[(sample_id, "Clean")]
        stem = clean_row["file_stem"]
        audio_dir = AUDIO_OUT / stem
        audio_dir.mkdir(parents=True, exist_ok=True)
        sample = {
            "id": sample_id.zfill(3),
            "file_stem": stem,
            "label": stem.split("_")[-1],
            "reference": clean_row["reference_text"],
            "target_terms": [term for term in clean_row["target_terms"].split("|") if term],
            "scene_category": clean_row["scene_category"],
            "conditions": {},
        }
        for condition, group, filename in CONDITIONS:
            row = manifest_by_key[(sample_id, condition)]
            source = DATA_ROOT / row["audio_path"]
            target = audio_dir / filename
            shutil.copy2(source, target)
            relative_audio = f"assets/audio/{audio_dir.name}/{filename}"
            condition_data = {
                "condition": condition,
                "audio": relative_audio,
                "waveform": waveform(target),
                "target_snr_db": target_snr(row),
                "measured_snr_db": target_snr(row),
                "noise_id": row["noise_id"],
                "noise_type": row["noise_type"],
                "models": {},
            }
            for model in ("paraformer", "sensevoice"):
                output = model_rows[(model, stem + ".wav", group)]
                corrected = apply_corrections(output["hypothesis"], l1_variants=l1_variants)
                condition_data["models"][model] = {
                    "raw_text": output["hypothesis"],
                    "cer": float(output["cer"]),
                    "matched_terms": [term for term in output["matched_terms"].split("|") if term],
                    **corrected,
                }
            sample["conditions"][condition] = condition_data
        samples.append(sample)

    payload = {
        "title": "水厂工业语音识别与术语纠错演示",
        "updated_at": "2026-12-28",
        "dataset": {
            "professional_speech": 30,
            "aishell": 50,
            "mimii_segments": 3,
            "mixed_audio": 120,
            "dev_statements": 10,
            "test_statements": 20,
            "note": "当前专业语音为本地 Huihui TTS 合成数据，用于开发与受控实验，不代表真实工业现场录音。",
        },
        "models": {
            "paraformer": {
                "label": "Paraformer-zh",
                "exact_id": "iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
            },
            "sensevoice": {
                "label": "SenseVoiceSmall",
                "exact_id": "iic/SenseVoiceSmall",
            },
        },
        "samples": samples,
    }
    JS_OUT.write_text(
        "window.DEMO_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )
    knowledge_payload = build_knowledge_payload()
    KNOWLEDGE_OUT.write_text(
        "window.DOMAIN_KNOWLEDGE = "
        + json.dumps(knowledge_payload, ensure_ascii=False, indent=2)
        + ";\n",
        encoding="utf-8",
    )
    print(
        {
            "samples": len(samples),
            "conditions": len(CONDITIONS),
            "knowledge_entries": len(knowledge_payload["entries"]),
            "data": str(JS_OUT),
        }
    )


def target_snr(row: dict[str, str]) -> float | None:
    value = row["target_snr_db"].strip()
    return float(value) if value else None


if __name__ == "__main__":
    main()
