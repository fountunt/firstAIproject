#!/usr/bin/env python3
"""ReguFlow 示例运行脚本"""

import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import run_demo


if __name__ == "__main__":
    run_demo()
