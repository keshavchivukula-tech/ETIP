"""S3 / MinIO implementation of BlobStorage port."""

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import Settings


class S3MinIOBlobStorage:
    """Stores and retrieves raw tender and knowledge files in MinIO or AWS S3."""

    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.S3_BUCKET_NAME
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL or None,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            config=Config(signature_version="s3v4"),
        )

    def ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)

    def put_object(self, key: str, data: bytes, content_type: str) -> str:
        self.ensure_bucket()
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type or "application/octet-stream",
        )
        return key

    def get_object(self, key: str) -> bytes:
        resp = self._client.get_object(Bucket=self._bucket, Key=key)
        return bytes(resp["Body"].read())

    def delete_object(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def health_check(self) -> bool:
        try:
            self.ensure_bucket()
            return True
        except Exception:
            return False
