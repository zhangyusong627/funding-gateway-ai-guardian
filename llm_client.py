#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能守护 | LLM 调用客户端（OpenAI 兼容协议，DeepSeek）
"""

from openai import (OpenAI, APIError, APITimeoutError, RateLimitError,
                     APIConnectionError, InternalServerError)
import time
import config

RETRYABLE = (APITimeoutError, RateLimitError, APIConnectionError, InternalServerError)
MAX_RETRIES = 3
RETRY_BASE_DELAY = 2

_client = None


def _get_client():
    global _client
    if _client is None:
        if not config.DEEPSEEK_API_KEY:
            raise RuntimeError("未配置 DEEPSEEK_API_KEY，请检查 .env 文件")
        _client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    return _client


def _sanitize(value):
    """递归清理非法 Unicode 代理字符，防止 openai SDK 序列化崩溃"""
    if isinstance(value, str):
        return value.encode("utf-8", errors="replace").decode("utf-8")
    if isinstance(value, dict):
        return {k: _sanitize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize(v) for v in value]
    return value


def chat(messages, tools=None, model=None):
    """
    调用 LLM，返回统一结构：
      {
        "content": str | None,
        "tool_calls": list | None,
        "usage": {"prompt": int, "completion": int} | None,
        "finish_reason": str,
      }
    """
    # 清理输入中的非法字符（如 surrogate）
    messages = _sanitize(messages)
    tools = _sanitize(tools) if tools else None

    kwargs = dict(
        model=model or config.STRONG_MODEL,
        messages=messages,
    )
    if tools:
        kwargs["tools"] = tools

    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = _get_client().chat.completions.create(**kwargs)
            msg = resp.choices[0].message
            return {
                "content": msg.content,
                "tool_calls": msg.tool_calls,
                "usage": {
                    "prompt": resp.usage.prompt_tokens,
                    "completion": resp.usage.completion_tokens,
                } if resp.usage else None,
                "finish_reason": resp.choices[0].finish_reason,
                "error": None,
            }
        except RETRYABLE as e:
            last_error = e
            if attempt < MAX_RETRIES:
                delay = RETRY_BASE_DELAY ** attempt
                print(f"  █【状态】LLM 瞬时失败 重试 {attempt}/{MAX_RETRIES}（{delay}s 后退避）: {type(e).__name__}")
                time.sleep(delay)
        except APIError as e:
            return _error_result(f"LLM API 错误（不可重试）: {type(e).__name__} - {e}")
        except Exception as e:
            return _error_result(f"LLM 调用异常: {type(e).__name__} - {e}")
    return _error_result(f"LLM 重试 {MAX_RETRIES} 次后仍失败: {type(last_error).__name__}")


def _error_result(msg):
    return {"content": None, "tool_calls": None, "usage": None, "finish_reason": "error", "error": msg}
