"""Statement service for generating account statements."""

import json
import secrets
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.account import Account
from app.models.statement import Statement
from app.models.transaction import Transaction, TransactionType

logger = get_logger()


class StatementService:
    """Service for statement generation and retrieval."""

    def __init__(self, db: Session):
        self.db = db

    def generate_statement_number(self) -> str:
        """Generate a unique statement number."""
        while True:
            number = f"STM{secrets.token_hex(8).upper()}"
            existing = (
                self.db.query(Statement)
                .filter(Statement.statement_number == number)
                .first()
            )
            if not existing:
                return number

    def generate_statement(
        self,
        account: Account,
        period_start: date,
        period_end: date,
    ) -> Statement:
        """Generate a statement for a given period."""
        if period_start >= period_end:
            raise ValueError("Period start must be before period end")

        if period_end > date.today():
            raise ValueError("Cannot generate statement for future dates")

        # Get transactions for the period
        transactions = (
            self.db.query(Transaction)
            .filter(
                Transaction.account_id == account.id,
                Transaction.transaction_date >= datetime.combine(
                    period_start, datetime.min.time()
                ),
                Transaction.transaction_date <= datetime.combine(
                    period_end, datetime.max.time()
                ),
            )
            .order_by(Transaction.transaction_date)
            .all()
        )

        # Calculate statement metrics
        opening_balance = self._calculate_opening_balance(account, period_start)
        closing_balance = account.balance

        total_deposits = Decimal("0.00")
        total_withdrawals = Decimal("0.00")
        total_fees = Decimal("0.00")
        total_interest = Decimal("0.00")

        transaction_data = []

        for txn in transactions:
            if txn.transaction_type in [
                TransactionType.DEPOSIT,
                TransactionType.TRANSFER_IN,
            ]:
                total_deposits += txn.amount
            elif txn.transaction_type in [
                TransactionType.WITHDRAWAL,
                TransactionType.TRANSFER_OUT,
                TransactionType.PAYMENT,
            ]:
                total_withdrawals += txn.amount
            elif txn.transaction_type == TransactionType.FEE:
                total_fees += txn.amount
            elif txn.transaction_type == TransactionType.INTEREST:
                total_interest += txn.amount

            transaction_data.append(
                {
                    "id": txn.id,
                    "type": txn.transaction_type.value,
                    "amount": str(txn.amount),
                    "balance_after": str(txn.balance_after),
                    "description": txn.description,
                    "reference": txn.reference_number,
                    "date": txn.transaction_date.isoformat(),
                }
            )

        # Create statement
        statement = Statement(
            account_id=account.id,
            statement_number=self.generate_statement_number(),
            period_start=period_start,
            period_end=period_end,
            opening_balance=opening_balance,
            closing_balance=closing_balance,
            total_deposits=total_deposits,
            total_withdrawals=total_withdrawals,
            total_fees=total_fees,
            total_interest=total_interest,
            transaction_count=len(transactions),
            statement_data=json.dumps(transaction_data),
        )

        self.db.add(statement)
        self.db.commit()
        self.db.refresh(statement)

        logger.info(
            "Statement generated",
            extra={
                "statement_id": statement.id,
                "account_id": account.id,
                "period": f"{period_start} to {period_end}",
                "transaction_count": len(transactions),
            },
        )
        return statement

    def get_statement(self, statement_id: int) -> Optional[Statement]:
        """Get a statement by ID."""
        return (
            self.db.query(Statement)
            .filter(Statement.id == statement_id)
            .first()
        )

    def get_statement_by_number(self, statement_number: str) -> Optional[Statement]:
        """Get a statement by statement number."""
        return (
            self.db.query(Statement)
            .filter(Statement.statement_number == statement_number)
            .first()
        )

    def get_account_statements(
        self,
        account_id: int,
        skip: int = 0,
        limit: int = 12,
    ) -> tuple[list[Statement], int]:
        """Get statements for an account with pagination."""
        query = self.db.query(Statement).filter(Statement.account_id == account_id)
        total = query.count()
        statements = (
            query.order_by(Statement.period_end.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return statements, total

    def get_statement_transactions(self, statement: Statement) -> list[dict]:
        """Get transaction data from a statement."""
        if statement.statement_data:
            return json.loads(statement.statement_data)
        return []

    def _calculate_opening_balance(
        self, account: Account, period_start: date
    ) -> Decimal:
        """Calculate the opening balance at the start of a period."""
        # Get the last transaction before the period
        last_transaction = (
            self.db.query(Transaction)
            .filter(
                Transaction.account_id == account.id,
                Transaction.transaction_date < datetime.combine(
                    period_start, datetime.min.time()
                ),
            )
            .order_by(Transaction.transaction_date.desc())
            .first()
        )

        if last_transaction:
            return last_transaction.balance_after

        # If no prior transactions, return current balance minus all transactions
        all_transactions = (
            self.db.query(Transaction)
            .filter(Transaction.account_id == account.id)
            .all()
        )

        if not all_transactions:
            return account.balance

        # Calculate initial balance
        balance = account.balance
        for txn in all_transactions:
            if txn.transaction_type in [
                TransactionType.DEPOSIT,
                TransactionType.TRANSFER_IN,
                TransactionType.INTEREST,
                TransactionType.REFUND,
            ]:
                balance -= txn.amount
            else:
                balance += txn.amount

        return balance

    def validate_statement_ownership(
        self, statement: Statement, account_holder_id: int
    ) -> bool:
        """Validate that a statement belongs to an account holder."""
        return statement.account.account_holder_id == account_holder_id
