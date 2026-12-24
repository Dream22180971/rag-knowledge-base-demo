# 07 · FAISS 检索

> 目标：理解检索这一层做了什么、`RAG_TOP_K` 在调节什么、以及「检索没命中」时该怎么查。

## 一、检索的本质

给一个查询向量，在已有的一堆块向量里找出最接近的 `k` 个。数学上就是「最近邻搜索」：

```
查询向量 q
候选向量 v1, v2, ..., vn      （n = 67，本示例）
目标：返回与 q 距离最小的 k 个 vi
```

暴力做法是一个个算距离再排序，复杂度 O(n)。67 个块当然没问题，但如果是 67 万个块，每次提问都全表扫描就不可接受了——这正是 FAISS 存在的意义。

## 二、FAISS 是什么

FAISS（Facebook AI Similarity Search）是 Meta 开源的高性能向量检索库。它提供多种索引结构：

| 索引类型 | 原理 | 适用规模 | 精度 |
| --- | --- | --- | --- |
| `IndexFlatL2` / `IndexFlatIP` | 暴力全量计算 | 万级以下 | 精确 |
| `IndexIVFFlat` | 先聚类分桶，只查最近的几个桶 | 十万～百万 | 近似 |
| `IndexHNSWFlat` | 图结构贪心搜索 | 百万级 | 近似、召回高 |
| `IndexIVFPQ` | 分桶 + 乘积量化压缩 | 亿级 | 近似、省内存 |

**本项目用的是最朴素的 `IndexFlatL2`**（LangChain 默认）。理由很实际：67 个块，暴力搜索耗时是微秒级，用近似索引是纯粹的过度设计。

**这也是一个重要的工程判断**：不要因为「FAISS 有高级索引」就去用。近似索引会引入召回损失，规模没到就上近似索引是负优化。等真正到十万级再考虑。

## 三、本项目的检索实现

```python
def get_vectorstore():
    global _vectorstore
    if _vectorstore is not None:
        return _vectorstore
    if os.path.exists(INDEX_DIR):
        try:
            from langchain_community.vectorstores import FAISS
            embeddings = _get_embeddings()
            _vectorstore = FAISS.load_local(INDEX_DIR, embeddings, allow_dangerous_deserialization=True)
            return _vectorstore
        except Exception as e:
            print(f"[!] cache load failed: {e}")
    return None


def search(query: str, top_k: int = RAG_TOP_K) -> List[dict]:
    vectorstore = get_vectorstore()
    if vectorstore is None:
        return []
    results = vectorstore.similarity_search_with_score(query, k=top_k)
    return [
        {"content": doc.page_content,
         "source": doc.metadata.get("source", "unknown"),
         "score": round(float(score), 4)}
        for doc, score in results
    ]
```

### 三个设计点

**1. 惰性加载 + 全局缓存。** `_vectorstore` 是模块级全局变量，第一次调用时才读盘，之后复用。Streamlit 每次交互都会重跑脚本，如果不缓存，每次提问都要重新加载索引（虽然只有几十毫秒，但会累积）。`reset_vectorstore_cache()` 提供了主动失效的入口——上传新文档后调用它。

**2. `allow_dangerous_deserialization=True` 是一把双刃剑。** 这个参数允许 LangChain 反序列化 pickle 文件。pickle 能执行任意代码，所以如果 `index.pkl` 被替换成恶意文件，加载时就会执行攻击者的代码。这里必须为 `True`，因为 `save_local()` 生成的就是 pickle。**安全前提是：索引文件必须来自你自己构建的、可信的目录。** 永远不要加载别人给你的 `faiss_store/`。

**3. `k=top_k` 默认取 `RAG_TOP_K`。** 这是检索与生成之间的一个接口：检索层返回几块，生成层就看到几块。

## 四、`RAG_TOP_K` 怎么选

这是最常被问、也最容易瞎调的参数。

**太小（1～2）**：召不回足够证据。问「退款需要哪些条件」，条件分散在三块里，只取 2 块就会漏。

**太大（10+）**：噪声淹没答案。模型要在十块里找相关的那一块，容易抓错；成本按比例上涨（每块都是要付费的 token）；上下文太长还会触发模型的「中部遗忘」。

**本项目的 4 是个合理的起点**，理由：

- 答案通常落在 2～3 块内（一块是主政策，一块是例外条款）；
- 多留一块作为冗余，应对切片边界问题；
- 加上对话历史后，Prompt 总长度仍在舒适区。

**怎么判断该调？** 看界面「引用与检索详情」里返回的 4 条资料——如果正确答案从来不在里面，说明是检索失败，调大 `k` 只是碰运气；如果正确答案在里面但模型没用，说明是 Prompt 问题，调大 `k` 反而更糟。

