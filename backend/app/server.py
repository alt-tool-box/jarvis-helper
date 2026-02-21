"""WebSocket and HTTP server for Jarvis AI Assistant."""

import json
import asyncio
import traceback
import re
from datetime import datetime
from typing import Set, Dict, Any
import websockets


def json_serializer(obj: Any) -> str:
    """Custom JSON serializer for objects not serializable by default json code."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def serialize_message(data: dict) -> str:
    """Serialize a message dict to JSON, handling datetime objects."""
    return json.dumps(data, default=json_serializer)
from websockets.server import WebSocketServerProtocol
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
import uvicorn
from contextlib import asynccontextmanager
from config import WEBSOCKET_HOST, WEBSOCKET_PORT, HTTP_PORT, VISION_MODEL, get_logger
from app.agent import jarvis_agent
from app.voice import voice_synthesizer
from app.tools.vision import image_analyzer
from app.tools.file_processor import file_processor
from app.tools.image_generator import image_generator
from app.database.connection import db
from app.database.settings_service import settings_service
from app.routes import auth_router, chats_router, files_router, settings_router, emails_router
from app.routes.social import router as social_router
from app.routes.chats import add_message_to_chat, get_chat_history
from app.database.user_chat_service import user_chat_service
from app.database.notification_service import notification_service
from app.database.connections_service import connections_service
from app.auth import get_current_user_ws
from app.storage import storage_client

# Setup logger
logger = get_logger("server")


def strip_urls_for_speech(text: str) -> str:
    """
    Remove URLs from text for natural TTS speech.
    URLs are kept in the UI display but stripped from audio synthesis.
    
    Examples:
        "Check out https://example.com for more" -> "Check out the link for more"
        "Source: https://bbc.com/news" -> "Source: the link"
        "(https://example.com)" -> ""
    """
    # Replace URLs in parentheses with empty string
    text = re.sub(r'\s*\(https?://[^\s\)]+\)\s*', ' ', text)
    
    # Replace "URL: https://..." patterns
    text = re.sub(r'URL:\s*https?://[^\s]+', '', text, flags=re.IGNORECASE)
    
    # Replace standalone URLs with "the link" or remove them
    text = re.sub(r'https?://[^\s\]\)]+', '', text)
    
    # Clean up extra whitespace
    text = re.sub(r'\s{2,}', ' ', text)
    text = re.sub(r'\s+([.,!?])', r'\1', text)
    
    return text.strip()


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events."""
    # Startup
    await db.connect()
    logger.info("✅ Database connected")
    
    # Initialize settings service with database
    settings_service.set_db(db.get_db())
    logger.info("✅ Settings service initialized")
    
    # Connect to MinIO
    if storage_client.connect():
        logger.info("✅ MinIO storage connected")
    else:
        logger.warning("⚠️ MinIO storage not available")
    
    yield
    # Shutdown
    await db.disconnect()
    logger.info("Database disconnected")


app = FastAPI(title="Jarvis AI Assistant API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(chats_router)
app.include_router(files_router)
app.include_router(settings_router)
app.include_router(emails_router)
app.include_router(social_router)


class ChatRequest(BaseModel):
    message: str
    voice_mode: bool = False


class ChatResponse(BaseModel):
    response: str
    audio: str = None
    status: str = "success"


class TTSRequest(BaseModel):
    text: str
    voice_id: str = None


class ImageAnalysisRequest(BaseModel):
    image: str  # Base64 encoded image
    prompt: str = None


class FileAnalysisRequest(BaseModel):
    file: str  # Base64 encoded file
    filename: str = ""
    prompt: str = None


class ImageGenerationRequest(BaseModel):
    prompt: str  # Text description of image to generate
    negative_prompt: str = None
    width: int = 1024  # SDXL native resolution
    height: int = 1024
    steps: int = 6  # More steps = better quality


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "jarvis-ai",
        "voice_enabled": voice_synthesizer.is_enabled,
        "vision_enabled": image_analyzer.check_model(),
        "vision_model": VISION_MODEL,
        "image_generation_enabled": image_generator.is_available(),
        "storage_enabled": storage_client.is_connected,
    }


