"""
Authentication API Routes
=====================

API routes for user authentication and authorization.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import logging

from ...backend.services.user_service import UserService
from ...backend.schemas.user import UserCreate, User, UserLogin, Token
from ...backend.auth.security import create_access_token, authenticate_user
from ...backend.database import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)

@router.post("/login", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    """Login and get access token"""
    user = await authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/register", response_model=User)
async def register_user(user: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user"""
    try:
        db_user = await UserService.create_new_user(db, user)
        logger.info(f"User registered: {db_user.username}")
        return db_user
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@router.post("/logout")
async def logout():
    """Logout user"""
    # In a real implementation, you might want to invalidate the token
    return {"message": "Successfully logged out"}

@router.post("/refresh", response_model=Token)
async def refresh_token():
    """Refresh access token"""
    # In a real implementation, you would validate the refresh token
    # and generate a new access token
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Token refresh not implemented"
    )