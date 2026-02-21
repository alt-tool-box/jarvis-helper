"""Service for managing user connections."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from bson import ObjectId
from config import get_logger
from app.database.connection import db
from app.database.models import ConnectionStatus

logger = get_logger("connections")


class ConnectionsService:
    """Service for user connections/friendships."""
    
    def _get_collection(self):
        """Get the connections collection."""
        return db.get_db().connections
    
    def _get_users_collection(self):
        """Get the users collection."""
        return db.get_db().users
    
    async def search_users(
        self,
        current_user_id: str,
        query: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        Search users by username or email.
        Returns users with their connection status to current user.
        """
        try:
            users_col = self._get_users_collection()
            connections_col = self._get_collection()
            
            # Search by username or email (case-insensitive)
            search_filter = {
                "$and": [
                    {"_id": {"$ne": ObjectId(current_user_id)}},  # Exclude self
                    {"$or": [
                        {"username": {"$regex": query, "$options": "i"}},
                        {"email": {"$regex": query, "$options": "i"}},
                        {"full_name": {"$regex": query, "$options": "i"}},
                    ]}
                ]
            }
            
            cursor = users_col.find(
                search_filter,
                {"hashed_password": 0}  # Exclude password
            ).limit(limit)
            
            users = await cursor.to_list(length=limit)
            
            # Get connection status for each user
            results = []
            for user in users:
                user_id_str = str(user["_id"])
                
                # Check connection status
                connection = await connections_col.find_one({
                    "$or": [
                        {"user_id": current_user_id, "connected_user_id": user_id_str},
                        {"user_id": user_id_str, "connected_user_id": current_user_id},
                    ]
                })
                
                status = ConnectionStatus.NONE
                if connection:
                    if connection["status"] == ConnectionStatus.CONNECTED:
                        status = ConnectionStatus.CONNECTED
                    elif connection["status"] == ConnectionStatus.BLOCKED:
                        status = ConnectionStatus.BLOCKED
                    elif connection["user_id"] == current_user_id:
                        status = ConnectionStatus.PENDING_SENT
                    else:
                        status = ConnectionStatus.PENDING_RECEIVED
                
                results.append({
                    "id": user_id_str,
                    "username": user.get("username"),
                    "email": user.get("email"),
                    "full_name": user.get("full_name"),
                    "avatar_url": user.get("avatar_url"),
                    "connection_status": status,
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching users: {e}")
            return []
    
    async def send_request(
        self,
        user_id: str,
        target_user_id: str,
        message: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send a connection request."""
        try:
            connections_col = self._get_collection()
            
            # Check if connection already exists
            existing = await connections_col.find_one({
                "$or": [
                    {"user_id": user_id, "connected_user_id": target_user_id},
                    {"user_id": target_user_id, "connected_user_id": user_id},
                ]
            })
            
            if existing:
                if existing["status"] == ConnectionStatus.CONNECTED:
                    return {"success": False, "error": "Already connected"}
                elif existing["status"] == ConnectionStatus.BLOCKED:
                    return {"success": False, "error": "Connection blocked"}
                else:
                    return {"success": False, "error": "Request already pending"}
            
            # Create new connection request
            now = datetime.utcnow()
            connection = {
                "user_id": user_id,
                "connected_user_id": target_user_id,
                "status": ConnectionStatus.PENDING_SENT,
                "message": message,
                "created_at": now,
                "updated_at": now,
            }
            
            result = await connections_col.insert_one(connection)
            
            logger.info(f"Connection request sent from {user_id} to {target_user_id}")
            
            return {
                "success": True,
                "connection_id": str(result.inserted_id),
            }
            
        except Exception as e:
            logger.error(f"Error sending connection request: {e}")
            return {"success": False, "error": str(e)}
    
    async def accept_request(
        self,
        user_id: str,
        request_id: str,
    ) -> Dict[str, Any]:
        """Accept a connection request."""
        try:
            connections_col = self._get_collection()
            
            # Find the request where current user is the target
            connection = await connections_col.find_one({
                "_id": ObjectId(request_id),
                "connected_user_id": user_id,
                "status": ConnectionStatus.PENDING_SENT,
            })
            
            if not connection:
                return {"success": False, "error": "Request not found"}
            
            # Update status to connected
            await connections_col.update_one(
                {"_id": ObjectId(request_id)},
                {
                    "$set": {
                        "status": ConnectionStatus.CONNECTED,
                        "updated_at": datetime.utcnow(),
                    }
                }
            )
            
            logger.info(f"Connection accepted: {connection['user_id']} <-> {user_id}")
            
            return {
                "success": True,
                "connected_user_id": connection["user_id"],
            }
            
        except Exception as e:
            logger.error(f"Error accepting connection request: {e}")
            return {"success": False, "error": str(e)}
    
    async def decline_request(
        self,
        user_id: str,
        request_id: str,
    ) -> Dict[str, Any]:
        """Decline a connection request."""
        try:
            connections_col = self._get_collection()
            
            result = await connections_col.delete_one({
                "_id": ObjectId(request_id),
                "connected_user_id": user_id,
                "status": ConnectionStatus.PENDING_SENT,
            })
            
            if result.deleted_count == 0:
                return {"success": False, "error": "Request not found"}
            
            logger.info(f"Connection request {request_id} declined by {user_id}")
            
            return {"success": True}
            
        except Exception as e:
            logger.error(f"Error declining connection request: {e}")
            return {"success": False, "error": str(e)}
    
    async def remove_connection(
        self,
        user_id: str,
        connected_user_id: str,
    ) -> Dict[str, Any]:
        """Remove an existing connection."""
        try:
            connections_col = self._get_collection()
            
            result = await connections_col.delete_one({
                "$or": [
                    {"user_id": user_id, "connected_user_id": connected_user_id},
                    {"user_id": connected_user_id, "connected_user_id": user_id},
                ],
                "status": ConnectionStatus.CONNECTED,
            })
            
            if result.deleted_count == 0:
                return {"success": False, "error": "Connection not found"}
            
            logger.info(f"Connection removed: {user_id} <-> {connected_user_id}")
            
            return {"success": True}
            
        except Exception as e:
            logger.error(f"Error removing connection: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_connections(
        self,
        user_id: str,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get user's connections."""
        try:
            connections_col = self._get_collection()
            users_col = self._get_users_collection()
            
            # Find all connections involving this user
            query = {
                "$or": [
                    {"user_id": user_id},
                    {"connected_user_id": user_id},
                ]
            }
            
            if status:
                query["status"] = status
            
            cursor = connections_col.find(query).sort("updated_at", -1)
            connections = await cursor.to_list(length=100)
            
            results = []
            for conn in connections:
                # Get the other user's ID
                other_user_id = conn["connected_user_id"] if conn["user_id"] == user_id else conn["user_id"]
                
                # Get user details
                other_user = await users_col.find_one(
                    {"_id": ObjectId(other_user_id)},
                    {"hashed_password": 0}
                )
                
                if other_user:
                    # Determine status from current user's perspective
                    display_status = conn["status"]
                    if conn["status"] == ConnectionStatus.PENDING_SENT:
                        if conn["user_id"] == user_id:
                            display_status = ConnectionStatus.PENDING_SENT
                        else:
                            display_status = ConnectionStatus.PENDING_RECEIVED
                    
                    results.append({
                        "id": str(conn["_id"]),
                        "user": {
                            "id": str(other_user["_id"]),
                            "username": other_user.get("username"),
                            "email": other_user.get("email"),
                            "full_name": other_user.get("full_name"),
                            "avatar_url": other_user.get("avatar_url"),
                            "status": other_user.get("status", "offline"),
                            "last_seen": other_user.get("last_seen"),
                        },
                        "status": display_status,
                        "message": conn.get("message"),
                        "created_at": conn["created_at"],
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Error getting connections: {e}")
            return []
    
    async def get_pending_requests(
        self,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """Get pending connection requests for a user."""
        try:
            connections_col = self._get_collection()
            users_col = self._get_users_collection()
            
            # Find requests where this user is the target
            cursor = connections_col.find({
                "connected_user_id": user_id,
                "status": ConnectionStatus.PENDING_SENT,
            }).sort("created_at", -1)
            
            requests = await cursor.to_list(length=50)
            
            results = []
            for req in requests:
                # Get requester's details
                requester = await users_col.find_one(
                    {"_id": ObjectId(req["user_id"])},
                    {"hashed_password": 0}
                )
                
                if requester:
                    results.append({
                        "id": str(req["_id"]),
                        "from_user": {
                            "id": str(requester["_id"]),
                            "username": requester.get("username"),
                            "email": requester.get("email"),
                            "full_name": requester.get("full_name"),
                            "avatar_url": requester.get("avatar_url"),
                        },
                        "message": req.get("message"),
                        "created_at": req["created_at"],
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Error getting pending requests: {e}")
            return []
    
    async def are_connected(
        self,
        user_id_1: str,
        user_id_2: str,
    ) -> bool:
        """Check if two users are connected."""
        try:
            connections_col = self._get_collection()
            
            connection = await connections_col.find_one({
                "$or": [
                    {"user_id": user_id_1, "connected_user_id": user_id_2},
                    {"user_id": user_id_2, "connected_user_id": user_id_1},
                ],
                "status": ConnectionStatus.CONNECTED,
            })
            
            return connection is not None
            
        except Exception as e:
            logger.error(f"Error checking connection: {e}")
            return False


# Singleton instance
connections_service = ConnectionsService()
