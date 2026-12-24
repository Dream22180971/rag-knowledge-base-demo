"""应用内教程：直接渲染仓库 docs/，让学习路径与可运行系统在同一页面。"""
from pathlib import Path

import streamlit as st

DOCS_DIR = Path(__file__).resolve().parent / "docs"


def _chapters() -> list[Path]:
    order = [
        "00-学习路线图.md",
        "01-RAG是什么.md",
        "02-环境准备.md",
        "03-项目结构总览.md",
        "04-文档加载与清洗.md",
        "05-切片原理.md",
        "06-Embedding与向量化.md",
        "07-FAISS检索.md",
        "08-Prompt与引用生成.md",
        "09-可视化流水线与UI.md",
        "10-多轮对话与会话管理.md",
        "11-进阶：混合检索与Rerank.md",
        "附录A-术语表.md",
        "附录B-思考题与面试题.md",
        "附录C-踩坑记录.md",
    ]
    return [DOCS_DIR / name for name in order if (DOCS_DIR / name).is_file()]


def render_learning_center() -> None:
    chapters = _chapters()
    if not chapters:
        st.info("尚未生成教程章节：请把 00-学习路线图.md 等文件放入 docs/ 后刷新。")
        return
    st.markdown(
        '<section class="learn-intro"><p class="learn-kicker">RAG FROM ZERO</p>'
        "<h1>从零到实践的 RAG 课程</h1>"
        "<p>先用最小实现理解原理，再回到可运行的工程版，逐层看清每一个抽象。</p></section>",
        unsafe_allow_html=True,
    )
    labels = [path.stem.replace("-", " ", 1) for path in chapters]
    selected = st.selectbox("选择章节", labels, label_visibility="collapsed")
    path = chapters[labels.index(selected)]
    current = labels.index(selected) + 1
    st.progress(current / len(chapters), text=f"第 {current}/{len(chapters)} 章")
    st.markdown('<article class="learn-reading">', unsafe_allow_html=True)
    st.markdown(path.read_text(encoding="utf-8"))
    st.markdown("</article>", unsafe_allow_html=True)
    with st.expander("运行最小 RAG（推荐在学完第 1 章后操作）"):
        st.code("python tutorial/minimal_rag.py", language="bash")
        st.caption("最小版不依赖 LangChain；工程版的同一条链路在 rag_pipeline_faiss.py。")
