"""Card service for debit and credit card management."""

import secrets
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.core.security import get_password_hash, verify_password
from app.models.account import Account, AccountStatus
from app.models.card import Card, CardType, CardStatus

logger = get_logger()


class CardService:
    """Service for card operations."""

    def __init__(self, db: Session):
        self.db = db

    def generate_card_number(self) -> str:
        """Generate a 16-digit card number."""
        # Use a simple format: 4xxx xxxx xxxx xxxx (Visa-like)
        prefix = "4"
        remaining = "".join([str(secrets.randbelow(10)) for _ in range(15)])
        return prefix + remaining

    def generate_cvv(self) -> str:
        """Generate a 3-digit CVV."""
        return "".join([str(secrets.randbelow(10)) for _ in range(3)])

    def create_card(
        self,
        account: Account,
        card_type: CardType,
        pin: str,
        daily_limit: Decimal = Decimal("5000.00"),
        monthly_limit: Decimal = Decimal("50000.00"),
        is_contactless: bool = True,
        is_international: bool = False,
    ) -> Card:
        """Create a new card for an account."""
        if account.status != AccountStatus.ACTIVE:
            raise ValueError("Can only create cards for active accounts")

        # Generate card details
        card_number = self.generate_card_number()
        cvv = self.generate_cvv()

        # Calculate expiry (3 years from now)
        now = datetime.now(timezone.utc)
        expiry_year = now.year + 3
        expiry_month = now.month

        card = Card(
            account_id=account.id,
            card_type=card_type,
            card_number_last_four=card_number[-4:],
            card_number_hash=get_password_hash(card_number),
            expiry_month=expiry_month,
            expiry_year=expiry_year,
            cvv_hash=get_password_hash(cvv),
            daily_limit=daily_limit,
            monthly_limit=monthly_limit,
            is_contactless=is_contactless,
            is_international=is_international,
            pin_hash=get_password_hash(pin),
        )

        self.db.add(card)
        self.db.commit()
        self.db.refresh(card)

        logger.info(
            "Card created",
            extra={
                "card_id": card.id,
                "account_id": account.id,
                "card_type": card_type.value,
                "last_four": card_number[-4:],
            },
        )

        # Store card number temporarily for response (in production, send securely)
        card._temp_card_number = card_number
        card._temp_cvv = cvv

        return card

    def get_card(self, card_id: int) -> Optional[Card]:
        """Get a card by ID."""
        return self.db.query(Card).filter(Card.id == card_id).first()

    def get_cards_by_account(self, account_id: int) -> list[Card]:
        """Get all cards for an account."""
        return self.db.query(Card).filter(Card.account_id == account_id).all()

    def update_card(
        self,
        card_id: int,
        status: Optional[CardStatus] = None,
        daily_limit: Optional[Decimal] = None,
        monthly_limit: Optional[Decimal] = None,
        is_contactless: Optional[bool] = None,
        is_international: Optional[bool] = None,
    ) -> Optional[Card]:
        """Update card settings."""
        card = self.get_card(card_id)
        if not card:
            return None

        if card.status == CardStatus.CANCELLED:
            raise ValueError("Cannot update a cancelled card")

        if status is not None:
            card.status = status
        if daily_limit is not None:
            card.daily_limit = daily_limit
        if monthly_limit is not None:
            card.monthly_limit = monthly_limit
        if is_contactless is not None:
            card.is_contactless = is_contactless
        if is_international is not None:
            card.is_international = is_international

        self.db.commit()
        self.db.refresh(card)

        logger.info("Card updated", extra={"card_id": card_id})
        return card

    def change_pin(
        self, card_id: int, current_pin: str, new_pin: str
    ) -> Optional[Card]:
        """Change a card's PIN."""
        card = self.get_card(card_id)
        if not card:
            return None

        if card.status in [CardStatus.CANCELLED, CardStatus.EXPIRED]:
            raise ValueError("Cannot change PIN for this card")

        if not verify_password(current_pin, card.pin_hash):
            logger.warning(
                "Invalid PIN change attempt",
                extra={"card_id": card_id},
            )
            raise ValueError("Invalid current PIN")

        card.pin_hash = get_password_hash(new_pin)
        self.db.commit()
        self.db.refresh(card)

        logger.info("Card PIN changed", extra={"card_id": card_id})
        return card

    def block_card(self, card_id: int) -> Optional[Card]:
        """Block a card."""
        card = self.get_card(card_id)
        if not card:
            return None

        if card.status == CardStatus.CANCELLED:
            raise ValueError("Cannot block a cancelled card")

        card.status = CardStatus.BLOCKED
        self.db.commit()
        self.db.refresh(card)

        logger.info("Card blocked", extra={"card_id": card_id})
        return card

    def unblock_card(self, card_id: int) -> Optional[Card]:
        """Unblock a card."""
        card = self.get_card(card_id)
        if not card:
            return None

        if card.status != CardStatus.BLOCKED:
            raise ValueError("Card is not blocked")

        card.status = CardStatus.ACTIVE
        self.db.commit()
        self.db.refresh(card)

        logger.info("Card unblocked", extra={"card_id": card_id})
        return card

    def cancel_card(self, card_id: int) -> Optional[Card]:
        """Cancel a card permanently."""
        card = self.get_card(card_id)
        if not card:
            return None

        if card.status == CardStatus.CANCELLED:
            raise ValueError("Card is already cancelled")

        card.status = CardStatus.CANCELLED
        self.db.commit()
        self.db.refresh(card)

        logger.info("Card cancelled", extra={"card_id": card_id})
        return card

    def validate_card_ownership(self, card: Card, account_holder_id: int) -> bool:
        """Validate that a card belongs to an account holder."""
        return card.account.account_holder_id == account_holder_id
