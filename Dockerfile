# ==============================================================================
# File: Dockerfile
# Description: Docker configuration for the Time Entry Portal container image.
# Author: Roo Code / Elite Python Architect
# Version: 2.0.0
# Date: 2026-04-10
# Notes: Optimized for GCP Cloud Run deployment using python:3.11-slim.
# ==============================================================================

# Use the official lightweight Python image.
FROM python:3.11-slim

# Allow statements and log messages to immediately appear in the Knative logs
ENV PYTHONUNBUFFERED True

# Copy local code to the container image.
ENV APP_HOME /app
WORKDIR $APP_HOME
COPY . ./

# Install production dependencies.
RUN pip install --no-cache-dir -r requirements.txt

# Run the web service on container startup.
# Timeout is set to 0 to disable the timeouts of the workers to allow Cloud Run to handle instance scaling.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
