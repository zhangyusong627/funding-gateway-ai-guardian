#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能守护 | 工具定义（4 只读 + 1 写操作）与合成数据执行
所有输入/输出用 █ 标记写在工具执行日志中
"""

import json
import os
import config

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")


def _load_json(filename):
    path = os.path.join(DATA_DIR, filename)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"数据文件不存在: {path}，请确认合成数据已就位")
    except json.JSONDecodeError as e:
        raise ValueError(f"数据文件解析失败: {path}，{e}")


# ===================== 工具 Schema（OpenAI 格式） =====================

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "query_metrics",
            "description": (
                "查询指定资方+接口维度的运行指标（QPS/响应时间/超时率/异常率/线程池水位）。"
                "用于异常诊断与治理建议的数据依据。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "institution": {
                        "type": "string",
                        "enum": list(config.INSTITUTIONS.keys()),
                        "description": "资方 code，如 HY(恒誉)/YT(云腾)/HF(衡丰)",
                    },
                    "interface": {
                        "type": "string",
                        "description": "接口名，如 credit_apply；缺省则查该资方全部接口",
                    },
                    "time_range": {
                        "type": "string",
                        "enum": ["1h", "24h", "7d"],
                        "description": "时间范围，默认为 24h",
                    },
                },
                "required": ["institution"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_history",
            "description": (
                "查询指定资方的历史异常事件（超时/限流/线程耗尽/异常率超标等）。"
                "用于辅助诊断当前异常的根因。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "institution": {
                        "type": "string",
                        "enum": list(config.INSTITUTIONS.keys()),
                        "description": "资方 code",
                    },
                    "interface": {
                        "type": "string",
                        "description": "可选，按接口过滤",
                    },
                    "time_range": {
                        "type": "string",
                        "enum": ["24h", "7d", "30d"],
                        "description": "时间范围，默认为 7d",
                    },
                },
                "required": ["institution"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_governance_rules",
            "description": (
                "查询适用的治理规则（触发条件/守护动作/参数）。"
                "生成治理建议时必须先查此规则库，确保建议符合治理规范。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "institution": {
                        "type": "string",
                        "description": "可选，按资方 code 过滤；缺省返回全部适用规则",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_report",
            "description": (
                "生成治理分析报告（只读输出，不修改系统状态，自动执行）。"
                "汇总当前指标、历史事件、治理规则，产出结构化分析。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "institution": {
                        "type": "string",
                        "enum": list(config.INSTITUTIONS.keys()),
                        "description": "资方 code",
                    },
                    "report_type": {
                        "type": "string",
                        "enum": ["summary", "detail"],
                        "description": "报告类型：summary(摘要)/detail(详细)",
                    },
                },
                "required": ["institution", "report_type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "suggest_adjustment",
            "description": (
                "提交治理建议（写操作，需人工审批）。"
                "调整接口 QPS 上限/超时阈值/线程池参数/触发熔断降级。"
                "此工具为提案性质，实际执行需通过 guardrails 安全闸门审批。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "institution": {
                        "type": "string",
                        "enum": list(config.INSTITUTIONS.keys()),
                        "description": "资方 code",
                    },
                    "interface": {
                        "type": "string",
                        "description": "目标接口名",
                    },
                    "action_type": {
                        "type": "string",
                        "enum": ["set_qps_limit", "set_timeout", "adjust_thread_pool", "circuit_break"],
                        "description": "动作类型",
                    },
                    "target_value": {
                        "type": "number",
                        "description": "目标值（QPS 数量/超时 ms/线程池大小/熔断标记 0/1）",
                    },
                    "reason": {
                        "type": "string",
                        "description": "建议理由与数据依据",
                    },
                },
                "required": ["institution", "interface", "action_type", "target_value", "reason"],
            },
        },
    },
]


# ===================== 工具执行 =====================

def _query_metrics(institution, interface=None, time_range="24h"):
    data = _load_json("metrics_20260808.json")
    inst_data = data.get(institution)
    if not inst_data:
        return {"error": f"资方 {institution} 无数据"}

    if interface:
        iface_data = inst_data.get(interface)
        if not iface_data:
            return {"error": f"资方 {institution} 接口 {interface} 无数据"}
        result = {interface: iface_data}
    else:
        result = inst_data

    print(f"  █【输出】query_metrics 返回: 资方={institution} 接口数={len(result)} 时间范围={time_range}")
    return {"institution": institution, "time_range": time_range, "metrics": result}


def _query_history(institution, interface=None, time_range="7d"):
    data = _load_json("events_20260808.json")
    events = data.get("events", [])
    filtered = [e for e in events if e["institution"] == institution]
    if interface:
        filtered = [e for e in filtered if e["interface"] == interface]
    print(f"  █【输出】query_history 返回: 资方={institution} 事件数={len(filtered)}")
    return {"institution": institution, "time_range": time_range, "events": filtered, "total": len(filtered)}


def _query_governance_rules(institution=None):
    data = _load_json("rules.json")
    trigger = data.get("trigger", [])
    check = data.get("check", [])
    print(f"  █【输出】query_governance_rules 返回: 触发类={len(trigger)}条 校验类={len(check)}条")
    return {"trigger_rules": trigger, "check_rules": check}


def _generate_report(institution, report_type):
    # 聚合指标 + 事件 + 规则，生成摘要
    metrics = _query_metrics(institution)["metrics"]
    events = _query_history(institution)["events"]
    rules = _query_governance_rules()

    total_ifaces = len(metrics)
    high_timeout_ifaces = [
        k for k, v in metrics.items() if v["timeout_rate"] > 0.03
    ]
    high_thread_ifaces = [
        k for k, v in metrics.items() if v["thread_pool_active"] > 20
    ]
    recent_events = len(events)

    summary = (
        f"【{institution} 治理分析报告（{report_type}）】"
        f"\n- 监控接口: {total_ifaces} 个"
        f"\n- 超时率 > 3% 接口: {len(high_timeout_ifaces)} 个 ({', '.join(high_timeout_ifaces) if high_timeout_ifaces else '无'})"
        f"\n- 线程池高水位接口: {len(high_thread_ifaces)} 个 ({', '.join(high_thread_ifaces) if high_thread_ifaces else '无'})"
        f"\n- 近 7 天异常事件: {recent_events} 条"
        f"\n- 适用治理规则: 触发类 {len(rules['trigger_rules'])} 条, 校验类 {len(rules['check_rules'])} 条"
    )
    print(f"  █【输出】generate_report({report_type}) 已生成")
    return {"report_type": report_type, "content": summary}


def execute_tool(tool_name, arguments):
    """
    按工具名分发执行，返回执行结果。
    注意：suggest_adjustment 在 harness 中会被 guardrails 拦截，此处不直接执行。
    """
    fn_map = {
        "query_metrics": _query_metrics,
        "query_history": _query_history,
        "query_governance_rules": _query_governance_rules,
        "generate_report": _generate_report,
    }
    fn = fn_map.get(tool_name)
    if fn:
        result = fn(**arguments)
        return result

    # suggest_adjustment：只返回提案元信息，不在此执行
    if tool_name == "suggest_adjustment":
        print(f"  █【状态】suggest_adjustment 提案，等待 guardrails 安全闸门审批")
        return {
            "status": "proposed",
            "proposal": arguments,
            "message": "治理提案已生成，等待安全闸门审批",
        }

    return {"error": f"未知工具: {tool_name}"}
