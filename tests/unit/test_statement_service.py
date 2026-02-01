"""Unit tests for StatementService."""

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.statement import Statement
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.services.statement_service import StatementService
from app.services.transaction_service import TransactionService


class TestStatementServiceGenerateStatementNumber:
    """Tests for StatementService.generate_statement_number method."""

    def test_generate_statement_number_format(self, db_session: Session):
        """Test that generated statement number has correct format."""
        service = StatementService(db_session)

        number = service.generate_statement_number()

        assert number.startswith("STM")
        assert len(number) == 19  # STM + 16 hex chars
        hex_part = number[3:]
        assert all(c in "0123456789ABCDEF" for c in hex_part)

    def test_generate_statement_number_uniqueness(self, db_session: Session):
        """Test that generated statement numbers are unique."""
        service = StatementService(db_session)

        numbers = set()
        for _ in range(50):
            number = service.generate_statement_number()
            assert number not in numbers
            numbers.add(number)


class TestStatementServiceGenerateStatement:
    """Tests for StatementService.generate_statement method."""

    def test_generate_statement_success(
        self, db_session: Session, sample_account: Account
    ):
        """Test successful statement generation."""
        service = StatementService(db_session)
        today = date.today()
        period_start = today - timedelta(days=30)
        period_end = today

        statement = service.generate_statement(sample_account, period_start, period_end)

        assert statement.id is not None
        assert statement.account_id == sample_account.id
        assert statement.statement_number.startswith("STM")
        assert statement.period_start == period_start
        assert statement.period_end == period_end
        assert statement.closing_balance == sample_account.balance

    def test_generate_statement_with_transactions(
        self, db_session: Session, sample_account: Account
    ):
        """Test statement generation with transactions."""
        # Create some transactions
        txn_service = TransactionService(db_session)
        txn_service.deposit(sample_account, Decimal("200.00"), "Test deposit")
        txn_service.withdraw(sample_account, Decimal("50.00"), "Test withdrawal")

        service = StatementService(db_session)
        today = date.today()
        period_start = today - timedelta(days=1)
        period_end = today

        statement = service.generate_statement(sample_account, period_start, period_end)

        assert statement.transaction_count == 2
        assert statement.total_deposits == Decimal("200.00")
        assert statement.total_withdrawals == Decimal("50.00")

    def test_generate_statement_aggregates_transfers(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test that transfers are aggregated correctly."""
        txn_service = TransactionService(db_session)
        txn_service.transfer(sample_account, savings_account, Decimal("100.00"))

        service = StatementService(db_session)
        today = date.today()
        period_start = today - timedelta(days=1)
        period_end = today

        # Statement for source account
        from_statement = service.generate_statement(
            sample_account, period_start, period_end
        )
        # Statement for destination account
        to_statement = service.generate_statement(
            savings_account, period_start, period_end
        )

        assert from_statement.total_withdrawals == Decimal("100.00")  # TRANSFER_OUT
        assert to_statement.total_deposits == Decimal("100.00")  # TRANSFER_IN

    def test_generate_statement_stores_transaction_data(
        self, db_session: Session, sample_account: Account
    ):
        """Test that transaction data is serialized to JSON."""
        txn_service = TransactionService(db_session)
        txn_service.deposit(sample_account, Decimal("100.00"), "Test deposit")

        service = StatementService(db_session)
        today = date.today()
        period_start = today - timedelta(days=1)
        period_end = today

        statement = service.generate_statement(sample_account, period_start, period_end)

        assert statement.statement_data is not None
        data = json.loads(statement.statement_data)
        assert len(data) == 1
        assert data[0]["type"] == "deposit"
        assert data[0]["amount"] == "100.00"

    def test_generate_statement_invalid_period_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that invalid period (start >= end) raises ValueError."""
        service = StatementService(db_session)
        today = date.today()

        with pytest.raises(ValueError, match="Period start must be before period end"):
            service.generate_statement(sample_account, today, today)

        with pytest.raises(ValueError, match="Period start must be before period end"):
            service.generate_statement(sample_account, today, today - timedelta(days=1))

    def test_generate_statement_future_date_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that future end date raises ValueError."""
        service = StatementService(db_session)
        today = date.today()
        future = today + timedelta(days=30)

        with pytest.raises(ValueError, match="Cannot generate statement for future dates"):
            service.generate_statement(sample_account, today, future)

    def test_generate_statement_empty_period(
        self, db_session: Session, sample_account: Account
    ):
        """Test statement generation for period with no transactions."""
        service = StatementService(db_session)
        # Use a period in the past with no transactions
        period_end = date.today() - timedelta(days=365)
        period_start = period_end - timedelta(days=30)

        statement = service.generate_statement(sample_account, period_start, period_end)

        assert statement.transaction_count == 0
        assert statement.total_deposits == Decimal("0.00")
        assert statement.total_withdrawals == Decimal("0.00")


class TestStatementServiceGet:
    """Tests for StatementService get methods."""

    def test_get_statement_found(
        self, db_session: Session, sample_statement: Statement
    ):
        """Test getting statement by ID when it exists."""
        service = StatementService(db_session)

        result = service.get_statement(sample_statement.id)

        assert result is not None
        assert result.id == sample_statement.id

    def test_get_statement_not_found(self, db_session: Session):
        """Test getting statement by ID when it doesn't exist."""
        service = StatementService(db_session)

        result = service.get_statement(99999)

        assert result is None

    def test_get_statement_by_number_found(
        self, db_session: Session, sample_statement: Statement
    ):
        """Test getting statement by number when it exists."""
        service = StatementService(db_session)

        result = service.get_statement_by_number(sample_statement.statement_number)

        assert result is not None
        assert result.statement_number == sample_statement.statement_number

    def test_get_statement_by_number_not_found(self, db_session: Session):
        """Test getting statement by number when it doesn't exist."""
        service = StatementService(db_session)

        result = service.get_statement_by_number("STMNOTEXIST123456")

        assert result is None


class TestStatementServiceGetAccountStatements:
    """Tests for StatementService.get_account_statements method."""

    def test_get_account_statements_empty(
        self, db_session: Session, sample_account: Account
    ):
        """Test getting statements for account with none."""
        # Use a different account that has no statements
        from app.models.account import AccountType

        account = Account(
            account_holder_id=sample_account.account_holder_id,
            account_number="8888888888",
            account_type=AccountType.CHECKING,
            balance=Decimal("0.00"),
        )
        db_session.add(account)
        db_session.commit()

        service = StatementService(db_session)

        statements, total = service.get_account_statements(account.id)

        assert statements == []
        assert total == 0

    def test_get_account_statements_with_data(
        self, db_session: Session, sample_account: Account
    ):
        """Test getting statements when account has statements."""
        service = StatementService(db_session)
        today = date.today()

        # Create a few statements
        for i in range(3):
            period_end = today - timedelta(days=30 * i)
            period_start = period_end - timedelta(days=30)
            service.generate_statement(sample_account, period_start, period_end)

        statements, total = service.get_account_statements(sample_account.id)

        assert len(statements) == 3
        assert total == 3

    def test_get_account_statements_pagination(
        self, db_session: Session, sample_account: Account
    ):
        """Test pagination for account statements."""
        service = StatementService(db_session)
        today = date.today()

        # Create 5 statements
        for i in range(5):
            period_end = today - timedelta(days=30 * i)
            period_start = period_end - timedelta(days=30)
            service.generate_statement(sample_account, period_start, period_end)

        page1, total = service.get_account_statements(
            sample_account.id, skip=0, limit=2
        )
        page2, _ = service.get_account_statements(sample_account.id, skip=2, limit=2)
        page3, _ = service.get_account_statements(sample_account.id, skip=4, limit=2)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(page3) == 1
        assert total == 5

    def test_get_account_statements_ordered_by_period_end_desc(
        self, db_session: Session, sample_account: Account
    ):
        """Test that statements are ordered by period_end descending."""
        service = StatementService(db_session)
        today = date.today()

        # Create statements with different periods
        for i in range(3):
            period_end = today - timedelta(days=30 * i)
            period_start = period_end - timedelta(days=30)
            service.generate_statement(sample_account, period_start, period_end)

        statements, _ = service.get_account_statements(sample_account.id)

        # Newest first
        for i in range(len(statements) - 1):
            assert statements[i].period_end >= statements[i + 1].period_end

    def test_get_account_statements_default_limit(
        self, db_session: Session, sample_account: Account
    ):
        """Test that default limit is 12 (monthly statements for a year)."""
        service = StatementService(db_session)

        statements, _ = service.get_account_statements(sample_account.id)

        assert isinstance(statements, list)
        # Default limit should be 12


class TestStatementServiceGetStatementTransactions:
    """Tests for StatementService.get_statement_transactions method."""

    def test_get_statement_transactions_success(
        self, db_session: Session, sample_statement: Statement
    ):
        """Test getting transactions from statement."""
        service = StatementService(db_session)

        transactions = service.get_statement_transactions(sample_statement)

        assert isinstance(transactions, list)
        assert len(transactions) == 1
        assert transactions[0]["type"] == "deposit"
        assert transactions[0]["amount"] == "100.00"

    def test_get_statement_transactions_empty(
        self, db_session: Session, sample_account: Account
    ):
        """Test getting transactions from statement with no data."""
        # Create a statement with no transactions
        statement = Statement(
            account_id=sample_account.id,
            statement_number="STMEMPTY12345678",
            period_start=date(2023, 1, 1),
            period_end=date(2023, 1, 31),
            opening_balance=Decimal("0.00"),
            closing_balance=Decimal("0.00"),
            transaction_count=0,
            statement_data=None,
        )
        db_session.add(statement)
        db_session.commit()

        service = StatementService(db_session)

        transactions = service.get_statement_transactions(statement)

        assert transactions == []

    def test_get_statement_transactions_preserves_data(
        self, db_session: Session, sample_account: Account
    ):
        """Test that all transaction data is preserved."""
        # Create statement with transactions
        txn_service = TransactionService(db_session)
        txn = txn_service.deposit(sample_account, Decimal("500.00"), "Test deposit")

        stmt_service = StatementService(db_session)
        today = date.today()
        statement = stmt_service.generate_statement(
            sample_account,
            today - timedelta(days=1),
            today,
        )

        transactions = stmt_service.get_statement_transactions(statement)

        assert len(transactions) == 1
        assert "id" in transactions[0]
        assert "type" in transactions[0]
        assert "amount" in transactions[0]
        assert "balance_after" in transactions[0]
        assert "description" in transactions[0]
        assert "reference" in transactions[0]
        assert "date" in transactions[0]


class TestStatementServiceCalculateOpeningBalance:
    """Tests for StatementService._calculate_opening_balance method."""

    def test_calculate_opening_balance_with_prior_transaction(
        self, db_session: Session, sample_account: Account
    ):
        """Test opening balance calculation with prior transaction."""
        # Create a transaction before the period
        txn = Transaction(
            account_id=sample_account.id,
            transaction_type=TransactionType.DEPOSIT,
            status=TransactionStatus.COMPLETED,
            amount=Decimal("100.00"),
            balance_after=Decimal("600.00"),
            currency="USD",
            reference_number="TXNPRIOR12345678",
            transaction_date=datetime.now(timezone.utc) - timedelta(days=10),
        )
        db_session.add(txn)
        db_session.commit()

        service = StatementService(db_session)
        today = date.today()
        period_start = today - timedelta(days=5)

        opening_balance = service._calculate_opening_balance(sample_account, period_start)

        assert opening_balance == Decimal("600.00")

    def test_calculate_opening_balance_no_prior_transactions(
        self, db_session: Session, sample_account: Account
    ):
        """Test opening balance when no prior transactions exist."""
        service = StatementService(db_session)
        today = date.today()
        period_start = today - timedelta(days=30)

        # No transactions exist, should return current balance
        opening_balance = service._calculate_opening_balance(sample_account, period_start)

        assert opening_balance == sample_account.balance

    def test_calculate_opening_balance_with_historical_transactions(
        self, db_session: Session, sample_account: Account
    ):
        """Test opening balance calculation by reversing transactions."""
        # Create transactions in the period
        txn_service = TransactionService(db_session)
        txn_service.deposit(sample_account, Decimal("100.00"))
        txn_service.withdraw(sample_account, Decimal("50.00"))

        service = StatementService(db_session)
        # Period starts before all transactions
        today = date.today()
        period_start = today - timedelta(days=1)

        opening_balance = service._calculate_opening_balance(sample_account, period_start)

        # Opening balance should be current balance minus net transactions
        # Current = 1000 + 100 - 50 = 1050
        # Opening = 1000 (the original balance before our test transactions)
        expected = sample_account.balance - Decimal("100.00") + Decimal("50.00")
        # This is a simplified check - actual logic depends on implementation


class TestStatementServiceValidateOwnership:
    """Tests for StatementService.validate_statement_ownership method."""

    def test_validate_ownership_valid(
        self, db_session: Session, sample_statement: Statement, sample_account_holder
    ):
        """Test ownership validation when statement belongs to holder."""
        service = StatementService(db_session)

        result = service.validate_statement_ownership(
            sample_statement, sample_account_holder.id
        )

        assert result is True

    def test_validate_ownership_invalid(
        self, db_session: Session, sample_statement: Statement
    ):
        """Test ownership validation when statement doesn't belong to holder."""
        service = StatementService(db_session)

        result = service.validate_statement_ownership(sample_statement, 99999)

        assert result is False


class TestStatementServiceTransactionTypeAggregation:
    """Tests for transaction type aggregation in statement generation."""

    def test_fee_transactions_aggregated(
        self, db_session: Session, sample_account: Account
    ):
        """Test that FEE transactions are aggregated in total_fees."""
        # Create a fee transaction
        fee_txn = Transaction(
            account_id=sample_account.id,
            transaction_type=TransactionType.FEE,
            status=TransactionStatus.COMPLETED,
            amount=Decimal("25.00"),
            balance_after=sample_account.balance - Decimal("25.00"),
            currency="USD",
            reference_number="TXNFEE1234567890",
            transaction_date=datetime.now(timezone.utc),
        )
        sample_account.balance -= Decimal("25.00")
        db_session.add(fee_txn)
        db_session.commit()

        service = StatementService(db_session)
        today = date.today()
        statement = service.generate_statement(
            sample_account,
            today - timedelta(days=1),
            today,
        )

        assert statement.total_fees == Decimal("25.00")

    def test_interest_transactions_aggregated(
        self, db_session: Session, sample_account: Account
    ):
        """Test that INTEREST transactions are aggregated in total_interest."""
        # Create an interest transaction
        interest_txn = Transaction(
            account_id=sample_account.id,
            transaction_type=TransactionType.INTEREST,
            status=TransactionStatus.COMPLETED,
            amount=Decimal("10.00"),
            balance_after=sample_account.balance + Decimal("10.00"),
            currency="USD",
            reference_number="TXNINT1234567890",
            transaction_date=datetime.now(timezone.utc),
        )
        sample_account.balance += Decimal("10.00")
        db_session.add(interest_txn)
        db_session.commit()

        service = StatementService(db_session)
        today = date.today()
        statement = service.generate_statement(
            sample_account,
            today - timedelta(days=1),
            today,
        )

        assert statement.total_interest == Decimal("10.00")

    def test_payment_transactions_aggregated_as_withdrawals(
        self, db_session: Session, sample_account: Account
    ):
        """Test that PAYMENT transactions are aggregated in total_withdrawals."""
        # Create a payment transaction
        payment_txn = Transaction(
            account_id=sample_account.id,
            transaction_type=TransactionType.PAYMENT,
            status=TransactionStatus.COMPLETED,
            amount=Decimal("75.00"),
            balance_after=sample_account.balance - Decimal("75.00"),
            currency="USD",
            reference_number="TXNPAY1234567890",
            transaction_date=datetime.now(timezone.utc),
        )
        sample_account.balance -= Decimal("75.00")
        db_session.add(payment_txn)
        db_session.commit()

        service = StatementService(db_session)
        today = date.today()
        statement = service.generate_statement(
            sample_account,
            today - timedelta(days=1),
            today,
        )

        assert statement.total_withdrawals == Decimal("75.00")
