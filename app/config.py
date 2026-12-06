"""Central, validated application configuration.

All settings are read from environment variables (or a local ``.env`` file),
validated by Pydantic, and exposed through a cached ``get_settings()``.
Nothing else in the project should read ``os.environ`` directly.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- application ---
    app_name: str = "Autonomous Agentic AI Coding Assistant"
    environment: Literal["development", "testing", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # --- LLM (used from Phase 2 onward) ---
    llm_provider: Literal["ollama"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    # 8 GB RAM laptop? Switch to a smaller model, e.g. llama3.2:3b
    ollama_model: str = "llama3.1:8b"
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    llm_timeout_seconds: int = Field(default=120, ge=5, le=600)

    # --- agent loop limits (used from Phase 4 onward) ---
    max_attempts: int = Field(default=3, ge=1, le=10)
    graph_recursion_limit: int = Field(default=40, ge=5, le=200)
    execution_timeout_seconds: int = Field(default=30, ge=1, le=300)

    # --- uploads ---
    max_upload_mb: int = Field(default=10, ge=1, le=100)

    # --- storage ---
    data_dir: Path = BASE_DIR / "data"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def output_dir(self) -> Path:
        return self.data_dir / "outputs"

    @property
    def checkpoint_db_path(self) -> Path:
        return self.data_dir / "checkpoints.sqlite"

    def ensure_directories(self) -> None:
        """Create runtime directories if they do not exist yet."""
        for path in (self.data_dir, self.upload_dir, self.output_dir):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
