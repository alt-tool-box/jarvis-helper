"""Email API routes for Outlook and Gmail integration with encrypted credential storage."""

from typing import Optional, Literal, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel

from app.services.outlook import outlook_service
from app.services.gmail import gmail_service
from app.auth.jwt import get_current_user
from app.agent import jarvis_agent
from app.database.settings_service import settings_service
from app.database.email_credentials_service import email_credentials_service
from app.database.email_chat_service import email_chat_service
from app.database.models import EmailCredentialsCreate, EmailCredentialsResponse
from config import get_logger

logger = get_logger("emails")

router = APIRouter(prefix="/api/emails", tags=["emails"])

# Type for email provider
EmailProvider = Literal["outlook", "gmail"]


class EmailSummaryRequest(BaseModel):
    """Request for email AI analysis."""
    email_id: str
    email_subject: str
    email_body: str
    prompt: Optional[str] = None


class EmailSummaryResponse(BaseModel):
    """Response from email AI analysis."""
    summary: str
    email_id: str


class EmailChatRequest(BaseModel):
    """Request for email chat with history."""
    provider: str  # 'gmail' or 'outlook'
    email_account: str  # User's email address
    email_id: str
    email_subject: str
    email_from: Optional[str] = None
    email_body: str  # For context
    message: str  # User's question


class GmailCredentials(BaseModel):
    """Gmail IMAP credentials."""
    email: str
    app_password: str


# ====================
# Credential Management
# ====================

@router.get("/credentials", response_model=List[EmailCredentialsResponse])
async def get_saved_credentials(
    current_user: dict = Depends(get_current_user),
):
    """Get all saved email accounts for the current user (no passwords returned)."""
    user_id = current_user["user_id"]
    return await email_credentials_service.get_all_credentials(user_id)


@router.post("/credentials", response_model=EmailCredentialsResponse)
async def save_credentials(
    credentials: EmailCredentialsCreate,
    current_user: dict = Depends(get_current_user),
):
    """
    Save email credentials (encrypted) for auto-login.
    
    For Gmail: use App Password (16 chars, no spaces)
    For Outlook: credentials are managed via Graph API (password not needed)
    """
    user_id = current_user["user_id"]
    
    # Validate provider
    if credentials.provider not in ["gmail", "outlook"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provider must be 'gmail' or 'outlook'"
        )
    
    # For Gmail, verify credentials work before saving
    if credentials.provider == "gmail":
        try:
            test_result = await gmail_service.get_emails(
                email_address=credentials.email,
                app_password=credentials.password,
                folder="inbox",
                top=1,
            )
            if "error" in test_result:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Gmail authentication failed: {test_result['error']}"
                )
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Gmail validation failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Gmail authentication failed. Check email and app password."
            )
    
    # Save encrypted credentials
    return await email_credentials_service.save_credentials(
        user_id=user_id,
        provider=credentials.provider,
        email=credentials.email,
        password=credentials.password,
    )


