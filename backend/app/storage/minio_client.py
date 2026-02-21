"""MinIO object storage client for file uploads."""

import io
import uuid
import base64
from datetime import datetime, timedelta
from typing import Optional
from pydantic import BaseModel
from minio import Minio
from minio.error import S3Error
from config import (
    MINIO_ENDPOINT,
    MINIO_ACCESS_KEY,
    MINIO_SECRET_KEY,
    MINIO_BUCKET,
    MINIO_SECURE,
    MINIO_PUBLIC_URL,
    get_logger,
)

logger = get_logger("storage.minio")


class FileUploadResponse(BaseModel):
    """Response model for file upload."""
    success: bool
    file_id: str = ""
    url: str = ""
    filename: str = ""
    content_type: str = ""
    size: int = 0
    error: str = ""


class MinIOStorage:
    """MinIO storage client for file uploads and downloads."""
    
    # Content type mapping
    CONTENT_TYPES = {
        # Images
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "gif": "image/gif",
        "webp": "image/webp",
        # Documents
        "pdf": "application/pdf",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "ppt": "application/vnd.ms-powerpoint",
        "md": "text/markdown",
        "markdown": "text/markdown",
        # Audio
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
        "ogg": "audio/ogg",
        "m4a": "audio/mp4",
        "webm": "audio/webm",
    }
    
    def __init__(self):
        self.client: Optional[Minio] = None
        self.bucket = MINIO_BUCKET
        self.public_url = MINIO_PUBLIC_URL
        self._connected = False
    
    def connect(self) -> bool:
        """Connect to MinIO server and ensure bucket exists."""
        try:
            self.client = Minio(
                MINIO_ENDPOINT,
                access_key=MINIO_ACCESS_KEY,
                secret_key=MINIO_SECRET_KEY,
                secure=MINIO_SECURE,
            )
            
            # Check if bucket exists, create if not
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
                logger.info(f"Created bucket: {self.bucket}")
                
                # Set bucket policy for public read access
                policy = {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {"AWS": ["*"]},
                            "Action": ["s3:GetObject"],
                            "Resource": [f"arn:aws:s3:::{self.bucket}/*"]
                        }
                    ]
                }
                import json
                self.client.set_bucket_policy(self.bucket, json.dumps(policy))
                logger.info(f"Set public read policy on bucket: {self.bucket}")
            
            self._connected = True
            logger.info(f"✅ Connected to MinIO at {MINIO_ENDPOINT}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to MinIO: {e}")
            self._connected = False
            return False
    
    @property
    def is_connected(self) -> bool:
        """Check if connected to MinIO."""
        return self._connected and self.client is not None
    
    def _get_content_type(self, filename: str) -> str:
        """Get content type from filename extension."""
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        return self.CONTENT_TYPES.get(ext, "application/octet-stream")
    
    def _generate_object_name(self, filename: str, user_id: str = "") -> str:
        """Generate unique object name with folder structure."""
        # Generate unique ID
        file_id = uuid.uuid4().hex[:12]
        # Get file extension
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        # Create date-based folder structure
        date_folder = datetime.utcnow().strftime("%Y/%m/%d")
        # User folder (if provided)
        user_folder = f"user_{user_id[:8]}/" if user_id else ""
        # Construct object name
        return f"{user_folder}{date_folder}/{file_id}.{ext}"
    
    def upload_file(
        self,
        file_data: bytes,
        filename: str,
        user_id: str = "",
        content_type: str = None,
    ) -> FileUploadResponse:
        """
        Upload a file to MinIO.
        
        Args:
            file_data: Raw file bytes
            filename: Original filename
            user_id: Optional user ID for folder organization
            content_type: Optional content type override
        
        Returns:
            FileUploadResponse with URL and metadata
        """
        if not self.is_connected:
            if not self.connect():
                return FileUploadResponse(
                    success=False,
                    error="Failed to connect to MinIO storage"
                )
        
        try:
            # Generate object name and content type
            object_name = self._generate_object_name(filename, user_id)
            content_type = content_type or self._get_content_type(filename)
            
            # Upload file
            file_stream = io.BytesIO(file_data)
            file_size = len(file_data)
            
            self.client.put_object(
                self.bucket,
                object_name,
                file_stream,
                file_size,
                content_type=content_type,
            )
            
            # Generate public URL
            file_url = f"{self.public_url}/{self.bucket}/{object_name}"
            
            logger.info(f"Uploaded file: {filename} -> {object_name} ({file_size} bytes)")
            
            return FileUploadResponse(
                success=True,
                file_id=object_name,
                url=file_url,
                filename=filename,
                content_type=content_type,
                size=file_size,
            )
            
        except S3Error as e:
            logger.error(f"MinIO upload error: {e}")
            return FileUploadResponse(
                success=False,
                error=f"Storage error: {e.message}"
            )
        except Exception as e:
            logger.error(f"Upload error: {e}")
            return FileUploadResponse(
                success=False,
                error=str(e)
            )
    
    def upload_base64(
        self,
        base64_data: str,
        filename: str,
        user_id: str = "",
    ) -> FileUploadResponse:
        """
        Upload a base64-encoded file to MinIO.
        
        Args:
            base64_data: Base64-encoded file data
            filename: Original filename
            user_id: Optional user ID for folder organization
        
        Returns:
            FileUploadResponse with URL and metadata
        """
        try:
            # Remove data URL prefix if present
            if "," in base64_data:
                base64_data = base64_data.split(",", 1)[1]
            
            # Decode base64
            file_data = base64.b64decode(base64_data)
            
            return self.upload_file(file_data, filename, user_id)
            
        except Exception as e:
            logger.error(f"Base64 decode error: {e}")
            return FileUploadResponse(
                success=False,
                error=f"Invalid base64 data: {e}"
            )
    
    def download_file(self, object_name: str) -> Optional[bytes]:
        """Download a file from MinIO."""
        if not self.is_connected:
            if not self.connect():
                return None
        
        try:
            response = self.client.get_object(self.bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            logger.error(f"Download error: {e}")
            return None
    
    def delete_file(self, object_name: str) -> bool:
        """Delete a file from MinIO."""
        if not self.is_connected:
            if not self.connect():
                return False
        
        try:
            self.client.remove_object(self.bucket, object_name)
            logger.info(f"Deleted file: {object_name}")
            return True
        except S3Error as e:
            logger.error(f"Delete error: {e}")
            return False
    
    def get_presigned_url(self, object_name: str, expires: int = 3600) -> Optional[str]:
        """
        Get a presigned URL for temporary access.
        
        Args:
            object_name: Object name in bucket
            expires: Expiration time in seconds (default 1 hour)
        
        Returns:
            Presigned URL or None on error
        """
        if not self.is_connected:
            if not self.connect():
                return None
        
        try:
            url = self.client.presigned_get_object(
                self.bucket,
                object_name,
                expires=timedelta(seconds=expires),
            )
            return url
        except S3Error as e:
            logger.error(f"Presigned URL error: {e}")
            return None


# Global storage client instance
storage_client = MinIOStorage()
