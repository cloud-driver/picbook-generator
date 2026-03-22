from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:14b"

    # ComfyUI
    comfyui_base_url: str = "http://127.0.0.1:8000"
    comfyui_model: str = "v1-5-pruned-emaonly.safetensors"

    # 儲存路徑
    storage_base_path: str | None = None

    # 服務
    backend_host: str = "0.0.0.0"
    backend_port: int = 8001
    cors_origins: str = "http://localhost:3000"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def storage_dir(self) -> Path:
        if self.storage_base_path:
            return Path(self.storage_base_path)
        return Path(__file__).parent.parent / "storage"

    @property
    def books_dir(self) -> Path:
        return self.storage_dir / "books"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]


settings = Settings()
