"""审核闭环 Agent

模拟内部合规官视角，对修改后的文档二次核查，并输出最终评估报告。
"""

from __future__ import annotations

import re
from typing import Optional

from agent_base import BaseAgent, AgentContext
from models import (
    FinalAssessment,
    FixSuggestion,
    ReportStatus,
    RiskChain,
    RiskReport,
    Severity,
)
from utils import generate_id, now_iso


class AuditClosureAgent(BaseAgent):
    """审核闭环 Agent —— 二次核查并输出最终评估。"""

    def __init__(self, version: str = "1.0.0"):
        super().__init__(name="审核闭环 Agent", version=version)

    def process(self, inputs: dict, context: Optional[AgentContext] = None) -> FinalAssessment:
        """
        输入: {
            "report": RiskReport,
            "remediated_text": str | None (可选 — 已修改的文档内容)
        }
        输出: FinalAssessment
        """
        report: RiskReport = inputs.get("report")
        remediated_text: str | None = inputs.get("remediated_text")

        if not report:
            raise ValueError("缺少 report")

        # 1) 复核高风险项的修复情况
        residual = self._find_residual_risks(report, remediated_text)

        # 2) 总体评分
        score = self._calculate_score(report, residual)

        # 3) 判断结论
        critical_residual = sum(1 for r in residual if r.severity == Severity.CRITICAL)
        high_residual = sum(1 for r in residual if r.severity == Severity.HIGH)

        if critical_residual == 0 and high_residual == 0 and score >= 80:
            verdict = "通过"
            approved = True
        elif critical_residual == 0 and high_residual <= 2 and score >= 60:
            verdict = "有条件通过"
            approved = True
        else:
            verdict = "不通过"
            approved = False

        # 4) 审计意见
        notes = self._build_audit_notes(verdict, score, report, residual)

        return FinalAssessment(
            report_id=report.report_id,
            auditor=self.name,
            audit_timestamp=self._now(),
            verdict=verdict,
            residual_risks=residual,
            overall_score=round(score, 1),
            audit_notes=notes,
            is_approved=approved,
        )

    def _find_residual_risks(
        self, report: RiskReport, remediated_text: str | None
    ) -> list[RiskChain]:
        """
        检查已修复文本，确认风险是否真正消除。
        如果没有提供修复后文本，则假设修复尚未实施。
        """
        if not remediated_text:
            # 未提供修复后文本 —— 将高致命风险列为未修复
            return [
                r for r in report.risk_items
                if r.severity in (Severity.CRITICAL, Severity.HIGH)
            ]

        residual: list[RiskChain] = []
        remediated_norm = re.sub(r"\s+", "", remediated_text)

        for risk in report.risk_items:
            # 检查原始问题文本是否还在
            original_norm = re.sub(r"\s+", "", risk.root_clause)

            # 如果原始文本依然存在（未被修改），则为残留风险
            if original_norm[:60] in remediated_norm:
                risk.confidence = max(0.5, risk.confidence - 0.1)  # 置信度下调
                residual.append(risk)

        return residual

    def _calculate_score(self, report: RiskReport, residual: list[RiskChain]) -> float:
        """
        基于风险分布计算合规评分 (0-100)。

        扣分规则:
        - CRITICAL: -25 分/项 (未修复), -15 (已修复)
        - HIGH:     -15 分/项 (未修复), -8  (已修复)
        - MEDIUM:   -8 分/项 (未修复), -4  (已修复)
        - LOW:      -3 分/项 (未修复), -1  (已修复)
        """
        score = 100.0
        residual_ids = {r.chain_id for r in residual}

        for risk in report.risk_items:
            is_residual = risk.chain_id in residual_ids

            deductions = {
                Severity.CRITICAL: 25 if is_residual else 15,
                Severity.HIGH:     15 if is_residual else 8,
                Severity.MEDIUM:   8 if is_residual else 4,
                Severity.LOW:      3 if is_residual else 1,
                Severity.INFO:     0,
            }
            score -= deductions.get(risk.severity, 0)

        return max(0, min(100, score))

    def _build_audit_notes(
        self, verdict: str, score: float, report: RiskReport, residual: list[RiskChain]
    ) -> str:
        """生成审计意见"""
        total_risks = len(report.risk_items)
        residual_count = len(residual)

        notes = [
            f"审核结论：{verdict}",
            f"合规评分：{score:.1f}/100",
            f"总风险项：{total_risks}，残留未修复：{residual_count}",
        ]

        if residual_count > 0:
            critical = [r for r in residual if r.severity == Severity.CRITICAL]
            high = [r for r in residual if r.severity == Severity.HIGH]
            if critical:
                notes.append(f"⚠ 仍有 {len(critical)} 项致命风险未修复")
            if high:
                notes.append(f"⚠ 仍有 {len(high)} 项严重风险未修复")
            notes.append("建议：按严重程度逐项整改后重新提交审核。")
        else:
            notes.append("✅ 所有风险项已修复或已出具有效整改方案。")

        return "\n".join(notes)
