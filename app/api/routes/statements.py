"""Statement routes for account statements."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.models.user import User
from app.schemas.statement import (
    StatementRequest,
    StatementResponse,
    StatementDetail,
    StatementListResponse,
)
from app.schemas.transaction import TransactionResponse
from app.services.statement_service import StatementService
from app.services.account_service import AccountService
from app.services.account_holder_service import AccountHolderService

router = APIRouter(prefix="/accounts/{account_id}/statements", tags=["Statements"])
logger = get_logger()


def get_validated_account(account_id: int, user: User, db: Session):
    """Get and validate account ownership."""
    holder_service = AccountHolderService(db)
    account_holder = holder_service.get_account_holder_by_user_id(user.id)

    if not account_holder:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account holder profile required",
        )

    account_service = AccountService(db)
    account = account_service.get_account(account_id)

    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    if not account_service.validate_account_ownership(account, account_holder.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    return account, account_holder


@router.post(
    "",
    response_model=StatementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a statement",
)
def generate_statement(
    account_id: int,
    data: StatementRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generate an account statement for a specified period.

    - **period_start**: Start date of the statement period
    - **period_end**: End date of the statement period
    """
    account, _ = get_validated_account(account_id, current_user, db)
    service = StatementService(db)

    try:
        statement = service.generate_statement(
            account=account,
            period_start=data.period_start,
            period_end=data.period_end,
        )
        return statement
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get(
    "",
    response_model=StatementListResponse,
    summary="List all statements",
)
def list_statements(
    account_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all statements for an account."""
    account, _ = get_validated_account(account_id, current_user, db)
    service = StatementService(db)

    skip = (page - 1) * page_size
    statements, total = service.get_account_statements(
        account.id,
        skip=skip,
        limit=page_size,
    )

    return StatementListResponse(statements=statements, total_count=total)


@router.get(
    "/{statement_id}",
    response_model=StatementDetail,
    summary="Get statement details",
)
def get_statement(
    account_id: int,
    statement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get detailed statement with transactions."""
    account, account_holder = get_validated_account(account_id, current_user, db)
    service = StatementService(db)

    statement = service.get_statement(statement_id)
    if not statement or statement.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statement not found",
        )

    # Get transaction data
    transaction_data = service.get_statement_transactions(statement)

    # Convert to response format
    transactions = []
    for txn in transaction_data:
        from app.models.transaction import TransactionType, TransactionStatus
        from decimal import Decimal
        from datetime import datetime

        transactions.append(
            TransactionResponse(
                id=txn["id"],
                account_id=account.id,
                transaction_type=TransactionType(txn["type"]),
                status=TransactionStatus.COMPLETED,
                amount=Decimal(txn["amount"]),
                balance_after=Decimal(txn["balance_after"]),
                currency=account.currency,
                description=txn.get("description"),
                reference_number=txn["reference"],
                transaction_date=datetime.fromisoformat(txn["date"]),
                created_at=datetime.fromisoformat(txn["date"]),
            )
        )

    return StatementDetail(
        id=statement.id,
        account_id=statement.account_id,
        statement_number=statement.statement_number,
        period_start=statement.period_start,
        period_end=statement.period_end,
        opening_balance=statement.opening_balance,
        closing_balance=statement.closing_balance,
        total_deposits=statement.total_deposits,
        total_withdrawals=statement.total_withdrawals,
        total_fees=statement.total_fees,
        total_interest=statement.total_interest,
        transaction_count=statement.transaction_count,
        generated_at=statement.generated_at,
        created_at=statement.created_at,
        transactions=transactions,
    )
