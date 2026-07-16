import json
import os
import tempfile
from pathlib import Path
from typing import Any


class Checkpoint:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self, default: dict[str, Any]) -> dict[str, Any]:
        if not self.path.exists():
            return default
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default

    def save(self, state: dict[str, Any]) -> None:
        fd, temp_name = tempfile.mkstemp(prefix=self.path.name, dir=str(self.path.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as temp:
            json.dump(state, temp, sort_keys=True, indent=2)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp_name, self.path)
