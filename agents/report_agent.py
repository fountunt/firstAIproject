"""报告与修复建议 Agent

汇总所有风险点，按严重程度排序，自动生成修改方案的文本对比草稿。
"""

from __future__ import annotations

from typing import Optional

from agent_base import BaseAgent, AgentContext
from models import (
    FixSuggestion,
    ParsedDocument,
    ReasoningResult,
    ReportStatus,
    RiskChain,
    RiskReport,
    Severity,
)
from utils import generate_id, now_iso


class ReportAgent(BaseAgent):
    """报告与修复建议 Agent —— 汇总风险并生成修复方案。"""

    # 修复建议模板库（按风险类型匹配）
    _FIX_TEMPLATES = {
        "模糊收费": {
            "pattern": ["可能", "左右", "约", "上下"],
            "suggestion": "建议明确展示年化利率（APR），删除模糊表述，使用精确数值。",
            "effort": "小",
        },
        "字面违规": {
            "pattern": ["保本", "保证本金", "承诺收益"],
            "suggestion": "建议删除'保证本金安全'等承诺性表述，改为'本产品为非保本浮动收益型产品，不保证本金不受损失'。",
            "effort": "小",
        },
        "捆绑销售": {
            "pattern": ["必须", "强制", "默认"],
            "suggestion": "建议将捆绑产品改为可选，以显著方式提示客户可单独购买。",
            "effort": "中",
        },
        "单方有利变更": {
            "pattern": ["有权", "可以单方", "自行"],
            "suggestion": "建议增加'经双方协商一致'条件，或增设提前通知条款。",
            "effort": "小",
        },
        "免责扩大化": {
            "pattern": ["任何", "所有", "一切"],
            "suggestion": "建议将免责范围限定在法定范围内，删除'一切''所有'等绝对化表述。",
            "effort": "中",
        },
        "自动续费陷阱": {
            "pattern": ["自动", "默认"],
            "suggestion": "建议将续费改为需客户主动确认，并在到期前以显著方式提醒。",
            "effort": "小",
        },
        "催收过度": {
            "pattern": ["联系人", "第三人", "紧急联系"],
            "suggestion": "建议明确催收对象仅限债务人本人，删除对第三人催收的授权。",
            "effort": "中",
        },
        "数据过度收集": {
            "pattern": ["全部", "所有信息"],
            "suggestion": "建议遵循最小必要原则，明确收集范围并取得单独授权。",
            "effort": "中",
        },
        "承诺收益": {
            "pattern": ["保证", "保障", "肯定"],
            "suggestion": "建议删除所有收益承诺表述，改为'预期年化收益率仅供参考，不构成收益承诺'。",
            "effort": "小",
        },
        "砍头息": {
            "pattern": ["扣除", "先行"],
            "suggestion": "建议删除先行扣除利息的表述，改为按照实际占用资金计算利息。",
            "effort": "小",
        },
    }

    def __init__(self, version: str = "1.0.0"):
        super().__init__(name="报告与修复建议 Agent", version=version)

    def process(self, inputs: dict, context: Optional[AgentContext] = None) -> RiskReport:
        """
        输入: {
            "document": ParsedDocument,
            "reasoning_results": list[ReasoningResult]
        }
        输出: RiskReport
        """
        doc: ParsedDocument = inputs.get("document")
        reasoning_results: list[ReasoningResult] = inputs.get("reasoning_results", [])

        if not doc:
            raise ValueError("缺少 document")

        # 汇总所有风险项
        risk_items: list[RiskChain] = []
        for rr in reasoning_results:
            risk_items.extend(rr.chains)

        # 按严重程度排序
        severity_order = {Severity.CRITICAL: 0, Severity.HIGH: 1, Severity.MEDIUM: 2, Severity.LOW: 3, Severity.INFO: 4}
        risk_items.sort(key=lambda r: severity_order.get(r.severity, 99))

        # 生成修复建议
        fix_suggestions = self._generate_fix_suggestions(risk_items, doc)

        # 统计
        dist = self._count_severity(risk_items)

        # 执行摘要
        executive_summary = self._build_executive_summary(doc, risk_items, dist)

        report = RiskReport(
            report_id=generate_id("rpt"),
            doc_title=doc.title,
            generated_at=self._now(),
            status=ReportStatus.FIRST_REVIEW,
            risk_items=risk_items,
            fix_suggestions=fix_suggestions,
            severity_distribution=dist,
            executive_summary=executive_summary,
        )
        return report

    def _generate_fix_suggestions(
        self, risk_items: list[RiskChain], doc: ParsedDocument
    ) -> list[FixSuggestion]:
        """为高风险项生成修复建议"""
        suggestions: list[FixSuggestion] = []

        for risk in risk_items:
            # 跳过 INFO 级别
            if risk.severity == Severity.INFO:
                continue

            original_text = risk.root_clause[:200]

            # 查找匹配的修复模板
            suggested = self._match_fix_template(risk)
            if not suggested:
                suggested = self._generic_fix_suggestion(risk)

            suggestions.append(FixSuggestion(
                risk_chain_id=risk.chain_id,
                original_text=original_text,
                suggested_text=suggested["text"],
                reason=suggested["reason"],
                effort=suggested.get("effort", "中"),
            ))

        return suggestions

    def _match_fix_template(self, risk: RiskChain) -> dict | None:
        """匹配风险类型到修复模板"""
        for risk_type, template in self._FIX_TEMPLATES.items():
            if risk_type in risk.risk_type:
                # 简单文本替换示例
                original = risk.root_clause
                for pat in template["pattern"]:
                    if pat in original:
                        # 如果模板推荐替换，尝试实际替换
                        break

                return {
                    "text": template["suggestion"],
                    "reason": f"检测到「{risk_type}」模式，根据监管合规要求建议修改",
                    "effort": template["effort"],
                }
        return None

    def _generic_fix_suggestion(self, risk: RiskChain) -> dict:
        """通用修复建议兜底"""
        return {
            "text": f"建议重新审视相关条款，确保符合「{risk.risk_type}」相关监管要求。"
                    f"建议咨询法务团队后出具修改方案。",
            "reason": f"风险类型：{risk.risk_type}，"
                      f"严重程度：{risk.severity.value}，"
                      f"置信度：{risk.confidence:.0%}",
            "effort": "中",
        }

    def _count_severity(self, items: list[RiskChain]) -> dict[str, int]:
        dist = {}
        for sev in Severity:
            count = sum(1 for r in items if r.severity == sev)
            if count > 0:
                dist[sev.value] = count
        return dist

    def _build_executive_summary(
        self, doc: ParsedDocument, risks: list[RiskChain], dist: dict[str, int]
    ) -> str:
        total = len(risks)
        if total == 0:
            return f"文档「{doc.title}」经全面合规审查，未发现合规风险。"

        critical = dist.get(Severity.CRITICAL.value, 0)
        high = dist.get(Severity.HIGH.value, 0)
        medium = dist.get(Severity.MEDIUM.value, 0)
        low = dist.get(Severity.LOW.value, 0)

        summary_parts = [
            f"文档「{doc.title}」合规审查报告",
            f"共识别 {total} 项风险点，其中致命 {critical} 项、严重 {high} 项、"
            f"中等 {medium} 项、低 {low} 项。"
        ]

        if critical > 0 or high > 0:
            summary_parts.append("建议立即整改后重新提交审核。")
        elif medium > 0:
            summary_parts.append("建议修改中等风险项后重新提交审核。")
        else:
            summary_parts.append("低风险项可作为优化建议处理。")

        return "\n".join(summary_parts)
