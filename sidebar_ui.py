"""RAG 学习实验室左栏：导航、会话历史与低频设置。"""
import glob
import html
import os

import streamlit as st

from brand_assets import PRODUCT_SUITE_CN, logo_img_html
from llm_providers import describe_active_provider
from rag_pipeline_faiss import build_index, get_index_meta, load_documents, reset_vectorstore_cache, split_documents
from session_manager import new_conversation, ordered_session_ids, persist_from_streamlit, session_label, switch_session
from upload_handler import persist_uploaded_document


def _go(page: str) -> None:
    st.session_state.active_page = page
    st.rerun()


def render_sidebar(knowledge_dir: str, upload_dir: str) -> bool:
    meta = get_index_meta()
    files = glob.glob(os.path.join(knowledge_dir, "**", "*.md"), recursive=True) + glob.glob(os.path.join(knowledge_dir, "**", "*.txt"), recursive=True) + glob.glob(os.path.join(knowledge_dir, "**", "*.pdf"), recursive=True) + glob.glob(os.path.join(knowledge_dir, "**", "*.docx"), recursive=True)
    with st.sidebar:
        st.markdown(f'<div class="lab-brand">{logo_img_html(34)}<div><p>{PRODUCT_SUITE_CN}</p><strong>RAG 从零实践</strong></div></div>', unsafe_allow_html=True)
        st.markdown('<p class="lab-nav-label">工作台</p>', unsafe_allow_html=True)
        if st.button("💬  对话实验室", use_container_width=True, key="nav_chat"):
            _go("chat")
        if st.button("▣  知识库", use_container_width=True, key="nav_knowledge"):
            _go("knowledge")
        if st.button("▤  学习路径", use_container_width=True, key="nav_learning"):
            _go("learning")
        st.divider()
        if st.button("＋ 新建对话", type="primary", use_container_width=True):
            new_conversation(st.session_state)
            _go("chat")
        st.markdown('<p class="lab-nav-label">历史会话</p>', unsafe_allow_html=True)
        ids = ordered_session_ids(st.session_state)
        if ids:
            current = st.session_state.current_session_id
            choice = st.selectbox("历史会话", ids, index=ids.index(current) if current in ids else 0, format_func=lambda sid: session_label(st.session_state, sid), label_visibility="collapsed")
            if choice != current:
                persist_from_streamlit(st.session_state, st.session_state.username)
                switch_session(st.session_state, st.session_state.username, choice)
                _go("chat")
        with st.expander("设置与资料管理"):
            st.caption(f"{len(files)} 个文件 · {describe_active_provider()}")
            st.caption(f"索引：{meta.get('chunk_count', 0) if meta else 0} 个片段")
            uploaded = st.file_uploader("上传资料", type=["pdf", "docx", "md", "txt"], label_visibility="collapsed")
            if uploaded is not None and st.button("导入并清洗", use_container_width=True):
                persist_uploaded_document(uploaded.getvalue(), uploaded.name, upload_dir)
                reset_vectorstore_cache()
                st.success("已导入，请重建索引。")
            if st.button("重建索引", use_container_width=True):
                with st.spinner("正在构建索引…"):
                    docs = load_documents(knowledge_dir)
                    if docs:
                        build_index(split_documents(docs))
                        st.success("索引已更新。")
                        st.rerun()
                    else:
                        st.warning("没有可加载的资料。")
            debug = st.checkbox("调试模式", value=False)
            return debug
    return False
