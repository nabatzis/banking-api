"""Transfer routes for money transfers between accounts."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.models.user import User
from app.schemas.transaction import TransferCreate, TransferResponse
from app.services.transaction_service import TransactionService
from app.services.account_service import AccountService
from app.services.account_holder_service import AccountHolderService

router = APIRouter(prefix="/transfers", tags=["Transfers"])
logger = get_logger()


@router.post(
    "",
    response_model=TransferResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Transfer money between accounts",
)
def transfer_money(
    data: TransferCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Transfer money between accounts.

    - **from_account_id**: Source account ID (must belong to you)
    - **to_account_id**: Destination account ID
    - **amount**: Amount to transfer (must be positive)
    - **description**: Optional description
    """
    holder_service = AccountHolderService(db)
    account_holder = holder_service.get_account_holder_by_user_id(current_user.id)

    if not account_holder:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account holder profile required",
        )

    account_service = AccountService(db)

    # Get and validate source account (must belong to user)
    from_account = account_service.get_account(data.from_account_id)
    if not from_account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source account not found",
        )

    if not account_service.validate_account_ownership(from_account, account_holder.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to source account",
        )

    # Get destination account (can be any account)
    to_account = account_service.get_account(data.to_account_id)
    if not to_account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Destination account not found",
        )

    # Execute transfer
    transaction_service = TransactionService(db)
    try:
        from_txn, to_txn = transaction_service.transfer(
            from_account,
            to_account,
            data.amount,
            data.description,
        )

        # Extract transfer ID from reference number
        transfer_id = from_txn.reference_number[3:-1]

        return TransferResponse(
            transfer_id=transfer_id,
            from_transaction=from_txn,
            to_transaction=to_txn,
            amount=data.amount,
            status="completed",
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
