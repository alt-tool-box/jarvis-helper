"""Gmail Email Service using IMAP and SMTP.

Simple and reliable - uses Python's built-in libraries.
No external dependencies needed!

Setup:
1. Enable IMAP in Gmail settings (Settings → See all settings → Forwarding and POP/IMAP)
2. Enable 2-Factor Authentication on your Google account
3. Create App Password: https://myaccount.google.com/apppasswords
4. Use the 16-character app password (not your regular password)

Features:
- Read emails (IMAP)
- Send emails (SMTP)
- Save/manage drafts (IMAP)
"""

import imaplib
import smtplib
import email
from email.header import decode_header
from email.utils import parsedate_to_datetime, formatdate
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from typing import Optional, List, Dict, Any
from datetime import datetime
import html
import re
import base64
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import get_logger, GMAIL_SMTP_HOST, GMAIL_SMTP_PORT

logger = get_logger("gmail")

# Gmail IMAP settings
GMAIL_IMAP_SERVER = "imap.gmail.com"
GMAIL_IMAP_PORT = 993

# Folder mapping (Gmail uses different names)
# Folder names with spaces must be quoted for IMAP
GMAIL_FOLDERS = {
    "inbox": "INBOX",
    "sent": '"[Gmail]/Sent Mail"',
    "sentitems": '"[Gmail]/Sent Mail"',
    "drafts": '"[Gmail]/Drafts"',
    "trash": '"[Gmail]/Trash"',
    "deleteditems": '"[Gmail]/Trash"',
    "spam": '"[Gmail]/Spam"',
    "starred": '"[Gmail]/Starred"',
    "all": '"[Gmail]/All Mail"',
}


