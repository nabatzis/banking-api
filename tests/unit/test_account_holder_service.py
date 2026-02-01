"""Unit tests for AccountHolderService."""

from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.account_holder import AccountHolder
from app.models.account import Account, AccountStatus
from app.schemas.account_holder import AccountHolderCreate, AccountHolderUpdate
from app.services.account_holder_service import AccountHolderService


class TestAccountHolderServiceCreate:
    """Tests for AccountHolderService.create_account_holder method."""

    def test_create_account_holder_success(self, db_session: Session, sample_user: User):
        """Test successful account holder creation."""
        service = AccountHolderService(db_session)
        data = AccountHolderCreate(
            first_name="Jane",
            last_name="Smith",
            date_of_birth=date(1985, 6, 20),
            phone_number="+1987654321",
            address="456 Oak Avenue",
            city="Los Angeles",
            state="CA",
            postal_code="90001",
            country="USA",
            tax_id="987-65-4321",
        )

        account_holder = service.create_account_holder(sample_user, data)

        assert account_holder.id is not None
        assert account_holder.user_id == sample_user.id
        assert account_holder.first_name == "Jane"
        assert account_holder.last_name == "Smith"
        assert account_holder.date_of_birth == date(1985, 6, 20)
        assert account_holder.phone_number == "+1987654321"
        assert account_holder.address == "456 Oak Avenue"
        assert account_holder.city == "Los Angeles"
        assert account_holder.state == "CA"
        assert account_holder.postal_code == "90001"
        assert account_holder.country == "USA"
        assert account_holder.tax_id == "987-65-4321"

    def test_create_account_holder_duplicate_user(
        self, db_session: Session, sample_user: User, sample_account_holder: AccountHolder
    ):
        """Test that creating duplicate account holder for same user raises ValueError."""
        service = AccountHolderService(db_session)
        data = AccountHolderCreate(
            first_name="Duplicate",
            last_name="User",
            date_of_birth=date(1990, 1, 1),
        )

        with pytest.raises(ValueError, match="User already has an account holder profile"):
            service.create_account_holder(sample_user, data)

    def test_create_account_holder_minimal_data(self, db_session: Session):
        """Test creating account holder with only required fields."""
        # Create a new user for this test
        from app.core.security import get_password_hash

        user = User(
            email="minimal@example.com",
            hashed_password=get_password_hash("Pass123Word"),
            is_active=True,
        )
        db_session.add(user)
        db_session.commit()

        service = AccountHolderService(db_session)
        data = AccountHolderCreate(
            first_name="Minimal",
            last_name="Fields",
            date_of_birth=date(2000, 12, 31),
        )

        account_holder = service.create_account_holder(user, data)

        assert account_holder.id is not None
        assert account_holder.first_name == "Minimal"
        assert account_holder.last_name == "Fields"
        assert account_holder.date_of_birth == date(2000, 12, 31)
        assert account_holder.phone_number is None
        assert account_holder.address is None
        assert account_holder.country == "USA"  # default value


