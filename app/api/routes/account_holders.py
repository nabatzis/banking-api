"""Account holder routes for customer management."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.models.user import User
from app.schemas.account_holder import (
    AccountHolderCreate,
    AccountHolderUpdate,
    AccountHolderResponse,
)
from app.services.account_holder_service import AccountHolderService

router = APIRouter(prefix="/account-holders", tags=["Account Holders"])
logger = get_logger()


@router.post(
    "",
    response_model=AccountHolderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create account holder profile",
)
def create_account_holder(
    data: AccountHolderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create an account holder profile for the authenticated user.

    Required for opening bank accounts.
    """
    service = AccountHolderService(db)
    try:
        account_holder = service.create_account_holder(current_user, data)
        return account_holder
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get(
    "/me",
    response_model=AccountHolderResponse,
    summary="Get current user's account holder profile",
)
def get_my_account_holder(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get the account holder profile for the authenticated user."""
    service = AccountHolderService(db)
    account_holder = service.get_account_holder_by_user_id(current_user.id)

    if not account_holder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account holder profile not found. Please create one first.",
        )

    return account_holder


@router.get(
    "/{account_holder_id}",
    response_model=AccountHolderResponse,
    summary="Get account holder by ID",
)
def get_account_holder(
    account_holder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get an account holder by ID (users can only view their own profile)."""
    service = AccountHolderService(db)
    account_holder = service.get_account_holder(account_holder_id)

    if not account_holder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account holder not found",
        )

    # Users can only view their own profile unless they're superuser
    if account_holder.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    return account_holder


@router.patch(
    "/{account_holder_id}",
    response_model=AccountHolderResponse,
    summary="Update account holder profile",
)
def update_account_holder(
    account_holder_id: int,
    data: AccountHolderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update an account holder's information."""
    service = AccountHolderService(db)
    account_holder = service.get_account_holder(account_holder_id)

    if not account_holder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account holder not found",
        )

    if account_holder.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    updated = service.update_account_holder(account_holder_id, data)
    return updated


@router.delete(
    "/{account_holder_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete account holder",
)
def delete_account_holder(
    account_holder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete (deactivate) an account holder profile."""
    service = AccountHolderService(db)
    account_holder = service.get_account_holder(account_holder_id)

    if not account_holder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account holder not found",
        )

    if account_holder.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    try:
        service.delete_account_holder(account_holder_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
