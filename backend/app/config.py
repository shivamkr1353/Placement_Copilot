from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="COPILOT_", env_file=".env", hide_input_in_errors=True
    )

    environment: Literal["development", "test", "production"] = "development"
    docs_enabled: bool = True
    request_timeout_seconds: float = Field(default=10, gt=0, le=120)
