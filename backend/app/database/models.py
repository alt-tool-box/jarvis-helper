"""Database models for MongoDB."""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from bson import ObjectId


class PyObjectId(ObjectId):
    """Custom ObjectId type for Pydantic."""
    
    @classmethod
    def __get_validators__(cls):
        yield cls.validate
    
    @classmethod
    def validate(cls, v, handler=None):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)
    
    @classmethod
    def __get_pydantic_json_schema__(cls, field_schema):
        field_schema.update(type="string")


# =====================
# User Models
# =====================

class UserBase(BaseModel):
    """Base user model."""
    email: EmailStr
    username: str
    full_name: Optional[str] = None


class UserCreate(UserBase):
    """User creation model."""
    password: str


class UserLogin(BaseModel):
    """User login model."""
    email: EmailStr
    password: str


class User(UserBase):
    """User database model."""
    id: Optional[str] = Field(default=None, alias="_id")
    hashed_password: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class UserResponse(UserBase):
    """User response model (without password)."""
    id: str
    is_active: bool
    created_at: datetime
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =====================
# File Models
# =====================

class FileAttachment(BaseModel):
    """File attachment metadata (stored in MinIO or legacy format)."""
    # All fields optional for backwards compatibility with old data
    file_id: Optional[str] = None  # MinIO object name
    url: Optional[str] = None  # Public URL to access the file
    filename: Optional[str] = None  # Original filename
    content_type: Optional[str] = None  # MIME type
    size: Optional[int] = None  # File size in bytes
    type: str = "unknown"  # Simplified type: 'image', 'pdf', 'pptx', 'markdown', 'audio'
    # Legacy fields
    name: Optional[str] = None  # Old format filename
    previewUrl: Optional[str] = None  # Old format preview URL


# =====================
# Chat Models
# =====================

class MessageModel(BaseModel):
    """Individual message in a chat."""
    role: str  # 'user' or 'assistant'
    content: str
    file: Optional[dict] = None  # For file attachments (flexible dict for compatibility)
    generated_image: Optional[str] = None  # For generated images (URL or base64)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ChatBase(BaseModel):
    """Base chat model."""
    title: str = "New Chat"


class ChatCreate(ChatBase):
    """Chat creation model."""
    pass


class Chat(ChatBase):
    """Chat database model."""
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str
    messages: List[MessageModel] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class ChatResponse(ChatBase):
    """Chat response model."""
    id: str
    user_id: str
    messages: List[MessageModel] = []
    created_at: datetime
    updated_at: datetime
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ChatListItem(BaseModel):
    """Chat list item (summary without full messages)."""
    id: str
    title: str
    message_count: int = 0
    last_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =====================
# Token Models
# =====================

