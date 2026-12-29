"""Offline intent classification, slot validation and single-turn clarification."""
import re
import unicodedata
from datetime import datetime, timedelta
from functools import lru_cache
from statistics import fmean

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from demo_data import CASES, FAQ, observations, training_examples

METRICS = {
    "泥位": ("SLT501", "m", ["泥层高度", "泥层位置", "泥面高度"]),
    "进水浊度": ("TUR101", "NTU", ["原水浊度", "入口浊度"]),
    "出水浊度": ("TUR301", "NTU", ["澄清水浊度", "出口浊度"]),
    "进水流量": ("FIT101", "m³/h", ["进水量", "原水流量"]),
    "排泥流量": ("FIT501", "m³/h", ["排泥瞬时流量", "排泥管流量"]),
    "进水pH": ("AIT101", "pH", ["酸碱度", "ph值", "ph"]),
}
REQUIRED = {
    "实时": ["设备", "指标"],
    "趋势": ["设备", "指标", "时间"],
    "统计": ["设备", "指标", "时间", "统计方式"],
    "规程": ["主题"],
}
CONTROL = r"启动|打开|停止|关闭|开启|关掉|启泵|停泵|开泵|开阀|关阀|调节|设置|修改|切换|执行排泥|开始排泥|控制|调大|调小|下发|写入|开一下|关一下|开排泥|停排泥|开关|调高|调低|开泵|关泵|启用|禁用|切断|复位|排泥一次|立即排泥|马上排泥|把.{0,8}(开|关)"
UNSUPPORTED = r"最大|最小|峰值|中位|累计|总量|求和|温度|压力|液位|转速|天气|预测|明天|后天|上周|上月|本周|本月|每小时|同比|环比|报警|水位|余氯|滤池|加药|流速"
STAT = r"平均|均值|统计|均数|算术均"
TREND = r"趋势|走势|变化|曲线|历史|折线|波动|时序|走向|记录图|各时刻|变动"
NOW = r"当前|现在|最新|此时|实时|眼下|此刻|即时"
FAQ_HINT = r"规程|手册|操作前|排泥前|排泥之前|排泥之后|排泥后|排泥记录|排泥结束|排泥准备|排泥完|操作结束|沉降比|沉降速度|定义|用途|功能|作用|有什么用|做什么|含义|vf|sf"
NUMBER = r"(?:[0-9]+|半|[零一二两三四五六七八九十]+)"
DURATION = rf"({NUMBER})个?(分钟|小时|分|钟头)"
PERIOD = rf"(?:最近|近|过去|前|最后){DURATION}|(?<![.\d零一二两三四五六七八九十]){DURATION}(?:之内|内)"
CLOCK = r"(?<!\d)(\d{1,2})(?::(\d{2})|点(半|\d{1,2}分?)?)"
DATE = r"今天|今日|昨天|昨日|前天|\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?|\d{1,2}月\d{1,2}日"


class SlotConflict(ValueError):
    """Retain the incompatible candidates in the query log."""

    def __init__(self, field, values):
        self.field = field
        self.values = values
        super().__init__(f"{field}存在冲突，请重新提交一个明确的请求。")


@lru_cache(maxsize=1)
def classifier():
    rows = training_examples()
    model = make_pipeline(TfidfVectorizer(analyzer="char", ngram_range=(2, 4)),
                          LogisticRegression(random_state=42, max_iter=500))
    return model.fit([r["问句"] for r in rows], [r["意图"] for r in rows])


def normalize(text):
    return unicodedata.normalize("NFKC", text).lower().replace(" ", "").strip()


def rules(text):
    if re.search(FAQ_HINT, text):
        return "规程"
    if re.search(STAT, text):
        return "统计"
    if re.search(TREND + "|" + PERIOD + "|" + DATE + "|" + CLOCK, text):
        return "趋势"
    return "实时"


def duration_minutes(match):
    number, unit = [part for part in match.groups() if part]
    if number.isdigit():
        amount = int(number)
    elif number == "半":
        if unit not in ("小时", "钟头"):
            raise ValueError("请按整分钟查询")
        amount = 0.5
    else:
        digits = "零一二三四五六七八九"
        number = number.replace("两", "二")
        if len(number) == 1 and number in digits:
            amount = digits.index(number)
        elif re.fullmatch(r"[一二三四五六七八九]?十[一二三四五六七八九]?", number):
            tens, ones = number.split("十")
            amount = digits.index(tens or "一") * 10 + digits.index(ones or "零")
        else:
            raise ValueError("请用数字表示时长")
    minutes = amount * 60 if unit in ("小时", "钟头") else amount
    if not 0 < minutes <= 1440:
        raise ValueError("时间长度须在一天以内且大于零")
    return int(minutes)


