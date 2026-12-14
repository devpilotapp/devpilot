import httpx
import pytest
from devpilot.services.github_client import GitHubClient, GitHubResponseError


@pytest.mark.anyio
async def test_read_only_github_repository_fields_are_whitelisted():
    seen = {}

    async def handler(request):
        seen["auth"] = request.headers.get("Authorization")
        return httpx.Response(
            200,
            json={
                "full_name": "owner/repo",
                "html_url": "https://github.com/owner/repo",
                "token": "never-return",
                "private": False,
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        api = GitHubClient(token="test-secret", client=client)
        result = await api.repository("owner", "repo")
    assert result["full_name"] == "owner/repo"
    assert "token" not in result
    assert seen["auth"] == "Bearer test-secret"


@pytest.mark.anyio
async def test_invalid_repository_name_is_rejected():
    api = GitHubClient(token="")
    with pytest.raises(ValueError):
        await api.repository("owner", "../repo")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "body"),
    [
        ("repository", []),
        ("issues", {"message": "upstream error"}),
        ("issues", ["not-an-issue"]),
        ("pull_requests", {"message": "upstream error"}),
        ("pull_requests", ["not-a-pull-request"]),
    ],
)
async def test_successful_github_response_with_invalid_shape_is_rejected(method, body):
    async def handler(_request):
        return httpx.Response(200, json=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        api = GitHubClient(token="", client=client)
        with pytest.raises(GitHubResponseError):
            await getattr(api, method)("owner", "repo")


@pytest.mark.anyio
async def test_successful_github_response_with_invalid_json_is_rejected():
    async def handler(_request):
        return httpx.Response(200, text="not JSON")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        api = GitHubClient(token="", client=client)
        with pytest.raises(GitHubResponseError):
            await api.repository("owner", "repo")