class TestAccountHolderServiceGet:
    """Tests for AccountHolderService get methods."""

    def test_get_account_holder_found(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test getting account holder by ID when it exists."""
        service = AccountHolderService(db_session)

        result = service.get_account_holder(sample_account_holder.id)

        assert result is not None
        assert result.id == sample_account_holder.id
        assert result.first_name == sample_account_holder.first_name

    def test_get_account_holder_not_found(self, db_session: Session):
        """Test getting account holder by ID when it doesn't exist."""
        service = AccountHolderService(db_session)

        result = service.get_account_holder(99999)

        assert result is None

    def test_get_account_holder_by_user_id_found(
        self, db_session: Session, sample_user: User, sample_account_holder: AccountHolder
    ):
        """Test getting account holder by user ID when it exists."""
        service = AccountHolderService(db_session)

        result = service.get_account_holder_by_user_id(sample_user.id)

        assert result is not None
        assert result.user_id == sample_user.id
        assert result.id == sample_account_holder.id

    def test_get_account_holder_by_user_id_not_found(
        self, db_session: Session, sample_user: User
    ):
        """Test getting account holder by user ID when it doesn't exist."""
        # sample_user without account holder profile
        from app.core.security import get_password_hash

        user_without_profile = User(
            email="no_profile@example.com",
            hashed_password=get_password_hash("Pass123Word"),
            is_active=True,
        )
        db_session.add(user_without_profile)
        db_session.commit()

        service = AccountHolderService(db_session)

        result = service.get_account_holder_by_user_id(user_without_profile.id)

        assert result is None


class TestAccountHolderServiceUpdate:
    """Tests for AccountHolderService.update_account_holder method."""

    def test_update_account_holder_single_field(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test updating a single field."""
        service = AccountHolderService(db_session)
        data = AccountHolderUpdate(first_name="Updated")

        result = service.update_account_holder(sample_account_holder.id, data)

        assert result is not None
        assert result.first_name == "Updated"
        assert result.last_name == sample_account_holder.last_name  # Unchanged

    def test_update_account_holder_multiple_fields(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test updating multiple fields at once."""
        service = AccountHolderService(db_session)
        data = AccountHolderUpdate(
            first_name="New First",
            last_name="New Last",
            phone_number="+9999999999",
            city="Chicago",
        )

        result = service.update_account_holder(sample_account_holder.id, data)

        assert result is not None
        assert result.first_name == "New First"
        assert result.last_name == "New Last"
        assert result.phone_number == "+9999999999"
        assert result.city == "Chicago"

    def test_update_account_holder_not_found(self, db_session: Session):
        """Test updating non-existent account holder returns None."""
        service = AccountHolderService(db_session)
        data = AccountHolderUpdate(first_name="Ghost")

        result = service.update_account_holder(99999, data)

        assert result is None

    def test_update_account_holder_partial_update(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test that unset fields are not changed (exclude_unset=True)."""
        service = AccountHolderService(db_session)
        original_last_name = sample_account_holder.last_name
        original_address = sample_account_holder.address

        data = AccountHolderUpdate(first_name="Partial")

        result = service.update_account_holder(sample_account_holder.id, data)

        assert result is not None
        assert result.first_name == "Partial"
        assert result.last_name == original_last_name
        assert result.address == original_address


class TestAccountHolderServiceDelete:
    """Tests for AccountHolderService.delete_account_holder method."""

    def test_delete_account_holder_success(
        self, db_session: Session, sample_user: User, sample_account_holder: AccountHolder
    ):
        """Test successful deletion (soft delete via user deactivation)."""
        service = AccountHolderService(db_session)
        assert sample_user.is_active is True

        result = service.delete_account_holder(sample_account_holder.id)

        assert result is True
        db_session.refresh(sample_user)
        assert sample_user.is_active is False

    def test_delete_account_holder_not_found(self, db_session: Session):
        """Test deleting non-existent account holder returns False."""
        service = AccountHolderService(db_session)

        result = service.delete_account_holder(99999)

        assert result is False

    def test_delete_account_holder_with_active_accounts(
        self, db_session: Session, sample_account_holder: AccountHolder, sample_account: Account
    ):
        """Test that deleting account holder with active accounts raises ValueError."""
        service = AccountHolderService(db_session)

        with pytest.raises(ValueError, match="Cannot delete account holder with active accounts"):
            service.delete_account_holder(sample_account_holder.id)

    def test_delete_account_holder_with_closed_accounts(
        self, db_session: Session, sample_account_holder: AccountHolder, closed_account: Account
    ):
        """Test that deleting account holder with only closed accounts succeeds."""
        service = AccountHolderService(db_session)
        # Ensure the closed_account is associated with sample_account_holder
        # (it already is through the fixture)

        result = service.delete_account_holder(sample_account_holder.id)

        assert result is True


class TestAccountHolderServiceList:
    """Tests for AccountHolderService.list_account_holders method."""

    def test_list_account_holders_empty(self, db_session: Session):
        """Test listing when no account holders exist."""
        service = AccountHolderService(db_session)

        result = service.list_account_holders()

        assert result == []

    def test_list_account_holders_single(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test listing with one account holder."""
        service = AccountHolderService(db_session)

        result = service.list_account_holders()

        assert len(result) == 1
        assert result[0].id == sample_account_holder.id

    def test_list_account_holders_pagination(self, db_session: Session):
        """Test pagination with skip and limit."""
        from app.core.security import get_password_hash

        # Create multiple users and account holders
        service = AccountHolderService(db_session)
        for i in range(5):
            user = User(
                email=f"list_test_{i}@example.com",
                hashed_password=get_password_hash("Pass123Word"),
                is_active=True,
            )
            db_session.add(user)
            db_session.commit()

            data = AccountHolderCreate(
                first_name=f"User{i}",
                last_name="Test",
                date_of_birth=date(1990, 1, 1),
            )
            service.create_account_holder(user, data)

        # Test pagination
        page1 = service.list_account_holders(skip=0, limit=2)
        page2 = service.list_account_holders(skip=2, limit=2)
        page3 = service.list_account_holders(skip=4, limit=2)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(page3) == 1

    def test_list_account_holders_default_limit(self, db_session: Session):
        """Test that default limit is applied."""
        service = AccountHolderService(db_session)

        # Just verify it doesn't error with defaults
        result = service.list_account_holders()

        assert isinstance(result, list)