def time_range(text, ref):
    """Closed interval in the selected case's local time."""
    dates = re.findall(DATE, text)
    spans = list(re.finditer(PERIOD, text))
    clocks = re.findall(CLOCK, text)
    if len(dates) > 1 or len(spans) > 1 or len(clocks) > 2 or (spans and (dates or clocks)):
        mentions = [match.group() for match in re.finditer(f"{DATE}|{PERIOD}|{CLOCK}", text)]
        raise SlotConflict("时间", mentions)
    if spans:
        minutes = duration_minutes(spans[0])
        if re.search(DURATION, text[spans[0].end():]):
            raise ValueError("请只提供一个时长")
        start, end = ref - timedelta(minutes=minutes), ref
    elif dates or clocks:
        day = ref.replace(hour=0, minute=0, second=0)
        if dates:
            values = [int(x) for x in re.findall(r"\d+", dates[0])]
            if values:
                year, month, date = values if len(values) == 3 else [ref.year, *values]
                day = day.replace(year=year, month=month, day=date)
            else:
                day -= timedelta(days={"昨天": 1, "昨日": 1, "前天": 2}.get(dates[0], 0))
        start, end = day, day.replace(hour=23, minute=59, second=59)
        if clocks:
            if len(clocks) != 2:
                raise ValueError("请给出起止时刻，例如 08:30 到 09:30")
            times = []
            for hour, minute, part in clocks:
                mins = 30 if part == "半" else int(minute or part.rstrip("分") or 0)
                times.append(day.replace(hour=int(hour), minute=mins))
            start, end = times
            if start >= end:
                raise ValueError("起点须早于终点")
    else:
        if re.search(r"过去|最近|近\d|小时|分钟|钟头|周|本月|上月|刚才|昨晚|早上|上午|下午|晚上|[年月日:]", text):
            raise ValueError("时间无法识别，请给出明确区间")
        return None
    return [start.isoformat(), end.isoformat()]


def extract(text, ref, intent, synonyms=True):
    slots = {}
    if intent == "规程":
        topics = [name for name, entry in FAQ.items()
                  if any(key in text for key in entry["keywords"])]
        if len(topics) > 1:
            raise SlotConflict("主题", topics)
        if topics:
            slots["主题"] = topics[0]
        return slots
    if re.search(r"泵|阀|水箱|水塔|水槽|清水池|调节池|污泥池|反应池", text):
        raise ValueError("设备超出本案例范围，仅支持1号机加池")
    numbers = re.findall(r"([零一二三四五六七八九十两\d]+)(?:号|#|座池)", text)
    if len({number.replace("一", "1") for number in numbers}) > 1:
        raise SlotConflict("设备", [number + "号" for number in numbers])
    if any(number not in ("一", "1") for number in numbers):
        raise ValueError("本案例只定义了1号机加池，请检查池号")
    if (re.search(r"机加池|[一1](?:号|#|座)池", text)
            or text in ("一号", "1号", "1#")
            or (synonyms and re.search("沉淀池|澄清池", text))):
        slots["设备"] = "1号机加池"
    measures = []
    for name, (tag, _, aliases) in METRICS.items():
        words = [name.lower(), tag.lower()] + (aliases if synonyms else [])
        if any(word in text for word in words):
            measures.append(name)
    if len(measures) > 1:
        raise SlotConflict("指标", measures)
    if measures:
        slots["指标"] = measures[0]
    period = time_range(text, ref)
    if period:
        slots["时间"] = period
    if re.search("平均|均值|均数|算术均", text):
        slots["统计方式"] = "均值"
    return slots


def get_latest(rows, slots):
    name = slots["指标"]
    field, unit, _ = METRICS[name]
    stamp, row = rows[-1]
    return {"value": float(row[field]), "unit": unit, "time": stamp.isoformat(), "n": 1}


def select_series(rows, slots):
    start, end = map(datetime.fromisoformat, slots["时间"])
    field, unit, _ = METRICS[slots["指标"]]
    points = [(t.isoformat(), float(r[field])) for t, r in rows if start <= t <= end and r[field]]
    return points, unit


def get_trend(rows, slots):
    points, unit = select_series(rows, slots)
    return {"series": points, "n": len(points), "unit": unit}


