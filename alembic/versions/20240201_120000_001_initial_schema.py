"""Initial schema creation

Revision ID: 001
Revises:
Create Date: 2024-02-01 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Users table
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("is_superuser", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # Account Holders table
    op.create_table(
        "account_holders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(100), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("phone_number", sa.String(20), nullable=True),
        sa.Column("address", sa.String(500), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("postal_code", sa.String(20), nullable=True),
        sa.Column("country", sa.String(100), default="USA"),
        sa.Column("tax_id", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index("ix_account_holders_id", "account_holders", ["id"])

    # Accounts table
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_holder_id", sa.Integer(), nullable=False),
        sa.Column("account_number", sa.String(20), nullable=False),
        sa.Column(
            "account_type",
            sa.Enum("checking", "savings", "money_market", "certificate_of_deposit", name="accounttype"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum("active", "frozen", "closed", name="accountstatus"),
            default="active",
        ),
        sa.Column("balance", sa.Numeric(precision=15, scale=2), default=0.00),
        sa.Column("currency", sa.String(3), default="USD"),
        sa.Column("interest_rate", sa.Numeric(precision=5, scale=4), default=0.0000),
        sa.Column("overdraft_limit", sa.Numeric(precision=15, scale=2), default=0.00),
        sa.Column("is_primary", sa.Boolean(), default=False),
        sa.Column("opened_at", sa.DateTime(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["account_holder_id"], ["account_holders.id"]),
    )
    op.create_index("ix_accounts_id", "accounts", ["id"])
    op.create_index("ix_accounts_account_number", "accounts", ["account_number"], unique=True)

    # Transactions table
    op.create_table(
        "transactions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column(
            "transaction_type",
            sa.Enum(
                "deposit", "withdrawal", "transfer_in", "transfer_out",
                "payment", "fee", "interest", "refund",
                name="transactiontype"
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum("pending", "completed", "failed", "reversed", name="transactionstatus"),
            default="pending",
        ),
        sa.Column("amount", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("balance_after", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("currency", sa.String(3), default="USD"),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("reference_number", sa.String(50), nullable=False),
        sa.Column("related_transaction_id", sa.Integer(), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.Column("transaction_date", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
        sa.ForeignKeyConstraint(["related_transaction_id"], ["transactions.id"]),
    )
    op.create_index("ix_transactions_id", "transactions", ["id"])
    op.create_index("ix_transactions_reference_number", "transactions", ["reference_number"], unique=True)

    # Cards table
    op.create_table(
        "cards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column(
            "card_type",
            sa.Enum("debit", "credit", name="cardtype"),
            nullable=False,
        ),
        sa.Column("card_number_last_four", sa.String(4), nullable=False),
        sa.Column("card_number_hash", sa.String(255), nullable=False),
        sa.Column("expiry_month", sa.Integer(), nullable=False),
        sa.Column("expiry_year", sa.Integer(), nullable=False),
        sa.Column("cvv_hash", sa.String(255), nullable=False),
        sa.Column(
            "status",
            sa.Enum("active", "inactive", "blocked", "expired", "cancelled", name="cardstatus"),
            default="active",
        ),
        sa.Column("daily_limit", sa.Numeric(precision=15, scale=2), default=5000.00),
        sa.Column("monthly_limit", sa.Numeric(precision=15, scale=2), default=50000.00),
        sa.Column("is_contactless", sa.Boolean(), default=True),
        sa.Column("is_international", sa.Boolean(), default=False),
        sa.Column("pin_hash", sa.String(255), nullable=True),
        sa.Column("issued_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
    )
    op.create_index("ix_cards_id", "cards", ["id"])

    # Statements table
    op.create_table(
        "statements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("statement_number", sa.String(50), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("opening_balance", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("closing_balance", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("total_deposits", sa.Numeric(precision=15, scale=2), default=0.00),
        sa.Column("total_withdrawals", sa.Numeric(precision=15, scale=2), default=0.00),
        sa.Column("total_fees", sa.Numeric(precision=15, scale=2), default=0.00),
        sa.Column("total_interest", sa.Numeric(precision=15, scale=2), default=0.00),
        sa.Column("transaction_count", sa.Integer(), default=0),
        sa.Column("statement_data", sa.Text(), nullable=True),
        sa.Column("generated_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
    )
    op.create_index("ix_statements_id", "statements", ["id"])
    op.create_index("ix_statements_statement_number", "statements", ["statement_number"], unique=True)


def downgrade() -> None:
    op.drop_table("statements")
    op.drop_table("cards")
    op.drop_table("transactions")
    op.drop_table("accounts")
    op.drop_table("account_holders")
    op.drop_table("users")
