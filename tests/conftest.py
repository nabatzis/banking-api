"""Shared test fixtures for unit and integration tests."""

import os
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Generator

import bcrypt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.security import get_password_hash
from app.models.user import User
from app.models.account_holder import AccountHolder
from app.models.account import Account, AccountType, AccountStatus
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.card import Card, CardType, CardStatus
from app.models.statement import Statement


def hash_password(password: str) -> str:
    """Hash a password using bcrypt directly for tests."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


# Use in-memory SQLite for tests
TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="function")
def db_engine():
    """Create a test database engine."""
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session(db_engine) -> Generator[Session, None, None]:
    """Create a test database session."""
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=db_engine
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def sample_user(db_session: Session) -> User:
    """Create a sample user for testing."""
    user = User(
        email="test@example.com",
        hashed_password=get_password_hash("TestPass123"),
        is_active=True,
        is_superuser=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def inactive_user(db_session: Session) -> User:
    """Create an inactive user for testing."""
    user = User(
        email="inactive@example.com",
        hashed_password=get_password_hash("TestPass123"),
        is_active=False,
        is_superuser=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def sample_account_holder(db_session: Session, sample_user: User) -> AccountHolder:
    """Create a sample account holder for testing."""
    account_holder = AccountHolder(
        user_id=sample_user.id,
        first_name="John",
        last_name="Doe",
        date_of_birth=date(1990, 1, 15),
        phone_number="+1234567890",
        address="123 Main Street",
        city="New York",
        state="NY",
        postal_code="10001",
        country="USA",
        tax_id="123-45-6789",
    )
    db_session.add(account_holder)
    db_session.commit()
    db_session.refresh(account_holder)
    return account_holder


@pytest.fixture
def sample_account(
    db_session: Session, sample_account_holder: AccountHolder
) -> Account:
    """Create a sample checking account for testing."""
    account = Account(
        account_holder_id=sample_account_holder.id,
        account_number="1234567890",
        account_type=AccountType.CHECKING,
        status=AccountStatus.ACTIVE,
        balance=Decimal("1000.00"),
        currency="USD",
        interest_rate=Decimal("0.0000"),
        overdraft_limit=Decimal("500.00"),
        is_primary=True,
    )
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)
    return account


@pytest.fixture
def savings_account(
    db_session: Session, sample_account_holder: AccountHolder
) -> Account:
    """Create a sample savings account for testing."""
    account = Account(
        account_holder_id=sample_account_holder.id,
        account_number="0987654321",
        account_type=AccountType.SAVINGS,
        status=AccountStatus.ACTIVE,
        balance=Decimal("5000.00"),
        currency="USD",
        interest_rate=Decimal("0.0200"),
        overdraft_limit=Decimal("0.00"),
        is_primary=False,
    )
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)
    return account


@pytest.fixture
def frozen_account(
    db_session: Session, sample_account_holder: AccountHolder
) -> Account:
    """Create a frozen account for testing."""
    account = Account(
        account_holder_id=sample_account_holder.id,
        account_number="1111111111",
        account_type=AccountType.CHECKING,
        status=AccountStatus.FROZEN,
        balance=Decimal("500.00"),
        currency="USD",
        interest_rate=Decimal("0.0000"),
        overdraft_limit=Decimal("0.00"),
        is_primary=False,
    )
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)
    return account


@pytest.fixture
def closed_account(
    db_session: Session, sample_account_holder: AccountHolder
) -> Account:
    """Create a closed account for testing."""
    account = Account(
        account_holder_id=sample_account_holder.id,
        account_number="2222222222",
        account_type=AccountType.CHECKING,
        status=AccountStatus.CLOSED,
        balance=Decimal("0.00"),
        currency="USD",
        interest_rate=Decimal("0.0000"),
        overdraft_limit=Decimal("0.00"),
        is_primary=False,
        closed_at=datetime.now(timezone.utc),
    )
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)
    return account


@pytest.fixture
def sample_transaction(db_session: Session, sample_account: Account) -> Transaction:
    """Create a sample deposit transaction for testing."""
    transaction = Transaction(
        account_id=sample_account.id,
        transaction_type=TransactionType.DEPOSIT,
        status=TransactionStatus.COMPLETED,
        amount=Decimal("100.00"),
        balance_after=Decimal("1100.00"),
        currency="USD",
        description="Test deposit",
        reference_number="TXN1234567890ABCDEF",
        transaction_date=datetime.now(timezone.utc),
    )
    db_session.add(transaction)
    db_session.commit()
    db_session.refresh(transaction)
    return transaction


@pytest.fixture
def sample_card(db_session: Session, sample_account: Account) -> Card:
    """Create a sample debit card for testing."""
    card = Card(
        account_id=sample_account.id,
        card_type=CardType.DEBIT,
        card_number_last_four="1234",
        card_number_hash=get_password_hash("4123456789012345"),
        expiry_month=12,
        expiry_year=2027,
        cvv_hash=get_password_hash("123"),
        status=CardStatus.ACTIVE,
        daily_limit=Decimal("5000.00"),
        monthly_limit=Decimal("50000.00"),
        is_contactless=True,
        is_international=False,
        pin_hash=get_password_hash("1234"),
    )
    db_session.add(card)
    db_session.commit()
    db_session.refresh(card)
    return card


@pytest.fixture
def blocked_card(db_session: Session, sample_account: Account) -> Card:
    """Create a blocked card for testing."""
    card = Card(
        account_id=sample_account.id,
        card_type=CardType.DEBIT,
        card_number_last_four="5678",
        card_number_hash=get_password_hash("4123456789015678"),
        expiry_month=12,
        expiry_year=2027,
        cvv_hash=get_password_hash("456"),
        status=CardStatus.BLOCKED,
        daily_limit=Decimal("5000.00"),
        monthly_limit=Decimal("50000.00"),
        is_contactless=True,
        is_international=False,
        pin_hash=get_password_hash("5678"),
    )
    db_session.add(card)
    db_session.commit()
    db_session.refresh(card)
    return card


@pytest.fixture
def cancelled_card(db_session: Session, sample_account: Account) -> Card:
    """Create a cancelled card for testing."""
    card = Card(
        account_id=sample_account.id,
        card_type=CardType.CREDIT,
        card_number_last_four="9012",
        card_number_hash=get_password_hash("4123456789019012"),
        expiry_month=6,
        expiry_year=2026,
        cvv_hash=get_password_hash("789"),
        status=CardStatus.CANCELLED,
        daily_limit=Decimal("10000.00"),
        monthly_limit=Decimal("100000.00"),
        is_contactless=False,
        is_international=True,
        pin_hash=get_password_hash("9012"),
    )
    db_session.add(card)
    db_session.commit()
    db_session.refresh(card)
    return card


@pytest.fixture
def sample_statement(db_session: Session, sample_account: Account) -> Statement:
    """Create a sample statement for testing."""
    statement = Statement(
        account_id=sample_account.id,
        statement_number="STM1234567890ABCDEF",
        period_start=date(2024, 1, 1),
        period_end=date(2024, 1, 31),
        opening_balance=Decimal("500.00"),
        closing_balance=Decimal("1000.00"),
        total_deposits=Decimal("600.00"),
        total_withdrawals=Decimal("100.00"),
        total_fees=Decimal("0.00"),
        total_interest=Decimal("0.00"),
        transaction_count=5,
        statement_data='[{"id": 1, "type": "deposit", "amount": "100.00"}]',
    )
    db_session.add(statement)
    db_session.commit()
    db_session.refresh(statement)
    return statement
