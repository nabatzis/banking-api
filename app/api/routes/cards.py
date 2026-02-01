"""Card routes for debit and credit card management."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.models.user import User
from app.schemas.card import (
    CardCreate,
    CardUpdate,
    CardPinChange,
    CardResponse,
    CardListResponse,
)
from app.services.card_service import CardService
from app.services.account_service import AccountService
from app.services.account_holder_service import AccountHolderService

router = APIRouter(prefix="/accounts/{account_id}/cards", tags=["Cards"])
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
    response_model=CardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue a new card",
)
def create_card(
    account_id: int,
    data: CardCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Issue a new debit or credit card for an account.

    - **card_type**: debit or credit
    - **pin**: 4-digit PIN
    - **daily_limit**: Daily spending limit
    - **monthly_limit**: Monthly spending limit
    """
    account, _ = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    try:
        card = service.create_card(
            account=account,
            card_type=data.card_type,
            pin=data.pin,
            daily_limit=data.daily_limit,
            monthly_limit=data.monthly_limit,
            is_contactless=data.is_contactless,
            is_international=data.is_international,
        )
        return card
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get(
    "",
    response_model=CardListResponse,
    summary="List all cards for an account",
)
def list_cards(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all cards for the specified account."""
    account, _ = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    cards = service.get_cards_by_account(account.id)
    return CardListResponse(cards=cards, total_count=len(cards))


@router.get(
    "/{card_id}",
    response_model=CardResponse,
    summary="Get card details",
)
def get_card(
    account_id: int,
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get details of a specific card."""
    account, account_holder = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    card = service.get_card(card_id)
    if not card or card.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found",
        )

    return card


@router.patch(
    "/{card_id}",
    response_model=CardResponse,
    summary="Update card settings",
)
def update_card(
    account_id: int,
    card_id: int,
    data: CardUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update card settings (limits, status, etc.)."""
    account, _ = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    card = service.get_card(card_id)
    if not card or card.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found",
        )

    try:
        updated = service.update_card(
            card_id=card_id,
            status=data.status,
            daily_limit=data.daily_limit,
            monthly_limit=data.monthly_limit,
            is_contactless=data.is_contactless,
            is_international=data.is_international,
        )
        return updated
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{card_id}/change-pin",
    response_model=CardResponse,
    summary="Change card PIN",
)
def change_card_pin(
    account_id: int,
    card_id: int,
    data: CardPinChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change the PIN for a card."""
    account, _ = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    card = service.get_card(card_id)
    if not card or card.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found",
        )

    try:
        updated = service.change_pin(card_id, data.current_pin, data.new_pin)
        return updated
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{card_id}/block",
    response_model=CardResponse,
    summary="Block a card",
)
def block_card(
    account_id: int,
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Block a card to prevent unauthorized use."""
    account, _ = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    card = service.get_card(card_id)
    if not card or card.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found",
        )

    try:
        blocked = service.block_card(card_id)
        return blocked
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{card_id}/unblock",
    response_model=CardResponse,
    summary="Unblock a card",
)
def unblock_card(
    account_id: int,
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Unblock a previously blocked card."""
    account, _ = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    card = service.get_card(card_id)
    if not card or card.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found",
        )

    try:
        unblocked = service.unblock_card(card_id)
        return unblocked
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{card_id}/cancel",
    response_model=CardResponse,
    summary="Cancel a card",
)
def cancel_card(
    account_id: int,
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently cancel a card."""
    account, _ = get_validated_account(account_id, current_user, db)
    service = CardService(db)

    card = service.get_card(card_id)
    if not card or card.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found",
        )

    try:
        cancelled = service.cancel_card(card_id)
        return cancelled
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
