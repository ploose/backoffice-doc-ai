import os
from pathlib import Path


def load_env_file() -> None:
    """Read KEY=VALUE lines into os.environ without overriding what is already set.

    The file is BACKOFFICE_ENV_FILE if that variable is set, else .env in the repository root.
    """
    default = Path(__file__).resolve().parents[2] / ".env"
    path = Path(os.environ.get("BACKOFFICE_ENV_FILE", default))
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        if value.strip():
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
