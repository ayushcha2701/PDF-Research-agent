from pydantic_settings import BaseSettings, SettingsConfigDict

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
    model_config = SettingsConfigDict(
        env_file = ".env",
        env_file_encoding="utf-8"
    )


settings = Settings()


