import pytest
from fastapi import status


def test_register_success(client, test_db):
    """Test successful user registration."""
    response = client.post(
        "/auth/register",
        json={
            "email": "newuser@example.com",
            "username": "newuser",
            "password": "password123"
        }
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert data["username"] == "newuser"
    assert "id" in data
    assert "password" not in data


def test_register_duplicate_email(client, test_db, test_user):
    """Test registration with duplicate email."""
    response = client.post(
        "/auth/register",
        json={
            "email": "test@example.com",
            "username": "differentuser",
            "password": "password123"
        }
    )
    assert response.status_code == status.HTTP_409_CONFLICT
    assert "Email already registered" in response.json()["message"]


def test_register_duplicate_username(client, test_db, test_user):
    """Test registration with duplicate username."""
    response = client.post(
        "/auth/register",
        json={
            "email": "different@example.com",
            "username": "testuser",
            "password": "password123"
        }
    )
    assert response.status_code == status.HTTP_409_CONFLICT
    assert "Username already taken" in response.json()["message"]


def test_login_success(client, test_db, test_user):
    """Test successful login."""
    response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "testpassword123"
        }
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "token" in data
    assert data["user"]["username"] == "testuser"
    assert data["user"]["email"] == "test@example.com"


def test_login_invalid_username(client, test_db):
    """Test login with invalid username."""
    response = client.post(
        "/auth/login",
        json={
            "username": "nonexistent",
            "password": "password123"
        }
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Invalid username or password" in response.json()["message"]


def test_login_invalid_password(client, test_db, test_user):
    """Test login with invalid password."""
    response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "wrongpassword"
        }
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Invalid username or password" in response.json()["message"]


def test_get_me_success(client, test_db, test_user, auth_headers):
    """Test getting current user information."""
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["username"] == "testuser"
    assert data["email"] == "test@example.com"


def test_get_me_unauthorized(client, test_db):
    """Test getting user info without authentication."""
    response = client.get("/auth/me")
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_logout_success(client, test_db, test_user, auth_headers):
    """Test successful logout."""
    response = client.post("/auth/logout", headers=auth_headers)
    assert response.status_code == status.HTTP_204_NO_CONTENT
    
    # Verify token is invalidated
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
