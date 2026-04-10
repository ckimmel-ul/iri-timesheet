#!/bin/bash

# ==============================================================================
# File: deploy.sh
# Description: Deployment script for the Time Entry Portal to GCP Cloud Run.
# Author: Roo Code / Elite Python Architect
# Version: 2.0.0
# Date: 2026-04-10
# Notes: Requires gcloud CLI configured with appropriate permissions.
# ==============================================================================

# Configuration
PROJECT_ID=$(gcloud config get-value project)
SERVICE_NAME="time-entry-portal"
REGION="us-central1"

echo "Deploying $SERVICE_NAME to $PROJECT_ID in $REGION..."

# Build the image using Cloud Build
gcloud builds submit --tag gcr.io/"$PROJECT_ID"/"$SERVICE_NAME"

# Deploy to Cloud Run
gcloud run deploy "$SERVICE_NAME" \
  --image gcr.io/"$PROJECT_ID"/"$SERVICE_NAME" \
  --platform managed \
  --region "$REGION" \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT="$PROJECT_ID"

echo "Deployment complete."
