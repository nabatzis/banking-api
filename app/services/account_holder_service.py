"""Account holder service for customer management."""

from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.account_holder import AccountHolder
from app.models.user import User
from app.schemas.account_holder import AccountHolderCreate, AccountHolderUpdate

logger = get_logger()


class AccountHolderService:
    """Service for account holder operations."""

    def __init__(self, db: Session):
        self.db = db

    def create_account_holder(
        self, user: User, data: AccountHolderCreate
    ) -> AccountHolder:
        """Create a new account holder profile for a user."""
        # Check if user already has an account holder profile
        existing = self.get_account_holder_by_user_id(user.id)
        if existing:
            logger.warning(
                "Attempt to create duplicate account holder",
                extra={"user_id": user.id},
            )
            raise ValueError("User already has an account holder profile")

        account_holder = AccountHolder(
            user_id=user.id,
            first_name=data.first_name,
            last_name=data.last_name,
            date_of_birth=data.date_of_birth,
            phone_number=data.phone_number,
            address=data.address,
            city=data.city,
            state=data.state,
            postal_code=data.postal_code,
            country=data.country,
            tax_id=data.tax_id,
        )

        self.db.add(account_holder)
        self.db.commit()
        self.db.refresh(account_holder)

        logger.info(
            "Account holder created",
            extra={"account_holder_id": account_holder.id, "user_id": user.id},
        )
        return account_holder

    def get_account_holder(self, account_holder_id: int) -> Optional[AccountHolder]:
        """Get an account holder by ID."""
        return (
            self.db.query(AccountHolder)
            .filter(AccountHolder.id == account_holder_id)
            .first()
        )

    def get_account_holder_by_user_id(self, user_id: int) -> Optional[AccountHolder]:
        """Get an account holder by user ID."""
        return (
            self.db.query(AccountHolder)
            .filter(AccountHolder.user_id == user_id)
            .first()
        )

    def update_account_holder(
        self, account_holder_id: int, data: AccountHolderUpdate
    ) -> Optional[AccountHolder]:
        """Update an account holder's information."""
        account_holder = self.get_account_holder(account_holder_id)
        if not account_holder:
            return None

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(account_holder, field, value)

        self.db.commit()
        self.db.refresh(account_holder)

        logger.info(
            "Account holder updated",
            extra={
                "account_holder_id": account_holder_id,
                "updated_fields": list(update_data.keys()),
            },
        )
        return account_holder

    def delete_account_holder(self, account_holder_id: int) -> bool:
        """Delete an account holder (soft delete by deactivating user)."""
        account_holder = self.get_account_holder(account_holder_id)
        if not account_holder:
            return False

        # Check if there are active accounts
        active_accounts = [
            acc for acc in account_holder.accounts if acc.status.value == "active"
        ]
        if active_accounts:
            logger.warning(
                "Cannot delete account holder with active accounts",
                extra={
                    "account_holder_id": account_holder_id,
                    "active_account_count": len(active_accounts),
                },
            )
            raise ValueError("Cannot delete account holder with active accounts")

        # Soft delete by deactivating the associated user
        account_holder.user.is_active = False
        self.db.commit()

        logger.info(
            "Account holder deactivated",
            extra={"account_holder_id": account_holder_id},
        )
        return True

    def list_account_holders(
        self, skip: int = 0, limit: int = 100
    ) -> list[AccountHolder]:
        """List all account holders with pagination."""
        return self.db.query(AccountHolder).offset(skip).limit(limit).all()
