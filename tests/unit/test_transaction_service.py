"""Unit tests for TransactionService."""

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.models.account import Account, AccountStatus
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.services.transaction_service import TransactionService


class TestTransactionServiceGenerateReferenceNumber:
    """Tests for TransactionService.generate_reference_number method."""

    def test_generate_reference_number_format(self, db_session: Session):
        """Test that generated reference number has correct format."""
        service = TransactionService(db_session)

        reference = service.generate_reference_number()

        assert reference.startswith("TXN")
        assert len(reference) == 19  # TXN + 16 hex chars
        # Check the suffix is valid hex
        hex_part = reference[3:]
        assert all(c in "0123456789ABCDEF" for c in hex_part)

    def test_generate_reference_number_uniqueness(self, db_session: Session):
        """Test that generated reference numbers are unique."""
        service = TransactionService(db_session)

        references = set()
        for _ in range(50):
            ref = service.generate_reference_number()
            assert ref not in references
            references.add(ref)


class TestTransactionServiceDeposit:
    """Tests for TransactionService.deposit method."""

    def test_deposit_success(self, db_session: Session, sample_account: Account):
        """Test successful deposit."""
        service = TransactionService(db_session)
        original_balance = sample_account.balance

        transaction = service.deposit(
            sample_account, Decimal("250.00"), "Test deposit"
        )

        assert transaction.id is not None
        assert transaction.transaction_type == TransactionType.DEPOSIT
        assert transaction.status == TransactionStatus.COMPLETED
        assert transaction.amount == Decimal("250.00")
        assert transaction.balance_after == original_balance + Decimal("250.00")
        assert transaction.description == "Test deposit"
        assert transaction.reference_number.startswith("TXN")

    def test_deposit_updates_account_balance(
        self, db_session: Session, sample_account: Account
    ):
        """Test that deposit updates account balance."""
        service = TransactionService(db_session)
        original_balance = sample_account.balance

        service.deposit(sample_account, Decimal("100.00"))

        db_session.refresh(sample_account)
        assert sample_account.balance == original_balance + Decimal("100.00")

    def test_deposit_default_description(
        self, db_session: Session, sample_account: Account
    ):
        """Test deposit with default description."""
        service = TransactionService(db_session)

        transaction = service.deposit(sample_account, Decimal("50.00"))

        assert transaction.description == "Cash deposit"

    def test_deposit_zero_amount_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that zero amount raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Deposit amount must be positive"):
            service.deposit(sample_account, Decimal("0.00"))

    def test_deposit_negative_amount_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that negative amount raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Deposit amount must be positive"):
            service.deposit(sample_account, Decimal("-50.00"))

    def test_deposit_to_frozen_account_raises_error(
        self, db_session: Session, frozen_account: Account
    ):
        """Test that deposit to frozen account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Account is frozen"):
            service.deposit(frozen_account, Decimal("100.00"))

    def test_deposit_to_closed_account_raises_error(
        self, db_session: Session, closed_account: Account
    ):
        """Test that deposit to closed account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Cannot perform transactions on a closed account"):
            service.deposit(closed_account, Decimal("100.00"))


