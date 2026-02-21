"""Service for managing email chat history in MongoDB."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from bson import ObjectId
from config import get_logger
from app.database.connection import db

logger = get_logger("email_chat")


class EmailChatService:
    """Service for storing and retrieving email chat history."""
    
    def __init__(self):
        self._cache: Dict[str, Dict] = {}  # Cache by email_id
    
    def _get_collection(self):
        """Get the email_chats collection."""
        return db.get_db().email_chats
    
    def _cache_key(self, user_id: str, email_id: str) -> str:
        """Generate cache key."""
        return f"{user_id}:{email_id}"
    
    async def get_chat(
        self,
        user_id: str,
        email_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get chat history for a specific email.
        
        Args:
            user_id: Jarvis user ID
            email_id: ID of the email
            
        Returns:
            Chat document or None
        """
        cache_key = self._cache_key(user_id, email_id)
        
        # Check cache first
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        try:
            collection = self._get_collection()
            # Motor operations are async - must await
            chat = await collection.find_one({
                "user_id": user_id,
                "email_id": email_id,
            })
            
            if chat:
                chat["id"] = str(chat.pop("_id"))
                self._cache[cache_key] = chat
                return chat
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching email chat: {e}")
            return None
    
    async def add_message(
        self,
        user_id: str,
        provider: str,
        email_account: str,
        email_id: str,
        email_subject: str,
        email_from: str,
        user_message: str,
        ai_response: str,
    ) -> Dict[str, Any]:
        """
        Add a message exchange to email chat history.
        Creates new chat if doesn't exist, appends if exists.
        
        Returns:
            Updated chat document
        """
        cache_key = self._cache_key(user_id, email_id)
        now = datetime.utcnow()
        
        try:
            collection = self._get_collection()
            
            # Check if chat exists - Motor operations are async
            existing = await collection.find_one({
                "user_id": user_id,
                "email_id": email_id,
            })
            
            user_msg = {
                "role": "user",
                "content": user_message,
                "timestamp": now,
            }
            
            ai_msg = {
                "role": "assistant",
                "content": ai_response,
                "timestamp": now,
            }
            
            if existing:
                # Append to existing chat - await the update
                await collection.update_one(
                    {"_id": existing["_id"]},
                    {
                        "$push": {
                            "messages": {
                                "$each": [user_msg, ai_msg]
                            }
                        },
                        "$set": {"updated_at": now}
                    }
                )
                
                # Update and return
                existing["messages"].extend([user_msg, ai_msg])
                existing["updated_at"] = now
                existing["id"] = str(existing.pop("_id"))
                self._cache[cache_key] = existing
                return existing
            else:
                # Create new chat - await the insert
                chat_doc = {
                    "user_id": user_id,
                    "provider": provider,
                    "email_account": email_account,
                    "email_id": email_id,
                    "email_subject": email_subject,
                    "email_from": email_from or "",
                    "messages": [user_msg, ai_msg],
                    "created_at": now,
                    "updated_at": now,
                }
                
                result = await collection.insert_one(chat_doc)
                chat_doc["id"] = str(result.inserted_id)
                if "_id" in chat_doc:
                    del chat_doc["_id"]
                
                self._cache[cache_key] = chat_doc
                logger.info(f"Created email chat for email {email_id}")
                return chat_doc
                
        except Exception as e:
            logger.error(f"Error adding message to email chat: {e}")
            raise
    
    async def get_user_chats(
        self,
        user_id: str,
        provider: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get all email chats for a user.
        
        Args:
            user_id: Jarvis user ID
            provider: Optional filter by provider
            limit: Max number of chats to return
            
        Returns:
            List of chat documents
        """
        try:
            collection = self._get_collection()
            
            query = {"user_id": user_id}
            if provider:
                query["provider"] = provider
            
            # Motor cursor needs to_list() to get all results
            cursor = collection.find(query).sort("updated_at", -1).limit(limit)
            chat_list = await cursor.to_list(length=limit)
            
            chats = []
            for chat in chat_list:
                chat["id"] = str(chat.pop("_id"))
                chats.append(chat)
            
            return chats
            
        except Exception as e:
            logger.error(f"Error fetching user email chats: {e}")
            return []
    
    async def delete_chat(
        self,
        user_id: str,
        email_id: str,
    ) -> bool:
        """Delete chat history for an email."""
        cache_key = self._cache_key(user_id, email_id)
        
        try:
            collection = self._get_collection()
            
            # Motor operations are async - must await
            result = await collection.delete_one({
                "user_id": user_id,
                "email_id": email_id,
            })
            
            # Clear cache
            if cache_key in self._cache:
                del self._cache[cache_key]
            
            return result.deleted_count > 0
            
        except Exception as e:
            logger.error(f"Error deleting email chat: {e}")
            return False
    
    async def clear_chat(
        self,
        user_id: str,
        email_id: str,
    ) -> bool:
        """Clear messages but keep the chat document."""
        cache_key = self._cache_key(user_id, email_id)
        
        try:
            collection = self._get_collection()
            
            # Motor operations are async - must await
            result = await collection.update_one(
                {"user_id": user_id, "email_id": email_id},
                {
                    "$set": {
                        "messages": [],
                        "updated_at": datetime.utcnow(),
                    }
                }
            )
            
            # Clear cache
            if cache_key in self._cache:
                del self._cache[cache_key]
            
            return result.modified_count > 0
            
        except Exception as e:
            logger.error(f"Error clearing email chat: {e}")
            return False


# Singleton instance
email_chat_service = EmailChatService()
