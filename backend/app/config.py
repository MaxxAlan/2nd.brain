import os
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Base paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    DATA_DIR: Path = BASE_DIR / "data"
    
    # SQLite Configuration
    SQLITE_PATH: Path = DATA_DIR / "db.sqlite"
    
    # Vector Database Configuration
    LANCE_DB_PATH: Path = DATA_DIR / "lancedb"
    
    # Ollama Configuration
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"
    OLLAMA_LLM_MODEL: str = "llama3.2:3b"
    
    # API key (optional for cloud LLMs like Gemini)
    GEMINI_API_KEY: str = ""
    
    class Config:
        env_file = ".env"
        extra = "ignore"

# Ensure data directory exists
os.makedirs(Settings().DATA_DIR, exist_ok=True)

settings = Settings()
