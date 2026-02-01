# Security Considerations

This document outlines the security measures implemented in the Banking API, known limitations, and recommendations for production deployment.

## Table of Contents

- [Implemented Security Features](#implemented-security-features)
- [Authentication & Authorization](#authentication--authorization)
- [Data Protection](#data-protection)
- [Input Validation](#input-validation)
- [Known Limitations](#known-limitations)
- [Production Recommendations](#production-recommendations)
- [OWASP Top 10 Compliance](#owasp-top-10-compliance)
- [Security Checklist](#security-checklist)
- [Incident Response](#incident-response)

## Implemented Security Features

### Password Security

- **Hashing Algorithm**: bcrypt with automatic salt generation
- **Password Policy**: Minimum 8 characters, requires uppercase, lowercase, and digit
- **No Plain Text Storage**: Passwords are never stored or logged in plain text
- **Automatic Scheme Updates**: passlib handles deprecated hash schemes

### Token Security

- **JWT-Based Authentication**: Stateless token authentication
- **Token Expiration**: Default 30-minute expiration (configurable)
- **HS256 Algorithm**: HMAC-SHA256 for token signing
- **Bearer Token Scheme**: Standard OAuth2 bearer token format

### Sensitive Data Handling

- **Card Numbers**: Hashed with bcrypt, only last 4 digits stored in plain text
- **CVV Codes**: Hashed with bcrypt, never stored in plain text
- **Card PINs**: Hashed with bcrypt
- **Tax IDs**: Stored encrypted (consider additional encryption at rest)

## Authentication & Authorization

### Authentication Flow

1. User submits credentials via `/api/v1/auth/login`
2. Server validates credentials against bcrypt hash
3. JWT token generated with user ID in `sub` claim
4. Token returned to client with expiration time
5. Client includes token in `Authorization: Bearer <token>` header
6. Server validates token signature and expiration on each request

### Authorization Model

| Role | Capabilities |
|------|--------------|
| Regular User | Access own resources only |
| Superuser | Access any account holder's profile |

### Resource Ownership Validation

All protected endpoints validate that the authenticated user owns the requested resource:

```python
# Example: Account ownership check
if account.account_holder_id != current_account_holder.id:
    raise HTTPException(status_code=403, detail="Access denied")
```

### Protected Resources

- Account holders (own profile only)
- Accounts (own accounts only)
- Transactions (own account transactions only)
- Cards (own account cards only)
- Statements (own account statements only)

## Data Protection

### Database Security

| Data Type | Protection Method |
|-----------|-------------------|
| Passwords | bcrypt hash |
| Card numbers | bcrypt hash + last 4 only |
| CVV | bcrypt hash |
| PIN | bcrypt hash |
| Tokens | Signed JWT |

### API Response Filtering

Sensitive fields are excluded from API responses:
- Password hashes never returned
- Full card numbers never returned (only last 4 digits)
- CVV codes never returned
- PIN values never returned

### Logging Security

- Passwords excluded from all logs
- Card numbers excluded from logs
- Structured logging with context (no sensitive data)
- Request/response logging excludes auth headers

## Input Validation

### Request Validation

All inputs are validated using Pydantic schemas:

- **Email**: Validated format with `email-validator`
- **Passwords**: Length and complexity requirements enforced
- **Amounts**: Positive decimal validation
- **Dates**: ISO format validation, age verification (18+)
- **Account Numbers**: Format and existence validation

### SQL Injection Prevention

- SQLAlchemy ORM with parameterized queries
- No raw SQL string concatenation
- Input sanitization through Pydantic

### XSS Prevention

- JSON-only API (no HTML rendering)
- Content-Type enforcement
- Response Content-Type headers set

## Known Limitations

### Current Limitations

1. **No Token Revocation**
   - JWT tokens cannot be invalidated before expiration
   - Logout does not revoke tokens
   - Compromised tokens valid until expiration

2. **No Rate Limiting**
   - Brute force attacks on login not prevented
   - No request throttling implemented

3. **SQLite Default Database**
   - Single-file database not suitable for production
   - No encryption at rest by default

4. **CORS Configuration**
   - Allows all origins in debug mode
   - Production CORS needs explicit configuration

5. **No Audit Trail**
   - Security events not logged to separate audit log
   - No compliance-ready audit trail

6. **No Multi-Factor Authentication**
   - Single-factor (password) authentication only
   - No TOTP, SMS, or email verification

7. **Temporary Card Data Exposure**
   - Full card number and CVV returned on card creation
   - Production should use secure delivery channel

## Production Recommendations

### Critical (Must Have)

1. **Secret Key Management**
   ```bash
   # Generate cryptographically secure secret
   python -c "import secrets; print(secrets.token_urlsafe(64))"
   ```
   - Store in secure secrets manager (AWS Secrets Manager, HashiCorp Vault)
   - Rotate periodically

2. **Database Security**
   - Use PostgreSQL with SSL/TLS connections
   - Enable encryption at rest
   - Use connection pooling with PgBouncer
   - Implement read replicas for sensitive queries

3. **HTTPS/TLS**
   - Terminate TLS at load balancer or reverse proxy
   - Use TLS 1.2+ only
   - Configure HSTS headers
   - Use strong cipher suites

4. **Token Blacklist**
   ```python
   # Implement Redis-based token blacklist
   class TokenBlacklist:
       def add(self, token_id: str, expires: datetime):
           redis.setex(f"blacklist:{token_id}", expires, "1")

       def is_blacklisted(self, token_id: str) -> bool:
           return redis.exists(f"blacklist:{token_id}")
   ```

### High Priority

5. **Rate Limiting**
   ```python
   # Example using slowapi
   from slowapi import Limiter
   limiter = Limiter(key_func=get_remote_address)

   @router.post("/login")
   @limiter.limit("5/minute")
   def login(request: Request, ...):
       ...
   ```

6. **Security Headers**
   ```python
   # Add security headers middleware
   @app.middleware("http")
   async def add_security_headers(request, call_next):
       response = await call_next(request)
       response.headers["X-Content-Type-Options"] = "nosniff"
       response.headers["X-Frame-Options"] = "DENY"
       response.headers["X-XSS-Protection"] = "1; mode=block"
       response.headers["Strict-Transport-Security"] = "max-age=31536000"
       return response
   ```

7. **Audit Logging**
   - Log all authentication attempts (success/failure)
   - Log all sensitive operations (transfers, card operations)
   - Send logs to centralized logging system (ELK, Splunk)
   - Implement log integrity verification

8. **Input Sanitization Enhancement**
   - Add request size limits
   - Implement content-type validation
   - Add JSON depth limits

### Medium Priority

9. **Multi-Factor Authentication**
   - TOTP-based 2FA for sensitive operations
   - Email verification for new accounts
   - SMS verification option

10. **API Key Authentication**
    - For service-to-service communication
    - Key rotation mechanism
    - Scoped permissions per key

11. **IP Allowlisting**
    - Restrict admin access by IP
    - Implement per-user IP restrictions
    - Geographic access controls

12. **Session Management**
    - Implement session tracking
    - Device fingerprinting
    - Concurrent session limits

## OWASP Top 10 Compliance

| Vulnerability | Status | Implementation |
|--------------|--------|----------------|
| A01:2021 Broken Access Control | Mitigated | Ownership validation on all resources |
| A02:2021 Cryptographic Failures | Mitigated | bcrypt hashing, JWT signing |
| A03:2021 Injection | Mitigated | SQLAlchemy ORM, parameterized queries |
| A04:2021 Insecure Design | Partial | Layered architecture, need threat modeling |
| A05:2021 Security Misconfiguration | Partial | Need production hardening |
| A06:2021 Vulnerable Components | Monitor | Regular dependency updates required |
| A07:2021 Auth Failures | Partial | JWT auth, needs rate limiting |
| A08:2021 Data Integrity Failures | Partial | Input validation, needs signing |
| A09:2021 Logging Failures | Partial | Structured logging, needs audit trail |
| A10:2021 SSRF | N/A | No external URL fetching |

## Security Checklist

### Pre-Production

- [ ] Change default `SECRET_KEY` to cryptographically random value
- [ ] Configure production database (PostgreSQL recommended)
- [ ] Enable TLS/HTTPS
- [ ] Configure CORS for specific origins
- [ ] Implement rate limiting
- [ ] Set up security headers
- [ ] Configure firewall rules
- [ ] Enable database encryption at rest
- [ ] Set up log aggregation
- [ ] Configure alerting for security events

### Deployment

- [ ] Remove debug mode (`DEBUG=false`)
- [ ] Disable Swagger/ReDoc in production
- [ ] Use non-root container user
- [ ] Scan container images for vulnerabilities
- [ ] Implement network segmentation
- [ ] Configure reverse proxy (nginx)
- [ ] Set up WAF if applicable

### Ongoing

- [ ] Regular dependency updates (`pip-audit`)
- [ ] Periodic security assessments
- [ ] Penetration testing
- [ ] Secret rotation schedule
- [ ] Log review process
- [ ] Incident response drills

## Incident Response

### Security Event Types

| Event | Severity | Response |
|-------|----------|----------|
| Multiple failed logins | Medium | Temporary account lock, alert |
| Unusual transaction pattern | High | Flag for review, notify user |
| Token reuse after logout | High | Invalidate all user tokens |
| SQL injection attempt | Critical | Block IP, investigate |
| Unauthorized access attempt | High | Log, alert, investigate |

### Response Procedures

1. **Detection**: Monitor logs for security events
2. **Containment**: Isolate affected systems/accounts
3. **Investigation**: Analyze logs and impact
4. **Remediation**: Fix vulnerabilities, reset credentials
5. **Recovery**: Restore normal operations
6. **Lessons Learned**: Update procedures, document findings

### Contact

For security concerns or to report vulnerabilities, contact the security team at: [security@yourcompany.com]

## Compliance Considerations

For financial applications, consider additional compliance requirements:

- **PCI DSS**: If handling card payments
- **SOC 2**: For service organization controls
- **GDPR**: For EU data protection
- **PSD2**: For EU payment services

Consult with compliance experts for specific requirements.
