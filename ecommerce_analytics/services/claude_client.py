import json
import re
from typing import Any

import anthropic

from config import settings


class ClaudeClient:
    def __init__(self):
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key) if settings.anthropic_api_key else None

    def _parse_json_response(self, text: str) -> dict | list:
        """从 Claude 响应中提取 JSON，兼容 markdown 代码块包裹的情况。"""
        text = text.strip()
        match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if match:
            text = match.group(1).strip()
        return json.loads(text)

    def analyze(self, system_prompt: str, user_prompt: str) -> dict | list:
        if self._client is None:
            raise RuntimeError(
                "ANTHROPIC_API_KEY 未配置，请在 .env 文件中设置或通过环境变量传入。"
            )
        message = self._client.messages.create(
            model=settings.claude_model,
            max_tokens=2048,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        raw = message.content[0].text
        return self._parse_json_response(raw)

    def is_available(self) -> bool:
        return self._client is not None
