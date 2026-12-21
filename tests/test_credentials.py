"""凭据占位符与格式校验：模板值不得触发真实请求。"""

import asyncio

import httpx
import pytest

from seu_alert.credentials import clean_api_key, is_placeholder_api_key
from seu_alert.pipeline.jev import JevClient
from seu_alert.pipeline.llm import ChatClient, ChatLayerUnavailable


@pytest.mark.parametrize("value", [
    "", "  ", "change-me", "sk_在这里填平台密钥", "在这里填平台密钥", "sk_...",
])
def test_template_keys_are_unconfigured(value):
    assert clean_api_key(value) == ""
    assert is_placeholder_api_key(value)


def test_real_key_is_preserved():
    assert clean_api_key("  sk-real123  ") == "sk-real123"
    assert not is_placeholder_api_key("sk-real123")


def test_chat_placeholder_key_never_posts():
    client = ChatClient("https://example.com/v1/chat/completions",
                        "sk_在这里填平台密钥", "test", layer="big")
    assert not client.enabled
    with pytest.raises(ChatLayerUnavailable, match="配置概览"):
        asyncio.run(client.complete("system", "user"))


def test_chat_non_ascii_key_is_rejected_before_request():
    client = ChatClient("https://example.com/v1/chat/completions",
                        "真实密钥", "test", layer="big")
    assert not client.enabled
    with pytest.raises(ChatLayerUnavailable, match="ASCII"):
        asyncio.run(client.complete("system", "user"))


def test_jev_placeholder_key_is_unconfigured():
    client = JevClient("https://example.com/v1/systemone", "sk_在这里填平台密钥")
    assert not client.enabled


def test_valid_chat_client_still_posts():
    seen = {}

    async def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "[]"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        })

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = ChatClient("https://example.com/v1/chat/completions",
                                "sk-real123", "test", client=http, layer="big")
            result = await client.complete("system", "user")
            assert result.text == "[]"

    asyncio.run(run())
    assert seen["auth"] == "Bearer sk-real123"
