"""Service for managing user-to-user chats."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from bson import ObjectId
from config import get_logger
from app.database.connection import db
from app.database.models import UserMessageStatus

logger = get_logger("user_chat")


class UserChatService:
    """Service for user-to-user messaging."""
    
    def _get_chats_collection(self):
        """Get the user_chats collection."""
        return db.get_db().user_chats
    
    def _get_messages_collection(self):
        """Get the user_messages collection."""
        return db.get_db().user_messages
    
    def _get_users_collection(self):
        """Get the users collection."""
        return db.get_db().users
    
    async def get_or_create_chat(
        self,
        user_id: str,
        other_user_id: str,
    ) -> Dict[str, Any]:
        """
        Get existing chat between users or create a new one.
        Returns chat document with participant details.
        """
        try:
            chats_col = self._get_chats_collection()
            users_col = self._get_users_collection()
            
            # Sort participant IDs for consistent lookup
            participants = sorted([user_id, other_user_id])
            
            # Find existing chat
            chat = await chats_col.find_one({
                "participants": participants,
                "chat_type": "direct",
            })
            
            if not chat:
                # Create new chat
                now = datetime.utcnow()
                chat = {
                    "participants": participants,
                    "chat_type": "direct",
                    "last_message": None,
                    "last_message_at": None,
                    "unread_count": {user_id: 0, other_user_id: 0},
                    "ai_enabled": False,
                    "is_active": True,
                    "created_at": now,
                    "updated_at": now,
                }
                result = await chats_col.insert_one(chat)
                chat["_id"] = result.inserted_id
                logger.info(f"Created new chat between {user_id} and {other_user_id}")
            
            # Get other user's details
            other_user = await users_col.find_one(
                {"_id": ObjectId(other_user_id)},
                {"hashed_password": 0}
            )
            
            return {
                "id": str(chat["_id"]),
                "participant": {
                    "id": str(other_user["_id"]) if other_user else other_user_id,
                    "username": other_user.get("username") if other_user else "Unknown",
                    "email": other_user.get("email") if other_user else "",
                    "full_name": other_user.get("full_name") if other_user else None,
                    "avatar_url": other_user.get("avatar_url") if other_user else None,
                    "status": other_user.get("status", "offline") if other_user else "offline",
                    "last_seen": other_user.get("last_seen") if other_user else None,
                },
                "last_message": chat.get("last_message"),
                "last_message_at": chat.get("last_message_at"),
                "unread_count": chat.get("unread_count", {}).get(user_id, 0),
                "ai_enabled": chat.get("ai_enabled", False),
                "created_at": chat["created_at"],
            }
            
        except Exception as e:
            logger.error(f"Error getting/creating chat: {e}")
            raise
    
    async def get_user_chats(
        self,
        user_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get all chats for a user, sorted by last message."""
        try:
            chats_col = self._get_chats_collection()
            users_col = self._get_users_collection()
            
            # Find all chats where user is a participant
            cursor = chats_col.find({
                "participants": user_id,
                "is_active": True,
            }).sort("last_message_at", -1).limit(limit)
            
            chats = await cursor.to_list(length=limit)
            
            results = []
            for chat in chats:
                # Get the other participant
                other_user_id = [p for p in chat["participants"] if p != user_id][0]
                
                other_user = await users_col.find_one(
                    {"_id": ObjectId(other_user_id)},
                    {"hashed_password": 0}
                )
                
                if other_user:
                    results.append({
                        "id": str(chat["_id"]),
                        "participant": {
                            "id": str(other_user["_id"]),
                            "username": other_user.get("username"),
                            "email": other_user.get("email"),
                            "full_name": other_user.get("full_name"),
                            "avatar_url": other_user.get("avatar_url"),
                            "status": other_user.get("status", "offline"),
                            "last_seen": other_user.get("last_seen"),
                        },
                        "last_message": chat.get("last_message"),
                        "last_message_at": chat.get("last_message_at"),
                        "unread_count": chat.get("unread_count", {}).get(user_id, 0),
                        "ai_enabled": chat.get("ai_enabled", False),
                        "created_at": chat["created_at"],
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Error getting user chats: {e}")
            return []
    
    async def send_message(
        self,
        chat_id: str,
        sender_id: str,
        content: str,
        message_type: str = "text",
        file: Optional[dict] = None,
        ai_enabled: bool = False,
        reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send a message in a chat."""
        try:
            chats_col = self._get_chats_collection()
            messages_col = self._get_messages_collection()
            
            # Verify chat exists and user is participant (or AI assistant)
            chat = await chats_col.find_one({"_id": ObjectId(chat_id)})
            if not chat:
                raise ValueError("Chat not found")
            
            # Allow AI assistant to send messages without being a participant
            is_ai_sender = sender_id == "ai_assistant"
            if not is_ai_sender and sender_id not in chat["participants"]:
                raise ValueError("User not in chat")
            
            # Create message
            now = datetime.utcnow()
            message = {
                "chat_id": chat_id,
                "sender_id": sender_id,
                "content": content,
                "message_type": message_type,
                "file": file,
                "ai_enabled": ai_enabled,
                "status": UserMessageStatus.SENT,
                "reactions": [],
                "reply_to": reply_to,
                "created_at": now,
                "edited_at": None,
            }
            
            result = await messages_col.insert_one(message)
            message["_id"] = result.inserted_id
            message["id"] = str(result.inserted_id)
            
            # Update chat with last message
            # For AI messages, increment unread for all participants
            # For user messages, increment unread for the other user only
            unread_count = chat.get("unread_count", {})
            
            if is_ai_sender:
                # AI message - increment unread for all participants
                for participant in chat["participants"]:
                    unread_count[participant] = unread_count.get(participant, 0) + 1
                recipient_id = None  # AI doesn't have a single recipient
            else:
                # User message - increment unread for other user
                other_user_id = [p for p in chat["participants"] if p != sender_id][0]
                unread_count[other_user_id] = unread_count.get(other_user_id, 0) + 1
                recipient_id = other_user_id
            
            await chats_col.update_one(
                {"_id": ObjectId(chat_id)},
                {
                    "$set": {
                        "last_message": {
                            "id": str(message["_id"]),
                            "sender_id": sender_id,
                            "content": content[:100],  # Preview
                            "message_type": message_type,
                            "created_at": now,
                        },
                        "last_message_at": now,
                        "unread_count": unread_count,
                        "updated_at": now,
                    }
                }
            )
            
            logger.info(f"Message sent in chat {chat_id} by {sender_id}")
            
            return {
                "id": str(message["_id"]),
                "chat_id": chat_id,
                "sender_id": sender_id,
                "content": content,
                "message_type": message_type,
                "file": file,
                "ai_enabled": ai_enabled,
                "status": UserMessageStatus.SENT,
                "reactions": [],
                "reply_to": reply_to,
                "created_at": now,
                "recipient_id": recipient_id,
                "participants": chat["participants"],  # Include for AI broadcasts
            }
            
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            raise
    
    async def get_messages(
        self,
        chat_id: str,
        user_id: str,
        limit: int = 50,
        before: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get messages from a chat."""
        try:
            chats_col = self._get_chats_collection()
            messages_col = self._get_messages_collection()
            
            # Verify user is participant
            chat = await chats_col.find_one({"_id": ObjectId(chat_id)})
            if not chat or user_id not in chat["participants"]:
                raise ValueError("Chat not found or access denied")
            
            # Build query
            query = {"chat_id": chat_id}
            if before:
                query["_id"] = {"$lt": ObjectId(before)}
            
            # Get messages (newest first, then reverse)
            cursor = messages_col.find(query).sort("created_at", -1).limit(limit)
            messages = await cursor.to_list(length=limit)
            
            # Reverse to get chronological order
            messages.reverse()
            
            results = []
            for msg in messages:
                results.append({
                    "id": str(msg["_id"]),
                    "sender_id": msg["sender_id"],
                    "content": msg["content"],
                    "message_type": msg.get("message_type", "text"),
                    "file": msg.get("file"),
                    "ai_enabled": msg.get("ai_enabled", False),
                    "status": msg.get("status", UserMessageStatus.SENT),
                    "reactions": msg.get("reactions", []),
                    "reply_to": msg.get("reply_to"),
                    "created_at": msg["created_at"],
                    "edited_at": msg.get("edited_at"),
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Error getting messages: {e}")
            return []
    
    async def mark_as_read(
        self,
        chat_id: str,
        user_id: str,
    ) -> bool:
        """Mark all messages in chat as read for user."""
        try:
            chats_col = self._get_chats_collection()
            messages_col = self._get_messages_collection()
            
            # Reset unread count
            await chats_col.update_one(
                {"_id": ObjectId(chat_id)},
                {"$set": {f"unread_count.{user_id}": 0}}
            )
            
            # Update message status for messages from other user
            await messages_col.update_many(
                {
                    "chat_id": chat_id,
                    "sender_id": {"$ne": user_id},
                    "status": {"$ne": UserMessageStatus.READ},
                },
                {"$set": {"status": UserMessageStatus.READ}}
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Error marking messages as read: {e}")
            return False
    
    async def add_reaction(
        self,
        message_id: str,
        user_id: str,
        emoji: str,
    ) -> bool:
        """Add a reaction to a message."""
        try:
            messages_col = self._get_messages_collection()
            
            # Remove existing reaction from this user first
            await messages_col.update_one(
                {"_id": ObjectId(message_id)},
                {"$pull": {"reactions": {"user_id": user_id}}}
            )
            
            # Add new reaction
            await messages_col.update_one(
                {"_id": ObjectId(message_id)},
                {"$push": {"reactions": {"user_id": user_id, "emoji": emoji}}}
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Error adding reaction: {e}")
            return False
    
    async def toggle_ai(
        self,
        chat_id: str,
        user_id: str,
        enabled: bool,
    ) -> bool:
        """Toggle AI assistance for a chat."""
        try:
            chats_col = self._get_chats_collection()
            
            # Verify user is participant
            chat = await chats_col.find_one({"_id": ObjectId(chat_id)})
            if not chat or user_id not in chat["participants"]:
                return False
            
            await chats_col.update_one(
                {"_id": ObjectId(chat_id)},
                {"$set": {"ai_enabled": enabled, "updated_at": datetime.utcnow()}}
            )
            
            logger.info(f"AI {'enabled' if enabled else 'disabled'} for chat {chat_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error toggling AI: {e}")
            return False
    
    async def delete_message(
        self,
        message_id: str,
        user_id: str,
    ) -> bool:
        """Delete a message (soft delete by clearing content)."""
        try:
            messages_col = self._get_messages_collection()
            
            result = await messages_col.update_one(
                {"_id": ObjectId(message_id), "sender_id": user_id},
                {
                    "$set": {
                        "content": "[Message deleted]",
                        "message_type": "deleted",
                        "file": None,
                        "edited_at": datetime.utcnow(),
                    }
                }
            )
            
            return result.modified_count > 0
            
        except Exception as e:
            logger.error(f"Error deleting message: {e}")
            return False
    
    async def get_unread_count(
        self,
        user_id: str,
    ) -> int:
        """Get total unread message count for a user."""
        try:
            chats_col = self._get_chats_collection()
            
            pipeline = [
                {"$match": {"participants": user_id, "is_active": True}},
                {"$project": {"unread": {"$ifNull": [f"$unread_count.{user_id}", 0]}}},
                {"$group": {"_id": None, "total": {"$sum": "$unread"}}}
            ]
            
            result = await chats_col.aggregate(pipeline).to_list(length=1)
            
            return result[0]["total"] if result else 0
            
        except Exception as e:
            logger.error(f"Error getting unread count: {e}")
            return 0
    
    async def update_user_status(
        self,
        user_id: str,
        status: str,  # 'online', 'offline', 'away', 'busy'
    ) -> bool:
        """Update a user's online status."""
        try:
            users_col = self._get_users_collection()
            
            update_data = {
                "status": status,
                "last_seen": datetime.utcnow(),
            }
            
            result = await users_col.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": update_data}
            )
            
            if result.modified_count > 0:
                logger.info(f"Updated user {user_id} status to {status}")
                return True
            return False
            
        except Exception as e:
            logger.error(f"Error updating user status: {e}")
            return False
    
    async def get_connected_user_ids(
        self,
        user_id: str,
    ) -> List[str]:
        """Get list of user IDs that are connected to this user."""
        try:
            connections_col = db.get_db().connections
            
            # Find all accepted connections
            cursor = connections_col.find({
                "$or": [
                    {"from_user_id": user_id, "status": "connected"},
                    {"to_user_id": user_id, "status": "connected"},
                ]
            })
            
            connections = await cursor.to_list(length=500)
            
            connected_ids = []
            for conn in connections:
                if conn["from_user_id"] == user_id:
                    connected_ids.append(conn["to_user_id"])
                else:
                    connected_ids.append(conn["from_user_id"])
            
            return connected_ids
            
        except Exception as e:
            logger.error(f"Error getting connected user IDs: {e}")
            return []


# Singleton instance
user_chat_service = UserChatService()
