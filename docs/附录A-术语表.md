# 附录 A · 术语表

> 按「你会遇到的顺序」组织，每条给出：一句话定义 + 在本项目里对应哪里 + 最常见的误解。

## 基础概念

**RAG（Retrieval-Augmented Generation，检索增强生成）**
先从外部资料里找出相关片段，再把这些片段作为证据交给模型生成回答。
本项目：整个仓库都是它的实现。
常见误解：以为 RAG 是「让模型学会新知识」。它不改变模型权重，只是每次临时给模型看资料。

**LLM（Large Language Model，大语言模型）**
本项目里指对话模型，负责生成最终回答。
本项目：`llm_providers.py` 的 `create_chat_model()`，默认 `qwen-turbo`。
常见误解：把对话模型和嵌入模型混为一谈。它们接口、用途、计费都不同。

**Embedding（嵌入 / 向量化）**
把文本映射成一串固定长度的浮点数，语义相近的文本向量也相近。
本项目：`_get_embeddings()`，模型 `text-embedding-v3`，输出 1024 维。
常见误解：以为向量每一维都有可解释的含义。实际上每一维都没有独立语义，只有整体距离有意义。

**向量 / Vector**
一段文本经过 embedding 后的数值表示。
本项目：`faiss_store/index.faiss` 里存的就是它。

**维度 / Dimension**
向量的长度。`text-embedding-v3` 是 1024。
常见误解：以为不同模型的同维度向量可以混用。**不可以**，坐标空间完全不同。

## 数据处理

**Chunk（块 / 切片）**
把长文档切成的若干小段，是检索的最小单位。
本项目：`split_documents()`，`chunk_size=500`。
常见误解：以为块越大越好（上下文全）或越小越好（精度高）。这是权衡，不是单调关系。

**chunk_size**
每块的最大字符数。
本项目：500。
常见误解：以为这是 token 数。它是 LangChain 按字符/长度单位度量的，与 token 不等价。

**chunk_overlap（重叠）**
相邻块共享的字符数，防止句子被切断在边界。
本项目：50（`chunk_size` 的 10%）。

**Document**
LangChain 的数据结构，包含 `page_content`（文本）和 `metadata`（来源等）。
本项目：`load_documents()` 返回 `List[Document]`。
常见误解：以为它是「文件」。一个文件可以产生多个 Document（PDF 按页），一份 Document 也可以来自文件的一部分。

**metadata / source**
附加在 Document 上的结构化信息。
本项目：`metadata={"source": f}`，是引用、调试、评估三件事的基础。
常见误解：以为它可有可无。丢了它，RAG 就退化成「模型说有就有」。

**清洗 / Cleaning**
规范化文本：Unicode 归一、空白压缩、换行统一。
本项目：`document_cleaning.py`，用 `NFKC` 归一化。
常见误解：以为清洗包括 OCR、去重、版面还原。本项目**都不做**。

**OCR（光学字符识别）**
从图片里识别文字。扫描版 PDF 必须靠它。
本项目：**不支持**。扫描件会抽出空字符串被跳过。
常见误解：以为 PDF 都能抽文字。扫描件是图片，抽不出。

## 检索

**FAISS**
Meta 开源的高性能向量检索库。
本项目：`IndexFlatL2`（暴力精确检索），因为只有 67 个块。
常见误解：以为上了 FAISS 就必须用近似索引。小规模用暴力索引更准更快。

**IndexFlatL2 / 暴力索引**
逐个计算距离再排序，结果精确，复杂度 O(n)。
本项目：正在使用。

**IVF / HNSW / PQ（近似索引）**
用分桶或图结构加速，牺牲部分精度换速度。
本项目：**未使用**，规模没到。

**Top-K / RAG_TOP_K**
一次检索返回多少个块。
本项目：4（`config.py`）。
常见误解：以为调大一定更好。召回的噪声也会一起变多。

**score / 距离**
`similarity_search_with_score` 返回的第二项。
本项目：`search()` 里 `round(float(score), 4)`。
**关键：数值越小越相似，不是越大。** 这是最容易搞反的一点。

**余弦相似度 / Cosine Similarity**
两个向量夹角的余弦值，范围 [-1, 1]，越大越相似。
本项目：`tutorial/minimal_rag.py` 里手写了 `cosine()`。
常见误解：把它和欧氏距离混用。两者数值语义相反（一个越大越好，一个越小越好）。

**BM25**
经典关键词检索算法，按词频与逆文档频率打分，擅长精确匹配。
本项目：**未实现**，11 章讨论。
常见误解：以为有了向量检索就不需要它。型号、编号、条款号必须靠它。

**混合检索 / Hybrid Search**
同时跑向量检索和关键词检索，融合排序。
本项目：**未实现**，11 章讨论。

