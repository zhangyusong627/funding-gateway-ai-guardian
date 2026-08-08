#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能守护 | 配置文件
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ========== LLM 配置 ==========
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"

# 阶段 1：先用同一模型；阶段 4 分层切换
STRONG_MODEL = "deepseek-chat"
LIGHT_MODEL = "deepseek-chat"

# ========== Agent 配置 ==========
MAX_STEPS = 10  # 兜底防失控循环

# ========== 合成资方 ==========
INSTITUTIONS = {
    "HY": "恒誉（直连）",
    "YT": "云腾（断直连）",
    "HF": "衡丰（混合）",
}

# 接口清单（每资方 4-6 个，真实场景每资方 ≥ 10 个）
INTERFACES = [
    "credit_apply",
    "loan_apply",
    "withhold_apply",
    "repay_notify",
    "credit_callback",
    "loan_callback",
]

# ========== 确定性规则阈值 ==========
SAFETY_QPS_MAX_CHANGE_PCT = 0.50   # 单次 QPS 调整幅度上限 50%
SAFETY_TIMEOUT_MAX_MS = 10000       # 超时上限 10 秒
SAFETY_THREAD_MAX_RATIO = 1.0       # 线程池不允许超过最大
SAFETY_AMOUNT_LIMIT = 1_000_000     # 调整涉及金额上限（分）
