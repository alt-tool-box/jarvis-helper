"""File upload and management routes."""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from fastapi.responses import JSONResponse
from typing import Optional
from pydantic import BaseModel
from app.storage import storage_client, FileUploadResponse
from app.auth import get_current_user
from config import get_logger

logger = get_logger("routes.files")

router = APIRouter(prefix="/files", tags=["files"])


class Base64UploadRequest(BaseModel):
    """Request for base64 file upload."""
    file_data: str  # Base64 encoded file
    filename: str
    file_type: Optional[str] = None


class FileResponse(BaseModel):
    """Response for file operations."""
    success: bool
    file_id: str = ""
    url: str = ""
    filename: str = ""
    content_type: str = ""
    size: int = 0
    error: str = ""


@router.post("/upload", response_model=FileResponse)
async def upload_file(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """
    Upload a file to MinIO storage.
    
    Accepts multipart/form-data file upload.
    Returns the file URL for use in chat messages.
    """
    try:
        # Read file content
        file_data = await file.read()
        
        if not file_data:
            raise HTTPException(status_code=400, detail="Empty file")
        
        # Get user ID
        user_id = current_user.get("user_id", "")
        
        # Upload to MinIO
        result = storage_client.upload_file(
            file_data=file_data,
            filename=file.filename or "unnamed",
            user_id=user_id,
            content_type=file.content_type,
        )
        
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error)
        
        logger.info(f"File uploaded: {file.filename} -> {result.url}")
        
        return FileResponse(
            success=True,
            file_id=result.file_id,
            url=result.url,
            filename=result.filename,
            content_type=result.content_type,
            size=result.size,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload-base64", response_model=FileResponse)
async def upload_file_base64(
    request: Base64UploadRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Upload a base64-encoded file to MinIO storage.
    
    Useful for files already in base64 format from the frontend.
    Returns the file URL for use in chat messages.
    """
    try:
        # Get user ID
        user_id = current_user.get("user_id", "")
        
        # Upload to MinIO
        result = storage_client.upload_base64(
            base64_data=request.file_data,
            filename=request.filename,
            user_id=user_id,
        )
        
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error)
        
        logger.info(f"File uploaded (base64): {request.filename} -> {result.url}")
        
        return FileResponse(
            success=True,
            file_id=result.file_id,
            url=result.url,
            filename=result.filename,
            content_type=result.content_type,
            size=result.size,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{file_id:path}")
async def delete_file(
    file_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a file from storage."""
    try:
        success = storage_client.delete_file(file_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="File not found or delete failed")
        
        return {"success": True, "message": "File deleted"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def storage_health():
    """Check storage health status."""
    connected = storage_client.is_connected or storage_client.connect()
    
    return {
        "status": "healthy" if connected else "unhealthy",
        "storage": "minio",
        "connected": connected,
    }
