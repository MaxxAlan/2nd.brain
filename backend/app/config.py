import os
from pathlib import Path
from pydantic_settings import BaseSettings

# Define sandbox root in user's home directory
APP_DATA_DIR = Path.home() / ".2ndbrain"

class Settings(BaseSettings):
    # Base paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    DATA_DIR: Path = APP_DATA_DIR / "data"
    
    # SQLite Configuration
    SQLITE_PATH: Path = DATA_DIR / "db.sqlite"
    
    # Vector Database Configuration
    LANCE_DB_PATH: Path = DATA_DIR / "lancedb"
    
    # Ollama Configuration
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"
    OLLAMA_LLM_MODEL: str = "llama3.2:3b"
    
    # Semantic cross-linking
    SEMANTIC_LINK_THRESHOLD: float = 0.65
    SEMANTIC_LINK_MAX: int = 5

    # Tier 5 Knowledge Base output
    KB_OUTPUT_DIR: Path = BASE_DIR / "data" / "subjectXknowledgeBase"

    # API key (optional for cloud LLMs like Gemini)
    GEMINI_API_KEY: str = ""
    
    class Config:
        env_file = ".env"
        extra = "ignore"

# Ensure directories exist
os.makedirs(APP_DATA_DIR / "data", exist_ok=True)
os.makedirs(APP_DATA_DIR / "data" / "lancedb", exist_ok=True)
os.makedirs(APP_DATA_DIR / "data" / "service", exist_ok=True)
os.makedirs(APP_DATA_DIR / "logs", exist_ok=True)

settings = Settings()
