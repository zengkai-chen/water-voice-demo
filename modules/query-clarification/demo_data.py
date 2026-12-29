"""Self-contained examples. No observations, labels or documents from private projects."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from math import pi, sin

CASES = ("incident-001", "incident-002")
FAQ = {
    "排泥前确认": {
        "keywords": ["排泥前", "操作前", "排泥之前", "排泥准备"],
        "excerpt": "本例展示如何查找检查清单。模拟系统不提供现场操作步骤。",
        "source": "DEMO-01 · 检查清单示例", "reviewed": False,
    },
    "排泥后记录": {
        "keywords": ["排泥后", "排泥结束", "排泥记录"],
        "excerpt": "示例记录包含案例编号、模拟时间和观测值。",
        "source": "DEMO-02 · 记录字段示例", "reviewed": False,
    },
    "沉降比": {
        "keywords": ["沉降比", "vf"],
        "excerpt": "这个词条用于演示专业术语匹配，未设置工艺阈值。",
        "source": "DEMO-03 · 术语示例", "reviewed": False,
    },
    "沉降速度": {
        "keywords": ["沉降速度", "sf"],
        "excerpt": "这里仅展示术语查询，演示数据不含沉降试验记录。",
        "source": "DEMO-04 · 术语示例", "reviewed": False,
    },
    "机加池功能": {
        "keywords": ["机加池功能", "机加池用途", "机加池的作用", "机加池有什么用"],
        "excerpt": "演示中机加池是六个模拟测点归属的查询对象。",
        "source": "DEMO-05 · 对象示例", "reviewed": False,
    },
}


@lru_cache(maxsize=len(CASES))
def observations(case):
    offset = CASES.index(case)
    start = datetime(2025, 1, 1 + offset, 8, tzinfo=timezone(timedelta(hours=8)))
    rows = []
    for i in range(121):
        wave = sin(i * pi / 30)
        values = {
            "SLT501": round(1.2 + .005 * i + .15 * offset, 3),
            "TUR301": round(.5 + .08 * wave + .03 * offset, 3),
            "TUR101": round(20 + 2 * wave + offset, 3),
            "FIT101": 5000 + 3 * i + 100 * offset,
            "FIT501": 30 if 50 <= i <= 60 else 0,
            "AIT101": round(7.2 + .1 * wave, 3),
        }
        rows.append((start + timedelta(minutes=i), values))
    return rows


def training_examples():
    """Generate small, illustrative classifier inputs in memory for the public demo."""
    templates = {
        "实时": ["机加池最新{}", "一号池的{}是多少", "当前{}", "查一下1号池的{}"],
        "趋势": ["查{}趋势", "机加池近30分钟{}曲线", "一号池{}走势", "近一小时{}的变化"],
        "统计": ["求{}均值", "机加池近30分钟平均{}", "一号池{}平均是多少", "统计{}的平均值"],
        "规程": ["查{}的规程", "{}的定义", "手册中的{}", "{}有什么要求"],
    }
    metrics = ["泥位", "进水浊度", "出水浊度", "进水流量", "排泥流量", "进水pH"]
    return [{"问句": pattern.format(noun), "意图": label}
            for label, patterns in templates.items()
            for pattern in patterns
            for noun in (FAQ if label == "规程" else metrics)]
