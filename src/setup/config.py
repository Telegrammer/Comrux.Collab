from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import BaseModel, field_validator
from pydantic import RedisDsn, KafkaDsn
from pathlib import Path
from enum import StrEnum

BASE_DIR = Path(__file__).parent.parent.parent


class RunConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8001


class TransportConfig(BaseModel):
    kafka_url: KafkaDsn


class AuthConfig(BaseModel): ...


class JwtAuthConfig(AuthConfig):
    private_key: Path = BASE_DIR / "certificates" / "jwt-private.pem"
    public_key: Path = BASE_DIR / "certificates" / "jwt-public.pem"
    algorithm: str
    access_token_expire_minutes: int

    @field_validator("algorithm")
    def validate_algorithm(cls, value: str) -> str:
        allowed: list[str] = [
            "RS256",
            "RS2048",
        ]

        if value in allowed:
            return value
        else:
            raise ValueError(
                f"""Current algorithm "{value}" is not allowed. Allowed: f{", ".join(allowed)}"""
            )

    @field_validator("access_token_expire_minutes")
    def validate_access_expire(cls, value: int) -> int:
        expire_min_time: int = 1
        expire_max_time: int = 24 * 60
        if expire_min_time <= value <= expire_max_time:
            return value
        else:
            raise ValueError("Expire time must be between 5 minutes and 24 hours")


class DatabaseConfig(BaseModel):
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str
    s3_secret_key: str
    s3_region: str = "us-east-1"
    redis_url: RedisDsn


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env_app",
        case_sensitive=False,
        env_nested_delimiter="__",
        env_prefix="APP_CONFIG__",
    )
    run: RunConfig = RunConfig()
    transport: TransportConfig
    db: DatabaseConfig
    auth: JwtAuthConfig


settings = Settings()