class Token(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenData(BaseModel):
    """JWT token payload data."""
    user_id: Optional[str] = None
    email: Optional[str] = None


# =====================
# Message for WebSocket
# =====================

class Message(BaseModel):
    """WebSocket message model."""
    chat_id: str
    role: str
    content: str
    file: Optional[dict] = None  # Flexible dict for file metadata


# =====================
# Settings Models
# =====================

class VoiceSettings(BaseModel):
    """Voice/TTS settings."""
    voice: str = "hi-IN-MadhurNeural"
    speed: str = "+20%"
    pitch: str = "+0Hz"
    auto_play: bool = True


class AppearanceSettings(BaseModel):
    """UI appearance settings."""
    theme: str = "dark"
    show_timestamps: bool = False
    font_size: str = "medium"
    # Profile settings
    avatar_url: Optional[str] = None
    display_name: Optional[str] = None
    bio: Optional[str] = None


class ModelSettings(BaseModel):
    """AI model configuration."""
    # Chat model
    ollama_model: str = "deepseek-r1:14b"
    ollama_base_url: str = "http://localhost:11434"
    # Vision model
    vision_model: str = "moondream"
    # Embedding model
    embedding_model: str = "nomic-embed-text"
    # Image generation
    image_model: str = "stabilityai/sdxl-turbo"
    image_width: int = 1024
    image_height: int = 1024
    image_steps: int = 6
    # Whisper
    whisper_model: str = "tiny"


class ServerSettings(BaseModel):
    """Server configuration."""
    websocket_host: str = "localhost"
    websocket_port: int = 8765
    http_host: str = "0.0.0.0"
    http_port: int = 8000


class StorageSettings(BaseModel):
    """MinIO storage configuration."""
    minio_endpoint: str = "127.0.0.1:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "jarvis-files"
    minio_secure: bool = False


class Settings(BaseModel):
    """Complete application settings."""
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str  # Settings are per-user
    voice: VoiceSettings = Field(default_factory=VoiceSettings)
    appearance: AppearanceSettings = Field(default_factory=AppearanceSettings)
    models: ModelSettings = Field(default_factory=ModelSettings)
    server: ServerSettings = Field(default_factory=ServerSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class SettingsUpdate(BaseModel):
    """Settings update model - all fields optional."""
    voice: Optional[VoiceSettings] = None
    appearance: Optional[AppearanceSettings] = None
    models: Optional[ModelSettings] = None
    server: Optional[ServerSettings] = None
    storage: Optional[StorageSettings] = None


class SettingsResponse(BaseModel):
    """Settings response model."""
    id: str
    user_id: str
    voice: VoiceSettings
    appearance: AppearanceSettings
    models: ModelSettings
    server: ServerSettings
    storage: StorageSettings
    created_at: datetime
    updated_at: datetime

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =====================
# Email Credentials Models
# =====================

class EmailCredentials(BaseModel):
    """Stored email credentials (password encrypted)."""
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str  # Jarvis user ID
    provider: str  # 'gmail' or 'outlook'
    email: str  # Email address
    encrypted_password: str  # Encrypted app password/token
    is_active: bool = True
    last_used: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class EmailCredentialsCreate(BaseModel):
    """Create email credentials request."""
    provider: str  # 'gmail' or 'outlook'
    email: str  # Email address
    password: str  # Plain password (will be encrypted)


class EmailCredentialsResponse(BaseModel):
    """Email credentials response (no password)."""
    id: str
    provider: str
    email: str
    is_active: bool
    last_used: Optional[datetime] = None
    created_at: datetime

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =====================
# Email Chat Models
# =====================

class EmailChatMessage(BaseModel):
    """Single message in email chat."""
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class EmailChat(BaseModel):
    """Chat history for a specific email."""
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str  # Jarvis user ID
    provider: str  # 'gmail' or 'outlook'
    email_account: str  # Which email account (user's gmail/outlook address)
    email_id: str  # ID of the email being discussed
    email_subject: str  # Subject of the email for reference
    email_from: Optional[str] = None  # Sender for reference
    messages: List[EmailChatMessage] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class EmailChatCreate(BaseModel):
    """Create/update email chat request."""
    provider: str
    email_account: str
    email_id: str
    email_subject: str
    email_from: Optional[str] = None
    message: str  # User's question
    response: str  # AI's response


class EmailChatResponse(BaseModel):
    """Email chat response."""
    id: str
    email_id: str
    email_subject: str
    messages: List[EmailChatMessage]
    created_at: datetime
    updated_at: datetime

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =====================
# Social Chat Models
# =====================

class UserProfile(BaseModel):
    """Extended user profile for social features."""
    id: str
    username: str
    email: str
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    status: str = "offline"  # 'online', 'offline', 'away', 'busy'
    last_seen: Optional[datetime] = None
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ConnectionStatus:
    """Connection status constants."""
    NONE = "none"
    PENDING_SENT = "pending_sent"
    PENDING_RECEIVED = "pending_received"
    CONNECTED = "connected"
    BLOCKED = "blocked"


class Connection(BaseModel):
    """User connection/friendship model."""
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str  # User who initiated
    connected_user_id: str  # User being connected to
    status: str = ConnectionStatus.PENDING_SENT  # Connection status
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class ConnectionRequest(BaseModel):
    """Connection request model for API."""
    target_user_id: str
    message: Optional[str] = None  # Optional message with request


class ConnectionResponse(BaseModel):
    """Connection response for API."""
    id: str
    user: UserProfile  # The other user in the connection
    status: str
    created_at: datetime
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =====================
# User-to-User Chat Models
# =====================

class UserMessageStatus:
    """Message status constants."""
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"


class UserChatMessage(BaseModel):
    """Message in a user-to-user chat."""
    id: Optional[str] = None
    sender_id: str
    content: str
    message_type: str = "text"  # 'text', 'image', 'file', 'ai_response'
    file: Optional[dict] = None  # File attachment metadata
    ai_enabled: bool = False  # Was AI involved in this message
    status: str = UserMessageStatus.SENT
    reactions: List[dict] = []  # [{user_id: str, emoji: str}]
    reply_to: Optional[str] = None  # ID of message being replied to
    created_at: datetime = Field(default_factory=datetime.utcnow)
    edited_at: Optional[datetime] = None
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class UserChat(BaseModel):
    """Chat room between two users."""
    id: Optional[str] = Field(default=None, alias="_id")
    participants: List[str]  # [user_id_1, user_id_2]
    chat_type: str = "direct"  # 'direct' (1:1) or 'group' (future)
    last_message: Optional[UserChatMessage] = None
    last_message_at: Optional[datetime] = None
    unread_count: dict = {}  # {user_id: count}
    ai_enabled: bool = False  # Is AI assistance enabled for this chat
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class UserChatResponse(BaseModel):
    """User chat response with participant details."""
    id: str
    participant: UserProfile  # The other user (not current user)
    last_message: Optional[UserChatMessage] = None
    last_message_at: Optional[datetime] = None
    unread_count: int = 0
    ai_enabled: bool = False
    created_at: datetime
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class SendUserMessageRequest(BaseModel):
    """Request to send a message in user chat."""
    content: str
    message_type: str = "text"
    file: Optional[dict] = None
    ai_enabled: bool = False  # Include AI in this message
    reply_to: Optional[str] = None


# =====================
# Notification Models
# =====================

class NotificationType:
    """Notification type constants."""
    CONNECTION_REQUEST = "connection_request"
    CONNECTION_ACCEPTED = "connection_accepted"
    NEW_MESSAGE = "new_message"
    MESSAGE_REACTION = "message_reaction"
    AI_MENTION = "ai_mention"
    SYSTEM = "system"


class Notification(BaseModel):
    """User notification model."""
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str  # Recipient user
    type: str  # NotificationType
    title: str
    message: str
    data: dict = {}  # Additional data (sender_id, chat_id, etc.)
    is_read: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}


class NotificationResponse(BaseModel):
    """Notification response for API."""
    id: str
    type: str
    title: str
    message: str
    data: dict
    is_read: bool
    created_at: datetime
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =====================
# User Search Models
# =====================

class UserSearchResult(BaseModel):
    """User search result."""
    id: str
    username: str
    email: str
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    connection_status: str = ConnectionStatus.NONE  # Current connection status with searcher
