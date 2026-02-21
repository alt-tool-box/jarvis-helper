"""Storage module exports."""

from .minio_client import storage_client, FileUploadResponse

__all__ = ["storage_client", "FileUploadResponse"]
