from passlib.context import CryptContext
from datetime import datetime, timedelta, timezone
import secrets
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models import User, Session as SessionModel
from typing import Optional

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def generate_token() -> str:
    """Generate a secure random token."""
    return secrets.token_urlsafe(32)


def create_session(db: Session, user_id: int) -> SessionModel:
    """Create a new session for a user."""
    token = generate_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    
    session = SessionModel(
        user_id=user_id,
        token=token,
        expires_at=expires_at
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_current_user(db: Session, token: str) -> Optional[User]:
    """Get the current user from a session token."""
    session = db.query(SessionModel).filter(
        and_(
            SessionModel.token == token,
            SessionModel.expires_at > datetime.now(timezone.utc)
        )
    ).first()
    
    if session:
        return session.user
    return None


def delete_session(db: Session, token: str) -> bool:
    """Delete a session by token."""
    session = db.query(SessionModel).filter(SessionModel.token == token).first()
    if session:
        db.delete(session)
        db.commit()
        return True
    return False
