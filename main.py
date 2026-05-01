#!/usr/bin/env python3
"""
ReguFlow —— 基于多 Agent 协作的智能合规审计系统。

面向金融机构，解决业务合同、产品文档与监管法规之间的鸿沟，
实现从"人找风险"到"风险找人"的转变。

用法:
    python main.py audit < 输入文件 > 输出报告
    python main.py demo              # 运行内置示例
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

# ── 条件导入，确保友好的错误提示 ──
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.syntax import Syntax
    from rich import box
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

from agent_base import AgentContext
from agents import (
    AuditClosureAgent,
    ReasoningAgent,
    RegulationRetrievalAgent,
    ReportAgent,
    RequirementAnalysisAgent,
)
from models import AuditPipelineResult, PipelineLog, ReportStatus
from utils import format_duration, generate_id, now_iso


# ════════════════════════════════════════════════════════════════
#  管线编排器
# ════════════════════════════════════════════════════════════════

class ReguFlowPipeline:
    """ReguFlow 审计管线 —— 编排所有 Agent 按序执行。"""

    def __init__(self):
        self.requirement_agent = RequirementAnalysisAgent()
        self.regulation_agent = RegulationRetrievalAgent()
        self.reasoning_agent = ReasoningAgent()
        self.report_agent = ReportAgent()
        self.audit_agent = AuditClosureAgent()

        self._logs: list[PipelineLog] = []
        self._total_tokens = 0
        self._total_duration_ms = 0

    def run(
        self,
        content: str,
        doc_id: Optional[str] = None,
        title: Optional[str] = None,
        doc_type: str = "合同",
        remediated_text: Optional[str] = None,
        verbose: bool = True,
    ) -> AuditPipelineResult:
        """
        执行完整审计流程。

        参数:
            content:         待审文档原始文本
            doc_id:          文档 ID（自动生成）
            title:           文档标题
            doc_type:        文档类型
            remediated_text: 修复后文本（可选，用于闭环审核）
            verbose:         是否输出详细日志

        返回:
            AuditPipelineResult 完整审计结果
        """
        doc_id = doc_id or generate_id("doc")
        title = title or "未命名文档"

        if verbose:
            _print_step(f"📄 开始审计「{title}」")

        # ── Step 1: 需求解析 ──
        doc, meta = self._run_agent(
            "需求解析 Agent", self.requirement_agent,
            {"doc_id": doc_id, "title": title, "doc_type": doc_type, "content": content},
            verbose,
        )
        if verbose:
            _console().print(f"   → 拆解出 {len(doc.clauses)} 个条款")

        # ── Step 2: 法规检索 ──
        reg_results, _ = self._run_agent(
            "法规检索 Agent", self.regulation_agent,
            {"document": doc},
            verbose,
        )
        total_regs = sum(len(r.results) for r in reg_results)
        if verbose:
            _console().print(f"   → 召回 {total_regs} 条相关法规")

        # ── Step 3: 长链推理 ──
        reasoning_results, _ = self._run_agent(
            "长链推理 Agent", self.reasoning_agent,
            {"document": doc, "regulation_results": reg_results},
            verbose,
        )
        total_risks = sum(len(r.chains) for r in reasoning_results)
        if verbose:
            _console().print(f"   → 识别 {total_risks} 项风险点")

        # ── Step 4: 报告生成 ──
        report, _ = self._run_agent(
            "报告与修复建议 Agent", self.report_agent,
            {"document": doc, "reasoning_results": reasoning_results},
            verbose,
        )

        # ── Step 5: 审核闭环 ──
        assessment, _ = self._run_agent(
            "审核闭环 Agent", self.audit_agent,
            {"report": report, "remediated_text": remediated_text},
            verbose,
        )

        if verbose:
            _console().print(f"   → 审核结论：{assessment.verdict}（评分：{assessment.overall_score:.1f}）")

        result = AuditPipelineResult(
            doc_id=doc_id,
            document=doc,
            regulations=reg_results,
            reasoning=reasoning_results,
            report=report,
            assessment=assessment,
            logs=self._logs,
            total_tokens=self._total_tokens,
            total_duration_ms=self._total_duration_ms,
        )

        if verbose:
            _print_summary(result)

        return result

    def _run_agent(self, name: str, agent, inputs: dict, verbose: bool) -> tuple:
        """执行单个 Agent 并记录日志"""
        start = time.perf_counter()
        result, meta = agent.execute(inputs)
        elapsed_ms = meta["duration_ms"]
        self._total_duration_ms += elapsed_ms

        self._logs.append(PipelineLog(
            doc_id=inputs.get("doc_id", ""),
            agent_name=name,
            action=f"execute {agent.__class__.__name__}",
            input_summary=str(type(inputs).__name__),
            output_summary=str(type(result).__name__),
            duration_ms=elapsed_ms,
            timestamp=now_iso(),
        ))

        if verbose:
            _console().print(f"  [{name}] 完成 ({format_duration(elapsed_ms)})")

        return result, meta


# ════════════════════════════════════════════════════════════════
#  内置演示
# ════════════════════════════════════════════════════════════════

_DEMO_DOCUMENT = """
【产品名称】智盈宝——结构性存款产品说明书

