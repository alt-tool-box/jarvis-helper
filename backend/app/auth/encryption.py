"""Encryption utilities for sensitive data like email passwords."""

import base64
import hashlib
from cryptography.fernet import Fernet
from config import ENCRYPTION_KEY, get_logger

logger = get_logger("encryption")


def _get_fernet_key() -> bytes:
    """
    Get or generate a valid Fernet key from the config.
    Fernet requires exactly 32 url-safe base64-encoded bytes.
    """
    # If the key is already valid Fernet format (44 chars base64), use it
    try:
        if len(ENCRYPTION_KEY) == 44:
            # Try to use it directly
            Fernet(ENCRYPTION_KEY.encode())
            return ENCRYPTION_KEY.encode()
    except Exception:
        pass
    
    # Otherwise, derive a valid key from the config key using SHA256
    key_hash = hashlib.sha256(ENCRYPTION_KEY.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key_hash)
    return fernet_key


# Initialize Fernet cipher
_fernet = Fernet(_get_fernet_key())


def encrypt_password(password: str) -> str:
    """
    Encrypt a password for secure storage.
    
    Args:
        password: Plain text password to encrypt
        
    Returns:
        Encrypted password as base64 string
    """
    if not password:
        return ""
    
    try:
        encrypted = _fernet.encrypt(password.encode())
        return encrypted.decode()
    except Exception as e:
        logger.error(f"Encryption failed: {e}")
        raise ValueError("Failed to encrypt password")


def decrypt_password(encrypted_password: str) -> str:
    """
    Decrypt a stored password.
    
    Args:
        encrypted_password: Base64 encrypted password
        
    Returns:
        Plain text password
    """
    if not encrypted_password:
        return ""
    
    try:
        decrypted = _fernet.decrypt(encrypted_password.encode())
        return decrypted.decode()
    except Exception as e:
        logger.error(f"Decryption failed: {e}")
        raise ValueError("Failed to decrypt password - key may have changed")
