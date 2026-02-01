"""Unit tests for CardService."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models.account import Account, AccountStatus
from app.models.card import Card, CardType, CardStatus
from app.services.card_service import CardService


class TestCardServiceGenerateCardNumber:
    """Tests for CardService.generate_card_number method."""

    def test_generate_card_number_format(self, db_session: Session):
        """Test that generated card number has correct format."""
        service = CardService(db_session)

        card_number = service.generate_card_number()

        assert len(card_number) == 16
        assert card_number.isdigit()
        assert card_number.startswith("4")  # Visa-like format

    def test_generate_card_number_uniqueness(self, db_session: Session):
        """Test that generated card numbers are unique."""
        service = CardService(db_session)

        numbers = set()
        for _ in range(50):
            number = service.generate_card_number()
            assert number not in numbers
            numbers.add(number)


class TestCardServiceGenerateCVV:
    """Tests for CardService.generate_cvv method."""

    def test_generate_cvv_format(self, db_session: Session):
        """Test that generated CVV has correct format."""
        service = CardService(db_session)

        cvv = service.generate_cvv()

        assert len(cvv) == 3
        assert cvv.isdigit()

    def test_generate_cvv_range(self, db_session: Session):
        """Test that CVV values are in valid range."""
        service = CardService(db_session)

        for _ in range(100):
            cvv = service.generate_cvv()
            assert 0 <= int(cvv) <= 999


class TestCardServiceCreate:
    """Tests for CardService.create_card method."""

    def test_create_debit_card_success(self, db_session: Session, sample_account: Account):
        """Test successful debit card creation."""
        service = CardService(db_session)

        card = service.create_card(
            sample_account,
            CardType.DEBIT,
            pin="1234",
            daily_limit=Decimal("3000.00"),
            monthly_limit=Decimal("30000.00"),
            is_contactless=True,
            is_international=False,
        )

        assert card.id is not None
        assert card.account_id == sample_account.id
        assert card.card_type == CardType.DEBIT
        assert card.status == CardStatus.ACTIVE
        assert len(card.card_number_last_four) == 4
        assert card.daily_limit == Decimal("3000.00")
        assert card.monthly_limit == Decimal("30000.00")
        assert card.is_contactless is True
        assert card.is_international is False

    def test_create_credit_card_success(self, db_session: Session, sample_account: Account):
        """Test successful credit card creation."""
        service = CardService(db_session)

        card = service.create_card(
            sample_account,
            CardType.CREDIT,
            pin="5678",
        )

        assert card.card_type == CardType.CREDIT
        assert card.status == CardStatus.ACTIVE

    def test_create_card_stores_hashed_data(
        self, db_session: Session, sample_account: Account
    ):
        """Test that card number, CVV, and PIN are hashed."""
        service = CardService(db_session)

        card = service.create_card(sample_account, CardType.DEBIT, pin="1234")

        # Check data is hashed (not plain text)
        assert card.card_number_hash != card._temp_card_number
        assert card.cvv_hash != card._temp_cvv
        assert len(card.card_number_hash) > 50  # bcrypt hashes are long
        assert len(card.cvv_hash) > 50
        assert len(card.pin_hash) > 50

    def test_create_card_temp_values_available(
        self, db_session: Session, sample_account: Account
    ):
        """Test that temporary card number and CVV are available after creation."""
        service = CardService(db_session)

        card = service.create_card(sample_account, CardType.DEBIT, pin="1234")

        assert hasattr(card, "_temp_card_number")
        assert hasattr(card, "_temp_cvv")
        assert len(card._temp_card_number) == 16
        assert len(card._temp_cvv) == 3
        # Last four of temp number should match stored last_four
        assert card._temp_card_number[-4:] == card.card_number_last_four

    def test_create_card_expiry_calculation(
        self, db_session: Session, sample_account: Account
    ):
        """Test that expiry is set to 3 years from now."""
        service = CardService(db_session)
        now = datetime.now(timezone.utc)

        card = service.create_card(sample_account, CardType.DEBIT, pin="1234")

        assert card.expiry_month == now.month
        assert card.expiry_year == now.year + 3

    def test_create_card_for_inactive_account_raises_error(
        self, db_session: Session, frozen_account: Account
    ):
        """Test that creating card for non-active account raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Can only create cards for active accounts"):
            service.create_card(frozen_account, CardType.DEBIT, pin="1234")

    def test_create_card_for_closed_account_raises_error(
        self, db_session: Session, closed_account: Account
    ):
        """Test that creating card for closed account raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Can only create cards for active accounts"):
            service.create_card(closed_account, CardType.DEBIT, pin="1234")

    def test_create_card_default_limits(
        self, db_session: Session, sample_account: Account
    ):
        """Test card creation with default limits."""
        service = CardService(db_session)

        card = service.create_card(sample_account, CardType.DEBIT, pin="1234")

        assert card.daily_limit == Decimal("5000.00")
        assert card.monthly_limit == Decimal("50000.00")


class TestCardServiceGet:
    """Tests for CardService get methods."""

    def test_get_card_found(self, db_session: Session, sample_card: Card):
        """Test getting card by ID when it exists."""
        service = CardService(db_session)

        result = service.get_card(sample_card.id)

        assert result is not None
        assert result.id == sample_card.id

    def test_get_card_not_found(self, db_session: Session):
        """Test getting card by ID when it doesn't exist."""
        service = CardService(db_session)

        result = service.get_card(99999)

        assert result is None

    def test_get_cards_by_account(
        self, db_session: Session, sample_account: Account, sample_card: Card
    ):
        """Test getting all cards for an account."""
        service = CardService(db_session)

        # Create another card
        service.create_card(sample_account, CardType.CREDIT, pin="5678")

        result = service.get_cards_by_account(sample_account.id)

        assert len(result) == 2

    def test_get_cards_by_account_empty(self, db_session: Session):
        """Test getting cards for account with no cards."""
        service = CardService(db_session)

        result = service.get_cards_by_account(99999)

        assert result == []