class GmailService:
    """Service for reading Gmail emails via IMAP."""
    
    def __init__(self):
        self._connections: Dict[str, imaplib.IMAP4_SSL] = {}
        logger.info("✅ Gmail IMAP service initialized")
    
    @property
    def is_enabled(self) -> bool:
        """Gmail IMAP is always available (no API key needed)."""
        return True
    
    def _get_connection(self, email_address: str, app_password: str) -> Optional[imaplib.IMAP4_SSL]:
        """Get or create IMAP connection for a user."""
        cache_key = f"{email_address}"
        
        # Check if we have a cached connection
        if cache_key in self._connections:
            try:
                # Test if connection is still alive
                self._connections[cache_key].noop()
                return self._connections[cache_key]
            except:
                # Connection dead, remove it
                del self._connections[cache_key]
        
        # Create new connection
        try:
            logger.info(f"Connecting to Gmail IMAP for {email_address}")
            conn = imaplib.IMAP4_SSL(GMAIL_IMAP_SERVER, GMAIL_IMAP_PORT)
            conn.login(email_address, app_password)
            self._connections[cache_key] = conn
            logger.info(f"✅ Connected to Gmail for {email_address}")
            return conn
        except imaplib.IMAP4.error as e:
            logger.error(f"Gmail authentication failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Gmail connection error: {e}")
            return None
    
    def _decode_header_value(self, value: str) -> str:
        """Decode email header value (handles encoded subjects, names)."""
        if not value:
            return ""
        
        decoded_parts = []
        for part, encoding in decode_header(value):
            if isinstance(part, bytes):
                try:
                    decoded_parts.append(part.decode(encoding or 'utf-8', errors='replace'))
                except:
                    decoded_parts.append(part.decode('utf-8', errors='replace'))
            else:
                decoded_parts.append(part)
        
        return ' '.join(decoded_parts)
    
    def _parse_email_address(self, addr_str: str) -> Dict[str, str]:
        """Parse email address string into name and email."""
        if not addr_str:
            return {"name": "", "email": ""}
        
        # Handle "Name <email@domain.com>" format
        match = re.match(r'^"?([^"<]*)"?\s*<?([^>]*)>?$', addr_str.strip())
        if match:
            name = self._decode_header_value(match.group(1).strip())
            email_addr = match.group(2).strip()
            return {"name": name, "email": email_addr}
        
        return {"name": "", "email": addr_str.strip()}
    
    def _get_email_body(self, msg: email.message.Message) -> Dict[str, str]:
        """Extract email body (prefers HTML, falls back to plain text)."""
        body_html = ""
        body_text = ""
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition", ""))
                
                # Skip attachments
                if "attachment" in content_disposition:
                    continue
                
                try:
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or 'utf-8'
                        text = payload.decode(charset, errors='replace')
                        
                        if content_type == "text/html":
                            body_html = text
                        elif content_type == "text/plain":
                            body_text = text
                except:
                    pass
        else:
            try:
                payload = msg.get_payload(decode=True)
                if payload:
                    charset = msg.get_content_charset() or 'utf-8'
                    text = payload.decode(charset, errors='replace')
                    
                    if msg.get_content_type() == "text/html":
                        body_html = text
                    else:
                        body_text = text
            except:
                pass
        
        # Prefer HTML, fall back to plain text
        if body_html:
            return {"content": body_html, "content_type": "html"}
        elif body_text:
            return {"content": body_text, "content_type": "text"}
        
        return {"content": "", "content_type": "text"}
    
    def _get_attachments(self, msg: email.message.Message, include_data: bool = False) -> List[Dict]:
        """Extract attachments from email."""
        import base64
        attachments = []
        index = 0
        
        if msg.is_multipart():
            for part in msg.walk():
                content_disposition = str(part.get("Content-Disposition", ""))
                
                if "attachment" in content_disposition:
                    filename = part.get_filename()
                    if filename:
                        filename = self._decode_header_value(filename)
                        payload = part.get_payload(decode=True) or b""
                        
                        attachment = {
                            "id": str(index),
                            "name": filename,
                            "content_type": part.get_content_type(),
                            "size": len(payload),
                        }
                        
                        # Include base64 data for download
                        if include_data:
                            attachment["data"] = base64.b64encode(payload).decode('utf-8')
                        
                        attachments.append(attachment)
                        index += 1
        
        return attachments
    
    def _get_inline_images(self, msg: email.message.Message) -> Dict[str, str]:
        """Extract inline images and return as CID -> data URL map."""
        import base64
        inline_images = {}
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_id = part.get("Content-ID", "")
                
                # Check if it's an inline image
                if content_type.startswith("image/") and content_id:
                    # Remove angle brackets from CID
                    cid = content_id.strip("<>")
                    
                    try:
                        payload = part.get_payload(decode=True)
                        if payload:
                            b64_data = base64.b64encode(payload).decode('utf-8')
                            inline_images[cid] = f"data:{content_type};base64,{b64_data}"
                    except:
                        pass
        
        return inline_images
    
    def _process_html_with_inline_images(self, html_content: str, inline_images: Dict[str, str]) -> str:
        """Replace CID references in HTML with data URLs."""
        if not inline_images:
            return html_content
        
        # Replace cid:xxx references with data URLs
        for cid, data_url in inline_images.items():
            html_content = html_content.replace(f"cid:{cid}", data_url)
        
        return html_content
    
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
            future_to_url = {executor.submit(self._fetch_external_image, url): url for url in external_urls[:20]}  # Limit to 20 images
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
            # Escape special regex characters in URL
            escaped_url = re.escape(url)
            html_content = re.sub(escaped_url, data_url, html_content)
        
        logger.info(f"Successfully proxied {len(url_to_data)} images")
        return html_content
    
    def _get_thread_info(self, msg: email.message.Message) -> Dict[str, str]:
        """Extract thread/conversation info from email headers."""
        # Get Message-ID (unique identifier for this email)
        message_id = msg.get("Message-ID", "").strip("<>")
        
        # Get In-Reply-To (the message this is replying to)
        in_reply_to = msg.get("In-Reply-To", "").strip("<>")
        
        # Get References (chain of all messages in the thread)
        references = msg.get("References", "")
        ref_list = [r.strip("<>") for r in references.split() if r.strip()]
        
        # Gmail-specific thread ID (X-GM-THRID)
        gmail_thread_id = msg.get("X-GM-THRID", "")
        
        # Determine conversation ID:
        # 1. Use Gmail thread ID if available
        # 2. Otherwise use first message in references chain
        # 3. Otherwise use In-Reply-To
        # 4. Otherwise use Message-ID (it's the first/only message)
        if gmail_thread_id:
            conversation_id = gmail_thread_id
        elif ref_list:
            conversation_id = ref_list[0]  # First message in thread
        elif in_reply_to:
            conversation_id = in_reply_to
        else:
            conversation_id = message_id
        
        return {
            "message_id": message_id,
            "in_reply_to": in_reply_to,
            "references": ref_list,
            "conversation_id": conversation_id,
        }
    
    def _transform_email(self, msg: email.message.Message, uid: str, include_body: bool = False) -> Dict:
        """Transform email message to standard format."""
        # Parse headers
        subject = self._decode_header_value(msg.get("Subject", "(No Subject)"))
        from_addr = self._parse_email_address(msg.get("From", ""))
        to_addrs = [self._parse_email_address(addr.strip()) 
                    for addr in (msg.get("To", "")).split(",") if addr.strip()]
        cc_addrs = [self._parse_email_address(addr.strip()) 
                    for addr in (msg.get("Cc", "")).split(",") if addr.strip()]
        
        # Parse date
        date_str = msg.get("Date", "")
        try:
            received_at = parsedate_to_datetime(date_str).isoformat() if date_str else None
        except:
            received_at = None
        
        # Get preview (first 200 chars of plain text)
        body_info = self._get_email_body(msg)
        preview = ""
        if body_info["content"]:
            preview_content = body_info["content"]
            if body_info["content_type"] == "html":
                # First, remove script and style tags with their content
                preview_content = re.sub(r'<script[^>]*>.*?</script>', '', preview_content, flags=re.DOTALL | re.IGNORECASE)
                preview_content = re.sub(r'<style[^>]*>.*?</style>', '', preview_content, flags=re.DOTALL | re.IGNORECASE)
                # Remove HTML comments
                preview_content = re.sub(r'<!--.*?-->', '', preview_content, flags=re.DOTALL)
                # Strip remaining HTML tags
                preview_content = re.sub(r'<[^>]+>', ' ', preview_content)
                # Decode HTML entities
                preview_content = html.unescape(preview_content)
            # Clean up whitespace and get first 200 chars
            preview = re.sub(r'\s+', ' ', preview_content).strip()[:200]
        
        # Check for attachments (without data for list view)
        attachments = self._get_attachments(msg, include_data=False)
        
        # Get thread info
        thread_info = self._get_thread_info(msg)
        
        # Check flags (seen = read)
        # Note: Flags are checked separately via IMAP
        
        transformed = {
            "id": uid,
            "subject": subject,
            "from": from_addr,
            "to": to_addrs,
            "cc": cc_addrs,
            "received_at": received_at,
            "preview": preview,
            "has_attachments": len(attachments) > 0,
            "is_read": True,  # Will be updated from flags
            "importance": "normal",
            "is_flagged": False,  # Will be updated from flags
            "conversation_id": thread_info["conversation_id"],
            "message_id": thread_info["message_id"],
            "in_reply_to": thread_info["in_reply_to"],
        }
        
        if include_body:
            # Get inline images and process HTML
            inline_images = self._get_inline_images(msg)
            if body_info["content_type"] == "html":
                # First, strip external resources (fonts, stylesheets) that violate CSP
                body_info["content"] = self._strip_external_resources(body_info["content"])
                # Replace CID references with inline images
                body_info["content"] = self._process_html_with_inline_images(
                    body_info["content"], 
                    inline_images
                )
                # Then, proxy external images to bypass CSP
                body_info["content"] = self._proxy_external_images(body_info["content"])
            
            transformed["body"] = body_info
            # Include attachment data for download
            transformed["attachments"] = self._get_attachments(msg, include_data=True)
        
        return transformed
    
    async def get_emails(
        self,
        email_address: str,
        app_password: str,
        folder: str = "inbox",
        top: int = 50,
        skip: int = 0,
        search: str = None,
    ) -> Dict[str, Any]:
        """Get emails from Gmail mailbox."""
        conn = self._get_connection(email_address, app_password)
        if not conn:
            return {"emails": [], "total_count": 0, "error": "Failed to connect to Gmail"}
        
        try:
            # Select folder
            folder_name = GMAIL_FOLDERS.get(folder.lower(), folder)
            status, data = conn.select(folder_name, readonly=True)
            
            if status != "OK":
                return {"emails": [], "total_count": 0, "error": f"Failed to select folder: {folder}"}
            
            # Search for emails
            if search:
                search_criteria = f'(OR SUBJECT "{search}" FROM "{search}" BODY "{search}")'
            else:
                search_criteria = "ALL"
            
            status, msg_ids = conn.search(None, search_criteria)
            
            if status != "OK":
                return {"emails": [], "total_count": 0, "error": "Search failed"}
            
            # Get message IDs (newest first)
            all_ids = msg_ids[0].split()
            all_ids.reverse()  # Newest first
            total_count = len(all_ids)
            
            # Apply pagination
            selected_ids = all_ids[skip:skip + top]
            
            if not selected_ids:
                return {"emails": [], "total_count": total_count, "has_more": False}
            
            # Fetch emails
            emails = []
            for msg_id in selected_ids:
                try:
                    # Fetch email
                    status, data = conn.fetch(msg_id, "(RFC822 FLAGS)")
                    if status != "OK":
                        continue
                    
                    # Parse flags
                    flags_data = data[0][0] if isinstance(data[0], tuple) else b""
                    is_read = b"\\Seen" in flags_data
                    is_flagged = b"\\Flagged" in flags_data
                    
                    # Parse email
                    raw_email = data[0][1] if isinstance(data[0], tuple) else data[0]
                    msg = email.message_from_bytes(raw_email)
                    
                    transformed = self._transform_email(msg, msg_id.decode(), include_body=False)
                    transformed["is_read"] = is_read
                    transformed["is_flagged"] = is_flagged
                    
                    emails.append(transformed)
                except Exception as e:
                    logger.error(f"Error parsing email {msg_id}: {e}")
                    continue
            
            return {
                "emails": emails,
                "total_count": total_count,
                "has_more": skip + top < total_count,
            }
            
        except Exception as e:
            logger.error(f"Error fetching emails: {e}")
            return {"emails": [], "total_count": 0, "error": str(e)}
    
    async def get_email(
        self,
        email_address: str,
        app_password: str,
        email_id: str,
        folder: str = "inbox",
    ) -> Optional[Dict]:
        """Get a single email by ID."""
        conn = self._get_connection(email_address, app_password)
        if not conn:
            return None
        
        try:
            # Select folder
            folder_name = GMAIL_FOLDERS.get(folder.lower(), folder)
            conn.select(folder_name, readonly=False)  # Read-write to mark as read
            
            # Fetch email
            status, data = conn.fetch(email_id.encode(), "(RFC822 FLAGS)")
            if status != "OK":
                return None
            
            # Parse flags
            flags_data = data[0][0] if isinstance(data[0], tuple) else b""
            is_read = b"\\Seen" in flags_data
            is_flagged = b"\\Flagged" in flags_data
            
            # Parse email
            raw_email = data[0][1] if isinstance(data[0], tuple) else data[0]
            msg = email.message_from_bytes(raw_email)
            
            transformed = self._transform_email(msg, email_id, include_body=True)
            transformed["is_read"] = is_read
            transformed["is_flagged"] = is_flagged
            
            # Mark as read
            conn.store(email_id.encode(), "+FLAGS", "\\Seen")
            
            return transformed
            
        except Exception as e:
            logger.error(f"Error fetching email: {e}")
            return None
    
    async def get_conversation(
        self,
        email_address: str,
        app_password: str,
        conversation_id: str,
        subject: str = None,
        folder: str = "all",
    ) -> Dict[str, Any]:
        """
        Get all emails in a conversation/thread.
        
        Uses References/In-Reply-To headers to find related messages.
        Subject matching alone is not reliable for generic subjects.
        """
        conn = self._get_connection(email_address, app_password)
        if not conn:
            return {"messages": [], "error": "Failed to connect to Gmail"}
        
        try:
            # Try to select a folder - try multiple options
            folder_selected = False
            folders_to_try = [
                '"[Gmail]/All Mail"',  # Quoted for IMAP
                '[Gmail]/All Mail',
                'INBOX',
            ]
            
            for folder_name in folders_to_try:
                try:
                    status, data = conn.select(folder_name, readonly=True)
                    if status == "OK":
                        folder_selected = True
                        logger.info(f"Selected folder: {folder_name}")
                        break
                except Exception as e:
                    logger.debug(f"Failed to select {folder_name}: {e}")
                    continue
            
            if not folder_selected:
                conn.select("INBOX", readonly=True)
            
            messages = []
            found_ids = set()
            thread_message_ids = set()  # Store Message-IDs of emails in this thread
            
            # Clean up conversation_id
            clean_conv_id = conversation_id.strip("<>")
            
            # Step 1: First, fetch the original email to get its thread headers
            original_email = None
            original_sender = None
            original_date = None
            
            if conversation_id:
                # conversation_id could be an IMAP message number or a Message-ID
                try:
                    # Try to fetch by sequence number first
                    status, data = conn.fetch(conversation_id.encode() if isinstance(conversation_id, str) else conversation_id, "(RFC822 FLAGS)")
                    if status == "OK" and data[0]:
                        raw_email = data[0][1] if isinstance(data[0], tuple) else data[0]
                        original_email = email.message_from_bytes(raw_email)
                        found_ids.add(conversation_id.encode() if isinstance(conversation_id, str) else conversation_id)
                        
                        # Extract thread info from original email
                        msg_id = original_email.get("Message-ID", "").strip("<>")
                        in_reply_to = original_email.get("In-Reply-To", "").strip("<>")
                        references = original_email.get("References", "")
                        original_sender = original_email.get("From", "")
                        original_date = original_email.get("Date", "")
                        
                        if msg_id:
                            thread_message_ids.add(msg_id)
                        if in_reply_to:
                            thread_message_ids.add(in_reply_to)
                        if references:
                            for ref in references.split():
                                thread_message_ids.add(ref.strip("<>"))
                        
                        logger.info(f"Original email has {len(thread_message_ids)} thread references, in_reply_to={bool(in_reply_to)}")
                except Exception as e:
                    logger.debug(f"Could not fetch original email by ID: {e}")
            
            # Check if this is a true thread (has In-Reply-To or References)
            has_thread_headers = len(thread_message_ids) > 1  # More than just its own Message-ID
            
            # Step 2: If we have thread references, search for related emails
            if has_thread_headers:
                for ref_id in thread_message_ids:
                    if not ref_id or len(ref_id) < 5:  # Skip empty/invalid IDs
                        continue
                    try:
                        # Search for emails that reference this message
                        for header in ['Message-ID', 'References', 'In-Reply-To']:
                            try:
                                status, msg_ids = conn.search(None, f'HEADER {header} "{ref_id}"')
                                if status == "OK" and msg_ids[0]:
                                    found_ids.update(msg_ids[0].split())
                            except:
                                pass
                    except Exception as e:
                        logger.debug(f"Header search failed for {ref_id}: {e}")
                
                logger.info(f"Thread search found {len(found_ids)} messages")
            
            # Step 3: If no thread headers but we have subject, try subject+sender matching
            # This groups emails like "Security alert" from the same sender
            if len(found_ids) <= 1 and subject and original_sender:
                base_subject = re.sub(r'^(Re:|Fwd:|RE:|FW:|Fw:)\s*', '', subject, flags=re.IGNORECASE).strip()
                
                # Extract sender email
                sender_match = re.search(r'<([^>]+)>', original_sender)
                sender_email = sender_match.group(1) if sender_match else original_sender
                
                if base_subject and sender_email:
                    try:
                        # Search by both subject AND from address
                        search_subject = base_subject.replace('"', '\\"')
                        search_from = sender_email.replace('"', '\\"')
                        
                        status, msg_ids = conn.search(None, f'SUBJECT "{search_subject}" FROM "{search_from}"')
                        if status == "OK" and msg_ids[0]:
                            # Limit to last 20 to avoid grouping ALL security alerts ever
                            matching_ids = msg_ids[0].split()[-20:]
                            found_ids.update(matching_ids)
                            logger.info(f"Subject+sender search found {len(matching_ids)} messages for: {base_subject} from {sender_email}")
                    except Exception as e:
                        logger.debug(f"Subject+sender search failed: {e}")
            
            # Step 4: If still no thread found (single email, no replies), just return the original
            if len(found_ids) <= 1 and original_email:
                logger.info("Single email, no thread found")
                transformed = self._transform_email(
                    original_email, 
                    conversation_id,
                    include_body=True
                )
                return {
                    "conversation_id": conversation_id,
                    "messages": [transformed],
                    "count": 1,
                }
            
            # Limit to prevent processing too many emails
            if len(found_ids) > 50:
                logger.warning(f"Too many messages ({len(found_ids)}), limiting to 50")
                found_ids = set(list(found_ids)[:50])
            
            logger.info(f"Fetching {len(found_ids)} messages in conversation")
            
            # Fetch all found messages with full body
            for msg_id in found_ids:
                try:
                    status, data = conn.fetch(msg_id, "(RFC822 FLAGS)")
                    if status != "OK":
                        continue
                    
                    flags_data = data[0][0] if isinstance(data[0], tuple) else b""
                    is_read = b"\\Seen" in flags_data
                    is_flagged = b"\\Flagged" in flags_data
                    
                    raw_email = data[0][1] if isinstance(data[0], tuple) else data[0]
                    msg = email.message_from_bytes(raw_email)
                    
                    transformed = self._transform_email(msg, msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id), include_body=True)
                    transformed["is_read"] = is_read
                    transformed["is_flagged"] = is_flagged
                    
                    messages.append(transformed)
                except Exception as e:
                    logger.error(f"Error parsing conversation email {msg_id}: {e}")
                    continue
            
            # Remove duplicates by message_id
            seen_ids = set()
            unique_messages = []
            for msg in messages:
                msg_id = msg.get("message_id") or msg.get("id")
                if msg_id not in seen_ids:
                    seen_ids.add(msg_id)
                    unique_messages.append(msg)
            
            # Sort by date (oldest first for conversation view)
            unique_messages.sort(key=lambda x: x.get("received_at") or "")
            
            logger.info(f"Returning {len(unique_messages)} messages in thread")
            
            return {
                "conversation_id": conversation_id,
                "messages": unique_messages,
                "count": len(unique_messages),
            }
            
        except Exception as e:
            logger.error(f"Error fetching conversation: {e}")
            return {"messages": [], "error": str(e)}
    
    async def get_mail_folders(self, email_address: str, app_password: str) -> List[Dict]:
        """Get available mail folders."""
        conn = self._get_connection(email_address, app_password)
        if not conn:
            return []
        
        try:
            status, folders = conn.list()
            if status != "OK":
                return []
            
            result = []
            for folder in folders:
                # Parse folder name
                match = re.search(rb'"([^"]*)" "?([^"]*)"?$', folder)
                if match:
                    folder_name = match.group(2).decode()
                    
                    # Get message count
                    try:
                        status, data = conn.select(folder_name, readonly=True)
                        if status == "OK":
                            count = int(data[0])
                        else:
                            count = 0
                    except:
                        count = 0
                    
                    result.append({
                        "id": folder_name,
                        "displayName": folder_name.replace("[Gmail]/", ""),
                        "totalItemCount": count,
                    })
            
            return result
            
        except Exception as e:
            logger.error(f"Error listing folders: {e}")
            return []
    
    async def mark_as_read(
        self,
        email_address: str,
        app_password: str,
        email_id: str,
        folder: str = "inbox",
        is_read: bool = True,
    ) -> bool:
        """Mark email as read or unread."""
        conn = self._get_connection(email_address, app_password)
        if not conn:
            return False
        
        try:
            folder_name = GMAIL_FOLDERS.get(folder.lower(), folder)
            conn.select(folder_name, readonly=False)
            
            if is_read:
                conn.store(email_id.encode(), "+FLAGS", "\\Seen")
            else:
                conn.store(email_id.encode(), "-FLAGS", "\\Seen")
            
            return True
        except Exception as e:
            logger.error(f"Error marking email: {e}")
            return False
    
    async def send_email(
        self,
        email_address: str,
        app_password: str,
        to: List[str],
        subject: str,
        body: str,
        cc: List[str] = None,
        bcc: List[str] = None,
        is_html: bool = False,
        reply_to_id: str = None,
        attachments: List[Dict] = None,
    ) -> Dict[str, Any]:
        """
        Send an email via Gmail SMTP.
        
        Args:
            email_address: Sender's Gmail address
            app_password: Gmail App Password
            to: List of recipient email addresses
            subject: Email subject
            body: Email body (plain text or HTML)
            cc: List of CC recipients
            bcc: List of BCC recipients
            is_html: Whether body is HTML
            reply_to_id: Message-ID to reply to (for threading)
            attachments: List of attachments [{"filename": str, "data": base64_str, "content_type": str}]
        
        Returns:
            {"success": True, "message_id": str} or {"success": False, "error": str}
        """
        try:
            # Create message
            if attachments:
                msg = MIMEMultipart('mixed')
                # Add body
                body_part = MIMEMultipart('alternative')
                if is_html:
                    body_part.attach(MIMEText(body, 'html', 'utf-8'))
                else:
                    body_part.attach(MIMEText(body, 'plain', 'utf-8'))
                msg.attach(body_part)
                
                # Add attachments
                for attachment in attachments:
                    try:
                        data = base64.b64decode(attachment['data'])
                        part = MIMEBase('application', 'octet-stream')
                        part.set_payload(data)
                        encoders.encode_base64(part)
                        part.add_header(
                            'Content-Disposition',
                            f'attachment; filename="{attachment["filename"]}"'
                        )
                        msg.attach(part)
                    except Exception as e:
                        logger.warning(f"Failed to attach {attachment.get('filename')}: {e}")
            else:
                if is_html:
                    msg = MIMEMultipart('alternative')
                    msg.attach(MIMEText(body, 'html', 'utf-8'))
                else:
                    msg = MIMEText(body, 'plain', 'utf-8')
            
            # Set headers
            msg['From'] = email_address
            msg['To'] = ', '.join(to)
            msg['Subject'] = subject
            msg['Date'] = formatdate(localtime=True)
            
            if cc:
                msg['Cc'] = ', '.join(cc)
            
            # For threading (replies)
            if reply_to_id:
                msg['In-Reply-To'] = f'<{reply_to_id}>'
                msg['References'] = f'<{reply_to_id}>'
            
            # All recipients for SMTP
            all_recipients = list(to)
            if cc:
                all_recipients.extend(cc)
            if bcc:
                all_recipients.extend(bcc)
            
            # Send via SMTP
            with smtplib.SMTP_SSL(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT) as server:
                server.login(email_address, app_password)
                server.send_message(msg, from_addr=email_address, to_addrs=all_recipients)
            
            logger.info(f"Email sent from {email_address} to {to}")
            return {
                "success": True,
                "message": "Email sent successfully",
                "to": to,
                "subject": subject,
            }
            
        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"SMTP authentication failed: {e}")
            return {"success": False, "error": "Authentication failed. Check your App Password."}
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error: {e}")
            return {"success": False, "error": f"Failed to send email: {str(e)}"}
        except Exception as e:
            logger.error(f"Error sending email: {e}")
            return {"success": False, "error": str(e)}
    
    async def save_draft(
        self,
        email_address: str,
        app_password: str,
        to: List[str],
        subject: str,
        body: str,
        cc: List[str] = None,
        is_html: bool = False,
    ) -> Dict[str, Any]:
        """
        Save an email as draft in Gmail.
        
        Returns:
            {"success": True, "draft_id": str} or {"success": False, "error": str}
        """
        conn = self._get_connection(email_address, app_password)
        if not conn:
            return {"success": False, "error": "Failed to connect to Gmail"}
        
        try:
            # Create message
            if is_html:
                msg = MIMEMultipart('alternative')
                msg.attach(MIMEText(body, 'html', 'utf-8'))
            else:
                msg = MIMEText(body, 'plain', 'utf-8')
            
            msg['From'] = email_address
            msg['To'] = ', '.join(to) if to else ''
            msg['Subject'] = subject
            msg['Date'] = formatdate(localtime=True)
            
            if cc:
                msg['Cc'] = ', '.join(cc)
            
            # Append to Drafts folder
            drafts_folder = '"[Gmail]/Drafts"'
            status, data = conn.append(
                drafts_folder,
                '\\Draft',
                None,
                msg.as_bytes()
            )
            
            if status == 'OK':
                logger.info(f"Draft saved for {email_address}")
                return {
                    "success": True,
                    "message": "Draft saved successfully",
                    "subject": subject,
                }
            else:
                return {"success": False, "error": f"Failed to save draft: {status}"}
                
        except Exception as e:
            logger.error(f"Error saving draft: {e}")
            return {"success": False, "error": str(e)}
    
    async def delete_draft(
        self,
        email_address: str,
        app_password: str,
        draft_id: str,
    ) -> bool:
        """Delete a draft email."""
        conn = self._get_connection(email_address, app_password)
        if not conn:
            return False
        
        try:
            drafts_folder = '"[Gmail]/Drafts"'
            conn.select(drafts_folder, readonly=False)
            conn.store(draft_id.encode(), '+FLAGS', '\\Deleted')
            conn.expunge()
            logger.info(f"Draft {draft_id} deleted")
            return True
        except Exception as e:
            logger.error(f"Error deleting draft: {e}")
            return False
    
    async def get_drafts(
        self,
        email_address: str,
        app_password: str,
        top: int = 20,
    ) -> Dict[str, Any]:
        """Get all draft emails."""
        return await self.get_emails(
            email_address=email_address,
            app_password=app_password,
            folder="drafts",
            top=top,
        )
    
    def disconnect(self, email_address: str):
        """Close connection for a user."""
        cache_key = email_address
        if cache_key in self._connections:
            try:
                self._connections[cache_key].logout()
            except:
                pass
            del self._connections[cache_key]
    
    def disconnect_all(self):
        """Close all connections."""
        for conn in self._connections.values():
            try:
                conn.logout()
            except:
                pass
        self._connections.clear()


# Singleton instance
gmail_service = GmailService()
