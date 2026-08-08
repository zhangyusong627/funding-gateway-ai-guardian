#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能守护 | 可观测性收集器

三支柱：
  日志 Logs：事件流
  指标 Metrics：步数/token/错误/耗时
  追踪 Traces：每步 span 耗时链
"""

import time


class AuditCollector:
    def __init__(self):
        self.logs = []
        self.spans = []
        self.metrics = {
            "steps": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "errors": 0,
            "total_ms": 0,
            "tool_calls": 0,
        }

    # ---- 日志 ----
    def log(self, msg):
        entry = f"[{time.strftime('%H:%M:%S')}] {msg}"
        self.logs.append(entry)
        return entry

    # ---- 追踪 ----
    def span_start(self):
        self._span_start = time.time()

    def span_end(self, name):
        elapsed = int((time.time() - self._span_start) * 1000)
        self.spans.append({"name": name, "elapsed_ms": elapsed})
        self.metrics["total_ms"] += elapsed
        return elapsed

    # ---- 指标 ----
    def add_step(self, prompt_tokens=0, completion_tokens=0):
        self.metrics["steps"] += 1
        self.metrics["prompt_tokens"] += prompt_tokens
        self.metrics["completion_tokens"] += completion_tokens

    def add_tool_call(self):
        self.metrics["tool_calls"] += 1

    def add_error(self):
        self.metrics["errors"] += 1

    # ---- 报告 ----
    def report(self):
        pt = self.metrics["prompt_tokens"]
        ct = self.metrics["completion_tokens"]
        # DeepSeek 定价：prompt $0.27/百万, completion $1.10/百万
        cost = round(pt / 1_000_000 * 0.27 + ct / 1_000_000 * 1.10, 6)
        return {
            "metrics": {**self.metrics, "cost_usd": cost},
            "spans": self.spans,
            "logs": self.logs,
        }
