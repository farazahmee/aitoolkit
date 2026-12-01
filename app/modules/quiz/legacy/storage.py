import os
import uuid
from abc import ABC, abstractmethod

from app.modules.quiz.legacy.config import get_legacy_settings

settings = get_legacy_settings()


class StorageBackend(ABC):
    @abstractmethod
    def save(self, filename: str, content: bytes) -> str:
        """Persist file content, return a storage path/key."""

    @abstractmethod
    def read(self, storage_path: str) -> bytes:
        """Read file content back."""


class LocalStorage(StorageBackend):
    def __init__(self, base_path: str):
        self.base_path = base_path
        os.makedirs(base_path, exist_ok=True)

    def save(self, filename: str, content: bytes) -> str:
        safe_name = f"{uuid.uuid4().hex}_{os.path.basename(filename)}"
        full_path = os.path.join(self.base_path, safe_name)
        with open(full_path, "wb") as f:
            f.write(content)
        return full_path

    def read(self, storage_path: str) -> bytes:
        with open(storage_path, "rb") as f:
            return f.read()


class S3Storage(StorageBackend):
    def __init__(self, bucket: str, region: str):
        import boto3

        self.bucket = bucket
        self.client = boto3.client("s3", region_name=region)

    def save(self, filename: str, content: bytes) -> str:
        key = f"uploads/{uuid.uuid4().hex}_{os.path.basename(filename)}"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=content)
        return key

    def read(self, storage_path: str) -> bytes:
        obj = self.client.get_object(Bucket=self.bucket, Key=storage_path)
        return obj["Body"].read()


def get_storage() -> StorageBackend:
    if settings.STORAGE_PROVIDER == "s3" and settings.S3_BUCKET:
        return S3Storage(settings.S3_BUCKET, settings.AWS_REGION)
    return LocalStorage(settings.LOCAL_STORAGE_PATH)
