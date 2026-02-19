from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from bot.storage import read_status, update_status

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATUS_PATH = PROJECT_ROOT / "data" / "status.json"
DECISIONS_PATH = PROJECT_ROOT / "data" / "decisions.jsonl"

st.set_page_config(page_title="Junya Bot", layout="wide")
st.markdown(
    """
<style>
.stApp { background: linear-gradient(180deg, #fefefe 0%, #f5f8ff 100%); }
.block-container { padding-top: 1.2rem; }
</style>
""",
    unsafe_allow_html=True,
)

st.title("Junya Trading Bot")

status = read_status(STATUS_PATH)

c1, c2, c3, c4 = st.columns(4)
c1.metric("账户余额", f"{status.balance:.2f} USDT")
c2.metric("当前持仓数", len(status.positions))
c3.metric("交易次数", "N/A")
c4.metric("机器人状态", "运行中" if status.is_active else "已停止")

with st.sidebar:
    st.subheader("控制面板")
    run_switch = st.toggle("机器人开关", value=status.is_active)
    st.selectbox("交易对", ["ETH"], index=0)

    if status.money_ratio == "auto":
        money_mode_index = 2
    elif status.money_ratio == "50%":
        money_mode_index = 0
    else:
        money_mode_index = 1
    money_mode = st.radio("开仓资金", ["默认50%", "自定义", "AI"], index=money_mode_index)
    money_value = status.money_ratio
    if money_mode == "自定义":
        default_money = 50
        if status.money_ratio.endswith("%"):
            try:
                default_money = int(float(status.money_ratio.replace("%", "")))
            except ValueError:
                default_money = 50
        default_money = max(20, min(100, default_money))
        money_value = f"{st.slider('资金比例(%)', 20, 100, default_money)}%"
    elif money_mode == "AI":
        money_value = "auto"
    else:
        money_value = "50%"

    if status.leverage == "auto":
        lev_mode_index = 2
    elif status.leverage == "20x":
        lev_mode_index = 0
    else:
        lev_mode_index = 1
    lev_mode = st.radio("杠杆", ["默认20x", "自定义", "AI"], index=lev_mode_index)
    lev_value = status.leverage
    if lev_mode == "自定义":
        default_lev = 20
        if status.leverage.endswith("x"):
            try:
                default_lev = int(float(status.leverage.replace("x", "")))
            except ValueError:
                default_lev = 20
        default_lev = max(5, min(50, default_lev))
        lev_value = f"{st.slider('杠杆', 5, 50, default_lev)}x"
    elif lev_mode == "AI":
        lev_value = "auto"
    else:
        lev_value = "20x"

    models = ["minimax", "deepseek", "gemini"]
    ai_model = st.selectbox(
        "AI 模型",
        models,
        index=models.index(status.ai_model) if status.ai_model in models else 0,
    )
    styles = ["conservative", "balanced", "aggressive"]
    style = st.selectbox(
        "策略风格",
        styles,
        index=styles.index(status.aggression) if status.aggression in styles else 1,
    )

    if st.button("保存配置", use_container_width=True):
        def _apply(s):
            s.is_active = run_switch
            s.money_ratio = money_value
            s.leverage = lev_value
            s.ai_model = ai_model
            s.aggression = style
            return s

        update_status(STATUS_PATH, _apply)
        st.success("配置已保存")

st.subheader("持仓详情")
if status.positions:
    st.json(status.positions)
else:
    st.info("当前无持仓")

st.subheader("账户信息")
st.json(status.to_dict())

st.subheader("AI 决策日志")
if DECISIONS_PATH.exists() and DECISIONS_PATH.read_text(encoding="utf-8").strip():
    lines = DECISIONS_PATH.read_text(encoding="utf-8").splitlines()[-100:]
    logs = [json.loads(line) for line in lines]
    st.dataframe(logs, use_container_width=True)
else:
    st.caption("暂无日志")
