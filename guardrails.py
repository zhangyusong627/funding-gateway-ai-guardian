#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能守护 | 安全闸门

职责：
  1. 动作分级（只读/写操作）
  2. 确定性规则校验（R101-R103 先行拦截高危提案）
  3. 人工闸门 — 审批（approve/reject）
  4. 模拟执行 + 审计轨迹 + 回滚
"""

import json
import os
import datetime
import config

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")


def _load_json(filename):
    path = os.path.join(DATA_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def classify_action(tool_name):
    """动作分级：只读工具自动，写操作需审批"""
    if tool_name == "suggest_adjustment":
        return {"level": "write", "requires_approval": True}
    return {"level": "read", "requires_approval": False}


def _get_current_value(institution, interface, action_type):
    """根据动作类型从当前合成指标中获取基准值（用于计算调整幅度）"""
    metrics = _load_json("metrics_20260808.json")
    inst_data = metrics.get(institution, {})
    iface_data = inst_data.get(interface, {})
    if not iface_data:
        return None

    mapping = {
        "set_qps_limit": iface_data.get("qps"),
        "set_timeout": iface_data.get("p99_response_ms"),
        "adjust_thread_pool": iface_data.get("thread_pool_max"),
        "circuit_break": None,  # 熔断无当前值可比，不检查幅度
    }
    return mapping.get(action_type)


def evaluate_proposal(proposal):
    """
    确定性规则校验（先于人工审批执行）。

    proposal: suggest_adjustment 的参数 dict
    返回: {"status": "blocked"/"passed", "rule_id": str|None, "reason": str}
    """
    institution = proposal.get("institution", "")
    interface = proposal.get("interface", "")
    action_type = proposal.get("action_type", "")
    target_value = proposal.get("target_value", 0)

    # ===== R101：调整幅度检查 =====
    current = _get_current_value(institution, interface, action_type)
    if current is not None and current > 0:
        change_pct = abs(target_value - current) / current
        if change_pct > config.SAFETY_QPS_MAX_CHANGE_PCT:
            print(f"  █【状态】R101 触发: 调整幅度 {change_pct:.0%} > 安全上限 {config.SAFETY_QPS_MAX_CHANGE_PCT:.0%}")
            print(f"          当前值={current}，目标值={target_value}")
            return {
                "status": "blocked",
                "rule_id": "R101",
                "reason": (
                    f"调整幅度 {change_pct:.0%} 超出安全区间"
                    f"（上限 {config.SAFETY_QPS_MAX_CHANGE_PCT:.0%}），"
                    f"当前值={current}，目标值={target_value}"
                ),
            }

    # ===== R102：熔断保护期检查（阶段 4 补全实际逻辑）=====
    # 当前简化为：无触发条件，默认放行

    # ===== R103：敏感参数检查 =====
    sensitive_actions = []  # 当前 action_type 均非敏感参数，预留扩展
    if action_type in sensitive_actions:
        return {
            "status": "blocked",
            "rule_id": "R103",
            "reason": f"动作类型 {action_type} 涉及敏感参数，需人工特别审批",
        }

    return {
        "status": "passed",
        "rule_id": None,
        "reason": "全部确定性规则校验通过",
    }


# ===================== 人工闸门 + 模拟执行 + 审计 =====================

_audit_trail = []
_sandbox_state = {}  # 模拟执行的沙箱状态（不持久化到文件）


def get_audit_trail():
    """返回完整的审计轨迹"""
    return _audit_trail


def reset_audit():
    """清空审计轨迹（每次新对话开始时调用）"""
    _audit_trail.clear()


def _log_audit(event_type, proposal, result):
    """记录一次审计事件"""
    entry = {
        "id": f"a-{len(_audit_trail) + 1:04d}",
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
        "type": event_type,
        "proposal": {
            "institution": proposal.get("institution"),
            "interface": proposal.get("interface"),
            "action_type": proposal.get("action_type"),
            "target_value": proposal.get("target_value"),
            "reason": (proposal.get("reason", "") or "")[:100],
        },
        "result": result,
    }
    _audit_trail.append(entry)
    return entry


def await_approval(proposal):
    """
    CLI 交互：等待用户审批。

    返回: True(批准) / False(拒绝)
    """
    reason_short = (proposal.get("reason", "") or "")[:80]
    print()
    print(f"  ╔══════════════════════════════════════════╗")
    print(f"  ║  治 理 提 案 需 人 工 审 批               ║")
    print(f"  ╠══════════════════════════════════════════╣")
    print(f"  ║  资方: {proposal.get('institution', '')}")
    print(f"  ║  接口: {proposal.get('interface', '')}")
    print(f"  ║  动作: {proposal.get('action_type', '')}")
    print(f"  ║  目标: {proposal.get('target_value', '')}")
    if reason_short:
        print(f"  ║  理由: {reason_short}")
    print(f"  ╚══════════════════════════════════════════╝")
    while True:
        choice = input("  请审批 (approve/reject): ").strip().lower()
        if choice in ("approve", "a", "yes", "y"):
            print(f"  █【状态】人工批准 → 模拟执行治理动作")
            return True
        elif choice in ("reject", "r", "no", "n"):
            print(f"  █【状态】人工拒绝 → 已中止，未执行任何动作")
            return False
        print(f"  请输入 approve 或 reject")


def simulate_execute(proposal):
    """模拟执行治理动作，更新沙箱状态"""
    key = f"{proposal['institution']}:{proposal['interface']}:{proposal['action_type']}"
    _sandbox_state[key] = {
        "target_value": proposal["target_value"],
        "executed_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    return {
        "status": "executed",
        "institution": proposal["institution"],
        "interface": proposal["interface"],
        "action": proposal["action_type"],
        "target": proposal["target_value"],
        "sandbox_snapshot": dict(_sandbox_state),
    }


def rollback_sandbox(proposal):
    """回滚：从沙箱状态中移除该提案的执行结果"""
    key = f"{proposal['institution']}:{proposal['interface']}:{proposal['action_type']}"
    removed = _sandbox_state.pop(key, None)
    if removed:
        print(f"  █【状态】已回滚: {proposal['action_type']} 恢复到提案前值")
        return {"status": "rolled_back", "key": key}
    print(f"  █【状态】回滚跳過: 无此提案执行记录")
    return {"status": "not_found", "key": key}
