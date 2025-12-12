from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from typing import Optional
from datetime import datetime
from ..dependencies import get_current_user
from ...backend.models.user import User

# Security scheme for Swagger UI
security = HTTPBearer()

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token"""
    try:
        token = credentials.credentials
        payload = jwt.decode(token, "SECRET_KEY", algorithms=["HS256"])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def verify_admin_role(current_user: User = Depends(get_current_user)):
    """Verify that the current user has admin role"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

async def verify_supervisor_role(current_user: User = Depends(get_current_user)):
    """Verify that the current user has supervisor or admin role"""
    if current_user.role not in ["admin", "supervisor"]:
        raise HTTPException(status_code=403, detail="Supervisor or admin access required")
    return current_user