**先分清是「没召回」还是「没用上」**，这是排查 RAG 的第一原则。

## 五、检索失败的四种原因

按发生频率排序，附对应的验证方法。

### 1. 该命中的块根本不存在

文档没被加载、或切片时内容被切碎。验证：在 `knowledge/texts/` 里 `grep` 关键词，确认原文存在；再打印所有块，`grep` 关键词，确认块里有。

### 2. 块存在但向量不相似

查询用词和文档用词差距太大，嵌入模型没建立语义关联。例：用户问「东西坏了」，文档写「商品破损」，如果模型能力弱就召不回。验证：直接算两者的余弦相似度。

### 3. 索引是旧模型/旧切片建的

见 06 章第五节。验证：核对 `meta.json` 的 `embedding_model` 与当前 `.env`。

### 4. Top-K 太小，正确块排在第 5 位

验证：临时把 `k` 调到 10，看正确答案是否出现。出现就说明是排序问题，可以考虑 Rerank（11 章）。

## 六、混合检索：本项目没做，但你应该知道

向量检索的弱点是**精确匹配**。假设知识库里有商品型号「XZ-2200」，用户问「XZ-2200 的保修期」，向量检索可能召回一堆「保修期」相关的段落，却没命中包含型号的那一段——因为型号这种字符串在语义空间里几乎不携带信息。

解决办法是混合检索：

```
最终得分 = α × 向量相似度得分 + (1-α) × BM25 关键词得分
```

BM25 是经典的关键词检索算法，对型号、编号、专有名词特别有效。两者互补：向量管「意思」，BM25 管「字面」。

LangChain 提供了 `EnsembleRetriever` 支持这种组合。本项目刻意没实现它，因为它会显著增加代码量、掩盖「基础检索」的教学重点。**但你在真实项目里几乎一定要加。** 11 章会给出思路。

## 七、FAISS 不支持的几件事

知道工具的边界比知道它的能力更重要：

**不支持删除。** `IndexFlatL2` 只能追加。想删一条只能重建整个索引。LangChain 的 `delete()` 在某些索引类型上会抛 `NotImplementedError`。

**不支持原地更新。** 改了文档内容，必须重建。

**不支持带过滤条件的检索。** 「只在某个类目下检索」需要自己先过滤文档再检索，或者用支持 metadata filter 的向量库（如 Qdrant、Milvus）。

**不持久化 metadata。** `index.faiss` 只有向量，文本和 metadata 都在 `index.pkl` 里。这就是为什么丢了 `index.pkl` 就相当于索引作废。

## 八、验证检索是否正常

```python
from rag_pipeline_faiss import search
hits = search("签收后发现商品破损该怎么处理？", top_k=4)
for i, h in enumerate(hits, 1):
    print(f"[{i}] score={h['score']}  {h['source'].split('/')[-1]}")
    print(h["content"][:100], "...\n")
```

三个判断标准：

1. **来源文件对不对**：问售后问题，召回的是 `faq_after_sales_and_complaints.md` 还是 `faq_presales_and_orders.md`？错了说明索引或切片有问题。
2. **score 是否合理**：第一条显著低于最后一条（如 0.3 vs 0.8）说明区分度好；四条都在 0.9 附近说明索引里可能根本没有相关内容。
3. **内容是否真的回答了问题**：这是最终标准。文件对了但段落不对，说明切片粒度需要调。

## 九、本章小结

- 检索 = 最近邻搜索，FAISS 负责高效实现。
- 本项目用 `IndexFlatL2` 暴力索引，因为数据量小；规模上去再考虑近似索引。
- `RAG_TOP_K=4` 是平衡点，调整前先分清「没召回」和「没用上」。
- `allow_dangerous_deserialization=True` 是必要的，但要求索引文件必须可信。
- FAISS 不支持删除与更新，改文档就得重建。
- 向量检索对型号、编号这类字面信息弱，真实项目要加 BM25 混合。

## 十、动手

1. 用上面的脚本打印 4 条检索结果，观察 score 的分布。
2. 把 `RAG_TOP_K` 改成 1，问一个复杂问题，观察答案变片面。
3. 改成 10，再问同一问题，观察答案是否被无关内容干扰。
4. 换一个知识库里完全没有的问题（如「你们的仓库在哪」），确认返回的 score 都很高（都「不相似」）。

---

上一章：[06 · Embedding 与向量化](06-Embedding与向量化.md) ｜ 下一章：[08 · Prompt 与引用生成](08-Prompt与引用生成.md)
