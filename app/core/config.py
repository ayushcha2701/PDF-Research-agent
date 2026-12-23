from pydantic_settings import BaseSettings, SettingsConfigDict
import os
class Settings(BaseSettings):

    app_name:str 
    environment: str
    llm_provider: str
    llm_model: str
    llm_base_url: str
    llm_temperature: float = 0.1
    llm_timeout: int
    embedding_base_url: str
    max_agent_steps: int
    api_key: str
    embedding_model: str
    documents_dir: str = "app/documents"
    data_dir: str = "app/data"
    rerank_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"
    # how many hybrid results the reranker re-scores; 0 turns reranking off
    rerank_candidates: int = 20
    model_config = SettingsConfigDict(
        env_file = ".env",
        env_file_encoding="utf-8"
    )
    langfuse_public_key: str
    langfuse_secret_key: str
    langfuse_base_url: str
    jwt_secret: str


settings = Settings()
os.environ["LANGFUSE_PUBLIC_KEY"] = settings.langfuse_public_key
os.environ["LANGFUSE_SECRET_KEY"] = settings.langfuse_secret_key
os.environ["LANGFUSE_BASE_URL"] = settings.langfuse_base_url


