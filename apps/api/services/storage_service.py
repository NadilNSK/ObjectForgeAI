"""
apps/api/services/storage_service.py

High-performance MinIO/S3 object storage client with automatic bucket initialization,
streaming upload/download, presigned URLs, and graceful local filesystem fallback.
"""

import os
import io
import shutil
import logging
from pathlib import Path
from typing import Optional, Union, BinaryIO, List
from datetime import timedelta

from minio import Minio
from minio.error import S3Error

from apps.api.core.config import settings

logger = logging.getLogger(__name__)


class StorageService:
    """Enterprise S3/MinIO storage interface with local fallback."""

    def __init__(self):
        self.endpoint = settings.S3_ENDPOINT
        self.access_key = settings.S3_ACCESS_KEY
        self.secret_key = settings.S3_SECRET_KEY
        self.use_ssl = settings.S3_USE_SSL
        self.evidence_bucket = settings.S3_BUCKET_EVIDENCE
        self.artifacts_bucket = settings.S3_BUCKET_ARTIFACTS
        self.fallback_dir = Path(settings.STORAGE_LOCAL_FALLBACK_DIR)
        self.fallback_dir.mkdir(parents=True, exist_ok=True)

        self.client: Optional[Minio] = None
        self._is_connected = False
        self._init_client()

    def _init_client(self):
        """Attempts connection to MinIO/S3 and verifies bucket presence."""
        try:
            self.client = Minio(
                endpoint=self.endpoint,
                access_key=self.access_key,
                secret_key=self.secret_key,
                secure=self.use_ssl,
            )
            self.ensure_buckets()
            self._is_connected = True
            logger.info("MinIO storage client connected successfully to %s", self.endpoint)
        except Exception as e:
            logger.warning("MinIO unavailable at %s (%s). Engaging local filesystem fallback.", self.endpoint, e)
            self._is_connected = False

    def ensure_buckets(self) -> None:
        """Verifies or provisions primary ObjectForge S3 storage buckets."""
        if self.client:
            for b in [self.evidence_bucket, self.artifacts_bucket]:
                try:
                    if not self.client.bucket_exists(b):
                        self.client.make_bucket(b)
                except Exception:
                    pass

    @property
    def fallback_mode(self) -> bool:
        """Returns True if local filesystem fallback is engaged."""
        return not self._is_connected

    def is_healthy(self) -> bool:
        """Returns True if MinIO is actively reachable, or fallback is operational."""
        if self._is_connected and self.client:
            try:
                self.client.list_buckets()
                return True
            except Exception:
                self._is_connected = False
                return self.fallback_dir.exists()
        return self.fallback_dir.exists()

    def upload_file(
        self,
        data: Optional[Union[bytes, BinaryIO]] = None,
        bucket: Optional[str] = None,
        object_name: Optional[str] = None,
        content_type: str = "application/octet-stream",
        file_data: Optional[Union[bytes, BinaryIO]] = None,
        **kwargs,
    ) -> str:
        """
        Uploads file to S3 bucket or local fallback.
        Accepts 'data' or 'file_data' and 'bucket' or 'bucket_name'.
        """
        payload = data if data is not None else file_data
        if payload is None:
            raise ValueError("Must provide either 'data' or 'file_data' to upload_file")

        target_bucket = bucket or kwargs.get("bucket_name") or self.evidence_bucket
        target_name = object_name or kwargs.get("name") or "unnamed_object"

        if isinstance(payload, bytes):
            data_stream = io.BytesIO(payload)
            data_length = len(payload)
        else:
            payload.seek(0, io.SEEK_END)
            data_length = payload.tell()
            payload.seek(0)
            data_stream = payload

        if self._is_connected and self.client:
            try:
                if not self.client.bucket_exists(target_bucket):
                    self.client.make_bucket(target_bucket)
                self.client.put_object(
                    bucket_name=target_bucket,
                    object_name=target_name,
                    data=data_stream,
                    length=data_length,
                    content_type=content_type,
                )
                return f"s3://{target_bucket}/{target_name}"
            except Exception as e:
                logger.error("MinIO upload failed (%s). Falling back to local storage.", e)

        # Local Fallback
        dest = self.fallback_dir / target_bucket / target_name
        dest.parent.mkdir(parents=True, exist_ok=True)
        data_stream.seek(0)
        with open(dest, "wb") as f:
            shutil.copyfileobj(data_stream, f)
        return str(dest)

    def download_file(
        self,
        bucket: Optional[str] = None,
        object_name: Optional[str] = None,
        **kwargs,
    ) -> bytes:
        """Downloads file content as bytes."""
        target_bucket = bucket or kwargs.get("bucket_name") or self.evidence_bucket
        target_name = object_name or kwargs.get("name")
        if not target_name:
            raise ValueError("object_name must be specified for download_file")

        if self._is_connected and self.client:
            try:
                response = self.client.get_object(bucket_name=target_bucket, object_name=target_name)
                try:
                    return response.read()
                finally:
                    response.close()
                    response.release_conn()
            except Exception as e:
                logger.warning("MinIO download failed (%s). Checking local storage.", e)

        # Local Fallback
        dest = self.fallback_dir / target_bucket / target_name
        if dest.exists():
            with open(dest, "rb") as f:
                return f.read()
        raise FileNotFoundError(f"Object '{target_name}' not found in bucket '{target_bucket}'")

    def download_by_storage_path(self, storage_path: str) -> bytes:
        """Downloads file bytes directly from an s3:// URL or local path."""
        if storage_path.startswith("s3://"):
            parts = storage_path[5:].split("/", 1)
            bucket = parts[0]
            object_name = parts[1] if len(parts) > 1 else ""
            return self.download_file(bucket=bucket, object_name=object_name)
        elif Path(storage_path).exists():
            return Path(storage_path).read_bytes()
        else:
            # Check fallback directory
            for b in [self.evidence_bucket, self.artifacts_bucket]:
                candidate = self.fallback_dir / b / storage_path
                if candidate.exists():
                    return candidate.read_bytes()
        raise FileNotFoundError(f"Cannot resolve storage path: {storage_path}")

    def get_file_as_local_path(self, storage_path: str, dest_dir: Path) -> Path:
        """
        Ensures a file from S3 or storage is available as a local filesystem file.
        Returns the local Path.
        """
        dest_dir.mkdir(parents=True, exist_ok=True)
        if storage_path.startswith("s3://"):
            parts = storage_path[5:].split("/", 1)
            bucket = parts[0]
            object_name = parts[1] if len(parts) > 1 else "unnamed_file"
            filename = Path(object_name).name
            target_path = dest_dir / filename
            data = self.download_file(bucket=bucket, object_name=object_name)
            target_path.write_bytes(data)
            return target_path
        elif Path(storage_path).exists():
            return Path(storage_path)
        else:
            filename = Path(storage_path).name
            target_path = dest_dir / filename
            data = self.download_by_storage_path(storage_path)
            target_path.write_bytes(data)
            return target_path

    def generate_presigned_download_url(
        self,
        bucket: Optional[str] = None,
        object_name: Optional[str] = None,
        expires_seconds: int = 3600,
        **kwargs,
    ) -> str:
        """Generates presigned download URL for direct browser asset access."""
        target_bucket = bucket or kwargs.get("bucket_name") or self.evidence_bucket
        target_name = object_name or kwargs.get("name") or ""

        if self._is_connected and self.client and target_name:
            try:
                return self.client.presigned_get_object(
                    bucket_name=target_bucket,
                    object_name=target_name,
                    expires=timedelta(seconds=expires_seconds),
                )
            except Exception as e:
                logger.error("Failed to generate presigned download URL: %s", e)

        # Fallback local URL endpoint
        return f"/api/v1/storage/download/{target_bucket}/{target_name}"

    def get_presigned_download_url(
        self,
        object_name: str,
        bucket: Optional[str] = None,
        expires_seconds: int = 3600,
    ) -> str:
        """Alias for generate_presigned_download_url with object_name first."""
        target_bucket = bucket or self.evidence_bucket
        return self.generate_presigned_download_url(
            bucket=target_bucket,
            object_name=object_name,
            expires_seconds=expires_seconds,
        )

    def delete_file(self, bucket: str, object_name: str) -> bool:
        """Deletes object from storage."""
        if self._is_connected and self.client:
            try:
                self.client.remove_object(bucket_name=bucket, object_name=object_name)
                return True
            except Exception:
                pass

        dest = self.fallback_dir / bucket / object_name
        if dest.exists():
            dest.unlink()
            return True
        return False


storage_service = StorageService()
