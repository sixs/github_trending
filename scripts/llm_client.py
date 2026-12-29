"""
OpenAI 兼容接口的大模型客户端。

任何实现了 `POST {base_url}/chat/completions` 的服务都能直接接入，例如：
OpenAI 官方、new-api / one-api 等自建网关、DashScope 兼容模式、Ollama、vLLM 等。

全部配置来自环境变量，代码中不写死任何提供商或模型：

    LLM_BASE_URL     必填  接口地址，例如 https://new-api.sixseven.ltd/v1
    LLM_API_KEY      必填  接口密钥
    LLM_MODEL        必填  模型名，由接口方决定
    LLM_TIMEOUT      可选  单次请求超时秒数，默认 60
    LLM_MAX_RETRIES  可选  最大尝试次数（含首次），默认 3
    LLM_TEMPERATURE  可选  采样温度，默认 0.3
    LLM_MAX_TOKENS   可选  设置后随请求发送 max_tokens；默认不发送，以兼容更多网关
"""

import os
import time

import requests


class LLMError(Exception):
    """大模型调用失败。"""


class LLMClient:
    """最简 OpenAI 兼容客户端：非流式、单轮 system+user、对临时性错误指数退避重试。"""

    # 这些状态码视为临时故障，可重试；其余 4xx 直接失败
    RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}

    def __init__(self):
        self.base_url = (os.environ.get("LLM_BASE_URL") or "").strip().rstrip("/")
        self.api_key = (os.environ.get("LLM_API_KEY") or "").strip()
        self.model = (os.environ.get("LLM_MODEL") or "").strip()
        self.timeout = self._float("LLM_TIMEOUT", 60)
        self.max_retries = max(1, int(self._float("LLM_MAX_RETRIES", 3)))
        self.temperature = self._float("LLM_TEMPERATURE", 0.3)
        self.max_tokens = self._int_or_none("LLM_MAX_TOKENS")

    @staticmethod
    def _float(name, default):
        try:
            return float(os.environ.get(name, default))
        except (TypeError, ValueError):
            return float(default)

    @staticmethod
    def _int_or_none(name):
        raw = (os.environ.get(name) or "").strip()
        try:
            return int(raw) if raw else None
        except ValueError:
            return None

    def missing_config(self):
        """返回缺失的必填环境变量名列表；为空表示配置完整。"""
        return [
            name for name, value in (
                ("LLM_BASE_URL", self.base_url),
                ("LLM_API_KEY", self.api_key),
                ("LLM_MODEL", self.model),
            ) if not value
        ]

    def chat(self, system, user):
        """发送一轮对话，返回助手回复文本；失败抛出 LLMError。"""
        missing = self.missing_config()
        if missing:
            raise LLMError(f"LLM 未配置，缺少环境变量: {', '.join(missing)}")

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.temperature,
            "stream": False,
        }
        if self.max_tokens:
            payload["max_tokens"] = self.max_tokens

        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            except (requests.Timeout, requests.ConnectionError) as e:
                last_error = f"网络错误: {e}"
            else:
                if response.status_code == 200:
                    content = self._extract_content(response)
                    if content is not None:
                        return content
                    last_error = "接口返回空内容"
                elif response.status_code in self.RETRYABLE_STATUS:
                    last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                else:
                    # 鉴权失败、模型名不存在等错误重试无意义，立即失败
                    raise LLMError(f"HTTP {response.status_code}: {response.text[:200]}")

            if attempt < self.max_retries:
                wait = min(2 ** attempt, 30)
                print(f"LLM 调用失败（第 {attempt}/{self.max_retries} 次），{wait}s 后重试：{last_error}")
                time.sleep(wait)

        raise LLMError(f"LLM 调用失败，已尝试 {self.max_retries} 次：{last_error}")

    @staticmethod
    def _extract_content(response):
        """从响应中取出回复正文；空内容返回 None，结构异常抛出 LLMError。"""
        try:
            data = response.json()
        except ValueError:
            raise LLMError(f"响应不是合法 JSON：{response.text[:200]}")
        if isinstance(data, dict) and data.get("error"):
            raise LLMError(f"接口返回错误：{data['error']}")
        choices = data.get("choices") if isinstance(data, dict) else None
        if not choices:
            return None
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
        return None
