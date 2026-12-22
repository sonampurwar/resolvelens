"""Central configuration, loaded from environment variables / .env file."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx"}


def _template_path() -> Path:
    raw = os.getenv("EMAIL_TEMPLATE_PATH", "templates/customer_email.txt")
    p = Path(raw)
    return p if p.is_absolute() else BASE_DIR / p


@dataclass
class Settings:
    provider: str = os.getenv("LLM_PROVIDER", "mock").lower()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    email_mode: str = os.getenv("EMAIL_MODE", "template").lower()  # template | llm
    company_name: str = os.getenv("COMPANY_NAME", "Your Company Name")
    team_name: str = os.getenv("SUPPORT_TEAM_NAME", "Customer Support Team")
    template_path: Path = field(default_factory=_template_path)
    max_workers: int = int(os.getenv("MAX_WORKERS", "4"))
    max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
    max_file_mb: int = int(os.getenv("MAX_FILE_MB", "50"))
    input_dir: Path = BASE_DIR / "data"
    output_dir: Path = BASE_DIR / "output"
    log_dir: Path = BASE_DIR / "logs"
