# Personal Finance API

A REST API for personal finance management built with FastAPI.

## Features

- **Authentication** - Register, login and session management
- **Multiple Accounts** - Create accounts with different currencies
- **Transactions** - Track income, expenses and transfers
- **Security** - Password hashing, rate limiting and request tracking

## Quick Start

### Option 1: Docker (Recommended)

```bash
# Start the API and PostgreSQL database
docker-compose up --build

# API available at http://localhost:8000
# Swagger docs at http://localhost:8000/docs
```

### Option 2: Local Development

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Create environment file
cp .env.example .env

# 3. Run the application
uvicorn app.main:app --reload
```

## Key Endpoints

| Endpoint | Description |
|----------|-------------|
| `POST /auth/register` | Create new user |
| `POST /auth/login` | Get authentication token |
| `POST /accounts` | Create new account |
| `GET /accounts` | List all accounts |
| `POST /transactions` | Create transaction |
| `GET /transactions` | List transactions with filters |

## Technical Details

### Tech Stack
- Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2
- SQLite (development) / PostgreSQL (production)
- Docker & Docker Compose

### Database Migrations
```bash
# Apply migrations
alembic upgrade head

# Create new migration
alembic revision --autogenerate -m "Description"
```

### Testing
```bash
pytest tests/ -v
```

### Environment Variables

| Variable | Purpose |
|----------|----------|
| `DATABASE_URL` | Database connection string |
| `SECRET_KEY` | For secure token generation |
| `FRONTEND_ORIGIN` | Allowed CORS origin |
| `ENVIRONMENT` | development/production |

