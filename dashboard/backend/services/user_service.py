"""
User Service
============

Service layer for user management operations.
"""

from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession

from ..crud.user import (
    get_user, get_user_by_username, get_user_by_email, 
    get_users, create_user, update_user, delete_user
)
from ..schemas.user import UserCreate, UserUpdate
from ..models.user import User

class UserService:
    """Service class for user management operations"""
    
    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
        """Get a user by ID"""
        return await get_user(db, user_id)
    
    @staticmethod
    async def get_user_by_username(db: AsyncSession, username: str) -> Optional[User]:
        """Get a user by username"""
        return await get_user_by_username(db, username)
    
    @staticmethod
    async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
        """Get a user by email"""
        return await get_user_by_email(db, email)
    
    @staticmethod
    async def get_all_users(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[User]:
        """Get all users with pagination"""
        return await get_users(db, skip, limit)
    
    @staticmethod
    async def create_new_user(db: AsyncSession, user_data: UserCreate) -> User:
        """Create a new user"""
        return await create_user(db, user_data)
    
    @staticmethod
    async def update_existing_user(db: AsyncSession, user_id: int, user_data: UserUpdate) -> Optional[User]:
        """Update an existing user"""
        return await update_user(db, user_id, user_data)
    
    @staticmethod
    async def delete_existing_user(db: AsyncSession, user_id: int) -> bool:
        """Delete a user"""
        return await delete_user(db, user_id)

# Global instance
user_service = UserService()