@router.delete("/credentials/{credential_id}")
async def delete_credentials(
    credential_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete saved email credentials."""
    user_id = current_user["user_id"]
    
    success = await email_credentials_service.delete_credentials(
        user_id=user_id,
        credential_id=credential_id,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credentials not found"
        )
    
    return {"success": True, "message": "Credentials deleted"}


# ====================
# Status Endpoint
# ====================

@router.get("/status")
async def get_email_status(
    current_user: dict = Depends(get_current_user),
):
    """Check which email services are available and if user has saved credentials."""
    user_id = current_user["user_id"]
    
    # Get saved credentials
    saved_credentials = await email_credentials_service.get_all_credentials(user_id)
    
    return {
        "outlook": {
            "enabled": outlook_service.is_enabled,
            "provider": "Microsoft Graph API",
        },
        "gmail": {
            "enabled": gmail_service.is_enabled,
            "provider": "IMAP",
            "setup_info": "Enable IMAP in Gmail settings, create App Password at https://myaccount.google.com/apppasswords"
        },
        "saved_accounts": [
            {"provider": c.provider, "email": c.email, "id": c.id}
            for c in saved_credentials
        ],
    }


# ====================
# Gmail Endpoints (with auto-credentials)
# ====================

@router.get("/gmail")
async def get_gmail_emails_auto(
    folder: str = Query("inbox", description="Mail folder"),
    top: int = Query(50, ge=1, le=100),
    skip: int = Query(0, ge=0),
    search: Optional[str] = Query(None),
    email: Optional[str] = Query(None, description="Email address to use (for multi-account)"),
    current_user: dict = Depends(get_current_user),
):
    """
    Get emails from Gmail using saved credentials.
    Automatically uses stored encrypted password.
    
    If email parameter is provided, uses credentials for that specific account.
    Otherwise, uses the first saved Gmail account.
    """
    user_id = current_user["user_id"]
    
    # Get saved credentials for specific email or any Gmail account
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved. Please connect your Gmail account first."
        )
    
    try:
        result = await gmail_service.get_emails(
            email_address=creds["email"],
            app_password=creds["password"],
            folder=folder,
            top=top,
            skip=skip,
            search=search,
        )
        
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result["error"]
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Gmail emails: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch emails: {str(e)}"
        )


@router.post("/gmail")
async def get_gmail_emails(
    credentials: GmailCredentials,
    folder: str = Query("inbox", description="Mail folder"),
    top: int = Query(50, ge=1, le=100),
    skip: int = Query(0, ge=0),
    search: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """
    Get emails from Gmail (with explicit credentials).
    Use GET /gmail endpoint for auto-credentials.
    """
    try:
        result = await gmail_service.get_emails(
            email_address=credentials.email,
            app_password=credentials.app_password,
            folder=folder,
            top=top,
            skip=skip,
            search=search,
        )
        
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED if "authentication" in result["error"].lower() else status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result["error"]
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Gmail emails: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch emails: {str(e)}"
        )


@router.get("/gmail/folders")
async def get_gmail_folders_auto(
    email: Optional[str] = Query(None, description="Email address to use (for multi-account)"),
    current_user: dict = Depends(get_current_user),
):
    """Get Gmail folders using saved credentials."""
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved"
        )
    
    try:
        folders = await gmail_service.get_mail_folders(
            creds["email"],
            creds["password"],
        )
        return {"folders": folders}
    except Exception as e:
        logger.error(f"Error fetching Gmail folders: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch folders: {str(e)}"
        )


@router.post("/gmail/folders")
async def get_gmail_folders(
    credentials: GmailCredentials,
    current_user: dict = Depends(get_current_user),
):
    """Get Gmail mail folders (with explicit credentials)."""
    try:
        folders = await gmail_service.get_mail_folders(
            credentials.email,
            credentials.app_password,
        )
        return {"folders": folders}
    except Exception as e:
        logger.error(f"Error fetching Gmail folders: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch folders: {str(e)}"
        )


@router.get("/gmail/{email_id}")
async def get_gmail_email_auto(
    email_id: str,
    folder: str = Query("inbox"),
    email: Optional[str] = Query(None, description="Email address to use (for multi-account)"),
    current_user: dict = Depends(get_current_user),
):
    """Get a single Gmail email using saved credentials."""
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved"
        )
    
    try:
        email = await gmail_service.get_email(
            creds["email"],
            creds["password"],
            email_id,
            folder,
        )
        
        if not email:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Email not found"
            )
        
        return email
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Gmail email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch email: {str(e)}"
        )


# ====================
# Gmail Send/Draft Models & Endpoints (must be before /gmail/{email_id})
# ====================

class SendEmailRequest(BaseModel):
    """Request to send an email."""
    to: List[str]
    subject: str
    body: str
    cc: Optional[List[str]] = None
    bcc: Optional[List[str]] = None
    is_html: Optional[bool] = False
    reply_to_id: Optional[str] = None


class DraftEmailRequest(BaseModel):
    """Request to save a draft email."""
    to: Optional[List[str]] = []
    subject: str
    body: str
    cc: Optional[List[str]] = None
    is_html: Optional[bool] = False


@router.post("/gmail/send")
async def send_gmail_email(
    request: SendEmailRequest,
    email: Optional[str] = Query(None, description="Gmail account to send from"),
    current_user: dict = Depends(get_current_user),
):
    """
    Send an email via Gmail.
    Uses saved credentials (App Password) for authentication.
    """
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved. Please connect your Gmail account first."
        )
    
    try:
        result = await gmail_service.send_email(
            email_address=creds["email"],
            app_password=creds["password"],
            to=request.to,
            subject=request.subject,
            body=request.body,
            cc=request.cc,
            bcc=request.bcc,
            is_html=request.is_html,
            reply_to_id=request.reply_to_id,
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Failed to send email")
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending Gmail: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send email: {str(e)}"
        )


@router.post("/gmail/drafts")
async def save_gmail_draft(
    request: DraftEmailRequest,
    email: Optional[str] = Query(None, description="Gmail account"),
    current_user: dict = Depends(get_current_user),
):
    """Save an email as draft in Gmail."""
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved"
        )
    
    try:
        result = await gmail_service.save_draft(
            email_address=creds["email"],
            app_password=creds["password"],
            to=request.to,
            subject=request.subject,
            body=request.body,
            cc=request.cc,
            is_html=request.is_html,
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Failed to save draft")
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving Gmail draft: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save draft: {str(e)}"
        )


@router.get("/gmail/drafts")
async def get_gmail_drafts(
    email: Optional[str] = Query(None, description="Gmail account"),
    top: int = Query(20, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """Get all draft emails from Gmail."""
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved"
        )
    
    return await gmail_service.get_drafts(
        email_address=creds["email"],
        app_password=creds["password"],
        top=top,
    )


@router.delete("/gmail/drafts/{draft_id}")
async def delete_gmail_draft(
    draft_id: str,
    email: Optional[str] = Query(None, description="Gmail account"),
    current_user: dict = Depends(get_current_user),
):
    """Delete a Gmail draft."""
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved"
        )
    
    success = await gmail_service.delete_draft(
        email_address=creds["email"],
        app_password=creds["password"],
        draft_id=draft_id,
    )
    
    return {"success": success}


# Dynamic email_id route (must be after static routes)
@router.post("/gmail/{email_id}")
async def get_gmail_email(
    email_id: str,
    credentials: GmailCredentials,
    folder: str = Query("inbox"),
    current_user: dict = Depends(get_current_user),
):
    """Get a single Gmail email (with explicit credentials)."""
    try:
        email = await gmail_service.get_email(
            credentials.email,
            credentials.app_password,
            email_id,
            folder,
        )
        
        if not email:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Email not found"
            )
        
        return email
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Gmail email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch email: {str(e)}"
        )


@router.get("/gmail/conversation/{conversation_id}")
async def get_gmail_conversation(
    conversation_id: str,
    email: Optional[str] = Query(None, description="Email address to use (for multi-account)"),
    subject: Optional[str] = Query(None, description="Email subject for fallback search"),
    current_user: dict = Depends(get_current_user),
):
    """
    Get all emails in a Gmail conversation/thread.
    Returns messages sorted by date (oldest first).
    
    Pass the email subject for more reliable thread detection.
    """
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail", email)
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved"
        )
    
    try:
        result = await gmail_service.get_conversation(
            creds["email"],
            creds["password"],
            conversation_id,
            subject=subject,
        )
        
        if "error" in result and result.get("count", 0) == 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result["error"]
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Gmail conversation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch conversation: {str(e)}"
        )


@router.patch("/gmail/{email_id}/read")
async def mark_gmail_email_read_auto(
    email_id: str,
    folder: str = Query("inbox"),
    is_read: bool = Query(True),
    current_user: dict = Depends(get_current_user),
):
    """Mark a Gmail email as read/unread using saved credentials."""
    user_id = current_user["user_id"]
    
    creds = await email_credentials_service.get_credentials(user_id, "gmail")
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No Gmail credentials saved"
        )
    
    try:
        success = await gmail_service.mark_as_read(
            creds["email"],
            creds["password"],
            email_id,
            folder,
            is_read,
        )
        return {"success": success}
    except Exception as e:
        logger.error(f"Error marking Gmail email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update email: {str(e)}"
        )


@router.post("/gmail/{email_id}/read")
async def mark_gmail_email_read(
    email_id: str,
    credentials: GmailCredentials,
    folder: str = Query("inbox"),
    is_read: bool = Query(True),
    current_user: dict = Depends(get_current_user),
):
    """Mark a Gmail email as read or unread (with explicit credentials)."""
    try:
        success = await gmail_service.mark_as_read(
            credentials.email,
            credentials.app_password,
            email_id,
            folder,
            is_read,
        )
        return {"success": success}
    except Exception as e:
        logger.error(f"Error marking Gmail email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update email: {str(e)}"
        )


# ====================
# Outlook Endpoints
# ====================

@router.get("/outlook")
async def get_outlook_emails(
    user_email: str = Query(..., description="User's Outlook email address"),
    folder: str = Query("inbox", description="Mail folder"),
    top: int = Query(50, ge=1, le=100),
    skip: int = Query(0, ge=0),
    search: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """Get emails from user's Outlook mailbox."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured. Please set CLIENT_ID, TENANT_ID, SECRET_VALUE in .env"
        )
    
    try:
        result = await outlook_service.get_emails(
            user_email=user_email,
            folder=folder,
            top=top,
            skip=skip,
            search=search,
        )
        
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result["error"]
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Outlook emails: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch emails: {str(e)}"
        )


