# 11 · 进阶：混合检索与 Rerank

> 目标：知道基础 RAG 的天花板在哪里、工业界用什么手段突破、以及如何用数字而不是感觉来判断「改了变好没有」。

前 10 章讲的是能跑通的最小系统。这一章讲它为什么在真实场景会不够用，以及在不动核心架构的前提下能怎么加强。**本章的代码方向是建议与示意，不是本仓库已实现的功能**——说清这一点比给你一段跑不起来的代码更有用。

## 一、基础检索的三个失效场景

### 1. 精确匹配失败（最致命）

知识库里有：

```
商品型号 XZ-2200 享有 2 年整机保修。
```

用户问：「XZ-2200 保修多久？」

向量检索拿到的是一个语义向量。型号 `XZ-2200` 在语义空间里几乎不携带信息——它是一串无意义的字符。最终召回的可能是所有含「保修」的段落，而真正含型号的那一段排在第 6 位，被 `RAG_TOP_K=4` 截掉。

**这类问题在电商、金融、政务、制造业资料里极其普遍**，因为产品名、合同编号、条款号、姓名都是「字面信息」。

### 2. 语义漂移

用户问：「我不想要了怎么办？」

知识库写的是「无理由退货需在签收后 7 天内申请，商品需保持完好」。

「不想要了」和「无理由退货」在语义上接近但不完全等同，向量检索可能召回「取消订单」「拒收」等相邻概念，混入不相关内容。

### 3. 排序不准

召回的 4 块里，第 1 块只是轻微相关，第 3 块才是真正答案。模型看到的是按得分排序的上下文，注意力被第 1 块吸引，答案就跑偏了。

**这三种失败的共同点：向量检索只做了一次「粗排」，没有第二次精排的机会。**

## 二、混合检索：给关键词一票

思路很直接：**同时跑向量检索和关键词检索，把两边的结果融合。**

```
                   ┌─ 向量检索（语义）  ─┐
用户问题 ──────────┤                      ├─ 融合排序 ─ 取 Top-K
                   └─ BM25 检索（字面）  ─┘
```

BM25 是经典的信息检索算法，本质是「按词频和逆文档频率打分」，它的核心优势恰恰是向量检索的弱点：**精确匹配关键词**。

- 用户问「XZ-2200」→ BM25 精确命中含该字符串的块，向量检索可能完全错过；
- 用户问「不想要了」→ 向量检索命中「无理由退货」，BM25 可能一个词都对不上。

两者互补，融合后召回率显著提升。

### 实现思路（LangChain）

```python
from langchain_community.retrievers import BM25Retriever
from langchain.retrievers import EnsembleRetriever

# 从索引里的所有块构建 BM25（中文需要先分词）
bm25 = BM25Retriever.from_documents(chunks, k=4)
vector_retriever = vectorstore.as_retriever(search_kwargs={"k": 4})

ensemble = EnsembleRetriever(
    retrievers=[bm25, vector_retriever],
    weights=[0.4, 0.6],      # 关键词 40%，语义 60%
)
docs = ensemble.invoke(query)
```

**中文的关键坑**：`BM25Retriever` 默认按空格分词，中文会整句当一个词，完全失效。必须自己做分词：

```python
import jieba
bm25 = BM25Retriever.from_documents(
    chunks,
    preprocess_func=lambda t: list(jieba.cut_for_search(t)),
    k=4,
)
```

`cut_for_search` 比 `cut` 更适合检索：它会把长词额外切出子词（「知识库」→「知识」「库」），提高召回。

### 权重怎么定

- 资料里**编号/型号/专有名词多** → 提高 BM25 权重（0.5～0.6）；
- 资料是**自然语言说明/FAQ** → 提高向量权重（0.6～0.7）；
- 不确定就从 0.5/0.5 开始，用评估集调。

## 三、Rerank：给候选做第二次精排

混合检索解决「召不回」，Rerank 解决「排不准」。

