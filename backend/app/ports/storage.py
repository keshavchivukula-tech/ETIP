"""Object / blob storage port definitions."""

from typing import Protocol


class BlobStorage(Protocol):
    """Port implemented by S3/MinIO or local encrypted blob storage."""

    def put_object(self, key: str, data: bytes, content_type: str) -> str: ...

    def get_object(self, key: str) -> bytes: ...

    def delete_object(self, key: str) -> None: ...

    def health_check(self) -> bool: ...
