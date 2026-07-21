from jose import jwt
from datetime import datetime, timedelta, timezone
from cryptography.fernet import Fernet
import bcrypt

SECRET_KEY = "eu90234lksdvv345678ertyujjhgbfv98i1f3z2dh4tg6dy54fg4d5f6g7h8j9k0l1m2n3o4p5q6r7s8t9u0v1w2x3y4"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# Stable base64-encoded 32-byte key for SSN encryption
FERNET_KEY = b"E2csgvc4QBYwniBx31UHmuRvZ5hyGErR1n96sQkzzK4="
cipher_suite = Fernet(FERNET_KEY)


def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password using bcrypt"""
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False


def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def encrypt_ssn(ssn: str) -> str:
    """Encrypt SSN using AES-256 (Fernet)"""
    if not ssn:
        return ""
    return cipher_suite.encrypt(ssn.encode()).decode()


def decrypt_ssn(encrypted_ssn: str) -> str:
    """Decrypt SSN using AES-256 (Fernet)"""
    if not encrypted_ssn:
        return ""
    try:
        return cipher_suite.decrypt(encrypted_ssn.encode()).decode()
    except Exception:
        return "DECRYPTION_ERROR"
