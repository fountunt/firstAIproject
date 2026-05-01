"""长链比对与推理 Agent

多跳推理：
1. 判断"条款字面是否合规"
2. 深入推演"实际业务场景下是否可能构成误导或变相违规"
3. 输出风险链路说明
"""

from __future__ import annotations

import re
from typing import Optional

from agent_base import BaseAgent, AgentContext
from models import (
    ClauseCategory,
    ReasoningResult,
    ReasoningStep,
    RiskChain,
    RegulationSearchResult,
    RetrievedRegulation,
    Severity,
)
from utils import generate_id


class ReasoningAgent(BaseAgent):
    """长链比对与推理 Agent —— 合规性多跳推理。"""

    # 隐性违规模式库
    _COVERT_PATTERNS = [
        ("模糊收费", ["费用", "收费", "费率"], ["可能", "等", "相关", "其他", "酌情"]),
        ("捆绑销售", ["同时", "一并", "配套", "组合"], ["必须", "强制", "默认"]),
        ("单方有利变更", ["有权", "可以单方", "自行"], ["修改", "调整", "变更", "解释"]),
        ("免责扩大化", ["不承担", "免责", "除外"], ["任何", "所有", "一切", "全部"]),
        ("自动续费陷阱", ["自动", "默认"], ["续期", "续约", "续费", "展期"]),
        ("催收过度", ["催收", "追偿"], ["关联人", "联系人", "第三人", "紧急联系"]),
        ("数据过度收集", ["收集"], ["全部", "所有", "任何信息", "无关"]),
        ("承诺收益", ["预期收益", "预计", "年化收益"], ["保证", "保障", "肯定", "确定"]),
        ("砍头息", ["扣除", "先行"], ["利息", "手续费", "费用"]),
    ]

    def __init__(self, max_depth: int = 3, version: str = "1.0.0"):
        super().__init__(name="长链推理 Agent", version=version)
        self.max_depth = max_depth

    def process(self, inputs: dict, context: Optional[AgentContext] = None) -> list[ReasoningResult]:
        """
        输入: {
            "document": ParsedDocument,
            "regulation_results": list[RegulationSearchResult]
        }
        输出: list[ReasoningResult]
        """
        doc = inputs.get("document")
        reg_results: list[RegulationSearchResult] = inputs.get("regulation_results", [])

        if not doc:
            raise ValueError("缺少 document")

        # 建立 clause_id -> regulation results 的映射
        reg_map = {r.query_clause_id: r for r in reg_results}

        results: list[ReasoningResult] = []
        for clause in doc.clauses:
            clause_regs = reg_map.get(clause.clause_id)
            chains = self._reason_on_clause(clause, clause_regs)
            overall = all(c.severity not in (Severity.CRITICAL, Severity.HIGH) for c in chains)
            summary = self._generate_summary(clause, chains, overall)
            results.append(ReasoningResult(
                clause_id=clause.clause_id,
                clause_text=clause.content[:120],
                chains=chains,
                overall_compliant=overall,
                summary=summary,
            ))

        return results

    def _reason_on_clause(
        self,
        clause,
        reg_result: Optional[RegulationSearchResult],
    ) -> list[RiskChain]:
        """对一个条款执行多跳推理"""
        chains: list[RiskChain] = []

        # ----- 第一跳: 字面合规性检查 -----
        if reg_result and reg_result.results:
            for retrieved in reg_result.results:
                chain = self._literal_compliance_check(clause, retrieved)
                if chain:
                    chains.append(chain)

        # ----- 第二跳: 隐性风险推演 -----
        covert_chains = self._covert_risk_analysis(clause)
        chains.extend(covert_chains)

        # ----- 第三跳: 业务场景推演 (如果有相关法规) -----
        if reg_result and reg_result.results:
            for retrieved in reg_result.results:
                chain = self._business_scenario_analysis(clause, retrieved)
                if chain:
                    chains.append(chain)

        # 去重：对相同 risk_type + 相同 root_clause 的风险仅保留一个
        chains = self._deduplicate_chains(chains)

        return chains

    def _deduplicate_chains(self, chains: list[RiskChain]) -> list[RiskChain]:
        """对相同类型的重复风险链路去重"""
        seen: set[tuple[str, str]] = set()
        deduped: list[RiskChain] = []
        for c in chains:
            key = (c.risk_type, c.root_clause[:100])
            if key not in seen:
                seen.add(key)
                deduped.append(c)
        return deduped

    # ────────── 第一跳: 字面合规 ──────────

    def _literal_compliance_check(
        self, clause, retrieved: RetrievedRegulation
    ) -> RiskChain | None:
        """检查条款字面是否与法规冲突"""
        reg = retrieved.regulation
        clause_text = clause.content
        steps: list[ReasoningStep] = []
        conflict_texts: list[str] = []

        for idx in retrieved.matched_clause_indices:
            if idx >= len(reg.clauses):
                continue
            reg_clause = reg.clauses[idx]

            # 检查是否有明确冲突
            conflict = self._detect_literal_conflict(clause_text, reg_clause, clause.category)
            if conflict:
                conflict_texts.append(reg_clause)
                steps.append(ReasoningStep(
                    step_number=len(steps) + 1,
                    premise=f"法规 {reg.title} 第 {idx+1} 条",
                    reasoning=f"条款原文与法规存在字面冲突：{conflict['reason']}",
                    conclusion=conflict['conclusion'],
                    confidence=conflict.get("confidence", 0.7),
                ))

        if not steps:
            return None

        # 构建风险链路
        severity = self._assess_severity(steps, clause.category)
        chain = RiskChain(
            chain_id=generate_id("risk"),
            root_clause=clause.content[:200],
            regulation_refs=[f"{reg.title} / {reg.issuing_body}"],
            inference_steps=steps,
            final_conclusion=steps[-1].conclusion if steps else "未发现明确违规",
            risk_type="字面违规",
            severity=severity,
            confidence=min(s.confidence for s in steps),
        )
        return chain

    def _detect_literal_conflict(
        self, clause_text: str, reg_text: str, category: ClauseCategory
    ) -> dict | None:
        """检测字面冲突"""
        clause_norm = re.sub(r"\s+", "", clause_text)
        reg_norm = re.sub(r"\s+", "", reg_text)

        # 负面模式：条款出现禁止性关键词
        NEGATIVE_PATTERNS = [
            ("保本", "承诺保本"),
            ("保收益", "承诺保收益"),
            ("保证收益", "保证收益"),
            ("预期收益率", "预期收益"),
            ("本金保障", "本金保障"),
        ]
        for pattern, desc in NEGATIVE_PATTERNS:
            if pattern in clause_norm and "不得" in reg_norm and "不得" not in clause_norm:
                return {
                    "reason": f"条款含 '{pattern}' 表述，与法规禁止性要求冲突",
                    "conclusion": f"存在明确违规：{desc}",
                    "confidence": 0.85,
                }

        # 收费模式冲突
        if category == ClauseCategory.FEE:
            if "砍头息" in clause_norm or ("扣除" in clause_norm and "利息" in clause_norm):
                if "不得" in reg_norm and ("砍头息" in reg_norm or "先行扣除" in reg_norm):
                    return {
                        "reason": "条款涉及先行扣除利息，与禁止'砍头息'规定冲突",
                        "conclusion": "存在明确违规：变相砍头息",
                        "confidence": 0.9,
                    }

            # 费用转嫁
            if "承担" in clause_norm and "费用" in clause_norm:
                if "转嫁" in reg_norm or "不得" in reg_norm:
                    return {
                        "reason": "条款要求客户承担费用，可能存在费用转嫁风险",
                        "conclusion": "需进一步核查费用承担方是否合规",
                        "confidence": 0.65,
                    }

        return None

    # ────────── 第二跳: 隐性风险 ──────────

    def _covert_risk_analysis(self, clause) -> list[RiskChain]:
        """分析条款中的隐性违规风险"""
        chains: list[RiskChain] = []
        clause_text = re.sub(r"\s+", "", clause.content)

        for pattern_name, must_have, may_have in self._COVERT_PATTERNS:
            if not all(p in clause_text for p in must_have):
                continue

            # 检查是否有缓和表述
            if may_have and not any(p in clause_text for p in may_have):
                continue

            severity_map = {
                "模糊收费": Severity.MEDIUM,
                "捆绑销售": Severity.HIGH,
                "单方有利变更": Severity.MEDIUM,
                "免责扩大化": Severity.HIGH,
                "自动续费陷阱": Severity.MEDIUM,
                "催收过度": Severity.HIGH,
                "数据过度收集": Severity.MEDIUM,
                "承诺收益": Severity.CRITICAL,
                "砍头息": Severity.CRITICAL,
            }
            severity = severity_map.get(pattern_name, Severity.MEDIUM)

            # 构建推理步骤
            steps = [
                ReasoningStep(
                    step_number=1,
                    premise=f"检测到模式：{pattern_name}",
                    reasoning=f"条款包含关键词 {'、'.join(must_have)}，符合 {pattern_name} 特征",
                    conclusion=f"识别为潜在[{pattern_name}]模式，需进一步推演",
                    confidence=0.75,
                ),
                ReasoningStep(
                    step_number=2,
                    premise=f"结合消费者保护法规要求",
                    reasoning="监管要求金融机构以显著方式、通俗语言充分披露信息，不得误导消费者",
                    conclusion=f"该表述在实际业务场景中可能导致消费者误解，存在合规风险",
                    confidence=0.7,
                ),
            ]

            chain = RiskChain(
                chain_id=generate_id("risk_h"),
                root_clause=clause.content[:200],
                regulation_refs=["金融消费者权益保护实施办法", "商业银行理财业务监督管理办法"],
                inference_steps=steps,
                final_conclusion=steps[-1].conclusion,
                risk_type=f"隐性风险-{pattern_name}",
                severity=severity,
                confidence=0.7,
            )
            chains.append(chain)

        return chains

    # ────────── 第三跳: 业务场景推演 ──────────

    def _business_scenario_analysis(
        self, clause, retrieved: RetrievedRegulation
    ) -> RiskChain | None:
        """结合实际业务场景推演变相违规风险"""
        clause_text = clause.content
        reg = retrieved.regulation

        # 场景 1: 费率表述虽未直接违规,但有模糊空间
        if "费率" in clause_text or "收费" in clause_text or "费用" in clause_text:
            if "可能" in clause_text or "左右" in clause_text or "上下" in clause_text or "约" in clause_text:
                return RiskChain(
                    chain_id=generate_id("risk_s"),
                    root_clause=clause.content[:200],
                    regulation_refs=[f"{reg.title} / 信贷融资收费通知"],
                    inference_steps=[
                        ReasoningStep(1, "条款费率表述含模糊词",
                                      "使用'可能''左右'等模糊表述，未明确展示年化利率",
                                      "费率披露不充分", 0.8),
                        ReasoningStep(2, "结合央行最新解释",
                                      "央行及银保监会要求所有贷款产品明确展示年化利率，不得仅展示日利率或月利率",
                                      "该表述可能被认定为模糊收费", 0.75),
                        ReasoningStep(3, "业务场景推演",
                                      "在实际销售场景中，客户可能因费率表述不清晰而低估实际成本",
                                      "构成隐性合规风险", 0.7),
                    ],
                    final_conclusion="费率表述模糊，在实际业务场景中可能构成变相违规",
                    risk_type="变相违规-模糊收费",
                    severity=Severity.MEDIUM,
                    confidence=0.7,
                )

        # 场景 2: 披露位置 —— 只有当披露条款极度过短时才标记
        if clause.category == ClauseCategory.RISK_DISCLOSURE:
            if len(clause_text) < 20 and "风险" in clause_text:
                return RiskChain(
                    chain_id=generate_id("risk_d"),
                    root_clause=clause.content[:200],
                    regulation_refs=["金融消费者权益保护实施办法"],
                    inference_steps=[
                        ReasoningStep(1, "风险披露条款过短",
                                      f"风险披露内容仅 {len(clause_text)} 字，可能覆盖不足",
                                      "风险披露完整性存疑", 0.65),
                        ReasoningStep(2, "合规场景推演",
                                      "风险披露不充分可能导致消费者在发生损失时追责",
                                      "存在法律风险", 0.6),
                    ],
                    final_conclusion="风险披露过于简略，可能不满足监管对充分披露的要求",
                    risk_type="披露不充分",
                    severity=Severity.MEDIUM,
                    confidence=0.65,
                )

        return None

    # ────────── 工具方法 ──────────

    def _assess_severity(self, steps: list[ReasoningStep], category: ClauseCategory) -> Severity:
        avg_conf = sum(s.confidence for s in steps) / len(steps)

        if avg_conf >= 0.85:
            return Severity.CRITICAL if category in (ClauseCategory.FEE, ClauseCategory.RISK_DISCLOSURE) else Severity.HIGH
        elif avg_conf >= 0.7:
            return Severity.HIGH
        elif avg_conf >= 0.55:
            return Severity.MEDIUM
        return Severity.LOW

    def _generate_summary(self, clause, chains: list[RiskChain], overall: bool) -> str:
        if overall and not chains:
            return f"✅ 条款「{clause.content[:60]}...」未发现合规风险"
        if overall and chains:
            low_risks = [c for c in chains if c.severity in (Severity.LOW, Severity.INFO)]
            if len(low_risks) == len(chains):
                return f"⚠️ 条款「{clause.content[:60]}...」存在 {len(chains)} 项低风险建议"
            return f"⚠️ 条款「{clause.content[:60]}...」存在 {len(chains)} 项风险点，均非致命"
        critical = [c for c in chains if c.severity == Severity.CRITICAL]
        high = [c for c in chains if c.severity == Severity.HIGH]
        parts = []
        if critical:
            parts.append(f"🔴 {len(critical)} 项致命违规")
        if high:
            parts.append(f"🟠 {len(high)} 项严重风险")
        return f"❌ 条款「{clause.content[:60]}...」存在{'、'.join(parts)}"
