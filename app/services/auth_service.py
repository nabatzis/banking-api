"""Authentication service for user management."""

from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User
from app.schemas.user import UserCreate, Token

settings = get_settings()
logger = get_logger()


class AuthService:
    """Service for authentication operations."""

    def __init__(self, db: Session):
        self.db = db

    def create_user(self, user_data: UserCreate) -> User:
        """Create a new user account."""
        # Check if email already exists
        existing_user = self.get_user_by_email(user_data.email)
        if existing_user:
            logger.warning(
                "Registration attempt with existing email",
                extra={"email": user_data.email},
            )
            raise ValueError("Email already registered")

        # Create user with hashed password
        hashed_password = get_password_hash(user_data.password)
        user = User(
            email=user_data.email,
            hashed_password=hashed_password,
        )

        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)

        logger.info(
            "New user registered",
            extra={"user_id": user.id, "email": user.email},
        )
        return user

    def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """Authenticate a user by email and password."""
        user = self.get_user_by_email(email)
        if not user:
            logger.warning(
                "Login attempt with unknown email",
                extra={"email": email},
            )
            return None

        if not verify_password(password, user.hashed_password):
            logger.warning(
                "Login attempt with invalid password",
                extra={"user_id": user.id, "email": email},
            )
            return None

        if not user.is_active:
            logger.warning(
                "Login attempt with inactive account",
                extra={"user_id": user.id, "email": email},
            )
            return None

        logger.info(
            "User authenticated successfully",
            extra={"user_id": user.id, "email": email},
        )
        return user

    def create_access_token_for_user(self, user: User) -> Token:
        """Create a JWT access token for a user."""
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": str(user.id)},
            expires_delta=access_token_expires,
        )
        return Token(access_token=access_token)

    def get_user_by_email(self, email: str) -> Optional[User]:
        """Get a user by email address."""
        return self.db.query(User).filter(User.email == email).first()

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        """Get a user by ID."""
        return self.db.query(User).filter(User.id == user_id).first()

    def deactivate_user(self, user_id: int) -> bool:
        """Deactivate a user account."""
        user = self.get_user_by_id(user_id)
        if not user:
            return False

        user.is_active = False
        self.db.commit()

        logger.info("User deactivated", extra={"user_id": user_id})
        return True
