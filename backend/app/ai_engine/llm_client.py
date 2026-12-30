from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


@dataclass
class LlmResult:
    content: str
    usage: dict[str, int] = field(default_factory=dict)
    model: str = ""


@dataclass
class LlmStreamEvent:
    event_type: str  # "delta" | "usage"
    content: str = ""
    usage: dict[str, int] = field(default_factory=dict)


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse JSON object from LLM text, gracefully handling optional markdown code fences."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("大模型返回内容为空")

    # Direct parse first
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fenced code block
    m = _JSON_FENCE_RE.search(text)
    if m:
        try:
            parsed = json.loads(m.group(1).strip())
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    # Fallback: outermost braces
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("无法从大模型返回内容中解析有效的 JSON 对象")


class LlmClient:
    """Async httpx client for DeepSeek OpenAI-compatible Chat Completions (non-stream, JSON, SSE)."""

    def _build_endpoint(self) -> str:
        base = (settings.LLM_BASE_URL or "https://api.deepseek.com").rstrip("/")
        if base.endswith("/v1"):
            return f"{base}/chat/completions"
        return f"{base}/v1/chat/completions"

    def _build_headers(self) -> dict[str, str]:
        api_key = (settings.LLM_API_KEY or "").strip()
        if not api_key:
            raise AppException(
                ErrorCode.AI_SERVICE_UNAVAILABLE,
                "云端大模型服务尚未配置 API 密钥，请联系管理员配置后重试",
            )
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def _normalize_usage(self, raw_usage: dict[str, Any] | None) -> dict[str, int]:
        if not raw_usage or not isinstance(raw_usage, dict):
            return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        prompt_t = int(raw_usage.get("prompt_tokens") or 0)
        comp_t = int(raw_usage.get("completion_tokens") or 0)
        total_t = int(raw_usage.get("total_tokens") or (prompt_t + comp_t))
        return {
            "prompt_tokens": prompt_t,
            "completion_tokens": comp_t,
            "total_tokens": total_t,
        }

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        response_format: dict[str, str] | None = None,
    ) -> LlmResult:
        url = self._build_endpoint()
        headers = self._build_headers()
        model = settings.LLM_MODEL or "deepseek-chat"
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if response_format:
            payload["response_format"] = response_format

        max_retries = max(0, int(settings.LLM_MAX_RETRIES))
        timeout = httpx.Timeout(settings.LLM_TIMEOUT_SECONDS, connect=15.0)
        last_err: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                        await asyncio.sleep(0.5 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    body = resp.json()
                    choices = body.get("choices") or []
                    if not choices:
                        raise ValueError("大模型响应缺少 choices 字段")
                    content = (choices[0].get("message") or {}).get("content") or ""
                    usage = self._normalize_usage(body.get("usage"))
                    return LlmResult(
                        content=content,
                        usage=usage,
                        model=str(body.get("model") or model),
                    )
            except AppException:
                raise
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError, ValueError) as exc:
                last_err = exc
                if attempt < max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                break
            except Exception as exc:
                last_err = exc
                break

        raise AppException(
            ErrorCode.AI_SERVICE_UNAVAILABLE,
            f"云端大模型调用失败或超时，请稍后重试或切换为人工处理（{type(last_err).__name__ if last_err else 'Unavailable'}）",
        )

    async def generate_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 2500,
    ) -> tuple[dict[str, Any], dict[str, int], str]:
        res = await self.chat_completion(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        try:
            obj = extract_json_object(res.content)
        except Exception as exc:
            raise AppException(
                ErrorCode.AI_SERVICE_UNAVAILABLE,
                f"大模型结构化输出格式异常，请稍后重试（{exc}）",
            ) from exc
        return obj, res.usage, res.model

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.4,
        max_tokens: int = 2500,
    ) -> AsyncIterator[LlmStreamEvent]:
        url = self._build_endpoint()
        headers = self._build_headers()
        model = settings.LLM_MODEL or "deepseek-chat"
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }

        max_retries = max(0, int(settings.LLM_MAX_RETRIES))
        timeout = httpx.Timeout(settings.LLM_TIMEOUT_SECONDS, connect=15.0)
        last_err: Exception | None = None

        for attempt in range(max_retries + 1):
            yielded_any = False
            final_usage: dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    async with client.stream("POST", url, headers=headers, json=payload) as resp:
                        if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                            await asyncio.sleep(0.5 * (attempt + 1))
                            continue
                        resp.raise_for_status()
                        async for raw_line in resp.aiter_lines():
                            line = raw_line.strip()
                            if not line or not line.startswith("data:"):
                                continue
                            data_str = line[5:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                            except json.JSONDecodeError:
                                continue
                            if chunk.get("usage"):
                                final_usage = self._normalize_usage(chunk["usage"])
                            choices = chunk.get("choices") or []
                            if choices:
                                delta = choices[0].get("delta") or {}
                                text = delta.get("content")
                                if text:
                                    yielded_any = True
                                    yield LlmStreamEvent(event_type="delta", content=text)
                yield LlmStreamEvent(event_type="usage", usage=final_usage)
                return
            except AppException:
                raise
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_err = exc
                if not yielded_any and attempt < max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                break
            except Exception as exc:
                last_err = exc
                break

        raise AppException(
            ErrorCode.AI_SERVICE_UNAVAILABLE,
            f"云端大模型流式响应中断或超时，请稍后重试（{type(last_err).__name__ if last_err else 'Unavailable'}）",
        )


llm_client = LlmClient()
