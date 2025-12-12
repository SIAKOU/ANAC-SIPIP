"""
User CRUD Operations
=================

CRUD operations for user management.
"""

from sqlalchemy.future import select
from sqlalchemy import and_
from typing import Optional, List
from datetime import datetime

# Handle User import with fallback for circular imports
try:
    from ..database import User
except (ImportError, ValueError):
    # Fallback for direct execution or circular import issues
    try:
        from ..models.user import User
    except (ImportError, ValueError):
        # Direct execution fallback
        from dashboard.backend.models.user import User

from ..schemas.user import UserCreate, UserUpdate
from ..auth.password import hash_password

async def get_user(db, user_id: int) -> Optional[User]:
    """Get a user by ID"""
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalars().first()

async def get_user_by_username(db, username: str) -> Optional[User]:
    """Get a user by username"""
    result = await db.execute(select(User).where(User.username == username))
    return result.scalars().first()

async def get_user_by_email(db, email: str) -> Optional[User]:
    """Get a user by email"""
    result = await db.execute(select(User).where(User.email == email))
    return result.scalars().first()

async def get_users(db, skip: int = 0, limit: int = 100) -> List[User]:
    """Get all users with pagination"""
    result = await db.execute(select(User).offset(skip).limit(limit))
    return result.scalars().all()

async def create_user(db, user: UserCreate) -> User:
    """Create a new user"""
    db_user = User(
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        hashed_password=hash_password(user.password),
        role=user.role
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    return db_user

async def update_user(db, user_id: int, user_update: UserUpdate) -> Optional[User]:
    """Update a user"""
    db_user = await get_user(db, user_id)
    if not db_user:
        return None
    
    update_data = user_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_user, key, value)
    
    db_user.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(db_user)
    return db_user

async def delete_user(db, user_id: int) -> bool:
    """Delete a user"""
    db_user = await get_user(db, user_id)
    if not db_user:
        return False
    
    await db.delete(db_user)
    await db.commit()
    return True

async def authenticate_user(db, username: str, password: str) -> Optional[User]:
    """Authenticate a user"""
    # This would use the password verification functions
    # Implementation depends on your authentication system
    pass