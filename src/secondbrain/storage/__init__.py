from secondbrain.storage.local import LocalStorage

__all__ = ["LocalStorage", "get_storage"]


def get_storage() -> LocalStorage:
    from secondbrain.config import get_settings

    settings = get_settings()
    if settings.storage_backend == "s3":
        from secondbrain.storage.s3 import S3Storage

        return S3Storage()
    return LocalStorage()
