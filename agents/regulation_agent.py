"""法规检索 Agent

连接实时更新的监管知识库，用语义检索召回最相关的法规条目，并给出权威性评分。
"""

from __future__ import annotations

from typing import Optional

from agent_base import BaseAgent, AgentContext
from knowledge_base import get_knowledge_base
from models import (
    ExtractedClause,
    ParsedDocument,
    RegulationSearchResult,
    RetrievedRegulation,
)
from utils import now_iso


class RegulationRetrievalAgent(BaseAgent):
    """法规检索 Agent —— 针对每个条款检索最相关法规。"""

    def __init__(
        self,
        top_k: int = 5,
        similarity_threshold: float = 0.20,
        version: str = "1.0.0",
    ):
        super().__init__(name="法规检索 Agent", version=version)
        self.top_k = top_k
        self.similarity_threshold = similarity_threshold

    def process(
        self, inputs: dict, context: Optional[AgentContext] = None
    ) -> list[RegulationSearchResult]:
        """
        输入: { "document": ParsedDocument }
        输出: list[RegulationSearchResult] —— 每条款对应一个检索结果
        """
        document: ParsedDocument = inputs.get("document")
        if not document:
            raise ValueError("缺少 document 输入")

        kb = self._get_knowledge_base()
        results: list[RegulationSearchResult] = []

        for clause in document.clauses:
            search_result = self._search_for_clause(kb, clause, document.doc_id)
            results.append(search_result)

        return results

    def _get_knowledge_base(self):
        """获取法规知识库（可被子类重写以连接外部数据库）"""
        return get_knowledge_base()

    def _search_for_clause(
        self, kb, clause: ExtractedClause, doc_id: str
    ) -> RegulationSearchResult:
        """为单个条款检索法规"""
        # 使用条款全文 + 关键词拼接作为查询
        query = clause.content + " " + " ".join(clause.keywords)

        raw_results = kb.search(
            query=query,
            top_k=self.top_k,
            threshold=self.similarity_threshold,
        )

        retrieved = []
        for reg, sim, auth, matched_indices in raw_results:
            retrieved.append(RetrievedRegulation(
                regulation=reg,
                similarity_score=round(sim, 4),
                authority_score=auth,
                matched_clause_indices=matched_indices,
            ))

        return RegulationSearchResult(
            query_clause_id=clause.clause_id,
            query_text=clause.content[:120],
            results=retrieved,
            search_timestamp=self._now(),
        )