**思路**：先用便宜的检索拿到 20～50 个候选（宁可多召回），再用一个更贵的模型**逐条判断「这块和问题到底有多相关」**，重排后取前 4 个。

```
用户问题
   ↓
向量/混合检索 → Top-30 候选（召回优先，宁多勿漏）
   ↓
Rerank 模型（Cross-Encoder）→ 逐条打分
   ↓
Top-4 → 送进 LLM
```

### 为什么 Rerank 更准

嵌入模型是 **Bi-Encoder**：问题和文档**分别**编码成向量，然后算距离。两者从未「见过彼此」。

Rerank 模型通常是 **Cross-Encoder**：把「问题 + 文档」拼在一起送进模型，直接输出相关性分数。模型能看到两者的交互，判断精度高得多。

代价是**无法预先索引**——每对（问题，文档）都要跑一次模型，无法像向量那样提前算好。所以只能用在少量候选上。

### 实现思路

```python
# 阿里云 DashScope 提供 gte-rerank
import dashscope
resp = dashscope.TextReRank.call(
    model="gte-rerank",
    query=question,
    documents=[c["content"] for c in candidates],
    top_n=4,
)
```

LangChain 也有 `DashScopeRerank` 封装。接进 `search()` 的位置很自然：

```python
def search(query, top_k=RAG_TOP_K):
    # 1. 先粗排多召回
    candidates = vectorstore.similarity_search_with_score(query, k=30)
    # 2. 再精排
    reranked = rerank(query, candidates, top_n=top_k)
    return reranked
```

### 成本与延迟

Rerank 一次要处理 30 个文档对。延迟从几十毫秒涨到 200～500ms，成本按调用量计。**但它通常比「把 `RAG_TOP_K` 从 4 调到 10」更划算**——后者会让每次生成多付 6 块的 token，且引入噪声。

## 四、其他值得做的改进

按「投入产出比」从高到低排列。

### 1. 块头加标题（成本极低，收益很高）

切片时把所属章节标题拼到每块开头：

```
【退换货政策 · 运费承担】
退货产生的运费：质量问题由商家承担，非质量问题由买家承担…
```

原本这块的第一句是「退货产生的运费：…」，缺少「这是哪份文档的哪一节」的信息。加上标题后，向量里就带上了主题词，检索显著改善。改动只有几行，建议优先做。

### 2. 父子块（Parent-Child）

- 用**小块**（200 字）建索引做检索 → 精度高；
- 命中后返回它所属的**大块**（1000 字）给模型 → 上下文完整。

解决了「切片小则检索准但上下文碎，切片大则上下文全但检索糊」的矛盾。LangChain 有 `ParentDocumentRetriever` 支持。

### 3. 多查询（Multi-Query）

让模型把一个问题改写成 3 个不同角度的查询，分别检索后合并去重。提高召回，代价是多几次 embedding 调用。

### 4. HyDE

让模型先「编」一个假答案，用这个假答案去检索。因为假答案的措辞更接近文档风格（而不是口语化提问），检索效果常意外地好。缺点是多一次 LLM 调用，且如果模型编得太离谱就适得其反。

### 5. 元数据过滤

先按类目/时间/权限过滤文档，再在子集里检索。这是企业场景的刚需（「只能检索我有权限的文档」），但需要换支持过滤的向量库（Qdrant、Milvus、pgvector）。

## 五、评估：把「感觉变好」变成数字

**这是本章最重要的一节。** 没有评估，上面所有改进都是玄学。

### 构建一个小评估集

不需要几百条。**20～50 条高质量问答对就足以指导决策。**

```json
[
  {
    "question": "满多少元可以包邮？",
    "expected_sources": ["policy_shipping_and_returns.md"],
    "expected_keywords": ["99", "包邮"]
  },
  {
    "question": "XZ-2200 保修多久？",
    "expected_sources": ["faq_after_sales_and_complaints.md"],
    "expected_keywords": ["2 年"]
  }
]
```

### 三个核心指标

