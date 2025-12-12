"""
User Model Schema
================

Pydantic models for user-related operations.
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

class UserBase(BaseModel):
    """Base user model"""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: Optional[str] = Field(None, max_length=100)

class UserCreate(UserBase):
    """Model for creating a new user"""
    password: str = Field(..., min_length=8)
    role: str = Field(default="operator")

class UserUpdate(BaseModel):
    """Model for updating a user"""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, max_length=100)
    role: Optional[str] = None
    is_active: Optional[bool] = None

class UserInDBBase(UserBase):
    """Base model for user in database"""
    id: int
    role: str
    is_active: bool
    is_superuser: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class User(UserInDBBase):
    """User model for API responses"""
    pass

class UserInDB(UserInDBBase):
    """User model with hashed password for database"""
    hashed_password: str

class Token(BaseModel):
    """Token model for authentication"""
    access_token: str
    token_type: str

class TokenData(BaseModel):
    """Token data model"""
    username: Optional[str] = None

class UserLogin(BaseModel):
    """Model for user login"""
    username: str
    password: str