import pytest
from devpilot.services.model_gateway import ModelNotConfigured, OpenAICompatibleGateway


@pytest.mark.anyio
async def test_gateway_does_not_send_when_unconfigured():
    gateway = OpenAICompatibleGateway(base_url="", api_key="unused-secret", model="")
    with pytest.raises(ModelNotConfigured):
        await gateway.complete("system", "user")


def test_local_provider_url_allowed_but_public_plain_http_rejected():
    assert OpenAICompatibleGateway(base_url="http://localhost:11434/v1", model="local").configured
    gateway = OpenAICompatibleGateway(base_url="http://example.com/v1", model="remote")
    assert gateway.configured
    with pytest.raises(ValueError):
        import asyncio

        asyncio.run(gateway.complete("s", "u"))
