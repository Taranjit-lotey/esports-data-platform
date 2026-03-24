# Esports Match Intelligence Platform

A serverless data platform that ingests professional Dota 2 match data, transforms it through a medallion architecture, and loads it into a dimensional data model for analytics.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      ESPORTS DATA PLATFORM                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   OpenDota API                                                           │
│       │                                                                  │
│       ▼                                                                  │
│   ┌──────────────┐     ┌─────────────────────────────────────────┐     │
│   │  EventBridge │────▶│           STEP FUNCTIONS                 │     │
│   │  (Schedule)  │     │                                         │     │
│   └──────────────┘     │  Ingest ──▶ Transform ──▶ Data Quality  │     │
│                        │                                         │     │
│                        └─────────────────────────────────────────┘     │
│                                         │                               │
│                                         ▼                               │
│   ┌─────────────────────────────────────────────────────────────┐     │
│   │                     S3 DATA LAKE                             │     │
│   │   Landing ──▶ Bronze ──▶ Silver ──▶ Gold                    │     │
│   └─────────────────────────────────────────────────────────────┘     │
│                                         │                               │
│                                         ▼                               │
│   ┌─────────────────────┐    ┌─────────────────────┐                  │
│   │     CloudWatch      │    │    SNS Alerts       │                  │
│   │  Metrics & Logs     │    │  Quality Issues     │                  │
│   └─────────────────────┘    └─────────────────────┘                  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

## Tech Stack

| Component | Technology |
|-----------|------------|
| Compute | AWS Lambda (Python 3.11) |
| Orchestration | AWS Step Functions |
| Storage | Amazon S3 |
| Monitoring | CloudWatch, SNS |
| IaC | AWS SAM |
| Data Source | OpenDota API |

## Project Structure

```
esports-data-platform/
├── lambdas/
│   ├── ingest_matches/      # Fetch data from OpenDota API
│   ├── transform_matches/   # Validate and transform data
│   └── data_quality/        # Run quality checks
├── step_functions/          # Pipeline orchestration
├── infrastructure/          # AWS SAM template
├── sql/                     # DDL and analytics queries
├── tests/                   # Unit tests
├── scripts/                 # Utility scripts
└── docs/                    # Documentation
```

## Data Model

### Star Schema Design

**Fact Tables:**
- `fact_player_match_performance` - Player stats per match (main analytical table)
- `fact_match_summary` - Match-level aggregates

**Dimension Tables:**
- `dim_player` (SCD Type 2) - Player info with team history
- `dim_hero` - Hero attributes
- `dim_team` (SCD Type 2) - Team info with roster history
- `dim_date` - Standard date dimension
- `dim_patch` - Game version tracking

## Setup

### Prerequisites

- AWS Account with CLI configured
- Python 3.11
- AWS SAM CLI
- Git

### Quick Start

```bash
# Clone repository
git clone https://github.com/YOUR_USERNAME/esports-data-platform.git
cd esports-data-platform

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Test API connectivity
python scripts/test_api.py

# Deploy to AWS
cd infrastructure
sam build
sam deploy --guided
```

### Configuration

Create a `.env` file (don't commit this):

```
AWS_REGION=us-east-1
RAW_BUCKET=your-raw-bucket-name
PROCESSED_BUCKET=your-processed-bucket-name
```

## Usage

### Manual Pipeline Trigger

```bash
aws stepfunctions start-execution \
    --state-machine-arn YOUR_STATE_MACHINE_ARN
```

### Monitor Pipeline

```bash
# View Lambda logs
aws logs tail /aws/lambda/esports-data-platform-dev-ingest --follow

# Check S3 for data
aws s3 ls s3://your-bucket/silver/player_performance/
```

## Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_transform.py -v
```

## Cost Estimate

| Phase | Monthly Cost |
|-------|-------------|
| Development | $5-15 |
| Light Production | $20-40 |

## Key Features

- **Incremental Loading**: Only fetches new matches since last run
- **Rate Limit Handling**: Exponential backoff for API resilience
- **Data Quality Checks**: Completeness, validity, uniqueness, freshness
- **Medallion Architecture**: Raw → Bronze → Silver → Gold layers
- **SCD Type 2**: Tracks historical changes in player/team dimensions
- **Observability**: CloudWatch metrics and SNS alerting

## Author

[Your Name]

## License

MIT
