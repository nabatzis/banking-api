"""Account routes for bank account management."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.models.user import User
from app.schemas.account import (
    AccountCreate,
    AccountUpdate,
    AccountResponse,
    AccountSummary,
)
from app.services.account_service import AccountService
from app.services.account_holder_service import AccountHolderService

router = APIRouter(prefix="/accounts", tags=["Accounts"])
logger = get_logger()


def get_user_account_holder(user: User, db: Session):
    """Helper to get account holder for a user."""
    service = AccountHolderService(db)
    account_holder = service.get_account_holder_by_user_id(user.id)
    if not account_holder:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account holder profile required. Please create one first.",
        )
    return account_holder


@router.post(
    "",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Open a new bank account",
)
def create_account(
    data: AccountCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Open a new bank account.

    - **account_type**: checking, savings, money_market, or certificate_of_deposit
    - **initial_deposit**: Starting balance (optional, default 0)
    - **is_primary**: Set as primary account (optional)
    """
    account_holder = get_user_account_holder(current_user, db)
    service = AccountService(db)

    account = service.create_account(account_holder, data)
    return account


@router.get(
    "",
    response_model=list[AccountSummary],
    summary="List all accounts",
)
def list_accounts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all accounts for the authenticated user."""
    account_holder = get_user_account_holder(current_user, db)
    service = AccountService(db)

    accounts = service.get_accounts_by_holder(account_holder.id)
    return accounts


@router.get(
    "/{account_id}",
    response_model=AccountResponse,
    summary="Get account details",
)
def get_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get detailed information about a specific account."""
    account_holder = get_user_account_holder(current_user, db)
    service = AccountService(db)

    account = service.get_account(account_id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    if not service.validate_account_ownership(account, account_holder.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    return account


@router.patch(
    "/{account_id}",
    response_model=AccountResponse,
    summary="Update account settings",
)
def update_account(
    account_id: int,
    data: AccountUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update account settings (status, limits, etc.)."""
    account_holder = get_user_account_holder(current_user, db)
    service = AccountService(db)

    account = service.get_account(account_id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    if not service.validate_account_ownership(account, account_holder.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    try:
        updated = service.update_account(account_id, data)
        return updated
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{account_id}/close",
    response_model=AccountResponse,
    summary="Close an account",
)
def close_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Close a bank account (balance must be zero)."""
    account_holder = get_user_account_holder(current_user, db)
    service = AccountService(db)

    account = service.get_account(account_id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    if not service.validate_account_ownership(account, account_holder.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    try:
        closed = service.close_account(account_id)
        return closed
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{account_id}/freeze",
    response_model=AccountResponse,
    summary="Freeze an account",
)
def freeze_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Freeze a bank account to prevent transactions."""
    account_holder = get_user_account_holder(current_user, db)
    service = AccountService(db)

    account = service.get_account(account_id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    if not service.validate_account_ownership(account, account_holder.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    try:
        frozen = service.freeze_account(account_id)
        return frozen
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{account_id}/unfreeze",
    response_model=AccountResponse,
    summary="Unfreeze an account",
)
def unfreeze_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Unfreeze a frozen bank account."""
    account_holder = get_user_account_holder(current_user, db)
    service = AccountService(db)

    account = service.get_account(account_id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    if not service.validate_account_ownership(account, account_holder.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    try:
        unfrozen = service.unfreeze_account(account_id)
        return unfrozen
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
