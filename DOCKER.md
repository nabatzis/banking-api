# Docker Deployment Guide

This guide covers containerizing and deploying the Banking API using Docker.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Dockerfile](#dockerfile)
- [Docker Compose](#docker-compose)
- [Production Deployment](#production-deployment)
- [Kubernetes Deployment](#kubernetes-deployment)
- [Troubleshooting](#troubleshooting)

## Prerequisites

- Docker 20.10+
- Docker Compose 2.0+ (optional, for multi-container setup)
- 512MB+ available RAM
- 1GB+ available disk space

## Quick Start

### Build and Run

```bash
# Build the image
docker build -t banking-api:latest .

# Run the container
docker run -d \
  --name banking-api \
  -p 8000:8000 \
  -e SECRET_KEY=your-secure-secret-key \
  -e DATABASE_URL=sqlite:///./data/banking.db \
  -v banking-data:/app/data \
  banking-api:latest
```

Access the API at `http://localhost:8000`

## Dockerfile

Create a `Dockerfile` in the project root:

```dockerfile
# Dockerfile
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Create non-root user for security
RUN groupadd --gid 1000 appgroup && \
    useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home appuser

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for layer caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY --chown=appuser:appgroup . .

# Create data directory for SQLite
RUN mkdir -p /app/data && chown appuser:appgroup /app/data

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Multi-Stage Build (Production)

For smaller production images:

```dockerfile
# Dockerfile.prod
# Build stage
FROM python:3.11-slim as builder

WORKDIR /app

COPY requirements.txt .
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements.txt

# Production stage
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Create non-root user
RUN groupadd --gid 1000 appgroup && \
    useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home appuser

WORKDIR /app

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy wheels from builder
COPY --from=builder /app/wheels /wheels
RUN pip install --no-cache-dir /wheels/*

# Copy application
COPY --chown=appuser:appgroup app/ ./app/
COPY --chown=appuser:appgroup alembic/ ./alembic/
COPY --chown=appuser:appgroup alembic.ini .

# Create data directory
RUN mkdir -p /app/data && chown appuser:appgroup /app/data

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

### .dockerignore

Create a `.dockerignore` file to exclude unnecessary files:

```
# .dockerignore
.git
.gitignore
.env
.env.*
*.pyc
__pycache__
*.pyo
*.pyd
.Python
*.so
.coverage
htmlcov/
.pytest_cache/
.mypy_cache/
*.egg-info/
dist/
build/
.eggs/
*.egg
.tox/
.venv/
venv/
ENV/
*.md
!README.md
Dockerfile*
docker-compose*.yml
tests/
*.db
*.sqlite
```

## Docker Compose

### Development Setup

Create `docker-compose.yml`:

```yaml
# docker-compose.yml
version: '3.8'

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: banking-api
    ports:
      - "8000:8000"
    environment:
      - DEBUG=true
      - DATABASE_URL=sqlite:///./data/banking.db
      - SECRET_KEY=dev-secret-key-change-in-production
      - LOG_LEVEL=DEBUG
    volumes:
      - ./app:/app/app:ro  # Mount source for development
      - banking-data:/app/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s

volumes:
  banking-data:
```

### Production Setup with PostgreSQL

Create `docker-compose.prod.yml`:

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.prod
    container_name: banking-api
    ports:
      - "8000:8000"
    environment:
      - DEBUG=false
      - ENVIRONMENT=production
      - DATABASE_URL=postgresql://banking:${DB_PASSWORD}@db:5432/banking
      - SECRET_KEY=${SECRET_KEY}
      - LOG_LEVEL=INFO
      - LOG_FORMAT=json
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 512M
        reservations:
          cpus: '0.25'
          memory: 256M

  db:
    image: postgres:15-alpine
    container_name: banking-db
    environment:
      - POSTGRES_USER=banking
      - POSTGRES_PASSWORD=${DB_PASSWORD}
      - POSTGRES_DB=banking
    volumes:
      - postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U banking -d banking"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 256M

  redis:
    image: redis:7-alpine
    container_name: banking-redis
    command: redis-server --appendonly yes
    volumes:
      - redis-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: '0.25'
          memory: 128M

  nginx:
    image: nginx:alpine
    container_name: banking-nginx
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/ssl:/etc/nginx/ssl:ro
    depends_on:
      - api
    restart: unless-stopped

volumes:
  postgres-data:
  redis-data:
```

### Nginx Configuration

Create `nginx/nginx.conf`:

```nginx
# nginx/nginx.conf
events {
    worker_connections 1024;
}

http {
    upstream api {
        server api:8000;
    }

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;
    limit_req_zone $binary_remote_addr zone=auth_limit:10m rate=5r/m;

    server {
        listen 80;
        server_name _;

        # Redirect HTTP to HTTPS
        return 301 https://$host$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name _;

        # SSL Configuration
        ssl_certificate /etc/nginx/ssl/cert.pem;
        ssl_certificate_key /etc/nginx/ssl/key.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256;
        ssl_prefer_server_ciphers off;

        # Security Headers
        add_header X-Frame-Options "DENY" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-XSS-Protection "1; mode=block" always;
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

        # API endpoints
        location /api/ {
            limit_req zone=api_limit burst=20 nodelay;
            proxy_pass http://api;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Auth endpoints with stricter rate limiting
        location /api/v1/auth/ {
            limit_req zone=auth_limit burst=5 nodelay;
            proxy_pass http://api;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Health checks (no rate limiting)
        location /health {
            proxy_pass http://api;
        }

        location /ready {
            proxy_pass http://api;
        }

        location /live {
            proxy_pass http://api;
        }
    }
}
```

## Production Deployment

### Environment File

Create `.env.prod`:

```bash
# .env.prod
SECRET_KEY=<generate-with: python -c "import secrets; print(secrets.token_urlsafe(64))">
DB_PASSWORD=<strong-database-password>
```

### Deploy Commands

```bash
# Build production images
docker compose -f docker-compose.prod.yml build

# Start services
docker compose -f docker-compose.prod.yml up -d

# View logs
docker compose -f docker-compose.prod.yml logs -f api

# Run database migrations
docker compose -f docker-compose.prod.yml exec api alembic upgrade head

# Scale API (if using Swarm)
docker compose -f docker-compose.prod.yml up -d --scale api=3

# Stop services
docker compose -f docker-compose.prod.yml down

# Stop and remove volumes (CAUTION: destroys data)
docker compose -f docker-compose.prod.yml down -v
```

### Container Management

```bash
# View running containers
docker ps

# View container logs
docker logs banking-api -f --tail 100

# Execute command in container
docker exec -it banking-api /bin/bash

# View container resource usage
docker stats banking-api

# Inspect container
docker inspect banking-api
```

## Kubernetes Deployment

### Deployment Manifest

Create `k8s/deployment.yaml`:

```yaml
# k8s/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: banking-api
  labels:
    app: banking-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: banking-api
  template:
    metadata:
      labels:
        app: banking-api
    spec:
      containers:
      - name: banking-api
        image: banking-api:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: banking-secrets
              key: database-url
        - name: SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: banking-secrets
              key: secret-key
        - name: DEBUG
          value: "false"
        - name: ENVIRONMENT
          value: "production"
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /live
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 30
          timeoutSeconds: 5
          failureThreshold: 3
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3
        startupProbe:
          httpGet:
            path: /health
            port: 8000
          failureThreshold: 30
          periodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
---
apiVersion: v1
kind: Service
metadata:
  name: banking-api
spec:
  selector:
    app: banking-api
  ports:
  - port: 80
    targetPort: 8000
  type: ClusterIP
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: banking-api
  annotations:
    nginx.ingress.kubernetes.io/rate-limit: "100"
    nginx.ingress.kubernetes.io/rate-limit-window: "1m"
spec:
  rules:
  - host: api.yourbank.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: banking-api
            port:
              number: 80
  tls:
  - hosts:
    - api.yourbank.com
    secretName: banking-tls
```

### Secrets

```yaml
# k8s/secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: banking-secrets
type: Opaque
stringData:
  database-url: postgresql://user:pass@host:5432/banking
  secret-key: your-secure-secret-key
```

### Deploy to Kubernetes

```bash
# Apply secrets
kubectl apply -f k8s/secrets.yaml

# Deploy application
kubectl apply -f k8s/deployment.yaml

# Check deployment status
kubectl rollout status deployment/banking-api

# View pods
kubectl get pods -l app=banking-api

# View logs
kubectl logs -l app=banking-api -f

# Scale deployment
kubectl scale deployment/banking-api --replicas=5
```

## Troubleshooting

### Common Issues

#### Container Won't Start

```bash
# Check container logs
docker logs banking-api

# Check if port is in use
lsof -i :8000

# Verify environment variables
docker exec banking-api env | grep -E "(DATABASE|SECRET)"
```

#### Database Connection Failed

```bash
# Test database connectivity
docker exec banking-api python -c "from app.core.database import engine; engine.connect()"

# Check PostgreSQL is running
docker exec banking-db pg_isready

# View PostgreSQL logs
docker logs banking-db
```

#### Health Check Failing

```bash
# Manual health check
curl http://localhost:8000/health

# Check inside container
docker exec banking-api curl -f http://localhost:8000/health
```

#### Out of Memory

```bash
# Check container stats
docker stats banking-api

# Increase memory limit in docker-compose
deploy:
  resources:
    limits:
      memory: 1G
```

### Debugging Commands

```bash
# Interactive shell
docker exec -it banking-api /bin/bash

# Python shell
docker exec -it banking-api python

# Run specific command
docker exec banking-api alembic current

# Copy files from container
docker cp banking-api:/app/logs ./logs
```

### Performance Monitoring

```bash
# Real-time stats
docker stats

# Container inspection
docker inspect banking-api --format='{{.State.Health.Status}}'

# View all container events
docker events --filter container=banking-api
```

## Security Best Practices

1. **Never run as root** - Use non-root user in Dockerfile
2. **Use secrets** - Never hardcode credentials
3. **Scan images** - Use `docker scan banking-api:latest`
4. **Keep base images updated** - Regularly rebuild with latest patches
5. **Limit resources** - Set memory and CPU limits
6. **Use read-only filesystem** where possible
7. **Network segmentation** - Use Docker networks to isolate services

## Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [FastAPI Deployment Guide](https://fastapi.tiangolo.com/deployment/)
