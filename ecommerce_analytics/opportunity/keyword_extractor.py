"""热词提取：TF-IDF 风格的轻量关键词提取，无外部依赖"""

from __future__ import annotations
import re
from collections import Counter
from typing import Dict, List, Tuple

from ..models.chat import ChatSession, MessageRole


# 停用词
_STOPWORDS = {
    "的", "了", "是", "在", "我", "你", "他", "她", "它", "我们", "你们",
    "他们", "这", "那", "什么", "怎么", "吗", "呢", "啊", "哦", "嗯",
    "对", "好", "可以", "因为", "所以", "但是", "如果", "就", "都",
    "也", "还", "又", "很", "太", "不", "没", "有", "会", "能", "要",
    "说", "看", "想", "知道", "觉得", "感觉", "一个", "一下", "这个",
    "那个", "哈哈", "嘻嘻", "哈", "啦", "噢", "唉", "额",
}

_TOKEN_PATTERN = re.compile(r"[一-龥a-zA-Z0-9]+")


def extract_keywords(
    sessions: List[ChatSession],
    top_n: int = 20,
    role: MessageRole = MessageRole.CUSTOMER,
) -> List[Tuple[str, int]]:
    """
    从多条会话中提取买家侧高频关键词。
    返回 (词, 频次) 列表，按频次降序。
    """
    counter: Counter = Counter()
    for session in sessions:
        text = session.full_text(role=role)
        tokens = _tokenize(text)
        counter.update(tokens)
    return counter.most_common(top_n)


def extract_session_keywords(session: ChatSession, top_n: int = 10) -> List[str]:
    """单会话关键词提取"""
    text = session.full_text(role=MessageRole.CUSTOMER)
    tokens = _tokenize(text)
    counted = Counter(tokens).most_common(top_n)
    return [word for word, _ in counted]


def build_hot_topic_report(sessions: List[ChatSession]) -> Dict[str, int]:
    """生成热点话题词频报告（买家侧）"""
    keywords = extract_keywords(sessions, top_n=50)
    return {word: count for word, count in keywords}


def _tokenize(text: str) -> List[str]:
    """简单分词：基于正则 + 停用词过滤，取 2–8 字符的词"""
    tokens = _TOKEN_PATTERN.findall(text)
    result = []
    for tok in tokens:
        # 纯数字跳过
        if tok.isdigit():
            continue
        # 停用词过滤
        if tok in _STOPWORDS:
            continue
        # 过短或过长的词过滤
        if len(tok) < 2 or len(tok) > 8:
            continue
        result.append(tok)
    return result