@router.get("/outlook/folders")
async def get_outlook_folders(
    user_email: str = Query(..., description="User's Outlook email address"),
    current_user: dict = Depends(get_current_user),
):
    """Get Outlook mail folders."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    try:
        folders = await outlook_service.get_mail_folders(user_email)
        return {"folders": folders}
    except Exception as e:
        logger.error(f"Error fetching Outlook folders: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch folders: {str(e)}"
        )


@router.get("/outlook/{email_id}")
async def get_outlook_email(
    email_id: str,
    user_email: str = Query(..., description="User's Outlook email address"),
    current_user: dict = Depends(get_current_user),
):
    """Get a single Outlook email by ID."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    try:
        email = await outlook_service.get_email(user_email, email_id)
        
        if not email:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Email not found"
            )
        
        await outlook_service.mark_as_read(user_email, email_id, True)
        return email
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Outlook email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch email: {str(e)}"
        )


@router.get("/outlook/conversation/{conversation_id}")
async def get_outlook_conversation(
    conversation_id: str,
    user_email: str = Query(..., description="User's Outlook email address"),
    current_user: dict = Depends(get_current_user),
):
    """
    Get all emails in an Outlook conversation/thread.
    Returns messages sorted by date (oldest first).
    """
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    try:
        result = await outlook_service.get_conversation(user_email, conversation_id)
        
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result["error"]
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Outlook conversation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch conversation: {str(e)}"
        )


