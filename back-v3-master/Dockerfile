# Build Stage
FROM python:3.10-slim AS builder

WORKDIR /app

# Install required dependencies for PostgreSQL
RUN apt-get update && apt-get install -y \
    gcc libpq-dev && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies in a wheel format
COPY requirements_dev.txt .
RUN pip wheel --disable-pip-version-check --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements_dev.txt

# Final Stage
FROM python:3.10-slim

WORKDIR /app

# Install PostgreSQL dependencies and create a system user
RUN apt-get update && apt-get install -y libpq-dev && \
    apt-get clean && rm -rf /var/lib/apt/lists/* 
    #groupadd --system app && \
    #useradd --system --no-create-home --shell /bin/false --uid 1001 --gid app app

# Copy Python dependencies
COPY --from=builder /app/wheels /wheels
COPY --from=builder /app/requirements_dev.txt .
RUN pip install --disable-pip-version-check --no-cache-dir /wheels/*

# Copy project files to the container
#USER app
COPY . .

# Expose port for the app
EXPOSE 8000

# CMD is omitted, as it is defined in docker-compose
