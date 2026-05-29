"""Load secrets from environment variables. Copy .env.example to .env locally."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(_REPO_ROOT / ".env")


def get_db_config() -> dict:
    return {
        "host": os.environ["DB_HOST"],
        "port": int(os.environ.get("DB_PORT", "3306")),
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"],
        "database": os.environ.get("DB_NAME", "weichat"),
        "charset": "utf8mb4",
        "autocommit": os.environ.get("DB_AUTOCOMMIT", "true").lower() == "true",
    }


def get_llm_config(*, max_tokens: int | None = None) -> dict:
    default_max = int(os.environ.get("SILICONFLOW_MAX_TOKENS", "1000"))
    return {
        "api_key": os.environ.get("SILICONFLOW_API_KEY", ""),
        "base_url": os.environ.get("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1"),
        "model": os.environ.get(
            "SILICONFLOW_MODEL", "deepseek-ai/DeepSeek-R1-0528-Qwen3-8B"
        ),
        "temperature": float(os.environ.get("SILICONFLOW_TEMPERATURE", "0.1")),
        "max_tokens": max_tokens if max_tokens is not None else default_max,
    }


def ensure_repo_on_path() -> Path:
  """Add repo root to sys.path when running scripts as files."""
  import sys

  root = str(_REPO_ROOT)
  if root not in sys.path:
    sys.path.insert(0, root)
  return _REPO_ROOT
