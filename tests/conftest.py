import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import tempfile
from app.main import app
from app.database import Base, get_db
from app.models import User, Account
from app.auth import hash_password
from app.rate_limit import login_rate_limiter

@pytest.fixture(autouse=True)
def clear_rate_limiter():
    """Clear rate limiter before each test."""
    login_rate_limiter.clear()
    yield
    login_rate_limiter.clear()

@pytest.fixture
def test_db():
    """Create a test database for each test."""
    # Create temporary database file
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name
    
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False, 
        autoflush=False, 
        bind=engine
    )
    
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    app.dependency_overrides[get_db] = override_get_db
    
    yield TestingSessionLocal
    
    # Cleanup
    app.dependency_overrides.clear()
    import os
    os.unlink(db_path)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def test_user(test_db):
    """Create a test user."""
    db = test_db()
    user = User(
        email="test@example.com",
        username="testuser",
        password_hash=hash_password("testpassword123")
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    db.close()
    return user


@pytest.fixture
def auth_headers(client, test_user):
    """Get authentication headers with a valid token."""
    response = client.post(
        "/auth/login",
        json={"username": "testuser", "password": "testpassword123"}
    )
    token = response.json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_account(test_db, test_user):
    """Create a test account."""
    db = test_db()
    account = Account(
        user_id=test_user.id,
        name="Test Account",
        currency="USD",
        balance_cents=100000,  # $1000.00
        overdraft_allowed=False
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    db.close()
    return account