class TestCardServiceUpdate:
    """Tests for CardService.update_card method."""

    def test_update_card_status(self, db_session: Session, sample_card: Card):
        """Test updating card status."""
        service = CardService(db_session)

        result = service.update_card(sample_card.id, status=CardStatus.INACTIVE)

        assert result is not None
        assert result.status == CardStatus.INACTIVE

    def test_update_card_limits(self, db_session: Session, sample_card: Card):
        """Test updating card limits."""
        service = CardService(db_session)

        result = service.update_card(
            sample_card.id,
            daily_limit=Decimal("2000.00"),
            monthly_limit=Decimal("20000.00"),
        )

        assert result is not None
        assert result.daily_limit == Decimal("2000.00")
        assert result.monthly_limit == Decimal("20000.00")

    def test_update_card_features(self, db_session: Session, sample_card: Card):
        """Test updating card features."""
        service = CardService(db_session)

        result = service.update_card(
            sample_card.id,
            is_contactless=False,
            is_international=True,
        )

        assert result is not None
        assert result.is_contactless is False
        assert result.is_international is True

    def test_update_card_not_found(self, db_session: Session):
        """Test updating non-existent card returns None."""
        service = CardService(db_session)

        result = service.update_card(99999, status=CardStatus.BLOCKED)

        assert result is None

    def test_update_cancelled_card_raises_error(
        self, db_session: Session, cancelled_card: Card
    ):
        """Test that updating cancelled card raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Cannot update a cancelled card"):
            service.update_card(cancelled_card.id, status=CardStatus.ACTIVE)

    def test_update_card_partial_update(self, db_session: Session, sample_card: Card):
        """Test that only specified fields are updated."""
        service = CardService(db_session)
        original_daily_limit = sample_card.daily_limit

        result = service.update_card(sample_card.id, is_international=True)

        assert result is not None
        assert result.is_international is True
        assert result.daily_limit == original_daily_limit  # Unchanged


class TestCardServiceChangePin:
    """Tests for CardService.change_pin method."""

    def test_change_pin_success(self, db_session: Session, sample_card: Card):
        """Test successful PIN change."""
        service = CardService(db_session)

        result = service.change_pin(sample_card.id, current_pin="1234", new_pin="5678")

        assert result is not None
        # Verify new PIN is set
        assert verify_password("5678", result.pin_hash)
        assert not verify_password("1234", result.pin_hash)

    def test_change_pin_invalid_current_pin(
        self, db_session: Session, sample_card: Card
    ):
        """Test that invalid current PIN raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Invalid current PIN"):
            service.change_pin(sample_card.id, current_pin="0000", new_pin="5678")

    def test_change_pin_card_not_found(self, db_session: Session):
        """Test changing PIN for non-existent card returns None."""
        service = CardService(db_session)

        result = service.change_pin(99999, current_pin="1234", new_pin="5678")

        assert result is None

    def test_change_pin_cancelled_card_raises_error(
        self, db_session: Session, cancelled_card: Card
    ):
        """Test that changing PIN for cancelled card raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Cannot change PIN for this card"):
            service.change_pin(cancelled_card.id, current_pin="9012", new_pin="5678")

    def test_change_pin_expired_card_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that changing PIN for expired card raises ValueError."""
        # Create an expired card
        from app.core.security import get_password_hash

        expired_card = Card(
            account_id=sample_account.id,
            card_type=CardType.DEBIT,
            card_number_last_four="9999",
            card_number_hash=get_password_hash("4999999999999999"),
            expiry_month=1,
            expiry_year=2020,  # Expired
            cvv_hash=get_password_hash("999"),
            status=CardStatus.EXPIRED,
            pin_hash=get_password_hash("1234"),
        )
        db_session.add(expired_card)
        db_session.commit()

        service = CardService(db_session)

        with pytest.raises(ValueError, match="Cannot change PIN for this card"):
            service.change_pin(expired_card.id, current_pin="1234", new_pin="5678")


