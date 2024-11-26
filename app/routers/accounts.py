from fastapi import APIRouter, Depends, HTTPException, status, Response, Query
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.schemas import AccountCreate, AccountResponse, ErrorResponse
from app.models import Account, User
from app.dependencies import get_current_user_dep

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.post("", response_model=AccountResponse, status_code=status.HTTP_201_CREATED, responses={
    401: {"description": "Unauthorized - Invalid or missing token", "model": ErrorResponse},
    422: {"description": "Validation error", "model": ErrorResponse}
}, openapi_extra={
    "security": [{"auth": []}]
})
def create_account(
    account_data: AccountCreate,
    user: User = Depends(get_current_user_dep),
    db: Session = Depends(get_db)
):
    """Create a new account."""
    account = Account(
        user_id=user.id,
        name=account_data.name,
        currency=account_data.currency,
        overdraft_allowed=account_data.overdraft_allowed,
        balance_cents=0
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    
    return account


@router.get("", response_model=List[AccountResponse], responses={
    401: {"description": "Unauthorized - Invalid or missing token", "model": ErrorResponse}
}, openapi_extra={
    "security": [{"auth": []}]
})
def list_accounts(
    response: Response,
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user_dep),
    db: Session = Depends(get_db)
):
    """List all accounts for the current user."""
    query = db.query(Account).filter(Account.user_id == user.id)
    
    # Gets total count
    total_count = query.count()
    
    # Applies pagination
    accounts = query.limit(limit).offset(offset).all()
    
    # Adds X-Total-Count header
    response.headers["X-Total-Count"] = str(total_count)
    
    return accounts


@router.get("/{account_id}", response_model=AccountResponse, responses={
    401: {"description": "Unauthorized - Invalid or missing token", "model": ErrorResponse},
    403: {"description": "Forbidden - Not your account", "model": ErrorResponse},
    404: {"description": "Account not found", "model": ErrorResponse}
}, openapi_extra={
    "security": [{"auth": []}]
})
def get_account(
    account_id: int,
    user: User = Depends(get_current_user_dep),
    db: Session = Depends(get_db)
):
    """Get a specific account."""
    account = db.query(Account).filter(
        Account.id == account_id,
        Account.user_id == user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found"
        )
    
    return account
