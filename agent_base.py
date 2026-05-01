"""ReguFlow 基础 Agent 类"""

from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class AgentContext:
    """Agent 执行上下文"""
    session_id: str = ""
    parent_doc_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    token_budget_remaining: int = 1_000_000


class BaseAgent(ABC):
    """所有 Agent 的抽象基类"""

    def __init__(self, name: str, version: str = "1.0.0"):
        self.name = name
        self.version = version
        self._context: Optional[AgentContext] = None

    @abstractmethod
    def process(self, inputs: Any, context: Optional[AgentContext] = None) -> Any:
        """处理输入并返回结果（子类实现）"""
        ...

    def execute(self, inputs: Any, context: Optional[AgentContext] = None) -> tuple[Any, dict]:
        """
        执行模板方法：计时 + 记录。
        返回 (result, meta)
        """
        start = time.perf_counter()
        self._context = context or AgentContext()

        result = self.process(inputs, context)

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        meta = {
            "agent": self.name,
            "version": self.version,
            "duration_ms": elapsed_ms,
            "timestamp": datetime.now().isoformat(),
        }
        return result, meta

    def _new_id(self, prefix: str = "") -> str:
        return f"{prefix}_{uuid.uuid4().hex[:12]}"

    def _now(self) -> str:
        return datetime.now().isoformat()
