"""Configuration for the LLM provider and model choices.

Switching a model is a configuration change, never a code change:
edit .env or pick a model in the app sidebar.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class ModelChoice:
    label: str
    base_url: str
    model: str


@dataclass(frozen=True)
class Settings:
    api_key: str
    default: ModelChoice
    choices: list[ModelChoice]
    lang: str = "he"


def _parse_extra(raw: str) -> list[ModelChoice]:
    choices = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        label, base_url, model = (p.strip() for p in part.split("|"))
        choices.append(ModelChoice(label=label, base_url=base_url, model=model))
    return choices


def load_settings(env_path: str | None = None) -> Settings:
    if env_path:
        load_dotenv(env_path)
    else:
        load_dotenv()
    base_url = os.environ.get("LLM_BASE_URL", "https://openrouter.ai/api/v1")
    model = os.environ.get("LLM_MODEL", "")
    api_key = os.environ.get("LLM_API_KEY", "")
    default = ModelChoice(label=model or "default", base_url=base_url, model=model)
    choices = [default] + _parse_extra(os.environ.get("EXTRA_MODELS", ""))
    return Settings(
        api_key=api_key,
        default=default,
        choices=choices,
        lang=os.environ.get("APP_LANG", "he"),
    )
