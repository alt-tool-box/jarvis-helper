"""Social chat API routes for user connections and messaging."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from pydantic import BaseModel
from config import get_logger
from app.auth.jwt import get_current_user
from app.database.connections_service import connections_service
from app.database.user_chat_service import user_chat_service
from app.database.notification_service import notification_service
from app.database.models import NotificationType
from bson import ObjectId

logger = get_logger("social_api")

router = APIRouter(prefix="/api/social", tags=["social"])


# =====================
# Request/Response Models
# =====================

class ConnectionRequestBody(BaseModel):
    """Request to send a connection."""
    target_user_id: str
    message: Optional[str] = None


class SendMessageRequest(BaseModel):
    """Request to send a message."""
    content: str
    message_type: str = "text"
    file: Optional[dict] = None
    ai_enabled: bool = False
    reply_to: Optional[str] = None


class ReactionRequest(BaseModel):
    """Request to add a reaction."""
    emoji: str


class ToggleAIRequest(BaseModel):
    """Request to toggle AI."""
    enabled: bool


# =====================
# User Search
# =====================

@router.get("/users/search")
async def search_users(
    q: str = Query(..., min_length=2, description="Search query"),
    limit: int = Query(20, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """Search users by username, email, or full name."""
    user_id = current_user["user_id"]
    
    results = await connections_service.search_users(
        current_user_id=user_id,
        query=q,
        limit=limit,
    )
    
    return {"users": results, "count": len(results)}


# =====================
# Connections
# =====================

@router.get("/connections")
async def get_connections(
    status: Optional[str] = Query(None, description="Filter by status"),
    current_user: dict = Depends(get_current_user),
):
    """Get user's connections."""
    user_id = current_user["user_id"]
    
    connections = await connections_service.get_connections(
        user_id=user_id,
        status=status,
    )
    
    return {"connections": connections, "count": len(connections)}


@router.get("/connections/requests")
async def get_pending_requests(
    current_user: dict = Depends(get_current_user),
):
    """Get pending connection requests."""
    user_id = current_user["user_id"]
    
    requests = await connections_service.get_pending_requests(user_id)
    
    return {"requests": requests, "count": len(requests)}


@router.post("/connections/request")
async def send_connection_request(
    request: ConnectionRequestBody,
    current_user: dict = Depends(get_current_user),
):
    """Send a connection request to another user."""
    user_id = current_user["user_id"]
    
    # Prevent self-connection
    if request.target_user_id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot connect with yourself"
        )
    
    result = await connections_service.send_request(
        user_id=user_id,
        target_user_id=request.target_user_id,
        message=request.message,
    )
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to send request")
        )
    
    # Create notification for target user
    try:
        await notification_service.notify_connection_request(
            to_user_id=request.target_user_id,
            from_user_name=current_user.get("username", "Someone"),
            from_user_id=user_id,
            request_id=result["connection_id"],
        )
    except Exception as e:
        logger.error(f"Failed to create notification: {e}")
    
    return result


@router.post("/connections/{request_id}/accept")
async def accept_connection_request(
    request_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Accept a connection request."""
    user_id = current_user["user_id"]
    
    result = await connections_service.accept_request(
        user_id=user_id,
        request_id=request_id,
    )
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to accept request")
        )
    
    # Create notification for the requester
    try:
        await notification_service.notify_connection_accepted(
            to_user_id=result["connected_user_id"],
            by_user_name=current_user.get("username", "Someone"),
            by_user_id=user_id,
        )
    except Exception as e:
        logger.error(f"Failed to create notification: {e}")
    
    return result


@router.post("/connections/{request_id}/decline")
async def decline_connection_request(
    request_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Decline a connection request."""
    user_id = current_user["user_id"]
    
    result = await connections_service.decline_request(
        user_id=user_id,
        request_id=request_id,
    )
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to decline request")
        )
    
    return result


@router.delete("/connections/{connected_user_id}")
async def remove_connection(
    connected_user_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Remove an existing connection."""
    user_id = current_user["user_id"]
    
    result = await connections_service.remove_connection(
        user_id=user_id,
        connected_user_id=connected_user_id,
    )
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to remove connection")
        )
    
    return result


# =====================
# User Chats
# =====================

@router.get("/chats")
async def get_user_chats(
    limit: int = Query(50, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """Get all user-to-user chats."""
    user_id = current_user["user_id"]
    
    chats = await user_chat_service.get_user_chats(
        user_id=user_id,
        limit=limit,
    )
    
    return {"chats": chats, "count": len(chats)}


@router.get("/chats/unread")
async def get_unread_count(
    current_user: dict = Depends(get_current_user),
):
    """Get total unread message count."""
    user_id = current_user["user_id"]
    
    count = await user_chat_service.get_unread_count(user_id)
    
    return {"unread_count": count}


@router.post("/chats/start/{other_user_id}")
async def start_chat(
    other_user_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Start or get existing chat with another user."""
    user_id = current_user["user_id"]
    
    # Verify users are connected
    are_connected = await connections_service.are_connected(user_id, other_user_id)
    if not are_connected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be connected to chat with this user"
        )
    
    chat = await user_chat_service.get_or_create_chat(
        user_id=user_id,
        other_user_id=other_user_id,
    )
    
    return chat


