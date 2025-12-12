"""
JWT Handler for Authentication
============================

Handles JWT token creation, validation, and refresh functionality.
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import jwt
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging

from ..config import settings

# Logger
logger = logging.getLogger(__name__)

# Security scheme for FastAPI
security = HTTPBearer()

class JWTHandler:
    """Handles JWT token operations"""
    
    def __init__(self, secret_key: str = None, algorithm: str = None):
        self.secret_key = secret_key or settings.SECRET_KEY
        self.algorithm = algorithm or settings.ALGORITHM
        self.access_token_expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
    
    def create_access_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """
        Create a JWT access token.
        
        Args:
            data: Data to encode in the token
            expires_delta: Token expiration time
            
        Returns:
            Encoded JWT token
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def create_refresh_token(self, data: Dict[str, Any]) -> str:
        """
        Create a JWT refresh token.
        
        Args:
            data: Data to encode in the token
            
        Returns:
            Encoded JWT refresh token
        """
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=7)  # Refresh token valid for 7 days
        to_encode.update({"exp": expire, "type": "refresh"})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def decode_token(self, token: str) -> Dict[str, Any]:
        """
        Decode a JWT token.
        
        Args:
            token: JWT token to decode
            
        Returns:
            Decoded token data
            
        Raises:
            HTTPException: If token is invalid or expired
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired"
            )
        except jwt.JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
    
    def verify_token(self, token: str) -> bool:
        """
        Verify if a token is valid.
        
        Args:
            token: JWT token to verify
            
        Returns:
            True if token is valid, False otherwise
        """
        try:
            self.decode_token(token)
            return True
        except HTTPException:
            return False
    
    def get_token_data(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Get data from a token without raising exceptions.
        
        Args:
            token: JWT token
            
        Returns:
            Token data if valid, None otherwise
        """
        try:
            return self.decode_token(token)
        except HTTPException:
            return None

# Create a global instance for convenience
jwt_handler = JWTHandler()

# Standalone functions for backward compatibility
def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    return jwt_handler.create_access_token(data, expires_delta)

def decode_token(token: str) -> Dict[str, Any]:
    """Decode a JWT token."""
    return jwt_handler.decode_token(token)

def verify_token(token: str) -> bool:
    """Verify if a token is valid."""
    return jwt_handler.verify_token(token)

def get_token_data(token: str) -> Optional[Dict[str, Any]]:
    """Get data from a token without raising exceptions."""
    return jwt_handler.get_token_data(token)

# FastAPI dependency for extracting token from Authorization header
async def get_token_from_header(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Extract token from Authorization header."""
    return credentials.credentials

# FastAPI dependency for verifying token
async def verify_token_dependency(token: str = Depends(get_token_from_header)) -> str:
    """Verify token and return it if valid."""
    if not verify_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
    return token