from __future__ import annotations

from pathlib import Path


def app_root() -> Path:
    """Returns the backend project root (the /app directory)."""
    return Path(__file__).resolve().parents[1]


def data_dir() -> Path:
    return app_root() / "data"


def bible_dir(bible_id: str) -> Path:
    return data_dir() / "bibles" / bible_id


def commentators_dir() -> Path:
    return data_dir() / "commentators"
