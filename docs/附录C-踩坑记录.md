# 附录 C · 踩坑记录

> 这里的每一条都是实际踩过、并且花时间才查出来的。按「现象 → 原因 → 处置」组织，可以直接当排查手册用。

## 一、API Key 进入了 Git 历史（最严重）

**现象**

`faiss_store/index.pkl` 被提交到公开仓库并推送。几个月后审计才发现，`git grep` 在整个工作树里搜不到任何密钥——因为 pickle 是二进制，文本搜索模式看不见它。

**原因**

`langchain_community.embeddings.DashScopeEmbeddings` 对象持有 `dashscope_api_key` 属性。`FAISS.save_local()` 会把整个 vectorstore（含 embedding 对象）pickle 成 `index.pkl`：

```python
_vectorstore.save_local(INDEX_DIR)   # → index.faiss + index.pkl
```

`index.pkl` 里就有明文的 API Key。后续有人 `.gitignore` 加了一行移除它，但**旧 blob 仍然挂在历史里**：

- `git log` 看不到（文件已删除）；
- `grep` 搜不到（二进制）；
- 但通过 `git/blobs/<sha>` 或 `contents/<path>?ref=<旧commit>` **仍然可以完整下载**。

**排查方法**

```bash
# 扫所有曾入库的二进制产物（不是只看 HEAD）
for f in $(git log --all --pretty=format: --name-only --diff-filter=A | sort -u | grep -E '\.(pkl|joblib|bin|npz|db)$'); do
  c=$(git log --all --format=%H --diff-filter=A -- "$f" | tail -1)
  git show "$c:$f" 2>/dev/null | grep -a -o -E 'sk-[A-Za-z0-9]{25,}' | head -1 && echo "HIT: $f"
done
```

关键点：`grep -a`（把二进制当文本）和 `--diff-filter=A`（取首次添加的 commit，因为文件后来被删了）。

线上取证要用 GitHub API 拿真实字节比对：

```bash
gh api repos/<owner>/<repo>/git/blobs/<blobsha> --jq '.content' > b64
python -c "import base64;raw=base64.b64decode(open('b64').read());print(len(raw))"
```

**处置**

1. **立刻吊销并重建密钥**——这一步优先于任何历史清理，因为清理需要时间，而密钥是即时可用的。
2. 历史清理：如果仓库公开时间较长，**假设已被克隆或抓取**，最稳的做法是删库重建（保留本地代码，新建仓库只推干净历史）。
3. 加防御：`.gitignore` 要忽略 `*.pkl *.joblib *.bin *.npz *.db *.pt *.onnx *.h5`，不只是 `.env`。
4. 加闸门：pre-commit 钩子扫描暂存内容，拦截 `sk-`、`ghp_`、`LTAI`、私钥块。

**教训**

**`.env` 不是唯一泄露口。** 任何序列化了「带凭证的对象」的产物都是泄露口——FAISS 索引、sklearn pipeline、joblib 模型、Dify 导出、LangChain 的 chain 快照。这一类文件的共同特征是：看起来是数据，实际包含代码和客户端状态。

## 二、中文切片退化成硬切字符

**现象**

检索结果莫名很差。问「退货要保留什么」，召回的块开头都是半句话，比如「…货，但需保留吊牌」。

**原因**

`RecursiveCharacterTextSplitter` 的默认 `separators` 是：

```python
["\n\n", "\n", " ", ""]
```

中文几乎不用空格，所以分隔符逐层降级，最后落到 `""`——**按字符硬切**。句子被从中间劈开。

**处置**

```python
separators=["\n\n", "\n", "。", "！", "？", " ", ""]
```

**教训**

这个 bug 不报错、不告警、界面正常，只是「效果不好」。中文 RAG 项目里必须显式检查 `separators` 是否包含中文标点。类似地，BM25 的 `preprocess_func` 默认按空格分词，中文也要换成 `jieba`。

## 三、换了嵌入模型但没重建索引

**现象**

改了 `EMBEDDING_MODEL` 之后，检索结果全变成噪声，但程序毫无异常。

**原因**

索引里存的是**旧模型算出的向量**，检索时用**新模型**编码问题。两个模型的坐标空间不同，跨空间算距离毫无意义。

如果维度不同（1024 vs 768），FAISS 会直接报矩阵形状错误——这种情况反而好查。如果维度相同但模型不同，**不报错，只是结果全错**。

