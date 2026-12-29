"""Streamlit UI. Each session owns a history and at most one pending request."""
from datetime import datetime
import json
from time import perf_counter

import altair as alt
import pandas as pd
import streamlit as st

from engine import CASES, FAQ, METRICS, observations, query

st.set_page_config(page_title="水厂自然语言查询与澄清", page_icon="💧", layout="wide")
st.markdown("""
<style>
.block-container {max-width: 1120px; padding-top: 3rem; padding-bottom: 3.5rem;}
h1 {font-size: 2rem !important; letter-spacing: .02em;}
h2 {font-size: 1.25rem !important;}
[data-testid="stMetricValue"] {font-size: 1.7rem;}
[data-testid="stSidebar"] h2 {padding-top: .25rem;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap: .85rem;}
div[data-testid="stForm"] {background: #f0f6f5; border: 1px solid #d4e4e0;}
</style>""", unsafe_allow_html=True)


def reset():
    st.session_state.history = []
    st.session_state.pending = None


if "history" not in st.session_state:
    reset()

with st.sidebar:
    st.header("查询设置")
    case = st.selectbox("模拟案例", list(CASES),
                        format_func=lambda key: "案例 " + key[-3:] + "  /  " + observations(key)[0][0].strftime("%m-%d"),
                        on_change=reset)
    mode = st.radio("意图识别", ["规则", "逻辑回归"], horizontal=True, on_change=reset)
    clarify = st.toggle("允许一次追问", value=True, on_change=reset)
    st.caption("切换设置会开始新会话。")
    st.divider()
    st.markdown("**查询范围**")
    st.write("设备为 1 号机加池，可简称一号池。每个案例独立回放。")
    st.write("、".join(METRICS))
    with st.expander("规程与知识条目"):
        for topic in FAQ:
            st.write(topic)
    st.button("清空对话", on_click=reset, use_container_width=True)

rows = observations(case)
first, last = rows[0][0], rows[-1][0]
st.title("水厂自然语言查询与澄清")
st.caption(f"公开演示 · 程序生成的模拟数据　 /　案例 {case[-3:]}　 /　{first:%Y-%m-%d  %H:%M} 至 {last:%H:%M}（北京时间）　 /　{len(rows)} 条记录")
pending = st.session_state.pending
if pending:
    st.info(f"原问题　{pending['input']}　　{pending['message']}  本轮补充后将结束本次请求。")
else:
    for col, metric in zip(st.columns(3), ("泥位", "出水浊度", "进水流量")):
        tag, unit, _ = METRICS[metric]
        col.metric(f"{metric}  ·  {last:%H:%M}", f"{float(rows[-1][1][tag]):,.2f} {unit}", border=True)

with st.form("ask", clear_on_submit=True, border=True):
    entry, submit = st.columns([5, 1], vertical_alignment="bottom")
    text = entry.text_input("补充查询条件" if pending else "输入问题",
                            placeholder="例如：1号机加池，近30分钟" if pending else "例如：机加池过去一小时的平均泥位是多少？")
    sent = submit.form_submit_button("补充" if pending else "查询", type="primary", use_container_width=True)
question = text.strip() if sent else ""
if sent and not question:
    st.warning("请先输入文字。")
if pending:
    if st.button("取消本次追问"):
        st.session_state.pending = None
        st.rerun()
else:
    examples = {"最新泥位": "机加池最新泥位", "出水浊度趋势": "1号池近一小时出水浊度趋势",
                "平均进水流量": "机加池近30分钟平均进水流量", "排泥前检查": "排泥前检查的规程",
                "试试缺少条件": "查泥位趋势"}
    for col, (label, value) in zip(st.columns(len(examples)), examples.items()):
        if col.button(label, use_container_width=True):
            question = value

if question:
    started = perf_counter()
    reply = query(question, pending, case, mode, clarify)
    reply["ms"] = round((perf_counter() - started) * 1000, 2)
    reply["mode"] = mode
    st.session_state.history.append(reply)
    st.session_state.pending = reply if reply["state"] == "NEED_CLARIFICATION" else None
    st.rerun()


def draw(points, label, unit):
    table = pd.DataFrame([(datetime.fromisoformat(t).strftime("%H:%M"), v)
                          for t, v in points], columns=["时间", label])
    ticks = list(table["时间"][::max(1, len(points) // 8)])
    chart = alt.Chart(table).mark_line(color="#087771", strokeWidth=2.5, point=len(points) < 8).encode(
        x=alt.X("时间:O", title=None, axis=alt.Axis(values=ticks, labelAngle=0)),
        y=alt.Y(label + ":Q", scale=alt.Scale(zero=False), title=f"{label} ({unit})"),
        tooltip=["时间", label],
    ).properties(height=230)
    st.altair_chart(chart, use_container_width=True)


history = st.session_state.history
if not history:
    st.subheader("案例预览　泥位趋势")
    draw([(t.isoformat(), float(row["SLT501"])) for t, row in rows], "泥位", "m")
else:
    title, export = st.columns([4, 1])
    title.subheader("对话记录")
    export.download_button("导出记录", json.dumps(history, ensure_ascii=False, indent=2),
                           file_name=case + "-history.json", mime="application/json", use_container_width=True)
    for item in reversed(history):
        with st.container(border=True):
            st.text(("补充　" if item["round"] else "提问　") + item["input"])
            if item["state"] in ("UNSUPPORTED", "REJECTED"):
                st.warning(item["message"])
            else:
                st.write(item["message"])
            output = item["output"] or {}
            if "时间" in item["slots"]:
                start, end = item["slots"]["时间"]
                st.caption(f"请求区间　{start[:16].replace('T',' ')} 至 {end[:16].replace('T',' ')}　含两端，仅统计案例内观测")
            if output.get("series"):
                draw(output["series"], item["slots"]["指标"], output["unit"])
            with st.expander(f"{item['state']}　 · 　{item['function'] or '未调用查询函数'}　 · 　{item['ms']} ms"):
                st.json({key: value for key, value in item.items() if key != "output"})
