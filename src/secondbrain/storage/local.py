import uuid
from pathlib import Path

from secondbrain.config import get_settings


class LocalStorage:
    def __init__(self) -> None:
        self._root = Path(get_settings().storage_path)
        self._root.mkdir(parents=True, exist_ok=True)

    def _path_for_key(self, storage_key: str) -> Path:
        full = self._root / storage_key
        full.parent.mkdir(parents=True, exist_ok=True)
        return full

    def build_key(self, user_id: uuid.UUID, ingestion_id: uuid.UUID, filename: str) -> str:
        return f"{user_id}/{ingestion_id}/{filename}"

    async def save(self, storage_key: str, data: bytes) -> str:
        path = self._path_for_key(storage_key)
        path.write_bytes(data)
        return storage_key

    async def load(self, storage_key: str) -> bytes:
        path = self._path_for_key(storage_key)
        if not path.is_file():
            raise FileNotFoundError(storage_key)
        return path.read_bytes()
