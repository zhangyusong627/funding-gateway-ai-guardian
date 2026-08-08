#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能守护 | CLI 入口

运行：python3 main.py
确保 .env 中已配置 DEEPSEEK_API_KEY
"""

import sys
import harness
import guardrails


def main():
    print("=" * 60)
    print("智能守护（funding-gateway-ai-guardian）")
    print("智能守护 | 资金网关 Agent — 阶段 4 工程化")
    print("=" * 60)
    print()
    print("示例问题：")
    print("  场景 S1: 恒誉今天授信接口异常率多少？")
    print("  场景 S2: 最近恒誉响应变慢，帮我分析原因")
    print("  输入 quit 退出")
    print()

    while True:
        try:
            user_input = input("请输入问题: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出")
            break

        if not user_input:
            continue
        # 清理非法字符后再检查 quit（防止含乱码的输入跳过退出检测）
        user_input = user_input.encode("utf-8", errors="replace").decode("utf-8")
        if user_input.lower() in ("quit", "exit", "q"):
            print("已退出")
            break

        print()
        answer, audit = harness.run_agent(user_input)
        print()
        print("=" * 60)
        if audit:
            m = audit.get("metrics", {})
            print(f"█【可观测报告】")
            print(f"  步数: {m.get('steps', 0)} | token: {m.get('prompt_tokens', 0)}p + {m.get('completion_tokens', 0)}c"
                  f" | 工具调用: {m.get('tool_calls', 0)} | 错误: {m.get('errors', 0)}"
                  f" | 耗时: {m.get('total_ms', 0)}ms | 成本: ${m.get('cost_usd', 0):.4f}")
            spans = audit.get("spans", [])
            if spans:
                trace = " → ".join(f"{s['name']}({s['elapsed_ms']}ms)" for s in spans)
                print(f"  Trace: {trace}")
        # 治理审计轨迹
        trail = guardrails.get_audit_trail()
        if trail:
            print("█【治理审计】：")
            for entry in trail:
                emoji = {"rule-block": "🚫", "human-approve": "✅", "human-reject": "❌"}.get(entry["type"], "📌")
                p = entry.get("proposal", {})
                print(f"  {emoji} [{entry['type']}] {p.get('institution','')}/{p.get('interface','')} "
                      f"{p.get('action_type','')}={p.get('target_value','')}")
        print("=" * 60)
        print()


if __name__ == "__main__":
    main()