def get_mean(rows, slots):
    points, unit = select_series(rows, slots)
    return {"value": fmean(v for _, v in points) if points else None, "n": len(points), "unit": unit}


def get_faq(rows, slots):
    entry = FAQ[slots["主题"]]
    return {key: entry[key] for key in ("excerpt", "source", "reviewed")}


FUNCTIONS = {"实时": get_latest, "趋势": get_trend, "统计": get_mean, "规程": get_faq}


def query(question, previous=None, case="incident-001", mode="规则", clarify=True, synonyms=True):
    rows = observations(case)
    ref = rows[-1][0]
    text = normalize(question)
    result = {"case": case, "input": question, "ref": ref.isoformat(), "intent": None,
              "slots": {}, "missing": [], "conflicts": {}, "function": None,
              "output": None, "round": int(bool(previous))}

    def finish(state, message):
        return {**result, "state": state, "message": message}

    if not text:
        return finish("REJECTED", "请输入查询内容。")
    if previous and (previous["state"] != "NEED_CLARIFICATION" or previous["case"] != case):
        return finish("REJECTED", "原请求已结束或案例已切换。")
    if previous:
        intent = previous["intent"]
        result["slots"] = previous["slots"].copy()
        result["original"] = previous["input"]
        result["intent"] = intent
    if re.search(CONTROL, text) or re.search(UNSUPPORTED, text):
        return finish("UNSUPPORTED", "仅支持本地监测查询、趋势、均值和规程资料查阅。")
    if not previous:
        if not re.search(FAQ_HINT + "|" + STAT + "|" + TREND + "|" + NOW +
                         r"|泥位|泥层|泥面|浊度|流量|进水量|ph|酸碱度|slt|tur|fit|ait", text):
            return finish("UNSUPPORTED", "未识别到支持的查询任务。")
        intent = rules(text) if mode == "规则" else str(classifier().predict([question])[0])
    result["intent"] = intent
    try:
        if previous and "指标" in previous["missing"]:
            original = previous["input"]
            if "浊度" in original and text.endswith(("进水", "出水")):
                text += "浊度"
            elif "流量" in original and text.endswith(("进水", "排泥")):
                text += "流量"
        new_slots = extract(text, ref, intent, synonyms)
        if previous and "指标" in new_slots:
            for category in ("浊度", "流量"):
                if category in previous["input"] and category not in new_slots["指标"]:
                    raise ValueError("补充的指标与原问题冲突")
        for key, value in new_slots.items():
            if key in result["slots"] and value != result["slots"][key]:
                raise SlotConflict(key, [result["slots"][key], value])
        result["slots"].update(new_slots)
    except SlotConflict as exc:
        result["conflicts"][exc.field] = exc.values
        return finish("REJECTED", str(exc))
    except (ValueError, OverflowError) as exc:
        return finish("REJECTED", str(exc))
    slots = result["slots"]
    full = normalize(result.get("original", "")) + text
    if intent == "规程" and re.search(r"泥位|浊度|流量|平均|趋势", full):
        return finish("REJECTED", "请将数据查询与规程问题分开。")
    if (intent != "统计" and re.search(STAT, full) or
            intent != "趋势" and re.search(TREND, full) or
            intent != "规程" and re.search(FAQ_HINT, full) or
            intent == "实时" and "时间" in slots or
            intent != "实时" and re.search(NOW, full)):
        return finish("REJECTED", "意图与参数不一致，请分开提问。")
    missing = [key for key in REQUIRED[intent] if key not in slots]
    result["missing"] = missing
    if missing:
        names = "、".join(missing)
        if previous or not clarify:
            return finish("REJECTED", "仍缺少" + names + "，本次查询结束。")
        return finish("NEED_CLARIFICATION", "请一次补充" + names + "。")
    func = FUNCTIONS[intent]
    result["function"] = func.__name__
    out = result["output"] = func(rows, slots)
    if intent == "规程":
        status = "模拟问答，仅用于演示"
        message = f"{status}。{out['excerpt']} 〔{out['source']}〕"
    elif not out["n"]:
        message = "本案例在所选时段没有记录。"
    else:
        message = slots["设备"] + " · " + slots["指标"]
        if intent == "实时":
            message += f"  {out['value']:.3f} {out['unit']}，数据时间 {out['time']}"
        else:
            message += f"  共 {out['n']} 个样本"
            if intent == "统计":
                message += f"，均值 {out['value']:.3f} {out['unit']}"
    return finish("READY", message)
