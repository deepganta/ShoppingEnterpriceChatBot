FROM python:3.11-slim

# System dependencies needed by some Python packages (pyodbc for Azure SQL, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    curl \
    unixodbc-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (separate layer for cache efficiency)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the full codebase
COPY . .

# Create a non-root user and own the app directory
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

# Expose the API port
EXPOSE 8000

# Entrypoint: seed DB then start the server
ENTRYPOINT ["sh", "scripts/docker-entrypoint.sh"]
