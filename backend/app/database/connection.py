"""MongoDB connection management."""

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient
from config import get_logger, MONGODB_URL, DATABASE_NAME

logger = get_logger("database")


class Database:
    """MongoDB database connection manager."""
    
    client: AsyncIOMotorClient = None
    sync_client: MongoClient = None
    
    async def connect(self):
        """Connect to MongoDB."""
        try:
            self.client = AsyncIOMotorClient(MONGODB_URL)
            self.sync_client = MongoClient(MONGODB_URL)
            
            # Test connection
            await self.client.admin.command('ping')
            logger.info(f"✅ Connected to MongoDB: {DATABASE_NAME}")
            
            # Create indexes
            await self._create_indexes()
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to MongoDB: {e}")
            raise
    
    async def disconnect(self):
        """Disconnect from MongoDB."""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")
    
    async def _create_indexes(self):
        """Create database indexes for performance."""
        db = self.client[DATABASE_NAME]
        
        # Users collection indexes
        await db.users.create_index("email", unique=True)
        await db.users.create_index("username", unique=True)
        
        # Chats collection indexes
        await db.chats.create_index("user_id")
        await db.chats.create_index([("user_id", 1), ("updated_at", -1)])
        
        # Messages collection indexes
        await db.messages.create_index("chat_id")
        await db.messages.create_index([("chat_id", 1), ("created_at", 1)])
        
        # Settings collection indexes
        await db.settings.create_index("user_id", unique=True)
        
        # Email credentials collection indexes
        await db.email_credentials.create_index("user_id")
        await db.email_credentials.create_index([("user_id", 1), ("provider", 1), ("email", 1)], unique=True)
        
        # Email chats collection indexes
        await db.email_chats.create_index("user_id")
        await db.email_chats.create_index([("user_id", 1), ("email_id", 1)], unique=True)
        await db.email_chats.create_index([("user_id", 1), ("updated_at", -1)])
        
        # =====================
        # Social Chat Indexes
        # =====================
        
        # Connections collection indexes
        await db.connections.create_index("user_id")
        await db.connections.create_index("connected_user_id")
        await db.connections.create_index([("user_id", 1), ("connected_user_id", 1)], unique=True)
        await db.connections.create_index("status")
        
        # User chats collection indexes
        await db.user_chats.create_index("participants")
        await db.user_chats.create_index([("participants", 1), ("updated_at", -1)])
        
        # User messages collection indexes
        await db.user_messages.create_index("chat_id")
        await db.user_messages.create_index([("chat_id", 1), ("created_at", -1)])
        await db.user_messages.create_index("sender_id")
        
        # Notifications collection indexes
        await db.notifications.create_index("user_id")
        await db.notifications.create_index([("user_id", 1), ("is_read", 1)])
        await db.notifications.create_index([("user_id", 1), ("created_at", -1)])
        
        # User presence/status index
        await db.users.create_index("status")
        await db.users.create_index("last_seen")
        
        logger.info("Database indexes created")
    
    def get_db(self):
        """Get the database instance."""
        return self.client[DATABASE_NAME]
    
    def get_sync_db(self):
        """Get synchronous database instance."""
        return self.sync_client[DATABASE_NAME]


# Global database instance
db = Database()


async def get_database():
    """Dependency to get database instance."""
    return db.get_db()
