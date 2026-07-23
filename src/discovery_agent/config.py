from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["groq", "openai", "gemini", "demo"]
AgentProfile = Literal["demo", "development", "production", "secure_enterprise"]
AgentBackend = Literal["default", "filesystem", "durable", "sandbox", "local_shell", "composite"]
CheckpointBackend = Literal["langgraph_memory", "langgraph_sqlite"]
ContextBackend = Literal["filesystem"]
DurableStoreBackend = Literal["sqlite"]
SandboxBackend = Literal["local"]
ShellAccess = Literal["disabled", "sandbox_only"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Engineering Discovery Agent"
    agent_profile: AgentProfile = "development"
    llm_provider: Provider = "groq"
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    google_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    database_path: Path = Path(".data/agent.db")
    agent_backend: AgentBackend = "composite"
    checkpoint_backend: CheckpointBackend = "langgraph_sqlite"
    context_backend: ContextBackend = "filesystem"
    context_path: Path = Path(".data/context")
    long_term_memory_path: Path = Path("memory/approved")
    memory_review_required: bool = True
    durable_store: DurableStoreBackend = "sqlite"
    sandbox_backend: SandboxBackend = "local"
    shell_access: ShellAccess = "sandbox_only"
    fixture_dir: Path = Path("fixtures")
    sandbox_root: Path = Path(".")
    api_base_url: str = "http://localhost:8000"
    allow_external_connectors: bool = False

    jira_base_url: str = ""
    jira_email: str = ""
    jira_api_token: SecretStr | None = None
    jira_allowed_projects: str = ""

    confluence_base_url: str = ""
    confluence_email: str = ""
    confluence_api_token: SecretStr | None = None
    confluence_allowed_spaces: str = ""

    github_base_url: str = "https://api.github.com"
    github_token: SecretStr | None = None
    github_allowed_repositories: str = ""

    db_analysis_url: SecretStr | None = None
    db_allowed_schemas: str = ""
    db_query_timeout_seconds: int = Field(default=10, ge=1, le=300)
    db_max_rows: int = Field(default=100, ge=1, le=10_000)

    @staticmethod
    def _csv(value: str) -> tuple[str, ...]:
        return tuple(item.strip() for item in value.split(",") if item.strip())

    @property
    def jira_projects(self) -> tuple[str, ...]:
        return self._csv(self.jira_allowed_projects)

    @property
    def confluence_spaces(self) -> tuple[str, ...]:
        return self._csv(self.confluence_allowed_spaces)

    @property
    def github_repositories(self) -> tuple[str, ...]:
        return self._csv(self.github_allowed_repositories)

    @property
    def database_schemas(self) -> tuple[str, ...]:
        return self._csv(self.db_allowed_schemas)

    def provider_available(self, provider: Provider) -> bool:
        return provider == "demo" or bool(
            {
                "groq": self.groq_api_key,
                "openai": self.openai_api_key,
                "gemini": self.google_api_key,
            }.get(provider)
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
