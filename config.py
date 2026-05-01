"""ReguFlow 系统配置"""

from pathlib import Path
from typing import Optional


# ---------- 路径 ----------
PROJECT_ROOT = Path(__file__).parent.resolve()
DATA_DIR = PROJECT_ROOT / "data"
EXAMPLES_DIR = PROJECT_ROOT / "examples"

# ---------- 智能体模型配置 ----------
LLM_CONFIG = {
    "provider": "openai",
    "model": "gpt-4o",
    "temperature": 0.1,
    "max_tokens": 4096,
    "api_key": None,  # 从环境变量 OPENAI_API_KEY 读取
}

# ---------- 法规检索 ----------
REGULATION_TOP_K = 5           # 每次检索召回的最多法规数
SIMILARITY_THRESHOLD = 0.25    # 语义相似度最低阈值

# ---------- 推理 ----------
MAX_REASONING_DEPTH = 3        # 多跳推理最大深度
CONFIDENCE_THRESHOLD = 0.6     # 风险标记置信度阈值

# ---------- 报告 ----------
REPORT_MAX_RISK_ITEMS = 50     # 单份报告最多列出的风险项

# ---------- Token 预算 ----------
DAILY_TOKEN_BUDGET = 8_000_000
MAX_INPUT_TOKENS = 128_000

# ---------- 中文分词 ----------
JIEBA_DICT_PATH: Optional[str] = None  # 使用默认词典
