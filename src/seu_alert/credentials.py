"""凭据占位符归一：模板值绝不能作为真实密钥发出。"""

from __future__ import annotations

import re

_PLACEHOLDERS = {
    "", "change-me", "changeme", "your-api-key", "your_api_key",
    "sk_在这里填平台密钥", "在这里填平台密钥", "请填写", "请替换",
}


def clean_api_key(value: str | None) -> str:
    """去除首尾空白；空值与已知模板占位符返回空串。"""
    key = (value or "").strip()
    if key.lower() in _PLACEHOLDERS or re.fullmatch(r"(?:sk[_-])?[.…xX*]{3,}", key):
        return ""
    return key


def is_placeholder_api_key(value: str | None) -> bool:
    key = (value or "").strip()
    return bool(re.fullmatch(r"(?:sk[_-])?[.…xX*]{3,}", key)) or key.lower() in _PLACEHOLDERS