@router.get("/chats/{chat_id}")
async def get_chat(
    chat_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Get chat details."""
    user_id = current_user["user_id"]
    
    # Get messages will verify access
    try:
        messages = await user_chat_service.get_messages(
            chat_id=chat_id,
            user_id=user_id,
            limit=1,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    
    # Mark as read
    await user_chat_service.mark_as_read(chat_id, user_id)
    
    return {"chat_id": chat_id, "access": True}


@router.get("/chats/{chat_id}/messages")
async def get_messages(
    chat_id: str,
    limit: int = Query(50, ge=1, le=100),
    before: Optional[str] = Query(None, description="Message ID for pagination"),
    current_user: dict = Depends(get_current_user),
):
    """Get messages from a chat."""
    user_id = current_user["user_id"]
    
    try:
        messages = await user_chat_service.get_messages(
            chat_id=chat_id,
            user_id=user_id,
            limit=limit,
            before=before,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    
    # Mark as read
    await user_chat_service.mark_as_read(chat_id, user_id)
    
    return {"messages": messages, "count": len(messages)}


@router.post("/chats/{chat_id}/messages")
async def send_message(
    chat_id: str,
    request: SendMessageRequest,
    current_user: dict = Depends(get_current_user),
):
    """Send a message in a chat."""
    user_id = current_user["user_id"]
    
    try:
        message = await user_chat_service.send_message(
            chat_id=chat_id,
            sender_id=user_id,
            content=request.content,
            message_type=request.message_type,
            file=request.file,
            ai_enabled=request.ai_enabled,
            reply_to=request.reply_to,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    # Create notification for recipient (in background)
    try:
        await notification_service.notify_new_message(
            to_user_id=message["recipient_id"],
            from_user_name=current_user.get("username", "Someone"),
            from_user_id=user_id,
            chat_id=chat_id,
            message_preview=request.content[:100],
        )
    except Exception as e:
        logger.error(f"Failed to create message notification: {e}")
    
    return message


@router.post("/chats/{chat_id}/read")
async def mark_chat_read(
    chat_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Mark all messages in chat as read."""
    user_id = current_user["user_id"]
    
    success = await user_chat_service.mark_as_read(chat_id, user_id)
    
    return {"success": success}


@router.post("/chats/{chat_id}/ai")
async def toggle_ai(
    chat_id: str,
    request: ToggleAIRequest,
    current_user: dict = Depends(get_current_user),
):
    """Toggle AI assistance for a chat."""
    user_id = current_user["user_id"]
    
    success = await user_chat_service.toggle_ai(
        chat_id=chat_id,
        user_id=user_id,
        enabled=request.enabled,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to toggle AI"
        )
    
    return {"success": True, "ai_enabled": request.enabled}


@router.post("/messages/{message_id}/reaction")
async def add_reaction(
    message_id: str,
    request: ReactionRequest,
    current_user: dict = Depends(get_current_user),
):
    """Add a reaction to a message."""
    user_id = current_user["user_id"]
    
    success = await user_chat_service.add_reaction(
        message_id=message_id,
        user_id=user_id,
        emoji=request.emoji,
    )
    
    return {"success": success}


@router.delete("/messages/{message_id}")
async def delete_message(
    message_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a message (soft delete)."""
    user_id = current_user["user_id"]
    
    success = await user_chat_service.delete_message(
        message_id=message_id,
        user_id=user_id,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to delete message or not authorized"
        )
    
    return {"success": True}


# =====================
# Notifications
# =====================

@router.get("/notifications")
async def get_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """Get user's notifications."""
    user_id = current_user["user_id"]
    
    notifications = await notification_service.get_notifications(
        user_id=user_id,
        unread_only=unread_only,
        limit=limit,
    )
    
    return {"notifications": notifications, "count": len(notifications)}


@router.get("/notifications/unread")
async def get_notification_unread_count(
    current_user: dict = Depends(get_current_user),
):
    """Get unread notification count."""
    user_id = current_user["user_id"]
    
    count = await notification_service.get_unread_count(user_id)
    
    return {"unread_count": count}


@router.post("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Mark a notification as read."""
    user_id = current_user["user_id"]
    
    success = await notification_service.mark_as_read(user_id, notification_id)
    
    return {"success": success}


@router.post("/notifications/read-all")
async def mark_all_notifications_read(
    current_user: dict = Depends(get_current_user),
):
    """Mark all notifications as read."""
    user_id = current_user["user_id"]
    
    count = await notification_service.mark_all_as_read(user_id)
    
    return {"success": True, "marked_count": count}


@router.delete("/notifications/{notification_id}")
async def delete_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a notification."""
    user_id = current_user["user_id"]
    
    success = await notification_service.delete_notification(user_id, notification_id)
    
    return {"success": success}
