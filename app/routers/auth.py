from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import UserRegister, UserResponse, UserLogin, TokenResponse, ErrorResponse
from app.models import User, Session as SessionModel
from app.auth import hash_password, verify_password, create_session, delete_session
from app.dependencies import get_current_user_dep, security
from app.rate_limit import login_rate_limiter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED, responses={
    400: {"description": "Bad request - Username or email already exists"},
    422: {"description": "Validation error"}
})
async def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    """Register a new user."""
    # Checks if email or username already exists
    existing_user = db.query(User).filter(
        (User.email == user_data.email) | (User.username == user_data.username)
    ).first()
    
    if existing_user:
        if existing_user.email == user_data.email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already taken"
            )
    
    # Creates new user
    user = User(
        email=user_data.email,
        username=user_data.username,
        password_hash=hash_password(user_data.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user


@router.post("/login", response_model=TokenResponse, responses={
    401: {"description": "Unauthorized - Invalid credentials"},
    429: {"description": "Too many requests - Rate limit exceeded"},
    422: {"description": "Validation error"}
})
async def login(
    request: Request,
    credentials: UserLogin,
    db: Session = Depends(get_db)
):
    """Login and create a session."""
    # Rate limiting
    client_ip = request.client.host if request.client else "unknown"
    rate_limit_key = login_rate_limiter.get_key(credentials.username, client_ip)
    
    if not login_rate_limiter.check_rate_limit(rate_limit_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later."
        )
    
    # Finds user
    user = db.query(User).filter(User.username == credentials.username).first()
    
    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    
    # Creates session
    session = create_session(db, user.id)
    
    return TokenResponse(
        token=session.token,
        user=UserResponse.model_validate(user)
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, responses={
    401: {"description": "Unauthorized - Invalid or missing token",
         "model": ErrorResponse}
}, response_class=Response, openapi_extra={
    "security": [{"auth": []}]
})
async def logout(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Logout user by deleting session."""
    delete_session(db, credentials.credentials)
    return None


@router.get("/me", response_model=UserResponse, responses={
    401: {"description": "Unauthorized - Invalid or missing token",
         "model": ErrorResponse}
}, openapi_extra={
    "security": [{"auth": []}]
})
def get_me(user: User = Depends(get_current_user_dep)):
    """Get current user information."""
    return user
