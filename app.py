"""RAG 学习实验室：对话实验、知识库与学习路径三页工作台。"""
from __future__ import annotations

import glob
import html
import importlib
import os
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv

from config import KB_BRAND_NAME, PAGE_ICON, PAGE_TITLE
from learning_ui import render_learning_center
from pipeline_steps import render_pipeline_steps
from rag_pipeline_faiss import get_index_meta, rag_pipeline
from session_manager import bootstrap_sessions, persist_from_streamlit
import sidebar_ui
import ui_styles

# Streamlit 开发服务器会缓存被导入模块；显式刷新呈现层，避免旧 CSS 留在热更新会话中。
importlib.reload(sidebar_ui)
importlib.reload(ui_styles)

load_dotenv()
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE_DIR = os.path.join(PROJECT_ROOT, "knowledge")
UPLOAD_DIR = os.path.join(KNOWLEDGE_DIR, "texts", "uploads")
ICON_PATH = os.path.join(PROJECT_ROOT, "assets", "logo_icon.svg")

# 本版工作台仅提供浅色阅读界面；覆盖旧会话残留的深色主题状态，避免文字与画布冲突。
st.session_state.theme = "light"
if "authenticated" not in st.session_state:
    st.session_state.authenticated = True
    st.session_state.username = "demo"
    st.session_state.login_at = datetime.now().isoformat(timespec="seconds")
if "active_page" not in st.session_state:
    st.session_state.active_page = "chat"

st.set_page_config(page_title=PAGE_TITLE, page_icon=ICON_PATH if os.path.isfile(ICON_PATH) else PAGE_ICON, layout="wide", initial_sidebar_state="expanded")
ui_styles.inject_enterprise_theme(st.session_state.theme)

if not st.session_state.get("chat_bootstrapped"):
    bootstrap_sessions(st.session_state, st.session_state.username)
    st.session_state.chat_bootstrapped = True

debug = sidebar_ui.render_sidebar(KNOWLEDGE_DIR, UPLOAD_DIR)
meta = get_index_meta()


def render_empty_chat() -> None:
    st.markdown(
        '<section class="lab-welcome"><div class="lab-bot">✦</div><p class="lab-kicker">RAG 对话实验室</p>'
        '<h1>今天想验证什么？</h1>'
        f'<p>向 <strong>{KB_BRAND_NAME}</strong> 提问，回答将附上可核验的知识库来源。</p></section>',
        unsafe_allow_html=True,
    )
    st.markdown('<p class="lab-section-label">从一个问题开始</p>', unsafe_allow_html=True)
    examples = ["满多少元可以包邮？", "签收后发现商品破损该怎么处理？", "售后单状态「待寄回」是什么意思？", "支持哪些支付方式？"]
    for index, question in enumerate(examples):
        if st.button(question, key=f"example_{index}", use_container_width=True):
            st.session_state.messages.append({"role": "user", "content": question})
            persist_from_streamlit(st.session_state, st.session_state.username)
            st.rerun()


def render_chat() -> None:
    if not st.session_state.messages:
        render_empty_chat()
    else:
        st.markdown('<div class="lab-page-head"><p>对话实验室</p><span>可继续追问 · 引用可核验</span></div>', unsafe_allow_html=True)
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

    if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
        question = st.session_state.messages[-1]["content"]
        with st.chat_message("assistant"):
            with st.spinner("正在检索知识库…"):
                try:
                    result = rag_pipeline(question, knowledge_dir=KNOWLEDGE_DIR, chat_history=st.session_state.messages[:-1])
                except Exception as exc:
                    st.error(f"运行异常：{exc}")
                    if debug:
                        st.exception(exc)
                    result = {"error": str(exc)}
            if "error" in result:
                response = f"系统错误：{result['error']}"
                st.error(response)
            else:
                response = result["answer"]
                st.markdown(response)
                with st.expander(f"引用与检索详情 · {len(result['sources'])} 条资料 · {result['elapsed_ms']} ms"):
                    for index, source in enumerate(result["sources"], 1):
                        st.markdown(f"**[{index}] {os.path.basename(source['source'])}**\n\n> {source['content'][:400]}")
                    st.divider()
                    render_pipeline_steps(result.get("steps", []), result["elapsed_ms"])
            st.session_state.messages.append({"role": "assistant", "content": response})
            persist_from_streamlit(st.session_state, st.session_state.username)

    if prompt := st.chat_input("输入问题，或继续追问…"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        persist_from_streamlit(st.session_state, st.session_state.username)
        st.rerun()


def render_knowledge() -> None:
    files = glob.glob(os.path.join(KNOWLEDGE_DIR, "**", "*.md"), recursive=True) + glob.glob(os.path.join(KNOWLEDGE_DIR, "**", "*.pdf"), recursive=True)
    count = meta.get("chunk_count", 0) if meta else 0
    embedding_model = meta.get("embedding_model", "未构建") if meta else "未构建"
    st.markdown('<div class="lab-page-head"><p>知识库</p><span>资料、索引与模型状态</span></div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="knowledge-metrics">'
        f'<div><span>资料文件</span><strong>{len(files)}</strong></div>'
        f'<div><span>索引片段</span><strong>{count}</strong></div>'
        f'<div><span>嵌入模型</span><strong>{html.escape(embedding_model)}</strong></div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown("### 如何管理资料")
    st.markdown("在左侧展开「设置」，上传 PDF、Word、Markdown 或 TXT；随后点击「重建索引」。索引完成后，新资料将可被对话实验室检索。")
    if files:
        st.markdown("### 已纳入的资料")
        file_rows = "".join(f"<li>{html.escape(os.path.basename(path))}</li>" for path in files)
        st.markdown(f'<ul class="knowledge-file-list">{file_rows}</ul>', unsafe_allow_html=True)


if st.session_state.active_page == "learning":
    render_learning_center()
elif st.session_state.active_page == "knowledge":
    render_knowledge()
else:
    render_chat()
