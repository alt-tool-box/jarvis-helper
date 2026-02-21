"""Service for managing user notifications."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from bson import ObjectId
from config import get_logger
from app.database.connection import db
from app.database.models import NotificationType

logger = get_logger("notifications")


class NotificationService:
    """Service for user notifications."""
    
    def _get_collection(self):
        """Get the notifications collection."""
        return db.get_db().notifications
    
    async def create(
        self,
        user_id: str,
        notification_type: str,
        title: str,
        message: str,
        data: Optional[dict] = None,
    ) -> Dict[str, Any]:
        """Create a new notification."""
        try:
            collection = self._get_collection()
            
            now = datetime.utcnow()
            notification = {
                "user_id": user_id,
                "type": notification_type,
                "title": title,
                "message": message,
                "data": data or {},
                "is_read": False,
                "created_at": now,
            }
            
            result = await collection.insert_one(notification)
            notification["_id"] = result.inserted_id
            
            logger.info(f"Notification created for {user_id}: {notification_type}")
            
            return {
                "id": str(notification["_id"]),
                "type": notification_type,
                "title": title,
                "message": message,
                "data": data or {},
                "is_read": False,
                "created_at": now,
            }
            
        except Exception as e:
            logger.error(f"Error creating notification: {e}")
            raise
    
    async def get_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get notifications for a user."""
        try:
            collection = self._get_collection()
            
            query = {"user_id": user_id}
            if unread_only:
                query["is_read"] = False
            
            cursor = collection.find(query).sort("created_at", -1).limit(limit)
            notifications = await cursor.to_list(length=limit)
            
            results = []
            for notif in notifications:
                results.append({
                    "id": str(notif["_id"]),
                    "type": notif["type"],
                    "title": notif["title"],
                    "message": notif["message"],
                    "data": notif.get("data", {}),
                    "is_read": notif["is_read"],
                    "created_at": notif["created_at"],
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Error getting notifications: {e}")
            return []
    
    async def mark_as_read(
        self,
        user_id: str,
        notification_id: str,
    ) -> bool:
        """Mark a notification as read."""
        try:
            collection = self._get_collection()
            
            result = await collection.update_one(
                {"_id": ObjectId(notification_id), "user_id": user_id},
                {"$set": {"is_read": True}}
            )
            
            return result.modified_count > 0
            
        except Exception as e:
            logger.error(f"Error marking notification as read: {e}")
            return False
    
    async def mark_all_as_read(
        self,
        user_id: str,
    ) -> int:
        """Mark all notifications as read for a user."""
        try:
            collection = self._get_collection()
            
            result = await collection.update_many(
                {"user_id": user_id, "is_read": False},
                {"$set": {"is_read": True}}
            )
            
            return result.modified_count
            
        except Exception as e:
            logger.error(f"Error marking all notifications as read: {e}")
            return 0
    
    async def delete_notification(
        self,
        user_id: str,
        notification_id: str,
    ) -> bool:
        """Delete a notification."""
        try:
            collection = self._get_collection()
            
            result = await collection.delete_one(
                {"_id": ObjectId(notification_id), "user_id": user_id}
            )
            
            return result.deleted_count > 0
            
        except Exception as e:
            logger.error(f"Error deleting notification: {e}")
            return False
    
    async def get_unread_count(
        self,
        user_id: str,
    ) -> int:
        """Get unread notification count for a user."""
        try:
            collection = self._get_collection()
            
            count = await collection.count_documents({
                "user_id": user_id,
                "is_read": False,
            })
            
            return count
            
        except Exception as e:
            logger.error(f"Error getting unread count: {e}")
            return 0
    
    async def clear_old_notifications(
        self,
        user_id: str,
        days: int = 30,
    ) -> int:
        """Delete notifications older than specified days."""
        try:
            collection = self._get_collection()
            
            from datetime import timedelta
            cutoff = datetime.utcnow() - timedelta(days=days)
            
            result = await collection.delete_many({
                "user_id": user_id,
                "created_at": {"$lt": cutoff},
                "is_read": True,  # Only delete read notifications
            })
            
            return result.deleted_count
            
        except Exception as e:
            logger.error(f"Error clearing old notifications: {e}")
            return 0
    
    # Helper methods for creating specific notification types
    
    async def notify_connection_request(
        self,
        to_user_id: str,
        from_user_name: str,
        from_user_id: str,
        request_id: str,
    ) -> Dict[str, Any]:
        """Create a connection request notification."""
        return await self.create(
            user_id=to_user_id,
            notification_type=NotificationType.CONNECTION_REQUEST,
            title="New Connection Request",
            message=f"{from_user_name} wants to connect with you",
            data={
                "from_user_id": from_user_id,
                "from_user_name": from_user_name,
                "request_id": request_id,
            },
        )
    
    async def notify_connection_accepted(
        self,
        to_user_id: str,
        by_user_name: str,
        by_user_id: str,
    ) -> Dict[str, Any]:
        """Create a connection accepted notification."""
        return await self.create(
            user_id=to_user_id,
            notification_type=NotificationType.CONNECTION_ACCEPTED,
            title="Connection Accepted",
            message=f"{by_user_name} accepted your connection request",
            data={
                "by_user_id": by_user_id,
                "by_user_name": by_user_name,
            },
        )
    
    async def notify_new_message(
        self,
        to_user_id: str,
        from_user_name: str,
        from_user_id: str,
        chat_id: str,
        message_preview: str,
    ) -> Dict[str, Any]:
        """Create a new message notification."""
        return await self.create(
            user_id=to_user_id,
            notification_type=NotificationType.NEW_MESSAGE,
            title=f"New message from {from_user_name}",
            message=message_preview[:100],
            data={
                "from_user_id": from_user_id,
                "from_user_name": from_user_name,
                "chat_id": chat_id,
            },
        )


# Singleton instance
notification_service = NotificationService()
