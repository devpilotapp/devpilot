"""Validated public API contracts."""

from pydantic import BaseModel, Field, field_validator


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)

    @field_validator("name")
    @classmethod
    def nonblank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Project name cannot be blank")
        return value.strip()


class RepositoryCreate(BaseModel):
    project_id: int = Field(gt=0)
    path: str = Field(min_length=1, max_length=2000)


class AnalysisCreate(BaseModel):
    repository_id: int = Field(gt=0)


class TestRunCreate(BaseModel):
    repository_id: int = Field(gt=0)
    command: str = Field(default="python -m pytest", max_length=100)


class IssueInvestigationCreate(BaseModel):
    repository_id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=8000)
    use_model: bool = False


class GithubIssue(BaseModel):
    number: int
    title: str
    state: str
    html_url: str
    body: str | None = None


class GithubPullRequest(BaseModel):
    number: int
    title: str
    state: str
    html_url: str
    draft: bool = False
