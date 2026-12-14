import pytest
from devpilot.services.model_gateway import ModelNotConfigured, OpenAICompatibleGateway


@pytest.mark.anyio
async def test_gateway_does_not_send_when_unconfigured():
    gateway = OpenAICompatibleGateway(base_url="", api_key="unused-secret", model="")
    with pytest.raises(ModelNotConfigured):
        await gateway.complete("system", "user")


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:11434/v1",
        "http://127.0.0.1:11434/v1",
        "http://[::1]:11434/v1",
        "https://api.example.com/v1",
    ],
)
def test_secure_and_exact_loopback_provider_urls_are_allowed(url):
    OpenAICompatibleGateway(base_url=url, model="configured")._validate_base_url()


@pytest.mark.parametrize(
    "url",
    ["http://example.com/v1", "http://user:pass@localhost/v1", "http://localhost:99999/v1"],
)
def test_invalid_provider_url_is_not_reported_as_configured(url):
    gateway = OpenAICompatibleGateway(base_url=url, model="configured")

    assert gateway.configured is False


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost.evil.example/v1",
        "http://127.0.0.1.evil.example/v1",
        "http://169.254.169.254/latest/meta-data",
        "http://user:password@localhost:11434/v1",
        "http://localhost:99999/v1",
        "http://localhost/v1?token=secret",
        "ftp://localhost/v1",
    ],
)
def test_non_loopback_http_and_malformed_provider_urls_are_rejected(url):
    with pytest.raises(ValueError):
        OpenAICompatibleGateway(
            base_url=url, api_key="not-sent", model="configured"
        )._validate_base_url()


@pytest.mark.anyio
async def test_public_plain_http_is_rejected_before_network_request():
    gateway = OpenAICompatibleGateway(base_url="http://example.com/v1", model="remote")
    with pytest.raises(ValueError):
        await gateway.complete("s", "u")
