"""Safe local .env loader (never prints, logs, or overwrites existing env vars)."""

from __future__ import annotations

from pathlib import Path

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


def load_studio_env(repo_root: Path | None = None) -> bool:
    """Load `<repo_root>/.env` into os.environ without overriding explicit shell variables.

    Returns True if a .env file existed and was loaded, False otherwise.
    """
    root = Path(repo_root) if repo_root else DEFAULT_REPO_ROOT
    env_file = root / ".env"
    if not env_file.is_file():
        return False

    try:
        from dotenv import load_dotenv
    except ImportError:
        return False

    return bool(load_dotenv(dotenv_path=env_file, override=False))
