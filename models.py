"""ReguFlow 数据模型"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


# ──────────────────── 枚举 ────────────────────

class Severity(str, Enum):
    """风险严重程度"""
    CRITICAL = "CRITICAL"      # 致命违规
    HIGH = "HIGH"              # 严重风险
    MEDIUM = "MEDIUM"          # 中等风险
    LOW = "LOW"                # 轻微瑕疵
    INFO = "INFO"              # 建议优化


class ClauseCategory(str, Enum):
    """条款分类"""
    FEE = "收费条款"
    RISK_DISCLOSURE = "风险披露"
    BUSINESS_TERM = "业务条款"
    DATA_PRIVACY = "数据隐私"
    TERMINATION = "终止与违约"
    GOVERNING_LAW = "管辖法律"
    CONFIDENTIALITY = "保密条款"
    INTELLECTUAL_PROPERTY = "知识产权"
    OTHER = "其他"


class ReportStatus(str, Enum):
    """报告状态"""
    DRAFT = "草稿"
    FIRST_REVIEW = "初审核"
    REMEDIATED = "已修复"
    FINAL_AUDIT = "终审通过"
    REJECTED = "驳回"


# ──────────────────── 条款相关 ────────────────────

@dataclass
class ExtractedClause:
    """从文档中提取的语义单元条款"""
    clause_id: str
    category: ClauseCategory
    content: str
    page_ref: Optional[str] = None
    keywords: list[str] = field(default_factory=list)
    embedding: Optional[list[float]] = None


@dataclass
class ParsedDocument:
    """需求解析 Agent 的输出"""
    doc_id: str
    title: str
    doc_type: str               # 合同 / 产品文档 / 公告
    clauses: list[ExtractedClause]
    raw_text: str
    total_chars: int = 0
    parse_timestamp: str = ""


# ──────────────────── 法规相关 ────────────────────

@dataclass
class Regulation:
    """法规条目"""
    reg_id: str
    title: str
    issuing_body: str           # 发布机构（央行 / 银保监会 / 证监会）
    publish_date: str
    effective_date: str
    category: str
    clauses: list[str]          # 具体法条文本
    embedding: Optional[list[float]] = None


@dataclass
class RetrievedRegulation:
    """法规检索结果"""
    regulation: Regulation
    similarity_score: float
    authority_score: float      # 0-1 权威性评分
    matched_clause_indices: list[int] = field(default_factory=list)


@dataclass
class RegulationSearchResult:
    """法规检索 Agent 的输出"""
    query_clause_id: str
    query_text: str
    results: list[RetrievedRegulation]
    search_timestamp: str = ""


# ──────────────────── 推理相关 ────────────────────

@dataclass
class ReasoningStep:
    """推理步骤"""
    step_number: int
    premise: str                # 前提（条款 / 法规 / 中间结论）
    reasoning: str              # 推理过程
    conclusion: str             # 本步结论
    confidence: float           # 0-1


@dataclass
class RiskChain:
    """风险链路"""
    chain_id: str
    root_clause: str            # 源头条款
    regulation_refs: list[str]  # 相关法规引用
    inference_steps: list[ReasoningStep]
    final_conclusion: str       # 最终风险判定
    risk_type: str              # 违规 / 模糊 / 隐性风险
    severity: Severity
    confidence: float


@dataclass
class ReasoningResult:
    """长链推理 Agent 的输出"""
    clause_id: str
    clause_text: str
    chains: list[RiskChain]
    overall_compliant: bool
    summary: str


# ──────────────────── 报告相关 ────────────────────

@dataclass
class FixSuggestion:
    """修复建议"""
    risk_chain_id: str
    original_text: str
    suggested_text: str
    reason: str
    effort: str                  # 小 / 中 / 大


@dataclass
class RiskReport:
    """风险报告"""
    report_id: str
    doc_title: str
    generated_at: str
    status: ReportStatus
    risk_items: list[RiskChain]
    fix_suggestions: list[FixSuggestion]
    severity_distribution: dict[str, int] = field(default_factory=dict)
    executive_summary: str = ""


# ──────────────────── 最终审计 ────────────────────

@dataclass
class FinalAssessment:
    """最终评估"""
    report_id: str
    verdict: str                # 通过 / 有条件通过 / 不通过
    auditor: str = "ReguFlow Audit Agent"
    audit_timestamp: str = ""
    residual_risks: list[RiskChain] = field(default_factory=list)
    overall_score: float = 0.0  # 0-100
    audit_notes: str = ""
    is_approved: bool = False


# ──────────────────── 系统日志 ────────────────────

@dataclass
class PipelineLog:
    """管道执行日志"""
    doc_id: str
    agent_name: str
    action: str
    input_summary: str
    output_summary: str
    token_usage: int = 0
    duration_ms: int = 0
    timestamp: str = ""


@dataclass
class AuditPipelineResult:
    """完整审计管道输出"""
    doc_id: str
    document: ParsedDocument
    regulations: list[RegulationSearchResult]
    reasoning: list[ReasoningResult]
    report: RiskReport
    assessment: FinalAssessment
    logs: list[PipelineLog] = field(default_factory=list)
    total_tokens: int = 0
    total_duration_ms: int = 0