**处置**

换嵌入模型 = 删掉 `faiss_store/` + 重建。并核对 `meta.json`：

```json
{ "chunk_count": 67, "embedding_model": "text-embedding-v3" }
```

**教训**

养成习惯：怀疑检索有问题时，第一件事是核对索引元信息里的模型名与当前配置是否一致。同时记住这条强约束——**索引与嵌入模型是绑定的，不可分离**。

## 四、FAISS 加载时的信任边界

**现象**

`FAISS.load_local()` 在 LangChain 新版本里必须显式传 `allow_dangerous_deserialization=True` 才能工作。

**原因**

`index.pkl` 是 pickle 格式，而 **pickle 反序列化可以执行任意代码**。如果有人替换了这个文件，你的程序在加载索引时就会执行攻击者的代码（RCE）。

**处置**

本项目必须传 `True`（因为索引就是 pickle）。安全前提是：**索引文件必须来自你自己构建的可信目录**，永远不要加载别人给的 `faiss_store/`。

**教训**

参数名叫 `allow_dangerous_deserialization` 是 LangChain 在提醒你风险。使用它的时候要清楚自己在信任什么。同理，任何「下载模型/索引然后加载」的流程都要校验来源。

## 五、Streamlit 改代码不生效

**现象**

改了 `rag_pipeline_faiss.py` 的逻辑，刷新页面，行为完全没变。

**原因**

Streamlit 会缓存已导入的模块。`app.py` 里对 `sidebar_ui`、`ui_styles` 显式做了 `importlib.reload()`：

```python
importlib.reload(sidebar_ui)
importlib.reload(ui_styles)
```

但**其他模块没有**。改核心流水线后，热重载不会重新导入它。

**处置**

改核心逻辑后重启进程。不要指望热更新。

**教训**

Streamlit 的热更新只对它监控的表层脚本生效。任何「明明改了却没反应」的情况，先重启再排查。

## 六、会话文件被写成半截 JSON

**现象**

某次按了 Ctrl+C，之后启动应用时历史会话全部丢失。打开 `data/sessions_demo.json` 发现是残缺的 JSON。

**原因**

直接 `open(path, "w")` 写文件时，进程中断会留下部分写入的内容。JSON 不完整，`json.load()` 抛异常。

**处置**

原子写：

```python
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)
os.replace(tmp, path)      # 同一文件系统上原子
```

读取时容错：

```python
try:
    return json.load(f)
except (json.JSONDecodeError, OSError):
    return {}
```

**教训**

任何持久化写入都应该用「临时文件 + 原子替换」，尤其是会被频繁覆盖的状态文件。这是标准做法，不是优化。

## 七、切换会话丢了当面改动

**现象**

在会话 A 里聊了几轮，从下拉框切到会话 B，再切回 A，A 的最后几条消息没了。

**原因**

切换顺序错了。如果先切换再保存，切换时 `st.session_state.messages` 已经被新会话内容覆盖，旧会话的修改就无从落盘。

**处置**

```python
persist_from_streamlit(state, user)   # 先存旧的
switch_session(state, user, choice)   # 再切新的
```

**教训**

状态管理里最常见的错误就是「在覆盖状态之前忘记落盘」。凡是「A 切换到 B」的场景，都要问一句：**A 的当前状态保存了吗？**

## 八、上传的文档不参与检索

**现象**

从界面上传了一份 PDF，点了「导入并清洗」，也点了「重建索引」，但提问时完全检索不到。

**原因**

三个可能，都要查：

1. **没重建索引**。上传只是把文件落盘到 `knowledge/texts/uploads/`，索引是离线产物，不会自动更新。
2. **内存缓存没失效**。`_vectorstore` 是模块级全局变量，重建索引后如果没调用 `reset_vectorstore_cache()`，进程里用的还是旧实例。
3. **扫描版 PDF**。抽出空文本，被 `if txt:` 过滤，文件存在但内容为空。

**处置**

```python
persist_uploaded_document(...)    # 1. 落盘
reset_vectorstore_cache()          # 2. 清缓存
# 3. 用户点「重建索引」→ build_index(split_documents(load_documents(...)))
```

**教训**

「文件在」不等于「索引里有」。验证要靠两件事：`load_documents()` 的输出有这份文件，且重建后 `meta.json` 的 `chunk_count` 变大了。

