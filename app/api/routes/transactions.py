"""Transaction routes for deposits, withdrawals, and history."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.models.user import User
from app.models.transaction import TransactionType
from app.schemas.transaction import (
    DepositCreate,
    WithdrawalCreate,
    TransactionResponse,
    TransactionHistory,
)
from app.services.transaction_service import TransactionService
from app.services.account_service import AccountService
from app.services.account_holder_service import AccountHolderService

router = APIRouter(prefix="/accounts/{account_id}/transactions", tags=["Transactions"])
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

    return account


@router.post(
    "/deposit",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Make a deposit",
)
def make_deposit(
    account_id: int,
    data: DepositCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Make a deposit to the specified account."""
    account = get_validated_account(account_id, current_user, db)
    service = TransactionService(db)

    try:
        transaction = service.deposit(account, data.amount, data.description)
        return transaction
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/withdraw",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Make a withdrawal",
)
def make_withdrawal(
    account_id: int,
    data: WithdrawalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Make a withdrawal from the specified account."""
    account = get_validated_account(account_id, current_user, db)
    service = TransactionService(db)

    try:
        transaction = service.withdraw(account, data.amount, data.description)
        return transaction
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get(
    "",
    response_model=TransactionHistory,
    summary="Get transaction history",
)
def get_transaction_history(
    account_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    transaction_type: Optional[TransactionType] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get transaction history for an account.

    - **page**: Page number (starts at 1)
    - **page_size**: Number of transactions per page (max 100)
    - **transaction_type**: Filter by type (optional)
    """
    account = get_validated_account(account_id, current_user, db)
    service = TransactionService(db)

    skip = (page - 1) * page_size
    transactions, total = service.get_account_transactions(
        account.id,
        skip=skip,
        limit=page_size,
        transaction_type=transaction_type,
    )

    total_pages = (total + page_size - 1) // page_size

    return TransactionHistory(
        transactions=transactions,
        total_count=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Get transaction details",
)
def get_transaction(
    account_id: int,
    transaction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get details of a specific transaction."""
    account = get_validated_account(account_id, current_user, db)
    service = TransactionService(db)

    transaction = service.get_transaction(transaction_id)
    if not transaction or transaction.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found",
        )

    return transaction
