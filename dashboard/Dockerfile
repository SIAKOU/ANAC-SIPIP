# Use Python 3.10 slim image
FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY dashboard/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy dashboard code
COPY dashboard/ ./dashboard/
COPY core/ ./core/
COPY video/ ./video/
COPY detection/ ./detection/
COPY parking/ ./parking/
COPY chatbot/ ./chatbot/
COPY scripts/ ./scripts/
COPY storage/ ./storage/

# Create necessary directories
RUN mkdir -p storage/database storage/logs

# Expose port
EXPOSE 8000

# Command to run the application
CMD ["python", "-m", "dashboard.backend.main"]