## 九、401 和 403 的错误归因

**现象**

```
401 Unauthorized
```

或

```
403 AllocationQuota.FreeTierOnly
```

**原因**

两者完全不同，但容易被当成同一类问题：

- **401**：密钥无效。可能是 key 写错、带了引号、过期、或被禁用。
- **403 / AllocationQuota**：密钥有效，但该模型的额度用完或未开通。

**处置**

401 看 `.env` 的格式（引号、空格）。403 去控制台看该模型的免费额度是否用尽、是否已开通。

**教训**

看错误码的数字和后面的 error code，不要只看「报错了」。阿里云的 `AllocationQuota.FreeTierOnly` 明确表示「仅免费额度可用但已用完」。

## 十、依赖版本漂移

**现象**

在自己机器上正常，换台机器 `pip install -r requirements.txt` 之后各种 import 错误、FAISS 崩溃。

**原因**

没有锁版本。`langchain` 与 `langchain-community` 的大版本之间有大量 API 变动，`faiss-cpu` 对 Python 版本敏感（3.12+ 可能没有预编译 wheel）。

**处置**

`requirements.txt` 全部固定版本：

```
streamlit==1.61.1
langchain==1.3.14
langchain-community==0.4.2
faiss-cpu==1.15.0
```

并用 Python 3.11。

**教训**

教学/演示项目的依赖必须锁死。否则学习者第一步就卡在环境上，而你无法复现他的问题。国内装依赖加 `--timeout 300`，否则大 wheel 经常下到一半超时。

## 十一、`import fitz` 找不到

**现象**

```
ModuleNotFoundError: No module named 'fitz'
```

但 `pip list` 里明明有 `pymupdf`。

**原因**

PyMuPDF 的**包名**是 `pymupdf`，**导入名**是 `fitz`。两者不一致。

**处置**

确认装的是 `pymupdf` 而不是其他同名包（历史上有个废弃的 `fitz` 包）。装对了就能 `import fitz`。

**教训**

包名和导入名不一致的情况不少见（`python-docx` → `docx`、`Pillow` → `PIL`、`beautifulsoup4` → `bs4`）。装完包先试 import，别只看 `pip list`。

## 十二、`.env` 被 `.gitignore` 忽略但仍泄露

**现象**

`.env` 从来没被提交过（`git log -- .env` 是空的），但 key 仍然泄露了。

**原因**

key 通过间接路径泄露——就是第一条里说的 pickle。**「我在 `.gitignore` 里加了 `.env`」不等于「key 安全」**，因为 key 可能被复制进了其他产物。

**处置**

审计时不能只查 `.env`，还要查：
- 所有二进制产物（`*.pkl/joblib/bin/npz/db`）；
- 日志文件（`*.log`，可能打印了完整请求头）；
- 导出文件（`.json`、`.csv` 里的配置快照）；
- 前端产物（`dist/`、`.next/` 里的环境变量被内联）。

**教训**

**凭证安全的判断标准不是「有没有提交那个文件」，而是「这个凭证的字符串有没有出现在任何被提交的内容里」**（包括历史和二进制）。前者是凭直觉，后者才可验证。

---

## 快速排查索引

| 现象 | 最可能的原因 | 先查什么 |
| --- | --- | --- |
| 检索全无关 | 索引与嵌入模型不一致 | `meta.json` 的 `embedding_model` |
| 块开头是半句话 | 中文分隔符缺失 | `separators` 有没有 `。！？` |
| 上传后搜不到 | 没重建索引 / 缓存没失效 | `chunk_count` 变了吗 |
| 改了参数没变化 | 没重建索引 | 删 `faiss_store/` 重来 |
| 改了代码没变化 | Streamlit 模块缓存 | 重启进程 |
| 回答编造 | 检索未命中 + Prompt 约束弱 | 看「引用与检索详情」 |
| `401` | key 格式/失效 | `.env` 有无引号空格 |
| `403 AllocationQuota` | 免费额度用尽 | 控制台额度页 |
| 换机就崩 | 依赖版本漂移 | `requirements.txt` 是否锁定 |
| 历史丢失 | 非原子写 / 顺序错 | 是否用 `os.replace`、先存后切 |

---

上一章：[B · 思考题与面试题](附录B-思考题与面试题.md) ｜ 回到 [00 · 学习路线图](00-学习路线图.md)
