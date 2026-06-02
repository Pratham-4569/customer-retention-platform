"""Application configuration."""
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./data/retention.db"
    use_sqlite: bool = True
    retention_budget: float = 1_000_000.0
    currency_symbol: str = "₹"
    random_seed: int = 42
    model_dir: str = "models/artifacts"
    data_dir: str = "data"
    raw_data_dir: str = "data/raw"
    processed_data_dir: str = "data/processed"

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
