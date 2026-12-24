# 06 · Embedding 与向量化

> 目标：理解「文本变向量」这一步到底发生了什么、为什么它决定了检索的天花板、以及换模型为什么必须重建索引。

## 一、Embedding 是什么

Embedding 是把一段文本映射成一串固定长度的浮点数。以本项目的 `text-embedding-v3` 为例，输出是 1024 维向量。

关键性质只有一条：**语义相近的文本，向量在空间中的距离也相近。**

```
"退货需要保留吊牌"        → [0.021, -0.113, 0.884, ...]
"吊牌不剪才能申请退货"    → [0.019, -0.108, 0.877, ...]   ← 距离很小
"今天天气不错"            → [-0.442, 0.731, 0.003, ...]   ← 距离很大
```

注意前两句字面上只有部分词重合，第三句和它们毫无关系。这个性质让检索能按「意思」匹配，而不是按「关键词」匹配——用户问「东西坏了怎么办」也能命中写着「商品破损处理流程」的段落。

**Embedding 模型和对话模型是两回事。** 前者只做「文本 → 向量」，不能对话；后者只做「文本 → 文本」，不产生向量。本项目两者都走 DashScope，但用的是不同接口、不同模型。

## 二、本项目的实现

```python
def _get_embeddings():
    from langchain_community.embeddings import DashScopeEmbeddings
    return DashScopeEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "text-embedding-v3"),
        dashscope_api_key=os.getenv("DASHSCOPE_API_KEY", "")
    )
```

只有五行，但每一行都有讲究。

**为什么是 `DashScopeEmbeddings` 而不是本项目自己写 HTTP？** 因为 LangChain 的 `FAISS` 集成要求接收一个 `Embeddings` 对象，它只需实现两个方法：

```python
embed_documents(texts)  # 批量：建索引时把 N 个块变成 N 个向量
embed_query(text)       # 单个：检索时把 1 个问题变成 1 个向量
```

只要对象满足这个接口，`FAISS.from_documents()` 和 `similarity_search()` 就能工作。这是「面向接口」带来的可替换性。

**`tutorial/minimal_rag.py` 里则完全手写**：

```python
def embed(texts):
    data = post("/embeddings", {"model": "text-embedding-v3", "input": texts})
    return [item["embedding"] for item in data["data"]]
```

它直接打 `https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings`。两相对照，你能看清 LangChain 到底替你做了什么：**批量、重试、格式适配，仅此而已**。没有魔法。

## 三、为什么嵌入模型是「天花板」

一个直觉上反常识的事实：**如果嵌入模型无法区分两块文本的语义差异，后面所有环节都救不回来。**

假设你的资料里同时有：

- 「满 99 元包邮」
- 「满 199 元包邮（偏远地区）」

如果嵌入模型把这两句映射到几乎相同的向量上，检索时就无法根据「偏远地区包邮门槛」这个查询把第二句排在前面。无论你把 `RAG_TOP_K` 调多大、Prompt 写多好，模型看到的都是两条矛盾的规则混在一起。

所以：**检索效果的上限由嵌入模型和切片共同决定，Prompt 只能逼近这个上限，不能突破。**

## 四、距离度量：score 越小越相似

`search()` 用的是：

```python
results = vectorstore.similarity_search_with_score(query, k=top_k)
```

返回 `(Document, score)` 的列表。**这里的 score 是距离，不是相似度**——数值越小表示越接近。这跟很多人「分数越大越好」的直觉相反，是读代码时最容易搞错的地方。

FAISS 默认对归一化向量使用内积或 L2 距离，LangChain 会转换成统一的 score 语义。实践中你只需要记住：

- 排序是升序（最好在前）；
- 0 表示完全相同；
- 不同模型之间的 score 不可直接比较（换了模型，绝对值全变）。

## 五、换模型为什么必须重建索引

这是全项目最重要的一条硬约束。

索引里存的**不是文本本身**，而是「文本 + 它对应的向量」。向量的维度、数值分布完全由生成它的模型决定：

| | text-embedding-v3 | 另一个模型（假设 768 维） |
| --- | --- | --- |
| 维度 | 1024 | 768 |
| 同一段文本的向量 | `[0.021, ...]` | `[-0.417, ...]` |

如果你用模型 A 建了索引，运行时用模型 B 去编码问题，会发生什么？

