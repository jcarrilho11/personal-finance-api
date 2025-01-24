import pytest
from fastapi import status


def test_create_account_success(client, test_db, test_user, auth_headers):
    """Test successful account creation."""
    response = client.post(
        "/accounts",
        json={
            "name": "Savings Account",
            "currency": "USD",
            "overdraft_allowed": False
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["name"] == "Savings Account"
    assert data["currency"] == "USD"
    assert data["balance_cents"] == 0
    assert data["overdraft_allowed"] == False
    assert "id" in data
    assert "created_at" in data


def test_create_account_with_overdraft(client, test_db, test_user, auth_headers):
    """Test creating account with overdraft allowed."""
    response = client.post(
        "/accounts",
        json={
            "name": "Checking Account",
            "currency": "EUR",
            "overdraft_allowed": True
        },
        headers=auth_headers
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["overdraft_allowed"] == True


def test_list_accounts_empty(client, test_db, test_user, auth_headers):
    """Test listing accounts when none exist."""
    response = client.get("/accounts", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_list_accounts_success(client, test_db, test_user, test_account, auth_headers):
    """Test listing user's accounts."""
    response = client.get("/accounts", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Test Account"
    assert data[0]["balance_cents"] == 100000


def test_get_account_success(client, test_db, test_user, test_account, auth_headers):
    """Test getting a specific account."""
    response = client.get(f"/accounts/{test_account.id}", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == test_account.id
    assert data["name"] == "Test Account"
    assert data["balance_cents"] == 100000


def test_get_account_not_found(client, test_db, test_user, auth_headers):
    """Test getting non-existent account."""
    response = client.get("/accounts/9999", headers=auth_headers)
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "Account not found" in response.json()["message"]


def test_get_account_unauthorized(client, test_db, test_account):
    """Test getting account without authentication."""
    response = client.get(f"/accounts/{test_account.id}")
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_cross_user_access_forbidden(client, test_db, test_account):
    """Test that users cannot access other users' accounts."""
    # Create another user
    response = client.post(
        "/auth/register",
        json={
            "email": "other@example.com",
            "username": "otheruser",
            "password": "password123"
        }
    )
    assert response.status_code == status.HTTP_201_CREATED
    
    # Login as the other user
    response = client.post(
        "/auth/login",
        json={
            "username": "otheruser",
            "password": "password123"
        }
    )
    token = response.json()["token"]
    other_headers = {"Authorization": f"Bearer {token}"}
    
    # Try to access first user's account
    response = client.get(f"/accounts/{test_account.id}", headers=other_headers)
    assert response.status_code == status.HTTP_404_NOT_FOUND
