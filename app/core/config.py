from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "PHANTOM V1.0"
    app_version: str = "1.0.0-prototype"
    db_url: str = "sqlite:///./data/phantom_v1.db"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    default_correlation_window_sec: int = 10
    default_emf_delta_threshold: float = 4.0       # uT above baseline mean
    default_temp_delta_threshold: float = 0.35     # degC deviation from baseline mean
    default_persistence_samples: int = 2
    default_pir_debounce_ms: int = 2000

    class Config:
        env_prefix = "PHANTOM_"
        env_file = ".env"


settings = Settings()
