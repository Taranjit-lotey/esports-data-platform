# Architecture Documentation

## System Overview

The Esports Match Intelligence Platform is a serverless data pipeline that ingests, transforms, and analyzes professional Dota 2 match data from the OpenDota API.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DATA INGESTION LAYER                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐      │
│    │   OpenDota   │         │  EventBridge │         │    Lambda    │      │
│    │     API      │◀────────│   Schedule   │────────▶│   (Ingest)   │      │
│    │              │         │  (6 hours)   │         │              │      │
│    └──────────────┘         └──────────────┘         └──────┬───────┘      │
│                                                              │              │
└──────────────────────────────────────────────────────────────┼──────────────┘
                                                               │
                                                               ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           DATA LAKE (S3)                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                │
│    │   Landing    │───▶│    Bronze    │───▶│    Silver    │                │
│    │   (Raw)      │    │  (Validated) │    │ (Transformed)│                │
│    │              │    │              │    │              │                │
│    │ • Exact copy │    │ • Schema OK  │    │ • Flattened  │                │
│    │ • JSON files │    │ • Deduplicated│   │ • Derived    │                │
│    │ • Partitioned│    │ • Timestamped│    │   fields     │                │
│    └──────────────┘    └──────────────┘    └──────────────┘                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         ORCHESTRATION (Step Functions)                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│    ┌─────────┐    ┌───────────┐    ┌─────────────┐    ┌──────────┐        │
│    │ Ingest  │───▶│ Transform │───▶│Data Quality │───▶│ Success/ │        │
│    │         │    │           │    │   Check     │    │  Alert   │        │
│    └─────────┘    └───────────┘    └─────────────┘    └──────────┘        │
│         │              │                  │                 │              │
│         └──────────────┴──────────────────┴─────────────────┘              │
│                              │                                              │
│                    ┌─────────▼─────────┐                                   │
│                    │  Error Handling   │                                   │
│                    │  • Retry logic    │                                   │
│                    │  • SNS alerts     │                                   │
│                    └───────────────────┘                                   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         MONITORING & ALERTING                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐      │
│    │  CloudWatch  │         │  CloudWatch  │         │     SNS      │      │
│    │    Logs      │         │   Metrics    │         │   Alerts     │      │
│    │              │         │              │         │              │      │
│    │ • Lambda logs│         │ • Quality    │         │ • Failures   │      │
│    │ • Errors     │         │   score      │         │ • Quality    │      │
│    │ • Duration   │         │ • Records    │         │   issues     │      │
│    └──────────────┘         └──────────────┘         └──────────────┘      │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Data Flow

### 1. Ingestion (Lambda: ingest_matches)
- Triggered by EventBridge schedule (every 6 hours)
- Fetches pro match list from OpenDota API
- Implements incremental loading via state file
- Handles rate limiting with exponential backoff
- Writes raw JSON to S3 landing zone

### 2. Transformation (Lambda: transform_matches)
- Triggered by Step Functions
- Validates data structure and completeness
- Calculates derived fields (KDA ratio, win flag)
- Flattens nested JSON to player-level records
- Writes to bronze (validated) and silver (transformed) layers

### 3. Data Quality (Lambda: data_quality)
- Triggered by Step Functions
- Runs 5 quality checks:
  - Completeness (null values)
  - Validity (value ranges)
  - Uniqueness (duplicates)
  - Freshness (data age)
  - Consistency (logical rules)
- Publishes metrics to CloudWatch
- Alerts via SNS if quality < 90%

## Data Model

### Dimensional Model (Star Schema)

```
                    ┌─────────────┐
                    │  dim_date   │
                    └──────┬──────┘
                           │
┌─────────────┐    ┌──────┴──────┐    ┌─────────────┐
│  dim_hero   │────│    FACT     │────│  dim_player │
└─────────────┘    │   _PLAYER_  │    │   (SCD2)    │
                   │   _MATCH_   │    └─────────────┘
┌─────────────┐    │ PERFORMANCE │    ┌─────────────┐
│  dim_team   │────│             │────│  dim_patch  │
│   (SCD2)    │    └─────────────┘    └─────────────┘
└─────────────┘
```

### SCD Type 2 (Slowly Changing Dimensions)

Players and teams use SCD Type 2 to track historical changes:
- `effective_from`: When this version became active
- `effective_to`: When this version ended (NULL = current)
- `is_current`: Boolean flag for easy filtering

This enables historical analysis like "What was this player's performance when they were on Team X?"

## Design Decisions

### Why Serverless?
- **Cost**: Pay only when running (~$5-15 for development)
- **Scaling**: Lambda handles burst traffic automatically
- **Operations**: No servers to manage

### Why Step Functions?
- **Separation of concerns**: Lambdas don't know about each other
- **Retry logic**: Built-in exponential backoff
- **Visibility**: Visual workflow in AWS Console
- **Error handling**: Centralized catch and notify

### Why Medallion Architecture?
- **Raw preservation**: Can reprocess from source
- **Fail fast**: Catch issues at bronze layer
- **Flexibility**: Different consumers use different layers

### Why Star Schema?
- **Query performance**: Fewer joins than normalized
- **Business friendly**: Intuitive structure
- **Aggregation ready**: Pre-calculated metrics

## Cost Breakdown

| Component | Free Tier | Typical Usage | Monthly Cost |
|-----------|-----------|---------------|--------------|
| Lambda | 1M requests | ~50K | $0 |
| S3 | 5GB | ~2GB | $0.05 |
| Step Functions | 4K transitions | ~3K | $0 |
| CloudWatch | 10 metrics | ~5 | $0 |
| SNS | 1M publishes | ~100 | $0 |
| **Total** | | | **~$5** |

## Security Considerations

- **Least privilege**: Each Lambda has minimal IAM permissions
- **No hardcoded secrets**: All config via environment variables
- **Private buckets**: S3 buckets block public access
- **Encryption**: S3 server-side encryption enabled by default

## Future Enhancements

1. **Redshift/Athena**: Add data warehouse for analytics
2. **QuickSight**: Build dashboards
3. **Kinesis**: Real-time streaming for live matches
4. **ML**: Player performance predictions
