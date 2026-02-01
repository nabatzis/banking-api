"""Account service for bank account operations."""

import secrets
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.account import Account, AccountStatus, AccountType
from app.models.account_holder import AccountHolder
from app.schemas.account import AccountCreate, AccountUpdate

logger = get_logger()


class AccountService:
    """Service for bank account operations."""

    def __init__(self, db: Session):
        self.db = db

    def generate_account_number(self) -> str:
        """Generate a unique account number."""
        while True:
            # Generate a 10-digit account number
            number = "".join([str(secrets.randbelow(10)) for _ in range(10)])
            existing = (
                self.db.query(Account)
                .filter(Account.account_number == number)
                .first()
            )
            if not existing:
                return number

    def create_account(
        self, account_holder: AccountHolder, data: AccountCreate
    ) -> Account:
        """Create a new bank account."""
        account_number = self.generate_account_number()

        # Set interest rate based on account type
        interest_rate = Decimal("0.0000")
        if data.account_type == AccountType.SAVINGS:
            interest_rate = Decimal("0.0200")  # 2% for savings
        elif data.account_type == AccountType.MONEY_MARKET:
            interest_rate = Decimal("0.0350")  # 3.5% for money market
        elif data.account_type == AccountType.CERTIFICATE_OF_DEPOSIT:
            interest_rate = Decimal("0.0450")  # 4.5% for CD

        account = Account(
            account_holder_id=account_holder.id,
            account_number=account_number,
            account_type=data.account_type,
            balance=data.initial_deposit,
            currency=data.currency,
            interest_rate=interest_rate,
            is_primary=data.is_primary,
        )

        # If this is the first account or marked as primary, handle primary flag
        if data.is_primary:
            self._clear_primary_flag(account_holder.id)

        self.db.add(account)
        self.db.commit()
        self.db.refresh(account)

        logger.info(
            "Account created",
            extra={
                "account_id": account.id,
                "account_number": account_number,
                "account_type": data.account_type.value,
                "account_holder_id": account_holder.id,
            },
        )
        return account

    def get_account(self, account_id: int) -> Optional[Account]:
        """Get an account by ID."""
        return self.db.query(Account).filter(Account.id == account_id).first()

    def get_account_by_number(self, account_number: str) -> Optional[Account]:
        """Get an account by account number."""
        return (
            self.db.query(Account)
            .filter(Account.account_number == account_number)
            .first()
        )

    def get_accounts_by_holder(self, account_holder_id: int) -> list[Account]:
        """Get all accounts for an account holder."""
        return (
            self.db.query(Account)
            .filter(Account.account_holder_id == account_holder_id)
            .all()
        )

    def update_account(
        self, account_id: int, data: AccountUpdate
    ) -> Optional[Account]:
        """Update an account's settings."""
        account = self.get_account(account_id)
        if not account:
            return None

        if account.status == AccountStatus.CLOSED:
            raise ValueError("Cannot update a closed account")

        update_data = data.model_dump(exclude_unset=True)

        # Handle primary flag updates
        if update_data.get("is_primary"):
            self._clear_primary_flag(account.account_holder_id)

        for field, value in update_data.items():
            setattr(account, field, value)

        self.db.commit()
        self.db.refresh(account)

        logger.info(
            "Account updated",
            extra={
                "account_id": account_id,
                "updated_fields": list(update_data.keys()),
            },
        )
        return account

    def close_account(self, account_id: int) -> Optional[Account]:
        """Close a bank account."""
        account = self.get_account(account_id)
        if not account:
            return None

        if account.status == AccountStatus.CLOSED:
            raise ValueError("Account is already closed")

        if account.balance != Decimal("0.00"):
            raise ValueError("Account balance must be zero to close")

        from datetime import datetime, timezone

        account.status = AccountStatus.CLOSED
        account.closed_at = datetime.now(timezone.utc)

        self.db.commit()
        self.db.refresh(account)

        logger.info("Account closed", extra={"account_id": account_id})
        return account

    def freeze_account(self, account_id: int) -> Optional[Account]:
        """Freeze a bank account."""
        account = self.get_account(account_id)
        if not account:
            return None

        if account.status == AccountStatus.CLOSED:
            raise ValueError("Cannot freeze a closed account")

        account.status = AccountStatus.FROZEN
        self.db.commit()
        self.db.refresh(account)

        logger.info("Account frozen", extra={"account_id": account_id})
        return account

    def unfreeze_account(self, account_id: int) -> Optional[Account]:
        """Unfreeze a bank account."""
        account = self.get_account(account_id)
        if not account:
            return None

        if account.status != AccountStatus.FROZEN:
            raise ValueError("Account is not frozen")

        account.status = AccountStatus.ACTIVE
        self.db.commit()
        self.db.refresh(account)

        logger.info("Account unfrozen", extra={"account_id": account_id})
        return account

    def _clear_primary_flag(self, account_holder_id: int) -> None:
        """Clear primary flag from all accounts of an account holder."""
        self.db.query(Account).filter(
            Account.account_holder_id == account_holder_id,
            Account.is_primary == True,
        ).update({"is_primary": False})

    def validate_account_ownership(
        self, account: Account, account_holder_id: int
    ) -> bool:
        """Validate that an account belongs to an account holder."""
        return account.account_holder_id == account_holder_id
