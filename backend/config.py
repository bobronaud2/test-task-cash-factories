import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    data_dir: Path

    @classmethod
    def from_environment(cls) -> "Settings":
        host = os.environ.get("HOST", "127.0.0.1")
        port = int(os.environ.get("PORT", "8000"))
        if not host or not 1 <= port <= 65535:
            raise ValueError(
                "HOST must be nonempty and PORT must be between 1 and 65535"
            )
        return cls(host, port, Path(os.environ.get("DATA_DIR", "data")))
