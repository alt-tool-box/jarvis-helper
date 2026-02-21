"""Service for managing encrypted email credentials."""

from typing import Optional, List
from datetime import datetime
from bson import ObjectId

from app.database.connection import db
from app.database.models import EmailCredentials, EmailCredentialsResponse
from app.auth.encryption import encrypt_password, decrypt_password
from config import get_logger

logger = get_logger("email_credentials")


def get_collection():
    """Get the email_credentials collection."""
    return db.get_db().email_credentials


class EmailCredentialsService:
    """Service for managing email credentials with encryption."""
    
    def __init__(self):
        self._cache: dict = {}  # Cache decrypted credentials in memory
    
    async def save_credentials(
        self,
        user_id: str,
        provider: str,
        email: str,
        password: str,
    ) -> EmailCredentialsResponse:
        """
        Save or update email credentials for a user.
        Password is encrypted before storage.
        """
        collection = get_collection()
        
        # Encrypt the password
        encrypted_password = encrypt_password(password)
        
        # Check if credentials already exist for this user + provider + email
        existing = await collection.find_one({
            "user_id": user_id,
            "provider": provider,
            "email": email.lower(),
        })
        
        now = datetime.utcnow()
        
        if existing:
            # Update existing credentials
            await collection.update_one(
                {"_id": existing["_id"]},
                {
                    "$set": {
                        "encrypted_password": encrypted_password,
                        "is_active": True,
                        "updated_at": now,
                    }
                }
            )
            cred_id = str(existing["_id"])
            created_at = existing.get("created_at", now)
            logger.info(f"Updated email credentials for {email} ({provider})")
        else:
            # Create new credentials
            doc = {
                "user_id": user_id,
                "provider": provider,
                "email": email.lower(),
                "encrypted_password": encrypted_password,
                "is_active": True,
                "last_used": None,
                "created_at": now,
                "updated_at": now,
            }
            result = await collection.insert_one(doc)
            cred_id = str(result.inserted_id)
            created_at = now
            logger.info(f"Saved new email credentials for {email} ({provider})")
        
        # Update cache
        cache_key = f"{user_id}:{provider}:{email.lower()}"
        self._cache[cache_key] = {
            "email": email.lower(),
            "password": password,  # Store decrypted in cache
            "provider": provider,
        }
        
        return EmailCredentialsResponse(
            id=cred_id,
            provider=provider,
            email=email.lower(),
            is_active=True,
            last_used=None,
            created_at=created_at,
        )
    
    async def get_credentials(
        self,
        user_id: str,
        provider: str,
        email: Optional[str] = None,
    ) -> Optional[dict]:
        """
        Get decrypted email credentials for a user.
        Returns dict with email and password (decrypted).
        """
        # Check cache first
        if email:
            cache_key = f"{user_id}:{provider}:{email.lower()}"
            if cache_key in self._cache:
                logger.debug(f"Cache hit for {email}")
                return self._cache[cache_key]
        
        collection = get_collection()
        
        # Query database
        query = {"user_id": user_id, "provider": provider, "is_active": True}
        if email:
            query["email"] = email.lower()
        
        doc = await collection.find_one(query)
        
        if not doc:
            return None
        
        # Decrypt password
        try:
            decrypted_password = decrypt_password(doc["encrypted_password"])
        except ValueError as e:
            logger.error(f"Failed to decrypt password: {e}")
            return None
        
        # Update cache
        cache_key = f"{user_id}:{provider}:{doc['email']}"
        result = {
            "email": doc["email"],
            "password": decrypted_password,
            "provider": provider,
        }
        self._cache[cache_key] = result
        
        # Update last_used timestamp
        await collection.update_one(
            {"_id": doc["_id"]},
            {"$set": {"last_used": datetime.utcnow()}}
        )
        
        return result
    
    async def get_all_credentials(self, user_id: str) -> List[EmailCredentialsResponse]:
        """Get all saved email accounts for a user (no passwords)."""
        collection = get_collection()
        
        cursor = collection.find({
            "user_id": user_id,
            "is_active": True,
        })
        
        results = []
        async for doc in cursor:
            results.append(EmailCredentialsResponse(
                id=str(doc["_id"]),
                provider=doc["provider"],
                email=doc["email"],
                is_active=doc["is_active"],
                last_used=doc.get("last_used"),
                created_at=doc["created_at"],
            ))
        
        return results
    
    async def delete_credentials(
        self,
        user_id: str,
        credential_id: str,
    ) -> bool:
        """Delete (soft delete) email credentials."""
        collection = get_collection()
        
        result = await collection.update_one(
            {
                "_id": ObjectId(credential_id),
                "user_id": user_id,
            },
            {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
        )
        
        if result.modified_count > 0:
            # Clear from cache
            doc = await collection.find_one({"_id": ObjectId(credential_id)})
            if doc:
                cache_key = f"{user_id}:{doc['provider']}:{doc['email']}"
                self._cache.pop(cache_key, None)
            logger.info(f"Deleted email credentials {credential_id}")
            return True
        
        return False
    
    async def has_credentials(self, user_id: str, provider: str) -> bool:
        """Check if user has saved credentials for a provider."""
        collection = get_collection()
        
        count = await collection.count_documents({
            "user_id": user_id,
            "provider": provider,
            "is_active": True,
        })
        return count > 0
    
    def clear_cache(self, user_id: str = None):
        """Clear credential cache."""
        if user_id:
            keys_to_delete = [k for k in self._cache if k.startswith(f"{user_id}:")]
            for k in keys_to_delete:
                del self._cache[k]
        else:
            self._cache.clear()


# Singleton instance
email_credentials_service = EmailCredentialsService()
