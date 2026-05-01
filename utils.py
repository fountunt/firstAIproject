"""ReguFlow 工具函数"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from typing import Any

import jieba


# ──────────────────── 文本处理 ────────────────────

def tokenize(text: str) -> list[str]:
    """中文分词（jieba）"""
    return list(jieba.cut(text))


def extract_keywords(text: str, top_n: int = 10) -> list[str]:
    """
    提取关键词：基于 TF 统计 + 停用词过滤。
    不依赖外部模型，轻量高效。
    """
    STOP_WORDS = {
        "的", "了", "在", "是", "我", "有", "和", "就", "不", "人",
        "都", "一", "一个", "上", "也", "很", "到", "说", "要", "去",
        "你", "会", "着", "没有", "看", "好", "自己", "这", "他", "她",
        "它", "们", "那", "些", "什么", "为", "等", "及", "与", "或",
        "并", "且", "但", "而", "从", "以", "对", "被", "把", "向",
        "让", "给", "所", "之", "其", "该", "将", "可", "未", "已",
    }

    words = tokenize(text)
    # 过滤停用词、单字、非中文字符
    filtered = []
    for w in words:
        w = w.strip()
        if len(w) < 2 or w in STOP_WORDS:
            continue
        if not re.match(r"^[一-鿿]+$", w):
            continue
        filtered.append(w)

    # 按频率排序
    from collections import Counter
    counter = Counter(filtered)
    return [w for w, _ in counter.most_common(top_n)]


def normalize_text(text: str) -> str:
    """去除多余空白，统一标点"""
    text = re.sub(r"\s+", "", text)
    text = text.replace("，", ",").replace("。", ".").replace("；", ";")
    return text.strip()


def split_sentences(text: str) -> list[str]:
    """按句分割"""
    sentences = re.split(r"[。！？；\n]+", text)
    return [s.strip() for s in sentences if len(s.strip()) > 5]


# ──────────────────── 相似度 ────────────────────

def jaccard_similarity(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b) if len(a | b) > 0 else 0.0


def keyword_overlap(a: list[str], b: list[str]) -> float:
    """关键词重叠率"""
    set_a, set_b = set(a), set(b)
    return jaccard_similarity(set_a, set_b)


# ──────────────────── 格式化 ────────────────────

def format_duration(ms: int) -> str:
    """将毫秒转为可读格式"""
    if ms < 1000:
        return f"{ms}ms"
    seconds = ms / 1000
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes = seconds / 60
    return f"{minutes:.1f}min"


def truncate(text: str, max_len: int = 80) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len - 3] + "..."


# ──────────────────── JSON ────────────────────

def safe_json_serialize(obj: Any, indent: int = 2) -> str:
    """安全 JSON 序列化（处理不可序列化类型）"""

    def _default(o: Any) -> str:
        if hasattr(o, "__dict__"):
            return str(o)
        return repr(o)

    return json.dumps(obj, ensure_ascii=False, indent=indent, default=_default)


def now_iso() -> str:
    return datetime.now().isoformat()


def generate_id(prefix: str = "rf") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"