@app.post("/analyze-image")
async def analyze_image(request: ImageAnalysisRequest):
    """Analyze an uploaded image using vision model."""
    try:
        result = await image_analyzer.analyze(request.image, request.prompt)
        return {"analysis": result, "status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze-file")
async def analyze_file(request: FileAnalysisRequest):
    """Analyze an uploaded file (PDF, PPTX, Markdown, Audio)."""
    try:
        result = await file_processor.process_file(
            request.file, 
            request.filename, 
            request.prompt
        )
        
        # If it's an image, delegate to image analyzer
        if result.get('type') == 'image' and result.get('raw_data'):
            analysis = await image_analyzer.analyze(result['raw_data'], request.prompt)
            return {"analysis": analysis, "type": "image", "status": "success"}
        
        return {
            "analysis": result.get('analysis', 'Unable to analyze file'),
            "type": result.get('type', 'unknown'),
            "content": result.get('content'),
            "status": "success"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate-image")
async def generate_image(request: ImageGenerationRequest):
    """Generate an image from a text prompt using Stable Diffusion."""
    try:
        if not image_generator.is_available():
            raise HTTPException(
                status_code=503, 
                detail="Image generation not available. Install: pip install diffusers transformers accelerate"
            )
        
        result = await image_generator.generate(
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            width=request.width,
            height=request.height,
            steps=request.steps,
        )
        
        if result["status"] == "error":
            raise HTTPException(status_code=500, detail=result["message"])
        
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tts")
async def text_to_speech(request: TTSRequest):
    if not voice_synthesizer.is_enabled:
        raise HTTPException(status_code=503, detail="Voice synthesis not available")
    
    audio_bytes = voice_synthesizer.synthesize(request.text, request.voice_id)
    if audio_bytes:
        return Response(content=audio_bytes, media_type="audio/mpeg")
    else:
        raise HTTPException(status_code=500, detail="Failed to generate audio")


@app.get("/voices")
async def list_voices():
    if not voice_synthesizer.is_enabled:
        return {"voices": [], "enabled": False}
    
    return {"voices": voice_synthesizer.list_voices(), "enabled": True}


class WebSocketServer:
    """WebSocket server for real-time chat communication with authentication."""
    
    def __init__(self):
        self.connections: Dict[str, Set[WebSocketServerProtocol]] = {}  # user_id -> connections
        self.connection_users: Dict[WebSocketServerProtocol, dict] = {}  # websocket -> user info
    
    async def handler(self, websocket: WebSocketServerProtocol):
        """Handle WebSocket connections with authentication."""
        user = None
        
        try:
            # Wait for authentication message
            auth_message = await asyncio.wait_for(websocket.recv(), timeout=30.0)
            auth_data = json.loads(auth_message)
            
            if auth_data.get("type") != "auth":
                await websocket.send(json.dumps({
                    "type": "error",
                    "message": "First message must be authentication"
                }))
                return
            
            token = auth_data.get("token")
            if not token:
                await websocket.send(json.dumps({
                    "type": "auth_error",
                    "message": "No token provided"
                }))
                return
            
            # Verify token
            user = get_current_user_ws(token)
            if not user:
                await websocket.send(json.dumps({
                    "type": "auth_error",
                    "message": "Invalid or expired token"
                }))
                return
            
            # Store connection
            user_id = user["user_id"]
            if user_id not in self.connections:
                self.connections[user_id] = set()
            self.connections[user_id].add(websocket)
            self.connection_users[websocket] = user
            
            logger.info(f"Client authenticated: {user['email']} ({len(self.connection_users)} total)")
            
            # Set user status to online and broadcast
            await self.update_user_status(user_id, "online")
            
            # Send auth success
            await websocket.send(json.dumps({
                "type": "auth_success",
                "user_id": user_id,
                "voice_enabled": voice_synthesizer.is_enabled,
                "vision_enabled": image_analyzer.check_model(),
                "image_generation_enabled": image_generator.is_available()
            }))
            
            # Process messages
            async for message in websocket:
                await self.process_message(websocket, message, user)
                
        except asyncio.TimeoutError:
            await websocket.send(json.dumps({
                "type": "error",
                "message": "Authentication timeout"
            }))
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"Client disconnected: {user['email'] if user else 'unauthenticated'}")
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
        finally:
            # Cleanup connection
            if user and user["user_id"] in self.connections:
                self.connections[user["user_id"]].discard(websocket)
                if not self.connections[user["user_id"]]:
                    del self.connections[user["user_id"]]
                    # Set user offline when all connections are closed
                    await self.update_user_status(user["user_id"], "offline")
            self.connection_users.pop(websocket, None)
    
    async def process_message(self, websocket: WebSocketServerProtocol, message: str, user: dict):
        """Process incoming WebSocket messages."""
        try:
            data = json.loads(message)
            msg_type = data.get("type", "chat")
            chat_id = data.get("chat_id")
            user_id = user["user_id"]
            
            # Fetch user settings for personalized experience
            user_settings = await settings_service.get_user_settings(user_id)
            voice_settings = user_settings.get("voice", {})
            model_settings = user_settings.get("models", {})
            
            if msg_type == "chat":
                user_message = data.get("message", "")
                voice_mode = data.get("voice_mode", False)
                file_info = data.get("file")
                
                if not chat_id:
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": "chat_id is required"
                    }))
                    return
                
                await websocket.send(json.dumps({
                    "type": "status",
                    "status": "processing",
                    "message": "Processing..."
                }))
                
                # Save user message to database
                await add_message_to_chat(chat_id, user_id, {
                    "role": "user",
                    "content": user_message,
                    "file": file_info
                })
                
                # Get chat history for context
                history = await get_chat_history(chat_id, user_id)
                
                # Get response from agent (with history context, voice mode awareness, and user's model settings)
                response = await jarvis_agent.chat(
                    user_message, 
                    history=history, 
                    voice_mode=voice_mode,
                    model_settings=model_settings
                )
                
                # Save assistant response to database
                await add_message_to_chat(chat_id, user_id, {
                    "role": "assistant",
                    "content": response
                })
                
                audio = None
                if voice_mode and voice_synthesizer.is_enabled:
                    # Strip URLs from text for natural speech (URLs will still show in UI)
                    speakable_text = strip_urls_for_speech(response)
                    # Use user's voice settings
                    audio = voice_synthesizer.synthesize_base64(speakable_text, voice_settings=voice_settings)
                
                await websocket.send(json.dumps({
                    "type": "response",
                    "message": response,
                    "chat_id": chat_id,
                    "audio": audio,
                    "status": "complete"
                }))
                
            elif msg_type == "analyze_image":
                image_data = data.get("image", "")
                prompt = data.get("prompt", None)
                voice_mode = data.get("voice_mode", False)
                file_info = data.get("file_info")  # MinIO file metadata
                
                await websocket.send(json.dumps({
                    "type": "status",
                    "status": "processing",
                    "message": "Analyzing image... 🔍"
                }))
                
                # If image_data is a URL (from MinIO), download it first
                if image_data.startswith('http'):
                    import httpx
                    import base64
                    async with httpx.AsyncClient() as client:
                        response = await client.get(image_data)
                        if response.status_code == 200:
                            image_bytes = response.content
                            image_data = f"data:image/jpeg;base64,{base64.b64encode(image_bytes).decode()}"
                        else:
                            raise Exception(f"Failed to download image: {response.status_code}")
                
                analysis = await image_analyzer.analyze(image_data, prompt)
                
                # Save to chat if chat_id provided
                if chat_id:
                    await add_message_to_chat(chat_id, user_id, {
                        "role": "user",
                        "content": prompt or "Analyze this image",
                        "file": file_info or {"type": "image"}
                    })
                    await add_message_to_chat(chat_id, user_id, {
                        "role": "assistant",
                        "content": analysis
                    })
                
                audio = None
                if voice_mode and voice_synthesizer.is_enabled:
                    audio = voice_synthesizer.synthesize_base64(analysis, voice_settings=voice_settings)
                
                await websocket.send(json.dumps({
                    "type": "response",
                    "message": analysis,
                    "chat_id": chat_id,
                    "audio": audio,
                    "status": "complete"
                }))
            
            elif msg_type == "analyze_file":
                file_data = data.get("file", "")
                filename = data.get("filename", "")
                prompt = data.get("prompt", None)
                voice_mode = data.get("voice_mode", False)
                file_info = data.get("file_info")  # MinIO file metadata
                
                # Determine file type for status message
                file_ext = filename.split('.')[-1].lower() if '.' in filename else 'file'
                status_messages = {
                    'pdf': 'Analyzing PDF document... 📄',
                    'pptx': 'Analyzing PowerPoint presentation... 📊',
                    'ppt': 'Analyzing PowerPoint presentation... 📊',
                    'md': 'Analyzing Markdown document... 📝',
                    'markdown': 'Analyzing Markdown document... 📝',
                    'mp3': 'Transcribing audio... 🎵',
                    'wav': 'Transcribing audio... 🎵',
                    'ogg': 'Transcribing audio... 🎵',
                    'm4a': 'Transcribing audio... 🎵',
                    'webm': 'Transcribing audio... 🎵',
                }
                status_msg = status_messages.get(file_ext, f'Processing {file_ext} file... 📁')
                
                await websocket.send(json.dumps({
                    "type": "status",
                    "status": "processing",
                    "message": status_msg
                }))
                
                # If file_data is a URL (from MinIO), download it first
                if file_data.startswith('http'):
                    import httpx
                    import base64
                    logger.info(f"Downloading file from MinIO: {filename}")
                    async with httpx.AsyncClient(timeout=60.0) as client:
                        response = await client.get(file_data)
                        if response.status_code == 200:
                            file_bytes = response.content
                            logger.info(f"Downloaded {len(file_bytes)} bytes for {filename}")
                            # Convert to base64 for processing
                            file_data = base64.b64encode(file_bytes).decode()
                        else:
                            raise Exception(f"Failed to download file: {response.status_code}")
                else:
                    file_size_mb = len(file_data) / (1024 * 1024)
                    logger.info(f"File upload received: {filename} ({file_size_mb:.2f}MB base64)")
                
                result = await file_processor.process_file(file_data, filename, prompt)
                
                # If it's an image, delegate to image analyzer
                if result.get('type') == 'image' and result.get('raw_data'):
                    analysis = await image_analyzer.analyze(result['raw_data'], prompt)
                else:
                    analysis = result.get('analysis', 'Unable to analyze file')
                
                # Save to chat if chat_id provided
                if chat_id:
                    await add_message_to_chat(chat_id, user_id, {
                        "role": "user",
                        "content": prompt or f"Analyze this {file_ext} file",
                        "file": file_info or {"type": result.get('type', 'unknown'), "name": filename}
                    })
                    await add_message_to_chat(chat_id, user_id, {
                        "role": "assistant",
                        "content": analysis
                    })
                
                audio = None
                if voice_mode and voice_synthesizer.is_enabled:
                    audio = voice_synthesizer.synthesize_base64(analysis, voice_settings=voice_settings)
                
                await websocket.send(json.dumps({
                    "type": "response",
                    "message": analysis,
                    "chat_id": chat_id,
                    "file_type": result.get('type', 'unknown'),
                    "audio": audio,
                    "status": "complete"
                }))
                
            elif msg_type == "generate_image":
                prompt = data.get("prompt", "")
                negative_prompt = data.get("negative_prompt", None)
                # Use request values if provided, otherwise use user's model settings
                width = data.get("width") or model_settings.get("image_width", 1024)
                height = data.get("height") or model_settings.get("image_height", 1024)
                steps = data.get("steps") or model_settings.get("image_steps", 6)
                
                if not image_generator.is_available():
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": "Image generation not available. Install: pip install diffusers transformers accelerate"
                    }))
                    return
                
                await websocket.send(json.dumps({
                    "type": "status",
                    "status": "processing",
                    "message": "🎨 Generating image... (this may take a moment)"
                }))
                
                # Use user's model settings for image generation
                result = await image_generator.generate(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    width=width,
                    height=height,
                    steps=steps,
                    model_settings=model_settings,
                )
                
                if result["status"] == "success":
                    # Upload generated image to MinIO
                    image_url = None
                    try:
                        import uuid
                        from datetime import datetime
                        
                        # Generate unique filename
                        timestamp = datetime.now().strftime("%Y/%m/%d")
                        unique_id = uuid.uuid4().hex[:12]
                        filename = f"generated_{unique_id}.png"
                        object_name = f"user_{user_id}/{timestamp}/{filename}"
                        
                        # Upload base64 image to MinIO
                        upload_result = storage_client.upload_base64(
                            base64_data=result["image"],
                            filename=filename,
                            user_id=user_id,
                        )
                        
                        if upload_result.success:
                            image_url = upload_result.url
                            logger.info(f"Generated image saved to MinIO: {image_url}")
                        else:
                            logger.error(f"Failed to save generated image: {upload_result.error}")
                    except Exception as e:
                        logger.error(f"Error saving generated image to MinIO: {e}")
                    
                    # Save to chat if chat_id provided
                    if chat_id:
                        await add_message_to_chat(chat_id, user_id, {
                            "role": "user",
                            "content": f"/imagine {prompt}"
                        })
                        await add_message_to_chat(chat_id, user_id, {
                            "role": "assistant",
                            "content": f"🎨 Generated: \"{prompt}\"",
                            "generated_image": image_url or f"data:image/png;base64,{result['image'][:50]}..."  # Store URL or truncated base64
                        })
                    
                    await websocket.send(json.dumps({
                        "type": "image_generated",
                        "image": result["image"],  # Still send base64 for immediate display
                        "image_url": image_url,  # Also send URL for persistence
                        "prompt": result["prompt"],
                        "chat_id": chat_id,
                        "width": result["width"],
                        "height": result["height"],
                        "status": "complete"
                    }))
                else:
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": result.get("message", "Image generation failed")
                }))
                
            # =====================
            # User-to-User Chat Messages
            # =====================
            
            elif msg_type == "user_message":
                # Send message in user-to-user chat
                user_chat_id = data.get("user_chat_id")
                content = data.get("content", "")
                message_type_inner = data.get("message_type", "text")
                file_info = data.get("file")
                ai_enabled = data.get("ai_enabled", False)
                reply_to = data.get("reply_to")
                
                if not user_chat_id or not content:
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": "user_chat_id and content are required"
                    }))
                    return
                
                try:
                    # Send message via service
                    message = await user_chat_service.send_message(
                        chat_id=user_chat_id,
                        sender_id=user_id,
                        content=content,
                        message_type=message_type_inner,
                        file=file_info,
                        ai_enabled=ai_enabled,
                        reply_to=reply_to,
                    )
                    
                    # Send confirmation to sender
                    await websocket.send(serialize_message({
                        "type": "user_message_sent",
                        "message": message,
                        "user_chat_id": user_chat_id,
                    }))
                    
                    # Broadcast to recipient if online
                    recipient_id = message.get("recipient_id")
                    if recipient_id and recipient_id in self.connections:
                        for conn in self.connections[recipient_id]:
                            try:
                                await conn.send(serialize_message({
                                    "type": "user_message_received",
                                    "message": message,
                                    "user_chat_id": user_chat_id,
                                    "from_user": {
                                        "id": user_id,
                                        "username": user.get("username"),
                                    }
                                }))
                            except Exception as e:
                                logger.error(f"Error broadcasting message: {e}")
                    
                    # If AI is enabled, get AI response
                    # AI will respond when ai_enabled is true (with or without @AI prefix)
                    if ai_enabled:
                        # Remove @AI prefix if present
                        ai_prompt = content.replace("@AI", "").strip() if content.startswith("@AI") else content
                        logger.info(f"AI invoked in user chat {user_chat_id}: {ai_prompt[:100]}...")
                        
                        try:
                            ai_response = await jarvis_agent.chat(
                                ai_prompt,
                                history=[],
                                voice_mode=False,
                                model_settings=model_settings,
                            )
                            
                            if not ai_response or ai_response.strip() == "":
                                ai_response = "I couldn't generate a response. Please try again."
                                logger.warning(f"Empty AI response for prompt: {ai_prompt[:50]}...")
                            
                            logger.info(f"AI response generated: {ai_response[:100]}...")
                            
                            # Send AI response as message
                            ai_message = await user_chat_service.send_message(
                                chat_id=user_chat_id,
                                sender_id="ai_assistant",
                                content=ai_response,
                                message_type="ai_response",
                                ai_enabled=True,
                            )
                            
                            # Broadcast AI response to all chat participants
                            participants = ai_message.get("participants", [user_id, recipient_id])
                            for uid in participants:
                                if uid and uid in self.connections:
                                    for conn in self.connections[uid]:
                                        try:
                                            await conn.send(serialize_message({
                                                "type": "ai_response_in_chat",
                                                "message": ai_message,
                                                "user_chat_id": user_chat_id,
                                            }))
                                            logger.debug(f"AI response sent to user {uid}")
                                        except Exception as e:
                                            logger.error(f"Error sending AI response to {uid}: {e}")
                        except Exception as ai_error:
                            logger.error(f"Error generating AI response: {ai_error}")
                            # Notify sender of error
                            await websocket.send(json.dumps({
                                "type": "error",
                                "message": f"AI could not respond: {str(ai_error)}"
                            }))
                    
                except Exception as e:
                    logger.error(f"Error sending user message: {e}")
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": f"Failed to send message: {str(e)}"
                    }))
            
            elif msg_type == "typing":
                # Typing indicator
                user_chat_id = data.get("user_chat_id")
                is_typing = data.get("is_typing", True)
                recipient_id = data.get("recipient_id")
                
                if recipient_id and recipient_id in self.connections:
                    for conn in self.connections[recipient_id]:
                        try:
                            await conn.send(json.dumps({
                                "type": "typing_indicator",
                                "user_chat_id": user_chat_id,
                                "from_user_id": user_id,
                                "is_typing": is_typing,
                            }))
                        except:
                            pass
            
            elif msg_type == "read_receipt":
                # Mark messages as read
                user_chat_id = data.get("user_chat_id")
                
                if user_chat_id:
                    await user_chat_service.mark_as_read(user_chat_id, user_id)
                    
                    # Notify other user
                    other_user_id = data.get("other_user_id")
                    if other_user_id and other_user_id in self.connections:
                        for conn in self.connections[other_user_id]:
                            try:
                                await conn.send(json.dumps({
                                    "type": "messages_read",
                                    "user_chat_id": user_chat_id,
                                    "by_user_id": user_id,
                                }))
                            except:
                                pass
            
            elif msg_type == "update_status":
                # Update user online status
                new_status = data.get("status", "online")
                # Update in database and broadcast to connections
                try:
                    from app.database.connection import db
                    from bson import ObjectId
                    from datetime import datetime
                    
                    await db.get_db().users.update_one(
                        {"_id": ObjectId(user_id)},
                        {"$set": {"status": new_status, "last_seen": datetime.utcnow()}}
                    )
                    
                    # Get connected users and notify them
                    connections = await connections_service.get_connections(user_id, status="connected")
                    for conn in connections:
                        other_user_id = conn["user"]["id"]
                        if other_user_id in self.connections:
                            for ws_conn in self.connections[other_user_id]:
                                try:
                                    await ws_conn.send(json.dumps({
                                        "type": "user_status_changed",
                                        "user_id": user_id,
                                        "status": new_status,
                                    }))
                                except:
                                    pass
                except Exception as e:
                    logger.error(f"Error updating status: {e}")
            
            elif msg_type == "ping":
                await websocket.send(json.dumps({
                    "type": "pong",
                    "status": "alive",
                    "user_id": user_id,
                    "voice_enabled": voice_synthesizer.is_enabled,
                    "vision_enabled": image_analyzer.check_model(),
                    "image_generation_enabled": image_generator.is_available()
                }))
                
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON received: {e}")
            await websocket.send(json.dumps({
                "type": "error",
                "message": "Invalid JSON format"
            }))
        except Exception as e:
            logger.error(f"{type(e).__name__}: {e}")
            logger.debug(traceback.format_exc())
            try:
                await websocket.send(json.dumps({
                    "type": "error",
                    "message": str(e)
                }))
            except:
                pass  # Connection might be closed
    
    async def update_user_status(self, user_id: str, status: str):
        """Update user's online status and broadcast to connected users."""
        try:
            # Update in database
            await user_chat_service.update_user_status(user_id, status)
            
            # Get connected users and notify them
            connected_user_ids = await user_chat_service.get_connected_user_ids(user_id)
            
            for other_user_id in connected_user_ids:
                if other_user_id in self.connections:
                    for ws_conn in self.connections[other_user_id]:
                        try:
                            await ws_conn.send(json.dumps({
                                "type": "user_status_changed",
                                "user_id": user_id,
                                "status": status,
                            }))
                        except:
                            pass
            
            logger.info(f"User {user_id} status updated to {status}")
            
        except Exception as e:
            logger.error(f"Error updating user status: {e}")
    
    async def start(self):
        logger.info(f"WebSocket server starting on ws://{WEBSOCKET_HOST}:{WEBSOCKET_PORT}")
        # Increase max_size to 100MB for large file uploads (base64 encoded)
        # Increase timeouts for large file processing
        async with websockets.serve(
            self.handler, 
            WEBSOCKET_HOST, 
            WEBSOCKET_PORT,
            max_size=100 * 1024 * 1024,  # 100MB max message size
            ping_interval=30,  # Send ping every 30 seconds
            ping_timeout=120,  # Wait 120 seconds for pong
            close_timeout=30,  # Wait 30 seconds for close
        ):
            await asyncio.Future()


ws_server = WebSocketServer()


async def run_http_server():
    config = uvicorn.Config(app, host="0.0.0.0", port=HTTP_PORT, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()


async def run_servers():
    # Connect to database first
    await db.connect()
    
    logger.info("=" * 50)
    logger.info("🤖 Jarvis AI Assistant Backend Starting")
    logger.info("=" * 50)
    logger.info(f"HTTP API:   http://localhost:{HTTP_PORT}")
    logger.info(f"WebSocket:  ws://{WEBSOCKET_HOST}:{WEBSOCKET_PORT}")
    logger.info(f"Voice:      {'✓ ElevenLabs' if voice_synthesizer.is_enabled else '○ Browser TTS'}")
    logger.info(f"Database:   ✓ MongoDB Connected")
    logger.info(f"Storage:    {'✓ MinIO' if storage_client.is_connected else '○ Not connected'}")
    logger.info("=" * 50)
    
    await asyncio.gather(
        ws_server.start(),
        run_http_server(),
    )


def main():
    asyncio.run(run_servers())


if __name__ == "__main__":
    main()