@router.patch("/outlook/{email_id}/read")
async def mark_outlook_email_read(
    email_id: str,
    user_email: str = Query(..., description="User's Outlook email address"),
    is_read: bool = Query(True),
    current_user: dict = Depends(get_current_user),
):
    """Mark an Outlook email as read or unread."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    try:
        success = await outlook_service.mark_as_read(user_email, email_id, is_read)
        return {"success": success}
    except Exception as e:
        logger.error(f"Error marking Outlook email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update email: {str(e)}"
        )


# ====================
# AI Analysis Endpoints (Works for both)
# ====================

@router.post("/summarize", response_model=EmailSummaryResponse)
async def summarize_email(
    request: EmailSummaryRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Use AI to summarize or analyze an email.
    Works with both Gmail and Outlook emails.
    """
    try:
        user_id = current_user["user_id"]
        
        # Get user's model settings
        user_settings = await settings_service.get_user_settings(user_id)
        model_settings = user_settings.models if hasattr(user_settings, 'models') else None
        
        # Build prompt for AI
        default_prompt = "Please summarize this email concisely, highlighting key points and any action items."
        user_prompt = request.prompt or default_prompt
        
        # Create context for the AI
        email_context = f"""
Email Subject: {request.email_subject}

Email Content:
{request.email_body}

---
User Request: {user_prompt}
"""
        
        # Get AI response
        response = await jarvis_agent.chat(
            email_context,
            history=None,
            voice_mode=False,
            model_settings=model_settings,
        )
        
        return EmailSummaryResponse(
            summary=response,
            email_id=request.email_id,
        )
        
    except Exception as e:
        logger.error(f"Error summarizing email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to summarize email: {str(e)}"
        )


@router.post("/ask")
async def ask_about_email(
    request: EmailSummaryRequest,
    current_user: dict = Depends(get_current_user),
):
    """Ask a question about an email."""
    if not request.prompt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a question in the prompt field"
        )
    
    return await summarize_email(request, current_user)


# ====================
# Email Chat with History
# ====================

