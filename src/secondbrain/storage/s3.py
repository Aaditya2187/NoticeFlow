"""S3-compatible storage (Cloudflare R2). Optional — configure via .env."""

from __future__ import annotations

import uuid

import httpx

from secondbrain.config import get_settings


class S3Storage:
    def __init__(self) -> None:
        settings = get_settings()
        self._endpoint = settings.r2_endpoint.rstrip("/")
        self._bucket = settings.r2_bucket
        self._access_key = settings.r2_access_key_id
        self._secret = settings.r2_secret_access_key

    def build_key(self, user_id: uuid.UUID, ingestion_id: uuid.UUID, filename: str) -> str:
        return f"{user_id}/{ingestion_id}/{filename}"

    async def save(self, storage_key: str, data: bytes) -> str:
        if not all([self._endpoint, self._bucket, self._access_key, self._secret]):
            from secondbrain.storage.local import LocalStorage

            return await LocalStorage().save(storage_key, data)
        url = f"{self._endpoint}/{self._bucket}/{storage_key}"
        async with httpx.AsyncClient() as client:
            response = await client.put(url, content=data, auth=(self._access_key, self._secret))
            response.raise_for_status()
        return storage_key

    async def load(self, storage_key: str) -> bytes:
        if not all([self._endpoint, self._bucket, self._access_key, self._secret]):
            from secondbrain.storage.local import LocalStorage

            return await LocalStorage().load(storage_key)
        url = f"{self._endpoint}/{self._bucket}/{storage_key}"
        async with httpx.AsyncClient() as client:
            response = await client.get(url, auth=(self._access_key, self._secret))
            response.raise_for_status()
            return response.content
