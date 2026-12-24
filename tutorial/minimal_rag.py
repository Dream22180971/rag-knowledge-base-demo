"""不依赖 LangChain 的最小 RAG：加载 -> 切片 -> 向量化 -> 检索 -> 生成。

运行前：在 .env 配置 DASHSCOPE_API_KEY；执行 python tutorial/minimal_rag.py。
这是教学代码，索引保存在内存中，适合理解链路而非生产使用。
"""

import json
import math
import os
import re
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
API_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def load_texts(directory: Path) -> list[dict]:
    """只读 MD/TXT，先把文件变成带来源的文本记录。"""
    rows = []
    for path in directory.rglob("*"):
        if path.suffix.lower() in {".md", ".txt"}:
            rows.append({"source": path.name, "text": path.read_text(encoding="utf-8")})
    return rows


def split(text: str, size: int = 300, overlap: int = 40) -> list[str]:
    """最朴素的滑动窗口；工程版用递归分隔符，尽量不截断段落。"""
    text = re.sub(r"\s+", " ", text).strip()
    step = size - overlap
    return [text[i : i + size] for i in range(0, len(text), step) if text[i : i + size]]


def post(path: str, body: dict) -> dict:
    key = os.getenv("DASHSCOPE_API_KEY")
    if not key:
        raise RuntimeError("请先在 .env 设置 DASHSCOPE_API_KEY")
    request = urllib.request.Request(
        f"{API_URL}{path}",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode())


def embed(texts: list[str]) -> list[list[float]]:
    data = post("/embeddings", {"model": "text-embedding-v3", "input": texts})
    return [item["embedding"] for item in data["data"]]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b)) / (
        math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    )


def retrieve(question: str, index: list[dict], top_k: int = 3) -> list[dict]:
    query_vector = embed([question])[0]
    ranked = sorted(index, key=lambda row: cosine(query_vector, row["vector"]), reverse=True)
    return ranked[:top_k]


def answer(question: str, hits: list[dict]) -> str:
    context = "\n".join(f"[{i}] {item['source']}：{item['text']}" for i, item in enumerate(hits, 1))
    data = post(
        "/chat/completions",
        {
            "model": os.getenv("MODEL_NAME", "qwen-turbo"),
            "messages": [
                {"role": "system", "content": "只根据参考资料回答；资料不足时明确说明；句末标注 [编号]。"},
                {"role": "user", "content": f"参考资料：\n{context}\n\n问题：{question}"},
            ],
        },
    )
    return data["choices"][0]["message"]["content"]


if __name__ == "__main__":
    chunks = [
        {"source": doc["source"], "text": piece}
        for doc in load_texts(ROOT / "knowledge" / "texts")
        for piece in split(doc["text"])
    ]
    vectors = embed([item["text"] for item in chunks])
    index = [{**item, "vector": vector} for item, vector in zip(chunks, vectors)]
    question = "签收后发现商品破损怎么办？"
    hits = retrieve(question, index)
    print(answer(question, hits))
    print("\n命中的来源：", ", ".join(item["source"] for item in hits))
