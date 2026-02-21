"""Outlook Email Service using Microsoft Graph API.

Uses OAuth 2.0 client credentials flow for authentication.
Requires: pip install msal requests
"""

import json
import re
import base64
from typing import Optional, List, Dict, Any
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import msal
import requests
from config import CLIENT_ID, TENANT_ID, SECRET_VALUE, get_logger

logger = get_logger("outlook")

# Microsoft Graph API endpoints
GRAPH_API_ENDPOINT = "https://graph.microsoft.com/v1.0"
AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"
SCOPES = ["https://graph.microsoft.com/.default"]


class OutlookService:
    """Service for reading Outlook emails via Microsoft Graph API."""
    
    def __init__(self):
        self._app = None
        self._token_cache = {}
        self._enabled = bool(CLIENT_ID and TENANT_ID and SECRET_VALUE)
        
        if self._enabled:
            logger.info("✅ Outlook service initialized")
        else:
            logger.warning("⚠️ Outlook service disabled - missing credentials")
    
    @property
    def is_enabled(self) -> bool:
        return self._enabled
    
    def _get_msal_app(self) -> msal.ConfidentialClientApplication:
        """Get or create MSAL application."""
        if self._app is None:
            self._app = msal.ConfidentialClientApplication(
                client_id=CLIENT_ID,
                client_credential=SECRET_VALUE,
                authority=AUTHORITY,
            )
        return self._app
    
    def _get_access_token(self, user_email: str = None) -> Optional[str]:
        """
        Get access token for Microsoft Graph API.
        
        For client credentials flow (app-only), we get a token that can access
        any user's mailbox if the app has the right permissions.
        
        For delegated flow (user-specific), we'd need user consent.
        """
        try:
            app = self._get_msal_app()
            
            # Try to get token from cache first
            result = app.acquire_token_silent(SCOPES, account=None)
            
            if not result:
                # Get new token
                result = app.acquire_token_for_client(scopes=SCOPES)
            
            if "access_token" in result:
                return result["access_token"]
            
            logger.error(f"Failed to get token: {result.get('error_description', result)}")
            return None
            
        except Exception as e:
            logger.error(f"Error getting access token: {e}")
            return None
    
    def _make_request(
        self, 
        endpoint: str, 
        method: str = "GET",
        params: dict = None,
        data: dict = None,
    ) -> Optional[Dict]:
        """Make authenticated request to Microsoft Graph API."""
        token = self._get_access_token()
        if not token:
            return None
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        
        url = f"{GRAPH_API_ENDPOINT}{endpoint}"
        
        try:
            if method == "GET":
                response = requests.get(url, headers=headers, params=params)
            elif method == "POST":
                response = requests.post(url, headers=headers, json=data)
            elif method == "PATCH":
                response = requests.patch(url, headers=headers, json=data)
            elif method == "DELETE":
                response = requests.delete(url, headers=headers)
            else:
                return None
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 204:
                return {"success": True}
            else:
                logger.error(f"Graph API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Request error: {e}")
            return None
    
    async def get_emails(
        self,
        user_email: str,
        folder: str = "inbox",
        top: int = 50,
        skip: int = 0,
        filter_query: str = None,
        search: str = None,
    ) -> Dict[str, Any]:
        """
        Get emails from user's mailbox.
        
        Args:
            user_email: User's email address
            folder: Mail folder (inbox, sentitems, drafts, etc.)
            top: Number of emails to return
            skip: Number of emails to skip (for pagination)
            filter_query: OData filter query
            search: Search query string
        
        Returns:
            Dict with 'emails' list and 'total_count'
        """
        if not self._enabled:
            return {"emails": [], "total_count": 0, "error": "Outlook service not configured"}
        
        endpoint = f"/users/{user_email}/mailFolders/{folder}/messages"
        
        params = {
            "$top": top,
            "$skip": skip,
            "$orderby": "receivedDateTime desc",
            "$select": "id,subject,from,toRecipients,receivedDateTime,bodyPreview,body,hasAttachments,isRead,importance,flag,conversationId",
            "$count": "true",
        }
        
        if filter_query:
            params["$filter"] = filter_query
        
        if search:
            params["$search"] = f'"{search}"'
        
        result = self._make_request(endpoint, params=params)
        
        if result:
            emails = result.get("value", [])
            total_count = result.get("@odata.count", len(emails))
            
            # Transform emails to a cleaner format
            transformed_emails = []
            for email in emails:
                transformed_emails.append(self._transform_email(email))
            
            return {
                "emails": transformed_emails,
                "total_count": total_count,
                "has_more": len(emails) == top,
            }
        
        return {"emails": [], "total_count": 0, "error": "Failed to fetch emails"}
    
    async def get_email(self, user_email: str, email_id: str) -> Optional[Dict]:
        """
        Get a single email by ID.
        
        Args:
            user_email: User's email address
            email_id: Email message ID
        
        Returns:
            Email details or None
        """
        if not self._enabled:
            return None
        
        endpoint = f"/users/{user_email}/messages/{email_id}"
        params = {
            "$select": "id,subject,from,toRecipients,ccRecipients,receivedDateTime,body,hasAttachments,attachments,isRead,importance,flag,conversationId",
            "$expand": "attachments",
        }
        
        result = self._make_request(endpoint, params=params)
        
        if result:
            return self._transform_email(result, include_body=True)
        
        return None
    
    async def get_mail_folders(self, user_email: str) -> List[Dict]:
        """Get user's mail folders."""
        if not self._enabled:
            return []
        
        endpoint = f"/users/{user_email}/mailFolders"
        params = {
            "$select": "id,displayName,totalItemCount,unreadItemCount",
        }
        
        result = self._make_request(endpoint, params=params)
        
        if result:
            return result.get("value", [])
        
        return []
    
    async def mark_as_read(self, user_email: str, email_id: str, is_read: bool = True) -> bool:
        """Mark an email as read or unread."""
        if not self._enabled:
            return False
        
        endpoint = f"/users/{user_email}/messages/{email_id}"
        data = {"isRead": is_read}
        
        result = self._make_request(endpoint, method="PATCH", data=data)
        return result is not None
    
    async def get_conversation(
        self,
        user_email: str,
        conversation_id: str,
    ) -> Dict[str, Any]:
        """
        Get all emails in a conversation/thread.
        
        Args:
            user_email: User's email address
            conversation_id: Conversation ID from Microsoft Graph
        
        Returns:
            Dict with 'messages' list and 'count'
        """
        if not self._enabled:
            return {"messages": [], "error": "Outlook service not configured"}
        
        # Search all mail folders for messages with this conversation ID
        endpoint = f"/users/{user_email}/messages"
        
        params = {
            "$filter": f"conversationId eq '{conversation_id}'",
            "$orderby": "receivedDateTime asc",  # Oldest first
            "$select": "id,subject,from,toRecipients,ccRecipients,receivedDateTime,body,hasAttachments,attachments,isRead,importance,flag,conversationId",
            "$expand": "attachments",
            "$top": 100,  # Get up to 100 messages in a conversation
        }
        
        result = self._make_request(endpoint, params=params)
        
        if result:
            emails = result.get("value", [])
            
            # Transform emails with full body
            transformed_emails = []
            for email_data in emails:
                transformed_emails.append(self._transform_email(email_data, include_body=True))
            
            return {
                "conversation_id": conversation_id,
                "messages": transformed_emails,
                "count": len(transformed_emails),
            }
        
        return {"messages": [], "error": "Failed to fetch conversation"}
    
    async def search_emails(
        self,
        user_email: str,
        query: str,
        top: int = 25,
    ) -> Dict[str, Any]:
        """
        Search emails using Microsoft Graph search.
        
        Args:
            user_email: User's email address
            query: Search query
            top: Max results
        """
        return await self.get_emails(user_email, search=query, top=top)
    
    async def get_attachments(self, user_email: str, email_id: str) -> List[Dict]:
        """Get attachments for an email."""
        if not self._enabled:
            return []
        
        endpoint = f"/users/{user_email}/messages/{email_id}/attachments"
        result = self._make_request(endpoint)
        
        if result:
            attachments = []
            for att in result.get("value", []):
                attachments.append({
                    "id": att.get("id"),
                    "name": att.get("name"),
                    "content_type": att.get("contentType"),
                    "size": att.get("size"),
                    "is_inline": att.get("isInline", False),
                })
            return attachments
        
        return []
    
    def _fetch_external_image(self, url: str) -> Optional[str]:
        """Fetch an external image and convert to data URL."""
        try:
            # Skip if already a data URL
            if url.startswith('data:'):
                return url
            
            # Only fetch http/https URLs
            if not url.startswith(('http://', 'https://')):
                return None
            
            # Fetch with timeout
            response = requests.get(url, timeout=5, headers={
                'User-Agent': 'Mozilla/5.0 (compatible; EmailClient/1.0)'
            })
            
            if response.status_code == 200:
                content_type = response.headers.get('Content-Type', 'image/png').split(';')[0]
                b64_data = base64.b64encode(response.content).decode('utf-8')
                return f"data:{content_type};base64,{b64_data}"
        except Exception as e:
            logger.debug(f"Failed to fetch image {url}: {e}")
        
        return None
    
    def _strip_external_resources(self, html_content: str) -> str:
        """
        Remove external stylesheet links and other resources that violate CSP.
        This allows emails to render with default fonts instead of failing to load.
        """
        if not html_content:
            return html_content
        
        # Remove <link> tags that load external stylesheets
        html_content = re.sub(
            r'<link[^>]+href=["\'][^"\']*fonts\.googleapis\.com[^"\']*["\'][^>]*>',
            '',
            html_content,
            flags=re.IGNORECASE
        )
        
        # Remove any external stylesheet links
        html_content = re.sub(
            r'<link[^>]+rel=["\']stylesheet["\'][^>]+href=["\']https?://[^"\']+["\'][^>]*>',
            '',
            html_content,
            flags=re.IGNORECASE
        )
        
        # Also handle href before rel
        html_content = re.sub(
            r'<link[^>]+href=["\']https?://[^"\']+["\'][^>]+rel=["\']stylesheet["\'][^>]*>',
            '',
            html_content,
            flags=re.IGNORECASE
        )
        
        # Remove @import rules for external stylesheets
        html_content = re.sub(
            r'@import\s+url\(["\']?https?://[^)]+["\']?\)\s*;?',
            '',
            html_content,
            flags=re.IGNORECASE
        )
        
        return html_content
    
    def _proxy_external_images(self, html_content: str) -> str:
        """
        Find external image URLs in HTML and convert them to data URLs.
        This bypasses CSP restrictions for email images.
        """
        if not html_content:
            return html_content
        
        # Find all img src attributes
        img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
        matches = re.findall(img_pattern, html_content, re.IGNORECASE)
        
        # Also find background-image URLs in style attributes
        bg_pattern = r'background(?:-image)?:\s*url\(["\']?([^"\')\s]+)["\']?\)'
        bg_matches = re.findall(bg_pattern, html_content, re.IGNORECASE)
        
        all_urls = list(set(matches + bg_matches))
        
        # Filter to only external URLs (not data: or cid:)
        external_urls = [url for url in all_urls if url.startswith(('http://', 'https://'))]
        
        if not external_urls:
            return html_content
        
        logger.info(f"Proxying {len(external_urls)} external images")
        
        # Fetch images in parallel (limit to 10 concurrent)
        url_to_data = {}
        with ThreadPoolExecutor(max_workers=10) as executor:
            future_to_url = {executor.submit(self._fetch_external_image, url): url for url in external_urls[:20]}
            for future in as_completed(future_to_url, timeout=15):
                url = future_to_url[future]
                try:
                    data_url = future.result()
                    if data_url:
                        url_to_data[url] = data_url
                except Exception as e:
                    logger.debug(f"Error fetching {url}: {e}")
        
        # Replace URLs in HTML
        for url, data_url in url_to_data.items():
            escaped_url = re.escape(url)
            html_content = re.sub(escaped_url, data_url, html_content)
        
        logger.info(f"Successfully proxied {len(url_to_data)} images")
        return html_content
    
    def _transform_email(self, email: Dict, include_body: bool = False) -> Dict:
        """Transform Graph API email to cleaner format."""
        from_data = email.get("from", {}).get("emailAddress", {})
        
        to_recipients = []
        for recipient in email.get("toRecipients", []):
            addr = recipient.get("emailAddress", {})
            to_recipients.append({
                "name": addr.get("name", ""),
                "email": addr.get("address", ""),
            })
        
        cc_recipients = []
        for recipient in email.get("ccRecipients", []):
            addr = recipient.get("emailAddress", {})
            cc_recipients.append({
                "name": addr.get("name", ""),
                "email": addr.get("address", ""),
            })
        
        transformed = {
            "id": email.get("id"),
            "subject": email.get("subject", "(No Subject)"),
            "from": {
                "name": from_data.get("name", ""),
                "email": from_data.get("address", ""),
            },
            "to": to_recipients,
            "cc": cc_recipients,
            "received_at": email.get("receivedDateTime"),
            "preview": email.get("bodyPreview", ""),
            "has_attachments": email.get("hasAttachments", False),
            "is_read": email.get("isRead", False),
            "importance": email.get("importance", "normal"),
            "is_flagged": email.get("flag", {}).get("flagStatus") == "flagged",
            "conversation_id": email.get("conversationId"),
        }
        
        if include_body:
            body = email.get("body", {})
            content = body.get("content", "")
            content_type = body.get("contentType", "text")
            
            # Process HTML content for CSP compliance
            if content_type.lower() == "html" and content:
                # Strip external resources (fonts, stylesheets) that violate CSP
                content = self._strip_external_resources(content)
                # Proxy external images to bypass CSP restrictions
                content = self._proxy_external_images(content)
            
            transformed["body"] = {
                "content": content,
                "content_type": content_type,
            }
            
            # Transform attachments if included
            attachments = email.get("attachments", [])
            transformed["attachments"] = [
                {
                    "id": att.get("id"),
                    "name": att.get("name"),
                    "content_type": att.get("contentType"),
                    "size": att.get("size"),
                }
                for att in attachments
            ]
        
        return transformed
    
    def get_email_text_content(self, email: Dict) -> str:
        """Extract plain text content from email for AI processing."""
        body = email.get("body", {})
        content = body.get("content", "")
        content_type = body.get("content_type", "text")
        
        if content_type == "html":
            # Simple HTML to text conversion
            import re
            # Remove scripts and styles
            content = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.DOTALL | re.IGNORECASE)
            content = re.sub(r'<style[^>]*>.*?</style>', '', content, flags=re.DOTALL | re.IGNORECASE)
            # Remove HTML tags
            content = re.sub(r'<[^>]+>', ' ', content)
            # Clean up whitespace
            content = re.sub(r'\s+', ' ', content)
            # Decode HTML entities
            import html
            content = html.unescape(content)
        
        return content.strip()
    
    async def send_email(
        self,
        user_email: str,
        to: List[str],
        subject: str,
        body: str,
        cc: List[str] = None,
        bcc: List[str] = None,
        is_html: bool = True,
        reply_to_id: str = None,
        attachments: List[Dict] = None,
    ) -> Dict[str, Any]:
        """
        Send an email via Microsoft Graph API.
        
        Args:
            user_email: Sender's Outlook email address
            to: List of recipient email addresses
            subject: Email subject
            body: Email body (plain text or HTML)
            cc: List of CC recipients
            bcc: List of BCC recipients
            is_html: Whether body is HTML (default True for Outlook)
            reply_to_id: Message-ID to reply to (for threading)
            attachments: List of attachments [{"filename": str, "data": base64_str, "content_type": str}]
        
        Returns:
            {"success": True, "message_id": str} or {"success": False, "error": str}
        """
        if not self._enabled:
            return {"success": False, "error": "Outlook service not configured"}
        
        try:
            token = self._get_access_token()
            if not token:
                return {"success": False, "error": "Failed to authenticate"}
            
            # Build message payload
            message = {
                "subject": subject,
                "body": {
                    "contentType": "HTML" if is_html else "Text",
                    "content": body,
                },
                "toRecipients": [
                    {"emailAddress": {"address": addr}} for addr in to
                ],
            }
            
            if cc:
                message["ccRecipients"] = [
                    {"emailAddress": {"address": addr}} for addr in cc
                ]
            
            if bcc:
                message["bccRecipients"] = [
                    {"emailAddress": {"address": addr}} for addr in bcc
                ]
            
            # Build request payload
            payload = {
                "message": message,
                "saveToSentItems": True,
            }
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            
            # Send email
            response = requests.post(
                f"{GRAPH_API_ENDPOINT}/users/{user_email}/sendMail",
                headers=headers,
                json=payload,
                timeout=30,
            )
            
            if response.status_code == 202:
                logger.info(f"Email sent from {user_email} to {to}")
                return {
                    "success": True,
                    "message": "Email sent successfully",
                    "to": to,
                    "subject": subject,
                }
            else:
                error_msg = response.json().get("error", {}).get("message", response.text)
                logger.error(f"Failed to send email: {error_msg}")
                return {"success": False, "error": error_msg}
                
        except Exception as e:
            logger.error(f"Error sending email: {e}")
            return {"success": False, "error": str(e)}
    
    async def create_draft(
        self,
        user_email: str,
        to: List[str],
        subject: str,
        body: str,
        cc: List[str] = None,
        is_html: bool = True,
    ) -> Dict[str, Any]:
        """
        Create a draft email in Outlook.
        
        Returns:
            {"success": True, "draft_id": str} or {"success": False, "error": str}
        """
        if not self._enabled:
            return {"success": False, "error": "Outlook service not configured"}
        
        try:
            token = self._get_access_token()
            if not token:
                return {"success": False, "error": "Failed to authenticate"}
            
            # Build message payload
            message = {
                "subject": subject,
                "body": {
                    "contentType": "HTML" if is_html else "Text",
                    "content": body,
                },
                "toRecipients": [
                    {"emailAddress": {"address": addr}} for addr in to
                ] if to else [],
            }
            
            if cc:
                message["ccRecipients"] = [
                    {"emailAddress": {"address": addr}} for addr in cc
                ]
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            
            # Create draft in messages folder
            response = requests.post(
                f"{GRAPH_API_ENDPOINT}/users/{user_email}/messages",
                headers=headers,
                json=message,
                timeout=30,
            )
            
            if response.status_code == 201:
                draft = response.json()
                logger.info(f"Draft created for {user_email}: {draft.get('id')}")
                return {
                    "success": True,
                    "draft_id": draft.get("id"),
                    "message": "Draft saved successfully",
                    "subject": subject,
                }
            else:
                error_msg = response.json().get("error", {}).get("message", response.text)
                logger.error(f"Failed to create draft: {error_msg}")
                return {"success": False, "error": error_msg}
                
        except Exception as e:
            logger.error(f"Error creating draft: {e}")
            return {"success": False, "error": str(e)}
    
    async def update_draft(
        self,
        user_email: str,
        draft_id: str,
        to: List[str] = None,
        subject: str = None,
        body: str = None,
        cc: List[str] = None,
        is_html: bool = True,
    ) -> Dict[str, Any]:
        """Update an existing draft."""
        if not self._enabled:
            return {"success": False, "error": "Outlook service not configured"}
        
        try:
            token = self._get_access_token()
            if not token:
                return {"success": False, "error": "Failed to authenticate"}
            
            # Build update payload (only include fields that are provided)
            message = {}
            
            if subject is not None:
                message["subject"] = subject
            
            if body is not None:
                message["body"] = {
                    "contentType": "HTML" if is_html else "Text",
                    "content": body,
                }
            
            if to is not None:
                message["toRecipients"] = [
                    {"emailAddress": {"address": addr}} for addr in to
                ]
            
            if cc is not None:
                message["ccRecipients"] = [
                    {"emailAddress": {"address": addr}} for addr in cc
                ]
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            
            response = requests.patch(
                f"{GRAPH_API_ENDPOINT}/users/{user_email}/messages/{draft_id}",
                headers=headers,
                json=message,
                timeout=30,
            )
            
            if response.status_code == 200:
                logger.info(f"Draft updated: {draft_id}")
                return {
                    "success": True,
                    "draft_id": draft_id,
                    "message": "Draft updated successfully",
                }
            else:
                error_msg = response.json().get("error", {}).get("message", response.text)
                return {"success": False, "error": error_msg}
                
        except Exception as e:
            logger.error(f"Error updating draft: {e}")
            return {"success": False, "error": str(e)}
    
    async def send_draft(
        self,
        user_email: str,
        draft_id: str,
    ) -> Dict[str, Any]:
        """Send an existing draft."""
        if not self._enabled:
            return {"success": False, "error": "Outlook service not configured"}
        
        try:
            token = self._get_access_token()
            if not token:
                return {"success": False, "error": "Failed to authenticate"}
            
            headers = {
                "Authorization": f"Bearer {token}",
            }
            
            response = requests.post(
                f"{GRAPH_API_ENDPOINT}/users/{user_email}/messages/{draft_id}/send",
                headers=headers,
                timeout=30,
            )
            
            if response.status_code == 202:
                logger.info(f"Draft sent: {draft_id}")
                return {
                    "success": True,
                    "message": "Draft sent successfully",
                }
            else:
                error_msg = response.json().get("error", {}).get("message", response.text)
                return {"success": False, "error": error_msg}
                
        except Exception as e:
            logger.error(f"Error sending draft: {e}")
            return {"success": False, "error": str(e)}
    
    async def delete_draft(
        self,
        user_email: str,
        draft_id: str,
    ) -> bool:
        """Delete a draft email."""
        if not self._enabled:
            return False
        
        try:
            token = self._get_access_token()
            if not token:
                return False
            
            headers = {
                "Authorization": f"Bearer {token}",
            }
            
            response = requests.delete(
                f"{GRAPH_API_ENDPOINT}/users/{user_email}/messages/{draft_id}",
                headers=headers,
                timeout=30,
            )
            
            if response.status_code == 204:
                logger.info(f"Draft deleted: {draft_id}")
                return True
            else:
                logger.error(f"Failed to delete draft: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Error deleting draft: {e}")
            return False
    
    async def get_drafts(
        self,
        user_email: str,
        top: int = 20,
    ) -> Dict[str, Any]:
        """Get all draft emails."""
        return await self.get_emails(
            user_email=user_email,
            folder="drafts",
            top=top,
        )


# Singleton instance
outlook_service = OutlookService()
