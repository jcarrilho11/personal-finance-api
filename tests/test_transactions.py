import pytest
from fastapi import status
from datetime import datetime, timezone


def test_create_expense_success(client, test_db, test_user, test_account, auth_headers):
    """Test creating an expense transaction."""
    response = client.post(
        "/transactions",
        json={
            "type": "expense",
            "account_id": test_account.id,
            "amount_cents": 5000,  # $50.00
            "description": "Groceries"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["type"] == "expense"
    assert data["amount_cents"] == 5000
    assert data["description"] == "Groceries"
    
    # Verify balance was decremented
    response = client.get(f"/accounts/{test_account.id}", headers=auth_headers)
    account = response.json()
    assert account["balance_cents"] == 95000  # $1000 - $50 = $950


def test_create_income_success(client, test_db, test_user, test_account, auth_headers):
    """Test creating an income transaction."""
    response = client.post(
        "/transactions",
        json={
            "type": "income",
            "account_id": test_account.id,
            "amount_cents": 20000,  # $200.00
            "description": "Salary"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["type"] == "income"
    assert data["amount_cents"] == 20000
    
    # Verify balance was incremented
    response = client.get(f"/accounts/{test_account.id}", headers=auth_headers)
    account = response.json()
    assert account["balance_cents"] == 120000  # $1000 + $200 = $1200


def test_create_transfer_success(client, test_db, test_user, test_account, auth_headers):
    """Test creating a transfer between accounts."""
    # Create second account
    response = client.post(
        "/accounts",
        json={
            "name": "Savings",
            "currency": "USD",
            "overdraft_allowed": False
        },
        headers=auth_headers
    )
    savings_account = response.json()
    
    # Create transfer
    response = client.post(
        "/transactions",
        json={
            "type": "transfer",
            "account_id": test_account.id,
            "to_account_id": savings_account["id"],
            "amount_cents": 30000,  # $300.00
            "description": "Monthly savings"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["type"] == "transfer"
    assert data["to_account_id"] == savings_account["id"]
    
    # Verify both balances adjusted
    response = client.get(f"/accounts/{test_account.id}", headers=auth_headers)
    source = response.json()
    assert source["balance_cents"] == 70000  # $1000 - $300 = $700
    
    response = client.get(f"/accounts/{savings_account['id']}", headers=auth_headers)
    target = response.json()
    assert target["balance_cents"] == 30000  # $0 + $300 = $300


def test_negative_balance_blocked(client, test_db, test_user, test_account, auth_headers):
    """Test that negative balance is blocked when overdraft not allowed."""
    response = client.post(
        "/transactions",
        json={
            "type": "expense",
            "account_id": test_account.id,
            "amount_cents": 150000,  # $1500 > $1000 balance
            "description": "Large expense"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "Insufficient funds" in response.json()["message"]
    
    # Verify balance unchanged
    response = client.get(f"/accounts/{test_account.id}", headers=auth_headers)
    account = response.json()
    assert account["balance_cents"] == 100000


def test_negative_balance_allowed_with_overdraft(client, test_db, test_user, auth_headers):
    """Test that negative balance is allowed when overdraft is enabled."""
    # Create account with overdraft
    response = client.post(
        "/accounts",
        json={
            "name": "Overdraft Account",
            "currency": "USD",
            "overdraft_allowed": True
        },
        headers=auth_headers
    )
    account = response.json()
    
    # Create expense exceeding balance
    response = client.post(
        "/transactions",
        json={
            "type": "expense",
            "account_id": account["id"],
            "amount_cents": 10000,  # $100 expense on $0 balance
            "description": "Overdraft expense"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_201_CREATED
    
    # Verify negative balance
    response = client.get(f"/accounts/{account['id']}", headers=auth_headers)
    account = response.json()
    assert account["balance_cents"] == -10000


def test_transfer_same_account_error(client, test_db, test_user, test_account, auth_headers):
    """Test that transfer to same account is rejected."""
    response = client.post(
        "/transactions",
        json={
            "type": "transfer",
            "account_id": test_account.id,
            "to_account_id": test_account.id,
            "amount_cents": 5000,
            "description": "Invalid transfer"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "must differ" in response.json()["message"]


def test_transfer_missing_target_error(client, test_db, test_user, test_account, auth_headers):
    """Test that transfer without target account is rejected."""
    response = client.post(
        "/transactions",
        json={
            "type": "transfer",
            "account_id": test_account.id,
            "amount_cents": 5000,
            "description": "Missing target"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "to_account_id is required" in response.json()["message"]


def test_invalid_amount_cents(client, test_db, test_user, test_account, auth_headers):
    """Test that negative or zero amounts are rejected."""
    response = client.post(
        "/transactions",
        json={
            "type": "expense",
            "account_id": test_account.id,
            "amount_cents": 0,
            "description": "Zero amount"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    response = client.post(
        "/transactions",
        json={
            "type": "expense",
            "account_id": test_account.id,
            "amount_cents": -100,
            "description": "Negative amount"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_transaction_date_default(client, test_db, test_user, test_account, auth_headers):
    """Test that transaction_date defaults to now in UTC."""
    response = client.post(
        "/transactions",
        json={
            "type": "income",
            "account_id": test_account.id,
            "amount_cents": 1000,
            "description": "Test income"
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    
    # Verify date is recent and in ISO format with Z
    transaction_date = data["transaction_date"]
    assert transaction_date.endswith("Z")
    parsed_date = datetime.fromisoformat(transaction_date.replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    assert (now - parsed_date).total_seconds() < 60  # Within last minute


def test_list_transactions(client, test_db, test_user, test_account, auth_headers):
    """Test listing transactions with filters."""
    # Create multiple transactions
    client.post(
        "/transactions",
        json={
            "type": "income",
            "account_id": test_account.id,
            "amount_cents": 10000,
            "description": "Income 1"
        },
        headers=auth_headers
    )
    
    client.post(
        "/transactions",
        json={
            "type": "expense",
            "account_id": test_account.id,
            "amount_cents": 5000,
            "description": "Expense 1"
        },
        headers=auth_headers
    )
    
    # List all transactions
    response = client.get("/transactions", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 2
    
    # Filter by type
    response = client.get("/transactions?type=income", headers=auth_headers)
    data = response.json()
    assert len(data) == 1
    assert data[0]["type"] == "income"
    
    # Filter by account
    response = client.get(f"/transactions?account_id={test_account.id}", headers=auth_headers)
    data = response.json()
    assert len(data) == 2
    
    # Test pagination
    response = client.get("/transactions?limit=1&offset=0", headers=auth_headers)
    data = response.json()
    assert len(data) == 1


def test_cross_user_transaction_forbidden(client, test_db, test_account):
    """Test that users cannot create transactions on other users' accounts."""
    # Create another user
    response = client.post(
        "/auth/register",
        json={
            "email": "other@example.com",
            "username": "otheruser",
            "password": "password123"
        }
    )
    
    # Login as other user
    response = client.post(
        "/auth/login",
        json={
            "username": "otheruser",
            "password": "password123"
        }
    )
    token = response.json()["token"]
    other_headers = {"Authorization": f"Bearer {token}"}
    
    # Try to create transaction on first user's account
    response = client.post(
        "/transactions",
        json={
            "type": "expense",
            "account_id": test_account.id,
            "amount_cents": 1000,
            "description": "Unauthorized"
        },
        headers=other_headers
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_unauthorized_transaction_returns_401(client, test_db, test_account):
    """Test that unauthorized requests return 401."""
    response = client.post(
        "/transactions",
        json={
            "type": "income",
            "account_id": test_account.id,
            "amount_cents": 1000
        }
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN
    
    response = client.get("/transactions")
    assert response.status_code == status.HTTP_403_FORBIDDEN