**1. 命中率（Recall@K）**

正确来源是否出现在返回的 K 块里。这是**检索**指标，与模型无关。

```python
def recall_at_k(dataset, k=4):
    hits = 0
    for item in dataset:
        results = search(item["question"], top_k=k)
        returned = {r["source"].split("/")[-1] for r in results}
        if returned & set(item["expected_sources"]):
            hits += 1
    return hits / len(dataset)
```

**2. 答案正确率**

人工或用一个强模型判断回答是否包含 `expected_keywords` 且不含错误信息。这是**端到端**指标。

**3. 拒答准确率**

对知识库未覆盖的问题，系统是否正确说「未找到」。这一项最能反映可信度。

```python
def refusal_rate(unanswerable_questions):
    correct = 0
    for q in unanswerable_questions:
        answer = rag_pipeline(q)["answer"]
        if "未找到" in answer or "无法回答" in answer:
            correct += 1
    return correct / len(unanswerable_questions)
```

### 怎么用

**每次改动前先跑一遍基线**，记下三个数字。改完再跑，对比。

| 改动 | Recall@4 | 答案正确率 | 拒答准确率 | 结论 |
| --- | --- | --- | --- | --- |
| 基线（chunk 500） | 0.72 | 0.65 | 0.80 | — |
| chunk 改 300 | 0.78 | 0.62 | 0.85 | 召回↑但上下文碎，答案↓ |
| 加 BM25 混合 | 0.88 | 0.78 | 0.85 | **全面提升，采纳** |
| 加 Rerank | 0.91 | 0.84 | 0.90 | **再提升，采纳** |

**没有这张表，你永远不知道自己是在改进还是在自嗨。** 而且很容易出现「改了一堆，某项指标升了另一项降了」的情况——只有数字能让你做出取舍。

## 六、不要过度工程化

最后一段是给「想一步做到工业级」的人的提醒。

**规模没到就不要上复杂方案。** 67 个块用暴力检索是微秒级；为了「性能」上 HNSW 或 IVF 是负优化（近似检索会损失召回）。

**先修数据，再修检索。** 文档重复、冲突、过期、格式混乱，任何算法都救不回来。知识库治理的投入产出比通常高于调参。

**Prompt 优化有天花板。** 检索没命中时，再精妙的 Prompt 也只能让模型更优雅地说「不知道」。

**评估集比模型重要。** 有一个稳定的 30 条评估集，比换三个更强的模型更能提升系统质量。

**先做可观测性。** 本项目第 9 章的六步流水线，比任何「高级检索」都更值得先拥有——它让你知道问题出在哪，而不是盲目换方案。

## 七、本章小结

- 基础向量检索在精确匹配（型号、编号）上必然失效，混合 BM25 是标准解法。
- 中文做 BM25 必须先分词，`jieba.cut_for_search` 是合适的选择。
- Rerank 用 Cross-Encoder 做二次精排，精度高但不能预索引，只用于少量候选。
- 低成本高收益的改进优先级：块头加标题 > 父子块 > 混合检索 > Rerank > Multi-Query/HyDE。
- 评估用 20～50 条问答对，看 Recall@K、答案正确率、拒答准确率三个指标。
- 没有评估表的「优化」不算优化。
- 规模没到不要上近似索引；先修数据，再修算法。

## 八、动手

1. 从 `knowledge/texts/` 里挑 10 个问题，写出 `expected_sources` 与 `expected_keywords`，建成你的第一个评估集。
2. 跑基线，记录 Recall@4 与答案正确率。
3. 只做一件事：给每块加上「文档名 + 小节标题」前缀，重建索引，再跑评估。对比数字。
4. 如果提升明显，继续加 BM25；如果不明显，说明你的瓶颈不在这里，回去看第 5 章的切片质量。

---

上一章：[10 · 多轮对话与会话管理](10-多轮对话与会话管理.md) ｜ 附录：[A · 术语表](附录A-术语表.md)
