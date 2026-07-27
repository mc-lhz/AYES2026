"""RAG-lite 检索层（BM25 关键词检索，无 embedding / 无向量库 / 零 token 成本）。

为「说人话 → 推荐模板」提供本地、离线、可解释的检索：
  - 用 BM25 对模板元数据（name / department / description / 字段 label·key）打分排序
  - 纯标准库实现，local-first 友好，契合 FormPilot 隐私合规卖点
  - 升级路径：Vector DB + 语义 RAG（见白皮书 2.3.3）
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable, Sequence

# 英文/数字按词、中文按字切分（零依赖的轻量分词，足够关键词匹配）
_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+|[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    """英文/数字按词、中文按单字切分。"""
    return _TOKEN_RE.findall(text.lower())


def _doc_tokens(tmpl: dict) -> list[str]:
    """把模板拼成「加权」可检索词序列。

    字段权重（重复次数）：
      - name（模板名）：×3  —— 模板身份信号最强
      - 字段 label：×2      —— 用户说「班级/姓名」直接命中列名
      - department / description / 字段 key：×1
    这样「说列名 → 命中对应模板」的直觉排序才成立，而非被长描述里的偶然词带偏。
    """
    toks: list[str] = []
    toks += tokenize(tmpl.get("name", "")) * 3
    toks += tokenize(tmpl.get("department", "")) * 1
    toks += tokenize(tmpl.get("description", "")) * 1
    for f in tmpl.get("fields", []) or []:
        toks += tokenize(f.get("label", "")) * 2
        toks += tokenize(f.get("key", "")) * 1
    return toks


class BM25:
    """最小可用 BM25 实现（Robertson/Spärck Jones 变体，带平滑 IDF）。"""

    def __init__(self, docs: Sequence[list[str]], k: float = 1.5, b: float = 0.75):
        self.k, self.b = k, b
        self.docs = [list(d) for d in docs]
        self.N = len(self.docs) or 1
        self.avgdl = (sum(len(d) for d in self.docs) / self.N) or 1.0
        self.df: Counter = Counter()
        for d in self.docs:
            for t in set(d):
                self.df[t] += 1

    def idf(self, t: str) -> float:
        # 平滑 IDF：避免 df=0 时整项归零
        return math.log(
            1 + (self.N - self.df.get(t, 0) + 0.5) / (self.df.get(t, 0) + 0.5)
        )

    def score(self, query: list[str], doc: list[str]) -> float:
        if not query or not doc:
            return 0.0
        freq = Counter(doc)
        dl = len(doc)
        s = 0.0
        for t in query:
            f = freq.get(t, 0)
            if f == 0:
                continue
            s += self.idf(t) * (f * (self.k + 1)) / (
                f + self.k * (1 - self.b + self.b * dl / self.avgdl)
            )
        return s


def build_index(templates: Iterable[dict]) -> tuple[BM25, list[dict]]:
    """从模板清单构建 BM25 索引，返回 (index, 同序模板列表)。"""
    templates = list(templates)
    docs = [_doc_tokens(t) for t in templates]
    return BM25(docs), templates


def suggest(query: str, templates: Iterable[dict], top_k: int = 3) -> list[dict]:
    """自然语言需求 → 返回最相关模板（按 BM25 降序，取 top_k）。

    - 完全零命中时保底返回 top_k（避免空结果让 LLM 误以为无模板）。
    """
    if not query or not templates:
        return []
    idx, tmpls = build_index(templates)
    q = tokenize(query)
    scored = [(idx.score(q, idx.docs[i]), i) for i in range(len(tmpls))]
    scored.sort(key=lambda x: x[0], reverse=True)
    hits = [tmpls[i] for s, i in scored if s > 0]
    if not hits:  # 保底
        hits = [tmpls[i] for s, i in scored]
    return hits[:top_k]
