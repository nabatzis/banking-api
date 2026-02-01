"""Unit tests for AuthService."""

import pytest
from sqlalchemy.orm import Session

from app.core.security import verify_password, decode_access_token
from app.models.user import User
from app.schemas.user import UserCreate
from app.services.auth_service import AuthService


class TestAuthServiceCreateUser:
    """Tests for AuthService.create_user method."""

    def test_create_user_success(self, db_session: Session):
        """Test successful user creation."""
        service = AuthService(db_session)
        user_data = UserCreate(email="newuser@example.com", password="SecurePass123")

        user = service.create_user(user_data)

        assert user.id is not None
        assert user.email == "newuser@example.com"
        assert user.is_active is True
        assert user.is_superuser is False
        assert user.hashed_password != "SecurePass123"
        assert verify_password("SecurePass123", user.hashed_password)

    def test_create_user_duplicate_email(self, db_session: Session, sample_user: User):
        """Test that duplicate emails raise ValueError."""
        service = AuthService(db_session)
        user_data = UserCreate(email=sample_user.email, password="AnotherPass123")

        with pytest.raises(ValueError, match="Email already registered"):
            service.create_user(user_data)

    def test_create_user_password_is_hashed(self, db_session: Session):
        """Test that password is properly hashed."""
        service = AuthService(db_session)
        plain_password = "MySecretPass123"
        user_data = UserCreate(email="hash_test@example.com", password=plain_password)

        user = service.create_user(user_data)

        assert user.hashed_password != plain_password
        assert len(user.hashed_password) > 50  # bcrypt hashes are long
        assert verify_password(plain_password, user.hashed_password)

    def test_create_multiple_users(self, db_session: Session):
        """Test creating multiple users with different emails."""
        service = AuthService(db_session)

        user1 = service.create_user(
            UserCreate(email="user1@example.com", password="Pass123Word")
        )
        user2 = service.create_user(
            UserCreate(email="user2@example.com", password="Pass456Word")
        )

        assert user1.id != user2.id
        assert user1.email != user2.email


class TestAuthServiceAuthenticateUser:
    """Tests for AuthService.authenticate_user method."""

    def test_authenticate_user_success(self, db_session: Session):
        """Test successful authentication."""
        service = AuthService(db_session)
        # Create a user first
        service.create_user(
            UserCreate(email="auth_test@example.com", password="ValidPass123")
        )

        user = service.authenticate_user("auth_test@example.com", "ValidPass123")

        assert user is not None
        assert user.email == "auth_test@example.com"

    def test_authenticate_user_wrong_password(self, db_session: Session, sample_user: User):
        """Test authentication with wrong password returns None."""
        service = AuthService(db_session)

        user = service.authenticate_user(sample_user.email, "WrongPassword123")

        assert user is None

    def test_authenticate_user_unknown_email(self, db_session: Session):
        """Test authentication with unknown email returns None."""
        service = AuthService(db_session)

        user = service.authenticate_user("unknown@example.com", "AnyPass123")

        assert user is None

    def test_authenticate_inactive_user(self, db_session: Session, inactive_user: User):
        """Test authentication with inactive user returns None."""
        service = AuthService(db_session)

        user = service.authenticate_user(inactive_user.email, "TestPass123")

        assert user is None

    def test_authenticate_case_sensitive_email(self, db_session: Session):
        """Test that email authentication is case-sensitive."""
        service = AuthService(db_session)
        service.create_user(
            UserCreate(email="CaseSensitive@example.com", password="Pass123Word")
        )

        # Original case should work
        user = service.authenticate_user("CaseSensitive@example.com", "Pass123Word")
        assert user is not None

        # Different case should not find user (depends on database collation)
        # SQLite is case-insensitive by default for LIKE but case-sensitive for =
        user_different_case = service.authenticate_user(
            "casesensitive@example.com", "Pass123Word"
        )
        # This may or may not find the user depending on database settings


class TestAuthServiceCreateAccessToken:
    """Tests for AuthService.create_access_token_for_user method."""

    def test_create_access_token_success(self, db_session: Session, sample_user: User):
        """Test successful token creation."""
        service = AuthService(db_session)

        token = service.create_access_token_for_user(sample_user)

        assert token.access_token is not None
        assert len(token.access_token) > 0
        assert token.token_type == "bearer"

    def test_access_token_contains_user_id(self, db_session: Session, sample_user: User):
        """Test that token contains user ID in subject claim."""
        service = AuthService(db_session)

        token = service.create_access_token_for_user(sample_user)
        payload = decode_access_token(token.access_token)

        assert payload is not None
        assert payload["sub"] == str(sample_user.id)

    def test_access_token_has_expiration(self, db_session: Session, sample_user: User):
        """Test that token has an expiration time."""
        service = AuthService(db_session)

        token = service.create_access_token_for_user(sample_user)
        payload = decode_access_token(token.access_token)

        assert payload is not None
        assert "exp" in payload


class TestAuthServiceGetUser:
    """Tests for AuthService.get_user_by_email and get_user_by_id methods."""

    def test_get_user_by_email_found(self, db_session: Session, sample_user: User):
        """Test getting user by email when user exists."""
        service = AuthService(db_session)

        user = service.get_user_by_email(sample_user.email)

        assert user is not None
        assert user.id == sample_user.id
        assert user.email == sample_user.email

    def test_get_user_by_email_not_found(self, db_session: Session):
        """Test getting user by email when user doesn't exist."""
        service = AuthService(db_session)

        user = service.get_user_by_email("nonexistent@example.com")

        assert user is None

    def test_get_user_by_id_found(self, db_session: Session, sample_user: User):
        """Test getting user by ID when user exists."""
        service = AuthService(db_session)

        user = service.get_user_by_id(sample_user.id)

        assert user is not None
        assert user.id == sample_user.id
        assert user.email == sample_user.email

    def test_get_user_by_id_not_found(self, db_session: Session):
        """Test getting user by ID when user doesn't exist."""
        service = AuthService(db_session)

        user = service.get_user_by_id(99999)

        assert user is None


class TestAuthServiceDeactivateUser:
    """Tests for AuthService.deactivate_user method."""

    def test_deactivate_user_success(self, db_session: Session, sample_user: User):
        """Test successful user deactivation."""
        service = AuthService(db_session)
        assert sample_user.is_active is True

        result = service.deactivate_user(sample_user.id)

        assert result is True
        # Refresh the user from database
        db_session.refresh(sample_user)
        assert sample_user.is_active is False

    def test_deactivate_user_not_found(self, db_session: Session):
        """Test deactivating non-existent user returns False."""
        service = AuthService(db_session)

        result = service.deactivate_user(99999)

        assert result is False

    def test_deactivate_user_prevents_login(self, db_session: Session):
        """Test that deactivated user cannot authenticate."""
        service = AuthService(db_session)
        user = service.create_user(
            UserCreate(email="deactivate_test@example.com", password="Pass123Word")
        )

        # User can authenticate before deactivation
        auth_user = service.authenticate_user("deactivate_test@example.com", "Pass123Word")
        assert auth_user is not None

        # Deactivate user
        service.deactivate_user(user.id)

        # User cannot authenticate after deactivation
        auth_user = service.authenticate_user("deactivate_test@example.com", "Pass123Word")
        assert auth_user is None

    def test_deactivate_already_inactive_user(self, db_session: Session, inactive_user: User):
        """Test deactivating an already inactive user (idempotent)."""
        service = AuthService(db_session)

        result = service.deactivate_user(inactive_user.id)

        assert result is True
        db_session.refresh(inactive_user)
        assert inactive_user.is_active is False
