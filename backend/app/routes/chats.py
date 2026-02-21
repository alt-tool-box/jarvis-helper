"""Chat routes for managing user chats."""

from datetime import datetime
from typing import List
from fastapi import APIRouter, HTTPException, status, Depends
from bson import ObjectId
from config import get_logger
from app.database.connection import db
from app.database.models import ChatCreate, ChatResponse, ChatListItem, MessageModel
from app.auth import get_current_user

logger = get_logger("chats.routes")
router = APIRouter(prefix="/chats", tags=["Chats"])


@router.get("", response_model=List[ChatListItem])
async def list_chats(current_user: dict = Depends(get_current_user)):
    """List all chats for current user."""
    database = db.get_db()
    
    cursor = database.chats.find(
        {"user_id": current_user["user_id"]}
    ).sort("updated_at", -1)
    
    chats = []
    async for chat in cursor:
        messages = chat.get("messages", [])
        last_message = None
        
        # Get last user message as preview
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_message = msg.get("content", "")[:50]
                if len(msg.get("content", "")) > 50:
                    last_message += "..."
                break
        
        chats.append(ChatListItem(
            id=str(chat["_id"]),
            title=chat.get("title", "New Chat"),
            message_count=len(messages),
            last_message=last_message,
            created_at=chat["created_at"],
            updated_at=chat["updated_at"]
        ))
    
    return chats


@router.post("", response_model=ChatResponse)
async def create_chat(
    chat_data: ChatCreate = None,
    current_user: dict = Depends(get_current_user)
):
    """Create a new chat."""
    database = db.get_db()
    
    chat_doc = {
        "user_id": current_user["user_id"],
        "title": chat_data.title if chat_data else "New Chat",
        "messages": [],
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    
    result = await database.chats.insert_one(chat_doc)
    chat_id = str(result.inserted_id)
    
    logger.info(f"Chat created: {chat_id} for user {current_user['user_id']}")
    
    return ChatResponse(
        id=chat_id,
        user_id=current_user["user_id"],
        title=chat_doc["title"],
        messages=[],
        created_at=chat_doc["created_at"],
        updated_at=chat_doc["updated_at"]
    )


@router.get("/{chat_id}", response_model=ChatResponse)
async def get_chat(chat_id: str, current_user: dict = Depends(get_current_user)):
    """Get a specific chat with all messages."""
    database = db.get_db()
    
    try:
        chat = await database.chats.find_one({
            "_id": ObjectId(chat_id),
            "user_id": current_user["user_id"]
        })
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid chat ID"
        )
    
    if not chat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat not found"
        )
    
    # Convert messages to proper format
    messages = []
    for msg in chat.get("messages", []):
        messages.append(MessageModel(
            role=msg["role"],
            content=msg["content"],
            file=msg.get("file"),
            generated_image=msg.get("generated_image"),
            created_at=msg.get("created_at", datetime.utcnow())
        ))
    
    return ChatResponse(
        id=str(chat["_id"]),
        user_id=chat["user_id"],
        title=chat.get("title", "New Chat"),
        messages=messages,
        created_at=chat["created_at"],
        updated_at=chat["updated_at"]
    )


@router.put("/{chat_id}/title")
async def update_chat_title(
    chat_id: str,
    title: str,
    current_user: dict = Depends(get_current_user)
):
    """Update chat title."""
    database = db.get_db()
    
    try:
        result = await database.chats.update_one(
            {"_id": ObjectId(chat_id), "user_id": current_user["user_id"]},
            {"$set": {"title": title, "updated_at": datetime.utcnow()}}
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid chat ID"
        )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat not found"
        )
    
    return {"success": True, "title": title}


@router.delete("/{chat_id}")
async def delete_chat(chat_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a chat."""
    database = db.get_db()
    
    try:
        result = await database.chats.delete_one({
            "_id": ObjectId(chat_id),
            "user_id": current_user["user_id"]
        })
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid chat ID"
        )
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat not found"
        )
    
    logger.info(f"Chat deleted: {chat_id}")
    
    return {"success": True}


@router.delete("/{chat_id}/messages")
async def clear_chat_messages(chat_id: str, current_user: dict = Depends(get_current_user)):
    """Clear all messages in a chat."""
    database = db.get_db()
    
    try:
        result = await database.chats.update_one(
            {"_id": ObjectId(chat_id), "user_id": current_user["user_id"]},
            {
                "$set": {
                    "messages": [],
                    "updated_at": datetime.utcnow()
                }
            }
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid chat ID"
        )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat not found"
        )
    
    return {"success": True}


async def add_message_to_chat(chat_id: str, user_id: str, message: dict):
    """Add a message to a chat (used by WebSocket handler)."""
    database = db.get_db()
    
    message_doc = {
        "role": message["role"],
        "content": message["content"],
        "file": message.get("file"),
        "generated_image": message.get("generated_image"),
        "created_at": datetime.utcnow()
    }
    
    # Update chat with new message
    await database.chats.update_one(
        {"_id": ObjectId(chat_id), "user_id": user_id},
        {
            "$push": {"messages": message_doc},
            "$set": {"updated_at": datetime.utcnow()}
        }
    )
    
    # Auto-generate title from first user message if title is "New Chat"
    chat = await database.chats.find_one({"_id": ObjectId(chat_id)})
    if chat and chat.get("title") == "New Chat" and message["role"] == "user":
        # Use first 30 chars of first message as title
        new_title = message["content"][:30]
        if len(message["content"]) > 30:
            new_title += "..."
        await database.chats.update_one(
            {"_id": ObjectId(chat_id)},
            {"$set": {"title": new_title}}
        )


async def get_chat_history(chat_id: str, user_id: str) -> list:
    """Get chat history for context (used by agent)."""
    database = db.get_db()
    
    try:
        chat = await database.chats.find_one({
            "_id": ObjectId(chat_id),
            "user_id": user_id
        })
    except Exception:
        return []
    
    if not chat:
        return []
    
    # Return last N messages for context
    messages = chat.get("messages", [])[-20:]  # Last 20 messages
    
    return [
        {"role": msg["role"], "content": msg["content"]}
        for msg in messages
    ]