**Rerank / 重排序**
用 Cross-Encoder 对候选块二次精排，精度高于向量检索。
本项目：**未实现**，11 章讨论。
常见误解：以为它能替代向量检索。它只能用在少量候选上，必须先粗排。

**Bi-Encoder / Cross-Encoder**
前者把问题和文档**分别**编码再算距离（快、可预索引）；后者把两者**拼在一起**编码（准、不能预索引）。

**召回 / Recall**
该找到的内容有没有被找到。与「排序」是两件事。
常见误解：把「没召回」和「召回但没用上」混为一谈。排查方向完全不同。

## 生成

**Prompt / 提示词**
送给模型的完整输入文本。
本项目：`generate_answer()` 里的 `system_prompt` + `history_block` + `context_text`。

**System Prompt**
角色设定与行为约束，优先级高于用户消息。
本项目：规定「仅根据参考信息」「不得编造」「必须标注引用」「信息不足要拒答」。

**Temperature**
输出随机性。0 = 确定性强，1+ = 更发散。
本项目：0.3。RAG 场景应该用低温度。

**幻觉 / Hallucination**
模型编造了不在资料中的内容。RAG 的首要防范对象。
本项目：靠 System Prompt 约束 + 拒答要求压制，但**无法完全消除**。

**拒答 / Refusal**
信息不足时明确说「未找到」，而不是猜测。
本项目：System Prompt 里写死了这个行为。
常见误解：以为拒答是系统缺陷。**拒答是可信度的体现**，一个不会拒答的 RAG 等于没有可信度。

**引用 / Citation**
回答里标注 `[1][2]` 指向具体来源块。
本项目：`_format_answer_with_citations()`。
作用：用户可核验、开发者可调试、评估可自动化。

**上下文窗口 / Context Window**
模型单次能处理的最大 token 数。
本项目：通过 `RAG_TOP_K=4` + 历史截断（10 条 × 700 字）来控制。

## 工程

**Streamlit**
Python 的快速 Web 框架，本项目用它做界面。
本项目：`app.py`。
关键特性：**每次交互重跑整个脚本**，所以状态必须放在 `st.session_state` 里。

**st.session_state**
Streamlit 的跨重跑状态容器。
本项目：存 `messages`、`chat_sessions`、`current_session_id`、`active_page`。

**游标式渲染 / 触发式生成**
Streamlit 没有事件处理器，只有重跑。所以「生成回答」是在下一次重跑时根据「最后一条是用户消息」触发的。
本项目：`render_chat()` 里的 `if messages[-1]["role"] == "user"`。

**pickle / 序列化**
Python 的对象序列化格式。
本项目：`faiss_store/index.pkl` 是 pickle，包含原文、metadata 和 **embedding 对象（含 API Key）**。
**安全警告**：绝不要加载不可信的 pickle，它能执行任意代码。

**allow_dangerous_deserialization**
LangChain `FAISS.load_local` 的参数，允许反序列化 pickle。
本项目：必须为 `True`，因为索引就是 pickle 格式。
前提：索引文件必须来自你自己构建的可信目录。

**原子写 / Atomic Write**
先写临时文件，再用 `os.replace()` 原子替换，避免产生半截文件。
本项目：`session_manager.py` 的 `save_user_sessions()`。

**幂等 / Idempotent**
重复执行结果不变。对「重建索引」这类操作很重要。
本项目：`build_index()` 覆盖写，重跑结果一致（除了时间戳）。

## 评测

**Recall@K**
正确来源出现在前 K 个结果里的比例。检索指标，与模型无关。
本项目：11 章给出实现思路。

**评估集 / Eval Set**
一组带标准答案的问答对，用于回归测试。
建议规模：20～50 条。
常见误解：以为要几百上千条才有用。小而稳定的评估集远比大而混乱的有价值。

**回归测试**
每次改动后重跑评估集，确认没有退化。

---

## 一页速查

| 术语 | 一句话 | 本项目位置 |
| --- | --- | --- |
| RAG | 先检索证据再生成 | 全仓库 |
| Embedding | 文本→向量 | `_get_embeddings()` |
| Chunk | 检索的最小单位 | `split_documents()` |
| FAISS | 向量检索库 | `get_vectorstore()` |
| Top-K | 返回几块 | `config.RAG_TOP_K = 4` |
| score | 越小越相似 | `search()` |
| 幻觉 | 编造资料外内容 | Prompt 防范 |
| 拒答 | 不足时说不 know | Prompt 要求 |
| pickle | 含 API Key 的序列化 | `index.pkl`（gitignore） |
| Recall@K | 检索命中率 | 11 章 |

---

下一章：[B · 思考题与面试题](附录B-思考题与面试题.md)
