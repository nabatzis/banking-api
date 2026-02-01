# Banking API

A production-ready RESTful Banking API built with FastAPI, featuring comprehensive account management, transaction processing, card management, and statement generation.

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [API Documentation](#api-documentation)
- [Project Structure](#project-structure)
- [Development](#development)
- [Testing](#testing)
- [Deployment](#deployment)

## Features

- **User Authentication**: JWT-based authentication with OAuth2 password flow
- **Account Management**: Create, update, freeze, and close bank accounts
- **Multiple Account Types**: Checking, Savings, Money Market, Certificate of Deposit
- **Transaction Processing**: Deposits, withdrawals, and transfers with real-time balance updates
- **Card Management**: Issue debit/credit cards with PIN management and spending limits
- **Statement Generation**: Generate account statements for any period
- **Health Checks**: Kubernetes-ready health, readiness, and liveness probes

## Tech Stack

| Component | Technology |
|-----------|------------|
| Framework | FastAPI 0.109.2 |
| Server | Uvicorn (ASGI) |
| Database | SQLAlchemy 2.0 + SQLite (configurable) |
| Authentication | JWT (python-jose) + bcrypt |
| Validation | Pydantic 2.6 |
| Migrations | Alembic |
| Testing | pytest + httpx |
| Logging | Structured JSON logging |

## Quick Start

### Prerequisites

- Python 3.10+
- pip or pipenv

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd banking-api
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your settings (especially SECRET_KEY for production)
   ```

5. **Run database migrations**
   ```bash
   alembic upgrade head
   ```

6. **Start the server**
   ```bash
   uvicorn app.main:app --reload
   ```

The API will be available at `http://localhost:8000`

### API Documentation

When running in debug mode (`DEBUG=true`), interactive API documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Configuration

Configuration is managed via environment variables. Copy `.env.example` to `.env` and adjust as needed:

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_NAME` | Banking API | Application name |
| `APP_VERSION` | 1.0.0 | Application version |
| `DEBUG` | false | Enable debug mode (enables /docs endpoint) |
| `ENVIRONMENT` | production | Environment name |
| `DATABASE_URL` | sqlite:///./banking.db | Database connection string |
| `SECRET_KEY` | *change-me* | **REQUIRED**: JWT signing secret |
| `ALGORITHM` | HS256 | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 30 | Token expiration time |
| `LOG_LEVEL` | INFO | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `LOG_FORMAT` | json | Log format (json or standard) |
| `HOST` | 0.0.0.0 | Server bind address |
| `PORT` | 8000 | Server port |

**Important**: Always change `SECRET_KEY` in production to a cryptographically secure random string.

## API Documentation

### Authentication

All protected endpoints require a JWT token in the Authorization header:
```
Authorization: Bearer <token>
```

#### Register a New User
```http
POST /api/v1/auth/signup
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "SecurePass123"
}
```

Password requirements:
- Minimum 8 characters
- At least one uppercase letter
- At least one lowercase letter
- At least one digit

#### Login
```http
POST /api/v1/auth/login
Content-Type: application/x-www-form-urlencoded

username=user@example.com&password=SecurePass123
```

Response:
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer"
}
```

### Endpoints Overview

#### Authentication (`/api/v1/auth`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/signup` | Register new user |
| POST | `/auth/login` | Authenticate and get token |

#### Account Holders (`/api/v1/account-holders`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/account-holders` | Create account holder profile |
| GET | `/account-holders/me` | Get current user's profile |
| GET | `/account-holders/{id}` | Get account holder by ID |
| PATCH | `/account-holders/{id}` | Update account holder |
| DELETE | `/account-holders/{id}` | Deactivate account holder |

#### Accounts (`/api/v1/accounts`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/accounts` | Open new account |
| GET | `/accounts` | List user's accounts |
| GET | `/accounts/{id}` | Get account details |
| PATCH | `/accounts/{id}` | Update account settings |
| POST | `/accounts/{id}/close` | Close account |
| POST | `/accounts/{id}/freeze` | Freeze account |
| POST | `/accounts/{id}/unfreeze` | Unfreeze account |

Account types and interest rates:
- `checking`: 0%
- `savings`: 2.0%
- `money_market`: 3.5%
- `certificate_of_deposit`: 4.5%

#### Transactions (`/api/v1/accounts/{account_id}/transactions`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/transactions/deposit` | Make a deposit |
| POST | `/transactions/withdraw` | Make a withdrawal |
| GET | `/transactions` | Get transaction history |
| GET | `/transactions/{id}` | Get transaction details |

#### Transfers (`/api/v1/transfers`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/transfers` | Transfer between accounts |

#### Cards (`/api/v1/accounts/{account_id}/cards`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/cards` | Issue new card |
| GET | `/cards` | List account cards |
| GET | `/cards/{id}` | Get card details |
| PATCH | `/cards/{id}` | Update card settings |
| POST | `/cards/{id}/change-pin` | Change card PIN |
| POST | `/cards/{id}/block` | Block card |
| POST | `/cards/{id}/unblock` | Unblock card |
| POST | `/cards/{id}/cancel` | Cancel card |

#### Statements (`/api/v1/accounts/{account_id}/statements`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/statements` | Generate statement |
| GET | `/statements` | List statements |
| GET | `/statements/{id}` | Get statement with transactions |

#### Health Checks
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Full health check with DB status |
| GET | `/ready` | Kubernetes readiness probe |
| GET | `/live` | Kubernetes liveness probe |
| GET | `/` | Root status endpoint |

### Example Workflows

#### 1. Create Account and Make Deposit

```bash
# 1. Register
curl -X POST http://localhost:8000/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "john@example.com", "password": "SecurePass123"}'

# 2. Login
TOKEN=$(curl -X POST http://localhost:8000/api/v1/auth/login \
  -d "username=john@example.com&password=SecurePass123" | jq -r '.access_token')

# 3. Create account holder profile
curl -X POST http://localhost:8000/api/v1/account-holders \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "first_name": "John",
    "last_name": "Doe",
    "date_of_birth": "1990-01-15",
    "phone_number": "+1234567890",
    "address": "123 Main St",
    "city": "New York",
    "state": "NY",
    "postal_code": "10001",
    "country": "USA",
    "tax_id": "123-45-6789"
  }'

# 4. Open a checking account
ACCOUNT_ID=$(curl -X POST http://localhost:8000/api/v1/accounts \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"account_type": "checking", "is_primary": true}' | jq -r '.data.id')

# 5. Make a deposit
curl -X POST http://localhost:8000/api/v1/accounts/$ACCOUNT_ID/transactions/deposit \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"amount": 1000.00, "description": "Initial deposit"}'
```

#### 2. Transfer Between Accounts

```bash
# Transfer $100 from account 1 to account 2
curl -X POST http://localhost:8000/api/v1/transfers \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "from_account_id": 1,
    "to_account_id": 2,
    "amount": 100.00,
    "description": "Payment for services"
  }'
```

### Response Format

All API responses follow a standard format:

**Success Response:**
```json
{
  "success": true,
  "message": "Operation completed successfully",
  "data": { ... }
}
```

**Error Response:**
```json
{
  "success": false,
  "message": "Error description",
  "error_code": "ERROR_CODE",
  "details": { ... }
}
```

## Project Structure

```
banking-api/
├── app/
│   ├── api/
│   │   └── routes/           # API endpoint handlers
│   │       ├── account_holders.py
│   │       ├── accounts.py
│   │       ├── auth.py
│   │       ├── cards.py
│   │       ├── health.py
│   │       ├── statements.py
│   │       ├── transactions.py
│   │       └── transfers.py
│   ├── core/                 # Core configuration
│   │   ├── config.py         # Settings management
│   │   ├── database.py       # Database connection
│   │   ├── logging.py        # Logging setup
│   │   └── security.py       # Password hashing & JWT
│   ├── models/               # SQLAlchemy ORM models
│   │   ├── account.py
│   │   ├── account_holder.py
│   │   ├── card.py
│   │   ├── statement.py
│   │   ├── transaction.py
│   │   └── user.py
│   ├── schemas/              # Pydantic validation schemas
│   │   ├── account.py
│   │   ├── account_holder.py
│   │   ├── card.py
│   │   ├── common.py
│   │   ├── statement.py
│   │   ├── transaction.py
│   │   └── user.py
│   ├── services/             # Business logic
│   │   ├── account_holder_service.py
│   │   ├── account_service.py
│   │   ├── auth_service.py
│   │   ├── card_service.py
│   │   ├── statement_service.py
│   │   └── transaction_service.py
│   └── main.py               # Application entry point
├── alembic/                  # Database migrations
├── tests/                    # Test suite
│   ├── unit/
│   └── integration/
├── .env.example              # Environment template
├── requirements.txt          # Python dependencies
└── README.md
```

## Development

### Running in Development Mode

```bash
# Enable debug mode for hot reload and API docs
DEBUG=true uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Database Migrations

```bash
# Create a new migration
alembic revision --autogenerate -m "Description of changes"

# Apply migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# View migration history
alembic history
```

### Code Style

The project follows PEP 8 guidelines. Use tools like `black` and `flake8` for formatting and linting:

```bash
pip install black flake8
black app/
flake8 app/
```

## Testing

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage report
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/unit/test_auth.py

# Run with verbose output
pytest -v
```

### Test Structure

```
tests/
├── unit/           # Unit tests for services
├── integration/    # API endpoint tests
└── conftest.py     # Shared fixtures
```

## Deployment

### Production Checklist

1. **Security**
   - [ ] Set a strong, unique `SECRET_KEY`
   - [ ] Use HTTPS/TLS termination
   - [ ] Review CORS settings
   - [ ] Enable rate limiting

2. **Database**
   - [ ] Use PostgreSQL for production
   - [ ] Configure connection pooling
   - [ ] Set up database backups

3. **Monitoring**
   - [ ] Configure log aggregation
   - [ ] Set up health check monitoring
   - [ ] Configure alerting

4. **Performance**
   - [ ] Use multiple Uvicorn workers
   - [ ] Configure reverse proxy (nginx)
   - [ ] Enable response compression

### Running in Production

```bash
# Using Uvicorn with multiple workers
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

# Using Gunicorn with Uvicorn workers (recommended)
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Docker Deployment

See [DOCKER.md](DOCKER.md) for detailed Docker deployment instructions.

### Kubernetes Deployment

The API includes health check endpoints for Kubernetes:

```yaml
livenessProbe:
  httpGet:
    path: /live
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 30

readinessProbe:
  httpGet:
    path: /ready
    port: 8000
  initialDelaySeconds: 5
  periodSeconds: 10
```

## Related Documentation

- [Security Considerations](SECURITY.md)
- [Docker Deployment](DOCKER.md)
- [Future Roadmap](ROADMAP.md)

## License

This project is licensed under the MIT License - see the LICENSE file for details.
