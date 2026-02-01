"""Transaction service for account operations."""

import secrets
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.account import Account, AccountStatus
from app.models.transaction import Transaction, TransactionType, TransactionStatus

logger = get_logger()


class TransactionService:
    """Service for transaction operations."""

    def __init__(self, db: Session):
        self.db = db

    def generate_reference_number(self) -> str:
        """Generate a unique transaction reference number."""
        while True:
            reference = f"TXN{secrets.token_hex(8).upper()}"
            existing = (
                self.db.query(Transaction)
                .filter(Transaction.reference_number == reference)
                .first()
            )
            if not existing:
                return reference

    def deposit(
        self,
        account: Account,
        amount: Decimal,
        description: Optional[str] = None,
    ) -> Transaction:
        """Make a deposit to an account."""
        self._validate_account_for_transaction(account)

        if amount <= 0:
            raise ValueError("Deposit amount must be positive")

        # Update balance
        new_balance = account.balance + amount
        account.balance = new_balance

        # Create transaction record
        transaction = Transaction(
            account_id=account.id,
            transaction_type=TransactionType.DEPOSIT,
            status=TransactionStatus.COMPLETED,
            amount=amount,
            balance_after=new_balance,
            currency=account.currency,
            description=description or "Cash deposit",
            reference_number=self.generate_reference_number(),
        )

        self.db.add(transaction)
        self.db.commit()
        self.db.refresh(transaction)

        logger.info(
            "Deposit completed",
            extra={
                "transaction_id": transaction.id,
                "account_id": account.id,
                "amount": str(amount),
                "new_balance": str(new_balance),
            },
        )
        return transaction

    def withdraw(
        self,
        account: Account,
        amount: Decimal,
        description: Optional[str] = None,
    ) -> Transaction:
        """Make a withdrawal from an account."""
        self._validate_account_for_transaction(account)

        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive")

        # Check sufficient funds (including overdraft)
        available_balance = account.balance + account.overdraft_limit
        if amount > available_balance:
            logger.warning(
                "Insufficient funds for withdrawal",
                extra={
                    "account_id": account.id,
                    "amount": str(amount),
                    "available": str(available_balance),
                },
            )
            raise ValueError("Insufficient funds")

        # Update balance
        new_balance = account.balance - amount
        account.balance = new_balance

        # Create transaction record
        transaction = Transaction(
            account_id=account.id,
            transaction_type=TransactionType.WITHDRAWAL,
            status=TransactionStatus.COMPLETED,
            amount=amount,
            balance_after=new_balance,
            currency=account.currency,
            description=description or "Cash withdrawal",
            reference_number=self.generate_reference_number(),
        )

        self.db.add(transaction)
        self.db.commit()
        self.db.refresh(transaction)

        logger.info(
            "Withdrawal completed",
            extra={
                "transaction_id": transaction.id,
                "account_id": account.id,
                "amount": str(amount),
                "new_balance": str(new_balance),
            },
        )
        return transaction

    def transfer(
        self,
        from_account: Account,
        to_account: Account,
        amount: Decimal,
        description: Optional[str] = None,
    ) -> tuple[Transaction, Transaction]:
        """Transfer money between accounts."""
        self._validate_account_for_transaction(from_account)
        self._validate_account_for_transaction(to_account)

        if from_account.id == to_account.id:
            raise ValueError("Cannot transfer to the same account")

        if amount <= 0:
            raise ValueError("Transfer amount must be positive")

        # Check sufficient funds
        available_balance = from_account.balance + from_account.overdraft_limit
        if amount > available_balance:
            raise ValueError("Insufficient funds for transfer")

        # Generate linked reference numbers
        transfer_id = secrets.token_hex(8).upper()
        from_ref = f"TXN{transfer_id}A"
        to_ref = f"TXN{transfer_id}B"

        # Update balances
        from_new_balance = from_account.balance - amount
        to_new_balance = to_account.balance + amount

        from_account.balance = from_new_balance
        to_account.balance = to_new_balance

        # Create outgoing transaction
        from_transaction = Transaction(
            account_id=from_account.id,
            transaction_type=TransactionType.TRANSFER_OUT,
            status=TransactionStatus.COMPLETED,
            amount=amount,
            balance_after=from_new_balance,
            currency=from_account.currency,
            description=description or f"Transfer to account {to_account.account_number[-4:]}",
            reference_number=from_ref,
        )

        # Create incoming transaction
        to_transaction = Transaction(
            account_id=to_account.id,
            transaction_type=TransactionType.TRANSFER_IN,
            status=TransactionStatus.COMPLETED,
            amount=amount,
            balance_after=to_new_balance,
            currency=to_account.currency,
            description=description or f"Transfer from account {from_account.account_number[-4:]}",
            reference_number=to_ref,
        )

        self.db.add(from_transaction)
        self.db.add(to_transaction)
        self.db.flush()

        # Link transactions
        from_transaction.related_transaction_id = to_transaction.id
        to_transaction.related_transaction_id = from_transaction.id

        self.db.commit()
        self.db.refresh(from_transaction)
        self.db.refresh(to_transaction)

        logger.info(
            "Transfer completed",
            extra={
                "transfer_id": transfer_id,
                "from_account_id": from_account.id,
                "to_account_id": to_account.id,
                "amount": str(amount),
            },
        )
        return from_transaction, to_transaction

    def get_transaction(self, transaction_id: int) -> Optional[Transaction]:
        """Get a transaction by ID."""
        return (
            self.db.query(Transaction)
            .filter(Transaction.id == transaction_id)
            .first()
        )

    def get_transaction_by_reference(
        self, reference_number: str
    ) -> Optional[Transaction]:
        """Get a transaction by reference number."""
        return (
            self.db.query(Transaction)
            .filter(Transaction.reference_number == reference_number)
            .first()
        )

    def get_account_transactions(
        self,
        account_id: int,
        skip: int = 0,
        limit: int = 50,
        transaction_type: Optional[TransactionType] = None,
    ) -> tuple[list[Transaction], int]:
        """Get transactions for an account with pagination."""
        query = self.db.query(Transaction).filter(Transaction.account_id == account_id)

        if transaction_type:
            query = query.filter(Transaction.transaction_type == transaction_type)

        total = query.count()
        transactions = (
            query.order_by(Transaction.transaction_date.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        return transactions, total

    def _validate_account_for_transaction(self, account: Account) -> None:
        """Validate that an account can perform transactions."""
        if account.status == AccountStatus.CLOSED:
            raise ValueError("Cannot perform transactions on a closed account")
        if account.status == AccountStatus.FROZEN:
            raise ValueError("Account is frozen")
