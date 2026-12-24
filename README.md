# 从零到实践：RAG 知识库教学项目

一个可运行、可拆解的中文 RAG 入门项目。它将“文档加载 → 切片 → Embedding → FAISS 检索 → 带引用生成”拆为教程、最小实现和工程版 UI 三条学习线，而非生产级知识库产品。

## 从这里开始

1. 阅读 [00 学习路线图](docs/00-学习路线图.md) 与 [01 RAG 是什么](docs/01-RAG是什么.md)。
2. 配置环境：查看 [02 环境准备](docs/02-环境准备.md)。
3. 运行 [手写最小 RAG](tutorial/minimal_rag.py)，理解每一层原理。
4. 启动工程版，打开页面中的「教程学习」，再切回「问答实践」验证实际效果。

```bash
pip install -i https://mirrors.aliyun.com/pypi/simple/ --timeout 300 -r requirements.txt
python -m streamlit run app.py --server.port 8501
```

## 你会学到什么

| 阶段 | 内容 |
| --- | --- |
| 原理 | RAG、Embedding、切片、向量检索与 Prompt |
| 最小实现 | 无 LangChain 的加载、向量、余弦检索和生成 |
| 工程实现 | LangChain、FAISS 缓存、Streamlit、会话、上传与引用 |
| 进阶 | 混合检索、Rerank、评估与常见故障 |

完整课程在 [docs/](docs/00-学习路线图.md)：00-11 章及三个附录，内容均为中文自包含说明。

## 代码地图

- [tutorial/minimal_rag.py](tutorial/minimal_rag.py)：约百行的朴素实现。
- [rag_pipeline_faiss.py](rag_pipeline_faiss.py)：工程版的现役流水线。
- [app.py](app.py)：问答与教程双工作区。

## 教学里程碑

| 版本 | 目标 | 建议分支 / Tag |
| --- | --- | --- |
| v0 | 手写最小 RAG | `tutorial/v0-minimal-rag` / `v0-minimal-rag` |
| v1 | 基础 RAG：加载、切片、向量、检索 | `tutorial/v1-basic-rag` / `v1-basic-rag` |
| v2 | 工程化：FAISS 缓存、引用、UI、会话 | `tutorial/v2-engineering` / `v2-engineering` |
| v3 | 增强：混合检索、Rerank、评估 | `tutorial/v3-enhanced-rag` / `v3-enhanced-rag` |

当前仓库是 v2 教学基线；请在每个里程碑实际可运行后再创建 tag，避免标签与代码脱节。

## 边界

这是学习与演示项目：本地 JSON 会话、简化登录与 FAISS 缓存不适合直接用于生产。生产场景还需要权限、审计、评估、限流、数据治理和可靠的部署方案。

## License

[MIT](LICENSE)