class TestTransactionServiceWithdraw:
    """Tests for TransactionService.withdraw method."""

    def test_withdraw_success(self, db_session: Session, sample_account: Account):
        """Test successful withdrawal."""
        service = TransactionService(db_session)
        original_balance = sample_account.balance

        transaction = service.withdraw(
            sample_account, Decimal("200.00"), "Test withdrawal"
        )

        assert transaction.id is not None
        assert transaction.transaction_type == TransactionType.WITHDRAWAL
        assert transaction.status == TransactionStatus.COMPLETED
        assert transaction.amount == Decimal("200.00")
        assert transaction.balance_after == original_balance - Decimal("200.00")
        assert transaction.description == "Test withdrawal"

    def test_withdraw_updates_account_balance(
        self, db_session: Session, sample_account: Account
    ):
        """Test that withdrawal updates account balance."""
        service = TransactionService(db_session)
        original_balance = sample_account.balance

        service.withdraw(sample_account, Decimal("150.00"))

        db_session.refresh(sample_account)
        assert sample_account.balance == original_balance - Decimal("150.00")

    def test_withdraw_default_description(
        self, db_session: Session, sample_account: Account
    ):
        """Test withdrawal with default description."""
        service = TransactionService(db_session)

        transaction = service.withdraw(sample_account, Decimal("50.00"))

        assert transaction.description == "Cash withdrawal"

    def test_withdraw_with_overdraft(
        self, db_session: Session, sample_account: Account
    ):
        """Test withdrawal using overdraft limit."""
        service = TransactionService(db_session)
        # sample_account has balance=1000, overdraft_limit=500
        # Available = 1500

        transaction = service.withdraw(sample_account, Decimal("1200.00"))

        assert transaction is not None
        db_session.refresh(sample_account)
        assert sample_account.balance == Decimal("-200.00")

    def test_withdraw_insufficient_funds_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that withdrawal exceeding available balance raises ValueError."""
        service = TransactionService(db_session)
        # sample_account has balance=1000, overdraft_limit=500
        # Trying to withdraw more than 1500

        with pytest.raises(ValueError, match="Insufficient funds"):
            service.withdraw(sample_account, Decimal("1600.00"))

    def test_withdraw_zero_amount_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that zero amount raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Withdrawal amount must be positive"):
            service.withdraw(sample_account, Decimal("0.00"))

    def test_withdraw_negative_amount_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that negative amount raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Withdrawal amount must be positive"):
            service.withdraw(sample_account, Decimal("-100.00"))

    def test_withdraw_from_frozen_account_raises_error(
        self, db_session: Session, frozen_account: Account
    ):
        """Test that withdrawal from frozen account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Account is frozen"):
            service.withdraw(frozen_account, Decimal("100.00"))

    def test_withdraw_from_closed_account_raises_error(
        self, db_session: Session, closed_account: Account
    ):
        """Test that withdrawal from closed account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Cannot perform transactions on a closed account"):
            service.withdraw(closed_account, Decimal("100.00"))


class TestTransactionServiceTransfer:
    """Tests for TransactionService.transfer method."""

    def test_transfer_success(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test successful transfer between accounts."""
        service = TransactionService(db_session)
        from_balance = sample_account.balance
        to_balance = savings_account.balance

        from_txn, to_txn = service.transfer(
            sample_account, savings_account, Decimal("300.00"), "Test transfer"
        )

        # Check from transaction
        assert from_txn.transaction_type == TransactionType.TRANSFER_OUT
        assert from_txn.amount == Decimal("300.00")
        assert from_txn.balance_after == from_balance - Decimal("300.00")

        # Check to transaction
        assert to_txn.transaction_type == TransactionType.TRANSFER_IN
        assert to_txn.amount == Decimal("300.00")
        assert to_txn.balance_after == to_balance + Decimal("300.00")

    def test_transfer_linked_transactions(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test that transfer creates linked transaction pair."""
        service = TransactionService(db_session)

        from_txn, to_txn = service.transfer(
            sample_account, savings_account, Decimal("100.00")
        )

        # Check they are linked
        assert from_txn.related_transaction_id == to_txn.id
        assert to_txn.related_transaction_id == from_txn.id

    def test_transfer_reference_numbers_linked(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test that transfer reference numbers are related."""
        service = TransactionService(db_session)

        from_txn, to_txn = service.transfer(
            sample_account, savings_account, Decimal("50.00")
        )

        # Both should start with TXN and share the same base ID
        assert from_txn.reference_number.startswith("TXN")
        assert to_txn.reference_number.startswith("TXN")
        assert from_txn.reference_number.endswith("A")
        assert to_txn.reference_number.endswith("B")
        # Same base (without A/B suffix)
        assert from_txn.reference_number[:-1] == to_txn.reference_number[:-1]

    def test_transfer_updates_both_balances(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test that transfer updates both account balances."""
        service = TransactionService(db_session)
        from_balance = sample_account.balance
        to_balance = savings_account.balance

        service.transfer(sample_account, savings_account, Decimal("200.00"))

        db_session.refresh(sample_account)
        db_session.refresh(savings_account)

        assert sample_account.balance == from_balance - Decimal("200.00")
        assert savings_account.balance == to_balance + Decimal("200.00")

    def test_transfer_to_same_account_raises_error(
        self, db_session: Session, sample_account: Account
    ):
        """Test that transfer to same account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Cannot transfer to the same account"):
            service.transfer(sample_account, sample_account, Decimal("100.00"))

    def test_transfer_zero_amount_raises_error(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test that zero amount raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Transfer amount must be positive"):
            service.transfer(sample_account, savings_account, Decimal("0.00"))

    def test_transfer_insufficient_funds_raises_error(
        self, db_session: Session, sample_account: Account, savings_account: Account
    ):
        """Test that insufficient funds raises ValueError."""
        service = TransactionService(db_session)
        # sample_account has balance=1000, overdraft=500, available=1500

        with pytest.raises(ValueError, match="Insufficient funds for transfer"):
            service.transfer(sample_account, savings_account, Decimal("2000.00"))

    def test_transfer_from_frozen_account_raises_error(
        self, db_session: Session, frozen_account: Account, sample_account: Account
    ):
        """Test that transfer from frozen account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Account is frozen"):
            service.transfer(frozen_account, sample_account, Decimal("100.00"))

    def test_transfer_to_frozen_account_raises_error(
        self, db_session: Session, sample_account: Account, frozen_account: Account
    ):
        """Test that transfer to frozen account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Account is frozen"):
            service.transfer(sample_account, frozen_account, Decimal("100.00"))

    def test_transfer_from_closed_account_raises_error(
        self, db_session: Session, closed_account: Account, sample_account: Account
    ):
        """Test that transfer from closed account raises ValueError."""
        service = TransactionService(db_session)

        with pytest.raises(ValueError, match="Cannot perform transactions on a closed account"):
            service.transfer(closed_account, sample_account, Decimal("100.00"))


class TestTransactionServiceGetTransaction:
    """Tests for TransactionService get methods."""

    def test_get_transaction_found(
        self, db_session: Session, sample_transaction: Transaction
    ):
        """Test getting transaction by ID when it exists."""
        service = TransactionService(db_session)

        result = service.get_transaction(sample_transaction.id)

        assert result is not None
        assert result.id == sample_transaction.id

    def test_get_transaction_not_found(self, db_session: Session):
        """Test getting transaction by ID when it doesn't exist."""
        service = TransactionService(db_session)

        result = service.get_transaction(99999)

        assert result is None

    def test_get_transaction_by_reference_found(
        self, db_session: Session, sample_transaction: Transaction
    ):
        """Test getting transaction by reference number when it exists."""
        service = TransactionService(db_session)

        result = service.get_transaction_by_reference(sample_transaction.reference_number)

        assert result is not None
        assert result.reference_number == sample_transaction.reference_number

    def test_get_transaction_by_reference_not_found(self, db_session: Session):
        """Test getting transaction by reference when it doesn't exist."""
        service = TransactionService(db_session)

        result = service.get_transaction_by_reference("TXNNOTEXIST123456")

        assert result is None


class TestTransactionServiceGetAccountTransactions:
    """Tests for TransactionService.get_account_transactions method."""

    def test_get_account_transactions_empty(
        self, db_session: Session, sample_account: Account
    ):
        """Test getting transactions for account with no transactions."""
        # Create a new account without transactions
        from app.models.account import AccountType

        account = Account(
            account_holder_id=sample_account.account_holder_id,
            account_number="9999999999",
            account_type=AccountType.CHECKING,
            balance=Decimal("0.00"),
        )
        db_session.add(account)
        db_session.commit()

        service = TransactionService(db_session)

        transactions, total = service.get_account_transactions(account.id)

        assert transactions == []
        assert total == 0

    def test_get_account_transactions_with_data(
        self, db_session: Session, sample_account: Account
    ):
        """Test getting transactions when account has transactions."""
        service = TransactionService(db_session)

        # Create some transactions
        service.deposit(sample_account, Decimal("100.00"))
        service.withdraw(sample_account, Decimal("50.00"))

        transactions, total = service.get_account_transactions(sample_account.id)

        assert len(transactions) == 2
        assert total == 2

    def test_get_account_transactions_pagination(
        self, db_session: Session, sample_account: Account
    ):
        """Test pagination for account transactions."""
        service = TransactionService(db_session)

        # Create 5 transactions
        for i in range(5):
            service.deposit(sample_account, Decimal("10.00"))

        page1, total = service.get_account_transactions(sample_account.id, skip=0, limit=2)
        page2, _ = service.get_account_transactions(sample_account.id, skip=2, limit=2)
        page3, _ = service.get_account_transactions(sample_account.id, skip=4, limit=2)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(page3) == 1
        assert total == 5

    def test_get_account_transactions_filter_by_type(
        self, db_session: Session, sample_account: Account
    ):
        """Test filtering transactions by type."""
        service = TransactionService(db_session)

        # Create mixed transactions
        service.deposit(sample_account, Decimal("100.00"))
        service.deposit(sample_account, Decimal("50.00"))
        service.withdraw(sample_account, Decimal("25.00"))

        deposits, deposit_total = service.get_account_transactions(
            sample_account.id, transaction_type=TransactionType.DEPOSIT
        )
        withdrawals, withdrawal_total = service.get_account_transactions(
            sample_account.id, transaction_type=TransactionType.WITHDRAWAL
        )

        assert deposit_total == 2
        assert withdrawal_total == 1
        assert all(t.transaction_type == TransactionType.DEPOSIT for t in deposits)
        assert all(t.transaction_type == TransactionType.WITHDRAWAL for t in withdrawals)

    def test_get_account_transactions_ordered_by_date_desc(
        self, db_session: Session, sample_account: Account
    ):
        """Test that transactions are ordered by date descending."""
        service = TransactionService(db_session)

        # Create transactions
        service.deposit(sample_account, Decimal("100.00"))
        service.deposit(sample_account, Decimal("200.00"))
        service.deposit(sample_account, Decimal("300.00"))

        transactions, _ = service.get_account_transactions(sample_account.id)

        # Newest first
        for i in range(len(transactions) - 1):
            assert transactions[i].transaction_date >= transactions[i + 1].transaction_date
