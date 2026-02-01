"""Unit tests for AccountService."""

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.models.account import Account, AccountType, AccountStatus
from app.models.account_holder import AccountHolder
from app.schemas.account import AccountCreate, AccountUpdate
from app.services.account_service import AccountService


class TestAccountServiceGenerateAccountNumber:
    """Tests for AccountService.generate_account_number method."""

    def test_generate_account_number_format(self, db_session: Session):
        """Test that generated account number has correct format."""
        service = AccountService(db_session)

        number = service.generate_account_number()

        assert len(number) == 10
        assert number.isdigit()

    def test_generate_account_number_uniqueness(self, db_session: Session):
        """Test that generated account numbers are unique."""
        service = AccountService(db_session)

        numbers = set()
        for _ in range(100):
            number = service.generate_account_number()
            assert number not in numbers
            numbers.add(number)

        assert len(numbers) == 100


class TestAccountServiceCreate:
    """Tests for AccountService.create_account method."""

    def test_create_checking_account(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test creating a checking account."""
        service = AccountService(db_session)
        data = AccountCreate(
            account_type=AccountType.CHECKING,
            initial_deposit=Decimal("100.00"),
            currency="USD",
            is_primary=True,
        )

        account = service.create_account(sample_account_holder, data)

        assert account.id is not None
        assert account.account_holder_id == sample_account_holder.id
        assert len(account.account_number) == 10
        assert account.account_type == AccountType.CHECKING
        assert account.status == AccountStatus.ACTIVE
        assert account.balance == Decimal("100.00")
        assert account.currency == "USD"
        assert account.interest_rate == Decimal("0.0000")  # 0% for checking
        assert account.is_primary is True

    def test_create_savings_account_interest_rate(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test that savings account gets 2% interest rate."""
        service = AccountService(db_session)
        data = AccountCreate(
            account_type=AccountType.SAVINGS,
            initial_deposit=Decimal("1000.00"),
        )

        account = service.create_account(sample_account_holder, data)

        assert account.interest_rate == Decimal("0.0200")

    def test_create_money_market_account_interest_rate(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test that money market account gets 3.5% interest rate."""
        service = AccountService(db_session)
        data = AccountCreate(
            account_type=AccountType.MONEY_MARKET,
            initial_deposit=Decimal("5000.00"),
        )

        account = service.create_account(sample_account_holder, data)

        assert account.interest_rate == Decimal("0.0350")

    def test_create_cd_account_interest_rate(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test that CD account gets 4.5% interest rate."""
        service = AccountService(db_session)
        data = AccountCreate(
            account_type=AccountType.CERTIFICATE_OF_DEPOSIT,
            initial_deposit=Decimal("10000.00"),
        )

        account = service.create_account(sample_account_holder, data)

        assert account.interest_rate == Decimal("0.0450")

    def test_create_primary_account_clears_other_primary(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test that setting primary account clears other primary flags."""
        service = AccountService(db_session)

        # Create first primary account
        data1 = AccountCreate(
            account_type=AccountType.CHECKING,
            initial_deposit=Decimal("100.00"),
            is_primary=True,
        )
        account1 = service.create_account(sample_account_holder, data1)
        assert account1.is_primary is True

        # Create second primary account
        data2 = AccountCreate(
            account_type=AccountType.SAVINGS,
            initial_deposit=Decimal("200.00"),
            is_primary=True,
        )
        account2 = service.create_account(sample_account_holder, data2)

        # Refresh account1
        db_session.refresh(account1)

        assert account2.is_primary is True
        assert account1.is_primary is False

    def test_create_account_zero_initial_deposit(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test creating account with zero initial deposit."""
        service = AccountService(db_session)
        data = AccountCreate(
            account_type=AccountType.CHECKING,
            initial_deposit=Decimal("0.00"),
        )

        account = service.create_account(sample_account_holder, data)

        assert account.balance == Decimal("0.00")


class TestAccountServiceGet:
    """Tests for AccountService get methods."""

    def test_get_account_found(self, db_session: Session, sample_account: Account):
        """Test getting account by ID when it exists."""
        service = AccountService(db_session)

        result = service.get_account(sample_account.id)

        assert result is not None
        assert result.id == sample_account.id

    def test_get_account_not_found(self, db_session: Session):
        """Test getting account by ID when it doesn't exist."""
        service = AccountService(db_session)

        result = service.get_account(99999)

        assert result is None

    def test_get_account_by_number_found(
        self, db_session: Session, sample_account: Account
    ):
        """Test getting account by account number when it exists."""
        service = AccountService(db_session)

        result = service.get_account_by_number(sample_account.account_number)

        assert result is not None
        assert result.account_number == sample_account.account_number

    def test_get_account_by_number_not_found(self, db_session: Session):
        """Test getting account by account number when it doesn't exist."""
        service = AccountService(db_session)

        result = service.get_account_by_number("0000000000")

        assert result is None

    def test_get_accounts_by_holder(
        self, db_session: Session, sample_account_holder: AccountHolder, sample_account: Account
    ):
        """Test getting all accounts for an account holder."""
        service = AccountService(db_session)

        # Create another account
        data = AccountCreate(
            account_type=AccountType.SAVINGS,
            initial_deposit=Decimal("500.00"),
        )
        service.create_account(sample_account_holder, data)

        result = service.get_accounts_by_holder(sample_account_holder.id)

        assert len(result) == 2

    def test_get_accounts_by_holder_empty(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test getting accounts when holder has none."""
        service = AccountService(db_session)

        # Use a holder with no accounts
        from app.core.security import get_password_hash
        from app.models.user import User
        from datetime import date

        user = User(
            email="no_accounts@example.com",
            hashed_password=get_password_hash("Pass123"),
        )
        db_session.add(user)
        db_session.commit()

        holder = AccountHolder(
            user_id=user.id,
            first_name="No",
            last_name="Accounts",
            date_of_birth=date(1990, 1, 1),
        )
        db_session.add(holder)
        db_session.commit()

        result = service.get_accounts_by_holder(holder.id)

        assert result == []


class TestAccountServiceUpdate:
    """Tests for AccountService.update_account method."""

    def test_update_account_overdraft_limit(
        self, db_session: Session, sample_account: Account
    ):
        """Test updating overdraft limit."""
        service = AccountService(db_session)
        data = AccountUpdate(overdraft_limit=Decimal("1000.00"))

        result = service.update_account(sample_account.id, data)

        assert result is not None
        assert result.overdraft_limit == Decimal("1000.00")

    def test_update_account_primary_flag(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test updating primary flag clears other primary accounts."""
        service = AccountService(db_session)
        assert sample_account.is_primary is True

        data = AccountUpdate(is_primary=True)
        result = service.update_account(savings_account.id, data)

        db_session.refresh(sample_account)

        assert result.is_primary is True
        assert sample_account.is_primary is False

    def test_update_account_not_found(self, db_session: Session):
        """Test updating non-existent account returns None."""
        service = AccountService(db_session)
        data = AccountUpdate(overdraft_limit=Decimal("500.00"))

        result = service.update_account(99999, data)

        assert result is None

    def test_update_closed_account_raises_error(
        self, db_session: Session, closed_account: Account
    ):
        """Test that updating a closed account raises ValueError."""
        service = AccountService(db_session)
        data = AccountUpdate(overdraft_limit=Decimal("500.00"))

        with pytest.raises(ValueError, match="Cannot update a closed account"):
            service.update_account(closed_account.id, data)


class TestAccountServiceClose:
    """Tests for AccountService.close_account method."""

    def test_close_account_success(
        self, db_session: Session, sample_account_holder: AccountHolder
    ):
        """Test successful account closure with zero balance."""
        service = AccountService(db_session)
        # Create account with zero balance
        data = AccountCreate(
            account_type=AccountType.CHECKING,
            initial_deposit=Decimal("0.00"),
        )
        account = service.create_account(sample_account_holder, data)

        result = service.close_account(account.id)

        assert result is not None
        assert result.status == AccountStatus.CLOSED
        assert result.closed_at is not None

    def test_close_account_with_balance_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that closing account with balance raises ValueError."""
        service = AccountService(db_session)

        with pytest.raises(ValueError, match="Account balance must be zero to close"):
            service.close_account(sample_account.id)

    def test_close_already_closed_account_raises_error(
        self, db_session: Session, closed_account: Account
    ):
        """Test that closing already closed account raises ValueError."""
        service = AccountService(db_session)

        with pytest.raises(ValueError, match="Account is already closed"):
            service.close_account(closed_account.id)

    def test_close_account_not_found(self, db_session: Session):
        """Test closing non-existent account returns None."""
        service = AccountService(db_session)

        result = service.close_account(99999)

        assert result is None


class TestAccountServiceFreeze:
    """Tests for AccountService.freeze_account method."""

    def test_freeze_account_success(self, db_session: Session, sample_account: Account):
        """Test successful account freeze."""
        service = AccountService(db_session)

        result = service.freeze_account(sample_account.id)

        assert result is not None
        assert result.status == AccountStatus.FROZEN

    def test_freeze_closed_account_raises_error(
        self, db_session: Session, closed_account: Account
    ):
        """Test that freezing closed account raises ValueError."""
        service = AccountService(db_session)

        with pytest.raises(ValueError, match="Cannot freeze a closed account"):
            service.freeze_account(closed_account.id)

    def test_freeze_account_not_found(self, db_session: Session):
        """Test freezing non-existent account returns None."""
        service = AccountService(db_session)

        result = service.freeze_account(99999)

        assert result is None

    def test_freeze_already_frozen_account(
        self, db_session: Session, frozen_account: Account
    ):
        """Test freezing already frozen account (idempotent)."""
        service = AccountService(db_session)

        result = service.freeze_account(frozen_account.id)

        assert result is not None
        assert result.status == AccountStatus.FROZEN


class TestAccountServiceUnfreeze:
    """Tests for AccountService.unfreeze_account method."""

    def test_unfreeze_account_success(
        self, db_session: Session, frozen_account: Account
    ):
        """Test successful account unfreeze."""
        service = AccountService(db_session)

        result = service.unfreeze_account(frozen_account.id)

        assert result is not None
        assert result.status == AccountStatus.ACTIVE

    def test_unfreeze_active_account_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that unfreezing active account raises ValueError."""
        service = AccountService(db_session)

        with pytest.raises(ValueError, match="Account is not frozen"):
            service.unfreeze_account(sample_account.id)

    def test_unfreeze_closed_account_raises_error(
        self, db_session: Session, closed_account: Account
    ):
        """Test that unfreezing closed account raises ValueError."""
        service = AccountService(db_session)

        with pytest.raises(ValueError, match="Account is not frozen"):
            service.unfreeze_account(closed_account.id)

    def test_unfreeze_account_not_found(self, db_session: Session):
        """Test unfreezing non-existent account returns None."""
        service = AccountService(db_session)

        result = service.unfreeze_account(99999)

        assert result is None


class TestAccountServiceValidateOwnership:
    """Tests for AccountService.validate_account_ownership method."""

    def test_validate_ownership_valid(
        self, db_session: Session, sample_account: Account, sample_account_holder: AccountHolder
    ):
        """Test ownership validation when account belongs to holder."""
        service = AccountService(db_session)

        result = service.validate_account_ownership(sample_account, sample_account_holder.id)

        assert result is True

    def test_validate_ownership_invalid(
        self, db_session: Session, sample_account: Account
    ):
        """Test ownership validation when account doesn't belong to holder."""
        service = AccountService(db_session)

        result = service.validate_account_ownership(sample_account, 99999)

        assert result is False
