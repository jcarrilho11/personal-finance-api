from fastapi import APIRouter, Depends, HTTPException, status, Query, Response, Header
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, asc
from typing import List, Optional
from datetime import datetime, timezone
import hashlib
from app.database import get_db
from app.schemas import TransactionCreate, TransactionResponse, TransactionType as TransactionTypeEnum, ErrorResponse
from app.models import Transaction, Account, User, TransactionType
from app.dependencies import get_current_user_dep

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED, responses={
    400: {"description": "Bad request - Insufficient funds or invalid transfer", "model": ErrorResponse},
    401: {"description": "Unauthorized - Invalid or missing token", "model": ErrorResponse},
    403: {"description": "Forbidden - Access denied to account", "model": ErrorResponse},
    404: {"description": "Account not found", "model": ErrorResponse},
    409: {"description": "Conflict - Transaction with this idempotency key already exists", "model": ErrorResponse},
    422: {"description": "Validation error", "model": ErrorResponse}
}, openapi_extra={
    "security": [{"auth": []}]
})
def create_transaction(
    transaction_data: TransactionCreate,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key", description="Recommended unique key to prevent duplicate transactions"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep)
):
    """Create a new transaction with proper invariants.
    
    Supports Idempotency-Key header to prevent duplicate transactions.
    
    Overdraft Rules:
    - Expenses and transfers from an account will be rejected if they would result in a negative balance,
      unless the account has overdraft_allowed=true.
    - Income transactions always succeed as they increase the balance.
    - Transfer validation checks both source (debit) and destination (credit) accounts.
    """
    
    # Handle idempotency key if provided
    idempotency_hash = None
    if idempotency_key:
        # Create a hash of the idempotency key + user id for uniqueness
        idempotency_hash = hashlib.sha256(f"{idempotency_key}:{current_user.id}".encode()).hexdigest()
        
        # Check if transaction with this idempotency key already exists
        existing = db.query(Transaction).filter(
            Transaction.user_id == current_user.id,
            Transaction.idempotency_key == idempotency_hash
        ).first()
        
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Transaction with this idempotency key already exists"
            )
    
    # Sets transaction date if not provided
    transaction_date = transaction_data.transaction_date or datetime.now(timezone.utc)
    
    # Starts a transaction with proper isolation level
    db.begin_nested()
    
    try:
        # Locks and verifies source account ownership
        source_account = db.query(Account).filter(
            Account.id == transaction_data.account_id
        ).with_for_update().first()
        
        if not source_account:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Source account not found"
            )
        
        if source_account.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this account"
            )
        
        # Handle transfer type
        target_account = None
        if transaction_data.type == TransactionTypeEnum.transfer:
            if not transaction_data.to_account_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="to_account_id is required for transfers"
                )
            
            if transaction_data.to_account_id == transaction_data.account_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Source and target accounts must differ"
                )
            
            # Lock and verify target account ownership
            target_account = db.query(Account).filter(
                Account.id == transaction_data.to_account_id
            ).with_for_update().first()
            
            if not target_account:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Target account not found"
                )
            
            if target_account.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to target account"
                )
        
        # Calculate new balances based on transaction type
        if transaction_data.type == TransactionTypeEnum.expense:
            new_source_balance = source_account.balance_cents - transaction_data.amount_cents
            
            # Check for negative balance
            if new_source_balance < 0 and not source_account.overdraft_allowed:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Insufficient funds - transaction would result in negative balance"
                )
            
            source_account.balance_cents = new_source_balance
            
        elif transaction_data.type == TransactionTypeEnum.income:
            source_account.balance_cents += transaction_data.amount_cents
            
        elif transaction_data.type == TransactionTypeEnum.transfer:
            new_source_balance = source_account.balance_cents - transaction_data.amount_cents
            
            # Check for negative balance
            if new_source_balance < 0 and not source_account.overdraft_allowed:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Insufficient funds - transfer would result in negative balance"
                )
            
            source_account.balance_cents = new_source_balance
            target_account.balance_cents += transaction_data.amount_cents
        
        # Create transaction record
        new_balance = source_account.balance_cents
        transaction = Transaction(
            user_id=current_user.id,
            type=transaction_data.type,
            account_id=transaction_data.account_id,
            to_account_id=transaction_data.to_account_id,
            amount_cents=transaction_data.amount_cents,
            balance_after_cents=new_balance,
            description=transaction_data.description,
            transaction_date=transaction_date,
            idempotency_key=idempotency_hash if idempotency_key else None
        )
        
        db.add(transaction)
        db.commit()
        db.refresh(transaction)
        
        return transaction
        
    except Exception as e:
        db.rollback()
        raise


@router.get("", response_model=List[TransactionResponse], responses={
    401: {"description": "Unauthorized - Invalid or missing token", "model": ErrorResponse},
    403: {"description": "Forbidden - Access denied to account", "model": ErrorResponse}
}, openapi_extra={
    "security": [{"auth": []}]
})
def list_transactions(
    response: Response,
    account_id: Optional[int] = None,
    type: Optional[TransactionType] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    sort: str = Query("transaction_date desc", pattern="^(transaction_date|created_at)\\s+(asc|desc)$"),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep)
):
    """List transactions with optional filters."""
    
    # Base query
    query = db.query(Transaction).filter(Transaction.user_id == current_user.id)
    
    # Apply filters
    if account_id:
        # Verify account ownership
        account = db.query(Account).filter(
            Account.id == account_id,
            Account.user_id == current_user.id
        ).first()
        
        if not account:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this account"
            )
        
        # Include transactions where account is source or target
        query = query.filter(
            or_(
                Transaction.account_id == account_id,
                Transaction.to_account_id == account_id
            )
        )
    
    if type:
        query = query.filter(Transaction.type == type)
    
    if start_date:
        query = query.filter(Transaction.transaction_date >= start_date)
    
    if end_date:
        query = query.filter(Transaction.transaction_date <= end_date)
    
    # Gets total count
    total_count = query.count()
    
    # Applies sorting
    sort_field, sort_order = sort.split()
    if sort_field == "transaction_date":
        order_by = desc(Transaction.transaction_date) if sort_order == "desc" else asc(Transaction.transaction_date)
    else:
        order_by = desc(Transaction.created_at) if sort_order == "desc" else asc(Transaction.created_at)
    
    query = query.order_by(order_by)
    
    # Applies pagination
    transactions = query.limit(limit).offset(offset).all()
    
    # Adds X-Total-Count header
    response.headers["X-Total-Count"] = str(total_count)
    
    return transactions
