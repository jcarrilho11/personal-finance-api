from pydantic import BaseModel, EmailStr, field_validator, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum
import re


class TransactionType(str, Enum):
    expense = "expense"
    income = "income"
    transfer = "transfer"


# User schemas
class UserRegister(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=50, pattern="^[a-zA-Z0-9_-]+$")
    password: str = Field(..., min_length=8)


class UserResponse(BaseModel):
    id: int
    email: str
    username: str
    
    class Config:
        from_attributes = True


# Auth schemas
class UserLogin(BaseModel):
    username: str
    password: str = Field(min_length=8)


class TokenResponse(BaseModel):
    token: str
    user: UserResponse


# Account schemas
class AccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    currency: str = Field(..., min_length=3, max_length=3, pattern="^[A-Z]{3}$", examples=["USD", "EUR", "GBP"])
    overdraft_allowed: bool = False


class AccountResponse(BaseModel):
    id: int
    user_id: int
    name: str
    currency: str
    balance_cents: int
    overdraft_allowed: bool
    created_at: datetime = Field(examples=["2025-09-02T22:59:42Z"])
    
    class Config:
        from_attributes = True
    
    @field_validator('created_at', mode='before')
    def format_datetime(cls, v):
        if isinstance(v, datetime):
            return v.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        return v


# Transaction schemas
class TransactionCreate(BaseModel):
    type: TransactionType
    account_id: int
    to_account_id: Optional[int] = None
    amount_cents: int = Field(gt=0, description="Amount in cents, must be positive")
    description: Optional[str] = Field(None, max_length=200)
    transaction_date: Optional[datetime] = Field(None, examples=["2025-09-02T22:59:42Z"])
    
    @field_validator('to_account_id')
    def validate_to_account(cls, v, values):
        if 'type' in values.data and values.data['type'] == TransactionType.transfer:
            if v is None:
                raise ValueError('to_account_id is required for transfers')
            if 'account_id' in values.data and v == values.data['account_id']:
                raise ValueError('Source and target accounts must differ')
        elif v is not None:
            raise ValueError('to_account_id should only be set for transfers')
        return v


class TransactionResponse(BaseModel):
    id: int
    type: TransactionType
    account_id: int
    to_account_id: Optional[int]
    amount_cents: int
    balance_after_cents: int
    description: Optional[str]
    transaction_date: datetime = Field(examples=["2025-09-02T22:59:42Z"])
    created_at: datetime = Field(examples=["2025-09-02T22:59:42Z"])
    
    class Config:
        from_attributes = True
    
    @field_validator('transaction_date', 'created_at', mode='before')
    def format_datetime(cls, v):
        if isinstance(v, datetime):
            return v.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        return v


# Error schemas
class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: Optional[str] = None
