"""需求解析 Agent

接收待审文档，自动拆解出关键业务条款、收费逻辑、风险披露等语义单元。
"""

from __future__ import annotations

import re
from typing import Optional

from agent_base import BaseAgent, AgentContext
from models import (
    ClauseCategory,
    ExtractedClause,
    ParsedDocument,
)
from utils import extract_keywords, generate_id, now_iso


class RequirementAnalysisAgent(BaseAgent):
    """需求解析 Agent —— 将原始文档拆解为结构化语义单元。"""

    # 各类别触发关键词
    _CATEGORY_PATTERNS: dict[ClauseCategory, list[str]] = {
        ClauseCategory.FEE: [
            "费率", "收费", "手续费", "管理费", "托管费", "认购费", "申购费",
            "赎回费", "年化", "利率", "利息", "收益", "报酬", "佣金", "服务费",
            "价款", "定价", "价格", "费用", "支出", "年费", "月费",
        ],
        ClauseCategory.RISK_DISCLOSURE: [
            "风险", "免责", "不保证", "可能", "不确定性", "损失", "亏损",
            "本金", "波动", "信用风险", "市场风险", "流动性风险", "操作风险",
        ],
        ClauseCategory.BUSINESS_TERM: [
            "产品", "服务", "业务", "投资", "理财", "贷款", "存款", "授信",
            "额度", "期限", "金额", "支付", "交易", "账户", "协议",
        ],
        ClauseCategory.DATA_PRIVACY: [
            "信息", "数据", "隐私", "个人", "收集", "使用", "共享", "披露",
            "保存", "删除", "授权", "同意", "保密",
        ],
        ClauseCategory.TERMINATION: [
            "终止", "解除", "违约", "提前", "到期", "续约", "撤销", "取消",
            "退", "停止", "失效",
        ],
        ClauseCategory.GOVERNING_LAW: [
            "法律", "法规", "管辖", "仲裁", "诉讼", "争议", "适用", "司法",
            "合规", "监管", "备案",
        ],
        ClauseCategory.CONFIDENTIALITY: [
            "保密", "机密", "秘密", "不得泄露", "不得披露", "保密义务",
        ],
        ClauseCategory.INTELLECTUAL_PROPERTY: [
            "知识产权", "专利", "商标", "著作权", "版权", "专有", "技术秘密",
        ],
    }

    def __init__(self, version: str = "1.0.0"):
        super().__init__(name="需求解析 Agent", version=version)

    def process(self, inputs: dict, context: Optional[AgentContext] = None) -> ParsedDocument:
        """
        输入: { "doc_id": ..., "title": ..., "doc_type": ..., "content": ... }
        输出: ParsedDocument
        """
        doc_id = inputs.get("doc_id", generate_id("doc"))
        title = inputs.get("title", "未命名文档")
        doc_type = inputs.get("doc_type", "合同")
        content = inputs.get("content", "")

        if not content:
            raise ValueError("文档内容为空，无法解析")

        clauses = self._extract_clauses(content, doc_id)

        return ParsedDocument(
            doc_id=doc_id,
            title=title,
            doc_type=doc_type,
            clauses=clauses,
            raw_text=content,
            total_chars=len(content),
            parse_timestamp=self._now(),
        )

    def _extract_clauses(self, text: str, doc_id: str) -> list[ExtractedClause]:
        """从文本中拆解出条款"""
        clauses: list[ExtractedClause] = []
        seen_texts: set[str] = set()

        # 1) 按段落拆解
        paragraphs = self._split_paragraphs(text)

        for idx, para in enumerate(paragraphs):
            if len(para) < 10:
                continue

            # 去重
            norm = re.sub(r"\s+", "", para)[:80]
            if norm in seen_texts:
                continue
            seen_texts.add(norm)

            # 分类
            category = self._classify(para)
            keywords = extract_keywords(para, top_n=6)

            clause = ExtractedClause(
                clause_id=f"{doc_id}_c{idx:04d}",
                category=category,
                content=para.strip(),
                page_ref=self._guess_page_ref(para, idx),
                keywords=keywords,
            )
            clauses.append(clause)

        # 2) 如果没有拆出条款，整段作为一个条款
        if not clauses:
            kw = extract_keywords(text, top_n=6)
            clauses.append(ExtractedClause(
                clause_id=f"{doc_id}_c0000",
                category=ClauseCategory.OTHER,
                content=text.strip()[:500],
                keywords=kw,
            ))

        return clauses

    def _split_paragraphs(self, text: str) -> list[str]:
        """将文档拆分为段落"""
        lines = text.split("\n")
        paragraphs = []
        current = ""

        for line in lines:
            line = line.strip()
            if not line:
                if current:
                    paragraphs.append(current)
                    current = ""
                continue
            # 条款编号行如 "第一条" / "1." / "(1)" 作为新段落
            if re.match(r"^[第（(]?\d+[）).、．条款]\s*", line):
                if current:
                    paragraphs.append(current)
                current = line
            else:
                current = (current + " " + line).strip()

        if current:
            paragraphs.append(current)

        return paragraphs or [text.strip()[:500]]

    def _classify(self, text: str) -> ClauseCategory:
        """基于关键词匹配判断条款类别"""
        scores: dict[ClauseCategory, int] = {}
        for category, patterns in self._CATEGORY_PATTERNS.items():
            score = 0
            for p in patterns:
                if p in text:
                    score += 1
            if score > 0:
                scores[category] = score

        if not scores:
            return ClauseCategory.OTHER

        return max(scores, key=scores.get)

    @staticmethod
    def _guess_page_ref(text: str, idx: int) -> str:
        """粗略估算页码"""
        return f"p.{idx // 5 + 1}"