一、产品要素
1. 产品类型：结构性存款
2. 产品期限：182天
3. 起购金额：人民币50,000元
4. 风险等级：R2（中低风险）
5. 发行机构：XX商业银行

二、收益说明
1. 预期年化收益率：3.8% - 4.2%（具体以到期实际收益为准）
2. 收益计算方式：本金 × 预期年化收益率 × 实际存续天数 ÷ 365
3. 本产品为保本浮动收益型产品，保证本金安全
4. 产品到期后，本金及收益将于3个工作日内到账

三、费用条款
1. 产品管理费：按产品本金的0.3%收取
2. 托管费：按产品本金的0.05%收取
3. 在本产品投资运作过程中可能产生的其他费用，由投资者承担
4. 若产品提前终止，已收取的管理费不予退还

四、风险揭示
1. 投资有风险，请谨慎投资
2. 本产品可能面临信用风险、市场风险、流动性风险等
3. 投资者应充分了解产品风险并自愿承担相关风险

五、信息披露
1. 产品存续期间，发行人有权根据市场情况调整产品费率
2. 产品存续期间，发行人有权单方面提前终止本产品
3. 信息将通过发行人官方网站或营业网点进行披露

六、其他约定
1. 本产品不可提前赎回，不可转让
2. 本产品说明书在法律允许的范围内由XX商业银行负责解释
3. 如因法律法规变化导致本产品无法继续运作，发行人不承担相关责任
4. 投资者信息将用于产品管理、风险控制及法律法规要求的用途
5. 发行人有权将投资者信息提供给合作方用于产品服务
"""


def run_demo():
    """运行内置演示"""
    console = _console()
    console.print(Panel.fit(
        "[bold cyan]ReguFlow 智能合规审计系统 · 演示模式[/bold cyan]\n"
        "基于多 Agent 协作的智能合规审计",
        border_style="cyan",
    ))

    # 显示待审文档
    console.print("\n[bold]待审文档：[/bold]智盈宝结构性存款产品说明书")
    console.print(Panel(_DEMO_DOCUMENT.strip(), border_style="blue"))

    # 执行审计
    pipeline = ReguFlowPipeline()
    console.print("\n[bold]开始审计...[/bold]\n")

    result = pipeline.run(
        content=_DEMO_DOCUMENT,
        title="智盈宝结构性存款产品说明书",
        doc_type="产品说明书",
        verbose=True,
    )

    # 打印详细报告
    _print_detailed_report(result, console)

    return result


# ════════════════════════════════════════════════════════════════
#  格式化输出
# ════════════════════════════════════════════════════════════════

def _console():
    if not RICH_AVAILABLE:
        return None
    import sys
    return Console(file=sys.stdout, force_terminal=False, no_color=False)


def _print_step(msg: str):
    if RICH_AVAILABLE:
        try:
            _console().print(f"\n[bold yellow]==> {msg}[/bold yellow]")
        except UnicodeEncodeError:
            print(f"\n==> {msg}")
    else:
        print(f"\n==> {msg}")


def _print_summary(result: AuditPipelineResult):
    console = _console()
    if console is None:
        return

    table = Table(title="审计摘要", box=box.ROUNDED)
    table.add_column("指标", style="cyan")
    table.add_column("数值", style="green")

    critical = result.report.severity_distribution.get("CRITICAL", 0)
    high = result.report.severity_distribution.get("HIGH", 0)

    table.add_row("文档", result.document.title)
    table.add_row("条款数", str(len(result.document.clauses)))
    table.add_row("风险总数", str(len(result.report.risk_items)))
    table.add_row("致命/严重", f"{critical}/{high}")
    table.add_row("审核结论", result.assessment.verdict)
    table.add_row("合规评分", f"{result.assessment.overall_score:.1f}/100")
    table.add_row("处理耗时", format_duration(result.total_duration_ms))

    console.print("\n")
    console.print(table)


def _print_detailed_report(result: AuditPipelineResult, console):
    """打印详细风险报告"""
    report = result.report

    console.print("\n" + "=" * 60)
    console.print("[bold cyan]合规审查详细报告[/bold cyan]")
    console.print("=" * 60)

    # 执行摘要
    console.print(f"\n[bold]执行摘要[/bold]")
    console.print(Panel(report.executive_summary, border_style="green"))

    # 风险分布
    console.print(f"\n[bold]风险分布[/bold]")
    sev_table = Table(box=box.SIMPLE)
    sev_table.add_column("严重程度")
    sev_table.add_column("数量")
    sev_table.add_column("处理建议")

    for sev_name, count in report.severity_distribution.items():
        color = {"CRITICAL": "red", "HIGH": "orange1", "MEDIUM": "yellow", "LOW": "white", "INFO": "grey"}.get(sev_name, "white")
        advice = {
            "CRITICAL": "必须立即整改",
            "HIGH": "必须整改",
            "MEDIUM": "建议整改",
            "LOW": "建议优化",
            "INFO": "可忽略",
        }
        sev_table.add_row(f"[{color}]{sev_name}[/{color}]", str(count), advice.get(sev_name, ""))
    console.print(sev_table)

    # 风险详情 + 修复建议
    if report.risk_items:
        console.print(f"\n[bold]风险详情与修复建议[/bold]")
        for i, risk in enumerate(report.risk_items[:10], 1):
            color = {"CRITICAL": "red", "HIGH": "orange1", "MEDIUM": "yellow", "LOW": "white"}.get(risk.severity.value, "white")
            console.print(f"\n  [{color}]● 风险 #{i}[/{color}] [{color}]{risk.severity.value}[/{color}] - {risk.risk_type}")

            for step in risk.inference_steps[:3]:
                console.print(f"    └─ Step {step.step_number}: {step.conclusion[:60]}")

            # 匹配修复建议
            for fix in report.fix_suggestions:
                if fix.risk_chain_id == risk.chain_id:
                    console.print(f"    [green]  修复建议:[/green] {fix.suggested_text[:80]}...")
                    console.print(f"    [green]  修改难度:[/green] {fix.effort}")
                    break

        if len(report.risk_items) > 10:
            console.print(f"\n    ... 还有 {len(report.risk_items) - 10} 项风险，详见完整报告")

    # 最终评估
    console.print(f"\n[bold]最终审核评估[/bold]")
    ass = result.assessment
    verdict_color = {"通过": "green", "有条件通过": "yellow", "不通过": "red"}.get(ass.verdict, "white")
    console.print(f"  审核结论: [{verdict_color}]{ass.verdict}[/{verdict_color}]")
    console.print(f"  合规评分: [bold]{ass.overall_score:.1f}[/bold]/100")
    console.print(f"  残留风险: {len(ass.residual_risks)} 项")
    console.print(f"  [dim]{ass.audit_notes[:120]}...[/dim]")

    console.print("\n" + "=" * 60)
    console.print("[bold cyan]审计完成[/bold cyan]")
    console.print("=" * 60)


# ════════════════════════════════════════════════════════════════
#  CLI 入口
# ════════════════════════════════════════════════════════════════

def cli_audit():
    """CLI 模式：从文件读取文档并审计"""
    import argparse

    parser = argparse.ArgumentParser(description="ReguFlow 智能合规审计系统")
    parser.add_argument("input", nargs="?", help="输入文件路径（省略则从 stdin 读取）")
    parser.add_argument("-t", "--title", help="文档标题")
    parser.add_argument("-o", "--output", help="输出报告路径")
    parser.add_argument("--demo", action="store_true", help="运行内置演示")
    args = parser.parse_args()

    if args.demo:
        run_demo()
        return

    # 读取输入
    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            content = f.read()
        title = args.title or Path(args.input).stem
    else:
        console = _console()
        if console:
            console.print("[yellow]请输入待审文档内容（Ctrl+D / Ctrl+Z 结束）:[/yellow]")
        content = sys.stdin.read()
        title = args.title or "标准输入文档"

    if not content.strip():
        print("错误：文档内容为空", file=sys.stderr)
        sys.exit(1)

    # 执行审计
    pipeline = ReguFlowPipeline()
    result = pipeline.run(content=content, title=title)

    # 输出报告
    if args.output:
        _export_report(result, args.output)
        print(f"报告已输出到: {args.output}")
    else:
        if RICH_AVAILABLE:
            _print_detailed_report(result, _console())
        else:
            print(result.report.executive_summary)


def _export_report(result: AuditPipelineResult, path: str):
    """导出报告到文件"""
    import json
    from utils import safe_json_serialize

    output = {
        "doc_id": result.doc_id,
        "document": {
            "title": result.document.title,
            "total_chars": result.document.total_chars,
            "clause_count": len(result.document.clauses),
        },
        "risk_summary": {
            "total_risks": len(result.report.risk_items),
            "severity_distribution": result.report.severity_distribution,
            "executive_summary": result.report.executive_summary,
        },
        "assessment": {
            "verdict": result.assessment.verdict,
            "overall_score": result.assessment.overall_score,
            "audit_notes": result.assessment.audit_notes,
            "residual_risks": len(result.assessment.residual_risks),
        },
        "performance": {
            "total_duration_ms": result.total_duration_ms,
            "total_tokens": result.total_tokens,
        },
    }

    with open(path, "w", encoding="utf-8") as f:
        f.write(safe_json_serialize(output, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        cli_audit()
    else:
        # 无参数时运行演示
        run_demo()
