#!/bin/bash
# ============================================
# Esports Data Platform - AWS Setup Script
# ============================================
# 
# This script helps set up the initial AWS resources.
# Run this AFTER configuring AWS CLI (aws configure)
#
# Usage: ./scripts/setup_aws.sh
#

set -e  # Exit on any error

echo "============================================"
echo "Esports Data Platform - AWS Setup"
echo "============================================"
echo ""

# Check if AWS CLI is configured
if ! aws sts get-caller-identity > /dev/null 2>&1; then
    echo "❌ AWS CLI not configured. Run 'aws configure' first."
    exit 1
fi

# Get account info
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=$(aws configure get region || echo "us-east-1")

echo "AWS Account: $ACCOUNT_ID"
echo "Region: $REGION"
echo ""

# Set unique identifier
read -p "Enter a unique identifier (e.g., your initials + numbers like 'jsmith-1234'): " UNIQUE_ID

if [ -z "$UNIQUE_ID" ]; then
    echo "❌ Unique identifier required"
    exit 1
fi

RAW_BUCKET="esports-data-platform-dev-raw-${UNIQUE_ID}"
PROCESSED_BUCKET="esports-data-platform-dev-processed-${UNIQUE_ID}"

echo ""
echo "Will create:"
echo "  - S3 Bucket: $RAW_BUCKET"
echo "  - S3 Bucket: $PROCESSED_BUCKET"
echo "  - SNS Topic: esports-data-platform-dev-alerts"
echo ""

read -p "Continue? (y/n): " CONFIRM
if [ "$CONFIRM" != "y" ]; then
    echo "Cancelled."
    exit 0
fi

# Create S3 buckets
echo ""
echo "Creating S3 buckets..."

aws s3 mb "s3://${RAW_BUCKET}" --region "$REGION" 2>/dev/null || echo "  Bucket $RAW_BUCKET may already exist"
aws s3 mb "s3://${PROCESSED_BUCKET}" --region "$REGION" 2>/dev/null || echo "  Bucket $PROCESSED_BUCKET may already exist"

echo "  ✅ S3 buckets created"

# Create SNS topic
echo ""
echo "Creating SNS topic..."
SNS_ARN=$(aws sns create-topic --name esports-data-platform-dev-alerts --query TopicArn --output text)
echo "  ✅ SNS topic created: $SNS_ARN"

# Ask for email subscription
echo ""
read -p "Enter your email for alerts (or press Enter to skip): " EMAIL

if [ -n "$EMAIL" ]; then
    aws sns subscribe \
        --topic-arn "$SNS_ARN" \
        --protocol email \
        --notification-endpoint "$EMAIL"
    echo "  ✅ Subscription created. Check your email to confirm!"
fi

# Create .env file
echo ""
echo "Creating .env file..."
cat > .env << EOF
# Esports Data Platform - Local Environment
# Created by setup_aws.sh on $(date)

AWS_REGION=$REGION
RAW_BUCKET=$RAW_BUCKET
PROCESSED_BUCKET=$PROCESSED_BUCKET
SNS_TOPIC_ARN=$SNS_ARN
ENVIRONMENT=dev
EOF

echo "  ✅ .env file created"

# Summary
echo ""
echo "============================================"
echo "Setup Complete!"
echo "============================================"
echo ""
echo "Next steps:"
echo "  1. Confirm your SNS email subscription (check inbox)"
echo "  2. Test the API: python scripts/test_api.py"
echo "  3. Run tests: pytest tests/ -v"
echo "  4. Deploy: cd infrastructure && sam build && sam deploy --guided"
echo ""
echo "Your .env file has been created with these values:"
echo "  RAW_BUCKET=$RAW_BUCKET"
echo "  PROCESSED_BUCKET=$PROCESSED_BUCKET"
echo "  SNS_TOPIC_ARN=$SNS_ARN"
echo ""