class TestCardServiceBlock:
    """Tests for CardService.block_card method."""

    def test_block_card_success(self, db_session: Session, sample_card: Card):
        """Test successful card blocking."""
        service = CardService(db_session)

        result = service.block_card(sample_card.id)

        assert result is not None
        assert result.status == CardStatus.BLOCKED

    def test_block_card_not_found(self, db_session: Session):
        """Test blocking non-existent card returns None."""
        service = CardService(db_session)

        result = service.block_card(99999)

        assert result is None

    def test_block_cancelled_card_raises_error(
        self, db_session: Session, cancelled_card: Card
    ):
        """Test that blocking cancelled card raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Cannot block a cancelled card"):
            service.block_card(cancelled_card.id)

    def test_block_already_blocked_card(
        self, db_session: Session, blocked_card: Card
    ):
        """Test blocking already blocked card (idempotent)."""
        service = CardService(db_session)

        result = service.block_card(blocked_card.id)

        assert result is not None
        assert result.status == CardStatus.BLOCKED


class TestCardServiceUnblock:
    """Tests for CardService.unblock_card method."""

    def test_unblock_card_success(self, db_session: Session, blocked_card: Card):
        """Test successful card unblocking."""
        service = CardService(db_session)

        result = service.unblock_card(blocked_card.id)

        assert result is not None
        assert result.status == CardStatus.ACTIVE

    def test_unblock_card_not_found(self, db_session: Session):
        """Test unblocking non-existent card returns None."""
        service = CardService(db_session)

        result = service.unblock_card(99999)

        assert result is None

    def test_unblock_active_card_raises_error(
        self, db_session: Session, sample_card: Card
    ):
        """Test that unblocking active card raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Card is not blocked"):
            service.unblock_card(sample_card.id)

    def test_unblock_cancelled_card_raises_error(
        self, db_session: Session, cancelled_card: Card
    ):
        """Test that unblocking cancelled card raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Card is not blocked"):
            service.unblock_card(cancelled_card.id)


class TestCardServiceCancel:
    """Tests for CardService.cancel_card method."""

    def test_cancel_card_success(self, db_session: Session, sample_card: Card):
        """Test successful card cancellation."""
        service = CardService(db_session)

        result = service.cancel_card(sample_card.id)

        assert result is not None
        assert result.status == CardStatus.CANCELLED

    def test_cancel_card_not_found(self, db_session: Session):
        """Test cancelling non-existent card returns None."""
        service = CardService(db_session)

        result = service.cancel_card(99999)

        assert result is None

    def test_cancel_already_cancelled_card_raises_error(
        self, db_session: Session, cancelled_card: Card
    ):
        """Test that cancelling already cancelled card raises ValueError."""
        service = CardService(db_session)

        with pytest.raises(ValueError, match="Card is already cancelled"):
            service.cancel_card(cancelled_card.id)

    def test_cancel_blocked_card_success(
        self, db_session: Session, blocked_card: Card
    ):
        """Test cancelling a blocked card."""
        service = CardService(db_session)

        result = service.cancel_card(blocked_card.id)

        assert result is not None
        assert result.status == CardStatus.CANCELLED


class TestCardServiceValidateOwnership:
    """Tests for CardService.validate_card_ownership method."""

    def test_validate_ownership_valid(
        self, db_session: Session, sample_card: Card, sample_account_holder
    ):
        """Test ownership validation when card belongs to holder."""
        service = CardService(db_session)

        result = service.validate_card_ownership(sample_card, sample_account_holder.id)

        assert result is True

    def test_validate_ownership_invalid(
        self, db_session: Session, sample_card: Card
    ):
        """Test ownership validation when card doesn't belong to holder."""
        service = CardService(db_session)

        result = service.validate_card_ownership(sample_card, 99999)

        assert result is False