- 维度不同：FAISS 直接报错（矩阵形状不匹配）。
- 维度相同但模型不同（更危险）：**不报错，但检索结果全是噪声**。因为两个模型把「语义」编码进了完全不同的坐标空间，跨空间算距离毫无意义。

第二种情况最难查：程序正常运行、返回结果、界面无异常，只是答案质量莫名其妙地差。排查时会先怀疑 Prompt、怀疑切片，最后才想到是模型不一致。

**因此：任何嵌入模型变更 = 删除 `faiss_store/` + 重建。** 本项目的 `meta.json` 记录了 `embedding_model` 字段，正是为了让这个不一致可以被**检查**出来：

```json
{ "chunk_count": 67, "embedding_model": "text-embedding-v3" }
```

养成习惯：怀疑检索有问题时，第一件事是核对 `meta.json` 里的模型名与 `.env` 里的 `EMBEDDING_MODEL` 是否一致。

## 六、成本与性能

**成本**：embedding 按 token 计费，比对话模型便宜一到两个数量级。67 个块（约 3 万字符）一次全量建索引，费用可以忽略不计。真正贵的是对话生成（每次提问都要传 4 个块 + 历史）。

**性能**：本项目的索引构建耗时记录在 `meta.json`：

```json
{ "chunk_count": 67, "build_time_sec": 7.4 }
```

67 个块用了 7.4 秒，主要开销是网络往返（分批调用 embedding 接口），不是本地计算。文档量到几千块时会线性增长，这时候需要考虑：

- 批大小（一次请求带多少个文本）；
- 并发（LangChain 默认串行，可以自己写并发）；
- 增量更新（只给新增的块算向量，但 FAISS 的 `IndexFlatL2` 不支持删除，通常只能整库重建）。

## 七、向量存在哪里

`build_index()` 落盘：

```python
os.makedirs(INDEX_DIR, exist_ok=True)
_vectorstore.save_local(INDEX_DIR)      # → index.faiss + index.pkl
```

`faiss_store/` 下有两个文件：

- `index.faiss`：纯向量矩阵，FAISS 的二进制格式。
- `index.pkl`：LangChain 序列化的 `docstore`（原始文本 + metadata），以及 **embedding 对象的 pickle**。

**`index.pkl` 包含 API Key。** 因为 `DashScopeEmbeddings` 对象持有 `dashscope_api_key` 属性，pickle 会把整个对象状态写进去。这是本仓库 `.gitignore` 里专门忽略 `*.pkl` 与 `faiss_store/` 的原因——详见 02 章第八节与附录 C。

## 八、怎么验证向量化真的在工作

三条可执行的检查：

**1. 直接比对相似度**

```python
from langchain_community.embeddings import DashScopeEmbeddings
e = DashScopeEmbeddings(model="text-embedding-v3")
vecs = e.embed_documents(["退货需要保留吊牌", "吊牌不剪才能申请退货", "今天天气不错"])
print(len(vecs[0]))          # 1024
```

**2. 看检索是否真能区分**

问两个语义接近但答案不同的问题，看 `sources` 里的文件名是否变化。如果两个完全不同的问题召回了完全相同的块，说明向量化或索引有问题。

**3. 核对元信息**

`meta.json` 里的 `chunk_count` 与 `embedding_model` 是否与预期一致。

## 九、本章小结

- Embedding 把文本压成向量，语义相近则向量相近，这是 RAG 能按「意思」检索的根本。
- 嵌入模型决定检索上限，Prompt 只能逼近、不能突破。
- score 是距离，**越小越相似**，与直觉相反。
- 换嵌入模型必须重建索引；维度和坐标空间都不兼容，且第二种情况不会报错，只会静默变差。
- 建索引的成本远低于对话生成，别为省这点钱把 `chunk_size` 调到极大。
- `index.pkl` 会把 embedding 对象（含 API Key）pickle 进去，绝不可提交。

## 十、动手

1. 打印一段文本的向量维度和前五个数值。
2. 构造三句话（两句同义、一句无关），算余弦相似度，验证「同义接近」。
3. 打开 `meta.json`，确认 `embedding_model` 与 `.env` 的 `EMBEDDING_MODEL` 一致。

---

上一章：[05 · 切片原理](05-切片原理.md) ｜ 下一章：[07 · FAISS 检索](07-FAISS检索.md)