@router.post("/chat")
async def chat_about_email(
    request: EmailChatRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Chat about an email with conversation history.
    Saves all messages to the database for future reference.
    """
    try:
        user_id = current_user["user_id"]
        
        if not request.message.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message cannot be empty"
            )
        
        # Get existing chat history for context
        existing_chat = await email_chat_service.get_chat(user_id, request.email_id)
        
        # Build conversation history for AI
        history = []
        if existing_chat and existing_chat.get("messages"):
            for msg in existing_chat["messages"]:
                history.append({
                    "role": msg["role"],
                    "content": msg["content"],
                })
        
        # Get user's model settings
        user_settings = await settings_service.get_user_settings(user_id)
        model_settings = user_settings.models if hasattr(user_settings, 'models') else None
        
        # Create context with email content
        email_context = f"""You are helping analyze and discuss this email:

Subject: {request.email_subject}
From: {request.email_from or 'Unknown'}

Email Content:
{request.email_body}

---
User Question: {request.message}"""
        
        # Get AI response with history context
        response = await jarvis_agent.chat(
            email_context,
            history=history if history else None,
            voice_mode=False,
            model_settings=model_settings,
        )
        
        # Save to database
        updated_chat = await email_chat_service.add_message(
            user_id=user_id,
            provider=request.provider,
            email_account=request.email_account,
            email_id=request.email_id,
            email_subject=request.email_subject,
            email_from=request.email_from,
            user_message=request.message,
            ai_response=response,
        )
        
        return {
            "response": response,
            "chat_id": updated_chat.get("id"),
            "messages": updated_chat.get("messages", []),
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in email chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process chat: {str(e)}"
        )


@router.get("/chat/{email_id}")
async def get_email_chat(
    email_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Get chat history for a specific email."""
    try:
        user_id = current_user["user_id"]
        chat = await email_chat_service.get_chat(user_id, email_id)
        
        if not chat:
            return {"messages": [], "email_id": email_id}
        
        return chat
        
    except Exception as e:
        logger.error(f"Error fetching email chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch chat: {str(e)}"
        )


@router.delete("/chat/{email_id}")
async def delete_email_chat(
    email_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete chat history for an email."""
    try:
        user_id = current_user["user_id"]
        success = await email_chat_service.delete_chat(user_id, email_id)
        return {"success": success}
        
    except Exception as e:
        logger.error(f"Error deleting email chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete chat: {str(e)}"
        )


@router.post("/chat/{email_id}/clear")
async def clear_email_chat(
    email_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Clear chat messages but keep the chat record."""
    try:
        user_id = current_user["user_id"]
        success = await email_chat_service.clear_chat(user_id, email_id)
        return {"success": success}
        
    except Exception as e:
        logger.error(f"Error clearing email chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear chat: {str(e)}"
        )


# Outlook Send/Draft Endpoints

@router.post("/outlook/send")
async def send_outlook_email(
    request: SendEmailRequest,
    user_email: str = Query(..., description="Outlook account to send from"),
    current_user: dict = Depends(get_current_user),
):
    """
    Send an email via Outlook (Microsoft Graph API).
    Uses the configured Azure AD app credentials.
    """
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    try:
        result = await outlook_service.send_email(
            user_email=user_email,
            to=request.to,
            subject=request.subject,
            body=request.body,
            cc=request.cc,
            bcc=request.bcc,
            is_html=request.is_html if request.is_html is not None else True,
            reply_to_id=request.reply_to_id,
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Failed to send email")
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending Outlook email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send email: {str(e)}"
        )


@router.post("/outlook/drafts")
async def create_outlook_draft(
    request: DraftEmailRequest,
    user_email: str = Query(..., description="Outlook account"),
    current_user: dict = Depends(get_current_user),
):
    """Create a draft email in Outlook."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    try:
        result = await outlook_service.create_draft(
            user_email=user_email,
            to=request.to,
            subject=request.subject,
            body=request.body,
            cc=request.cc,
            is_html=request.is_html if request.is_html is not None else True,
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Failed to create draft")
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating Outlook draft: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create draft: {str(e)}"
        )


@router.get("/outlook/drafts")
async def get_outlook_drafts(
    user_email: str = Query(..., description="Outlook account"),
    top: int = Query(20, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """Get all draft emails from Outlook."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    return await outlook_service.get_drafts(
        user_email=user_email,
        top=top,
    )


@router.patch("/outlook/drafts/{draft_id}")
async def update_outlook_draft(
    draft_id: str,
    request: DraftEmailRequest,
    user_email: str = Query(..., description="Outlook account"),
    current_user: dict = Depends(get_current_user),
):
    """Update an existing Outlook draft."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    result = await outlook_service.update_draft(
        user_email=user_email,
        draft_id=draft_id,
        to=request.to,
        subject=request.subject,
        body=request.body,
        cc=request.cc,
        is_html=request.is_html if request.is_html is not None else True,
    )
    
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.get("error", "Failed to update draft")
        )
    
    return result


@router.post("/outlook/drafts/{draft_id}/send")
async def send_outlook_draft(
    draft_id: str,
    user_email: str = Query(..., description="Outlook account"),
    current_user: dict = Depends(get_current_user),
):
    """Send an existing Outlook draft."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    result = await outlook_service.send_draft(
        user_email=user_email,
        draft_id=draft_id,
    )
    
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.get("error", "Failed to send draft")
        )
    
    return result


@router.delete("/outlook/drafts/{draft_id}")
async def delete_outlook_draft(
    draft_id: str,
    user_email: str = Query(..., description="Outlook account"),
    current_user: dict = Depends(get_current_user),
):
    """Delete an Outlook draft."""
    if not outlook_service.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Outlook service not configured"
        )
    
    success = await outlook_service.delete_draft(
        user_email=user_email,
        draft_id=draft_id,
    )
    
    return {"success": success}
