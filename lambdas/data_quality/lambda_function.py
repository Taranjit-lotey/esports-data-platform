"""
Lambda: Data Quality Checks

This Lambda function:
1. Reads processed data from silver layer
2. Runs completeness, validity, uniqueness, freshness checks
3. Calculates quality score
4. Publishes metrics to CloudWatch
5. Sends alerts if quality falls below threshold

Trigger: Step Functions (after transform completes)
"""

import json
import boto3
import os
from datetime import datetime
from typing import Dict, List, Any

s3 = boto3.client('s3')
cloudwatch = boto3.client('cloudwatch')
sns = boto3.client('sns')

# Configuration
PROCESSED_BUCKET = os.environ.get('PROCESSED_BUCKET', 'esports-data-platform-dev-processed')
SNS_TOPIC_ARN = os.environ.get('SNS_TOPIC_ARN', '')
QUALITY_THRESHOLD = 90  # Minimum acceptable quality score


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda entry point.
    
    Args:
        event: Contains 'silver_key' from transform Lambda
        context: Lambda context object
        
    Returns:
        Dict with quality score and check results
    """
    print(f"Starting data quality checks at {datetime.utcnow().isoformat()}")
    print(f"Event received: {json.dumps(event)}")
    
    # Extract silver key
    silver_key = event.get('silver_key')
    
    if not silver_key:
        return {
            'statusCode': 400,
            'error': 'No silver_key provided',
            'passed': False,
            'quality_score': 0
        }
    
    # Read silver layer data
    try:
        response = s3.get_object(Bucket=PROCESSED_BUCKET, Key=silver_key)
        records = json.loads(response['Body'].read().decode('utf-8'))
        print(f"Loaded {len(records)} records for quality checks")
    except Exception as e:
        print(f"Error reading from S3: {e}")
        return {
            'statusCode': 500,
            'error': str(e),
            'passed': False,
            'quality_score': 0
        }
    
    if not records:
        return {
            'statusCode': 200,
            'passed': True,
            'quality_score': 100,
            'message': 'No records to check'
        }
    
    # Run quality checks
    quality_results = {
        'total_records': len(records),
        'null_checks': check_nulls(records),
        'range_checks': check_ranges(records),
        'duplicate_check': check_duplicates(records),
        'freshness_check': check_freshness(records),
        'consistency_check': check_consistency(records)
    }
    
    # Calculate overall quality score
    checks = [
        quality_results['null_checks']['passed'],
        quality_results['range_checks']['passed'],
        quality_results['duplicate_check']['passed'],
        quality_results['freshness_check']['passed'],
        quality_results['consistency_check']['passed']
    ]
    checks_passed = sum(checks)
    total_checks = len(checks)
    quality_score = round((checks_passed / total_checks) * 100, 1)
    
    quality_results['quality_score'] = quality_score
    quality_results['checks_passed'] = checks_passed
    quality_results['total_checks'] = total_checks
    
    print(f"Quality score: {quality_score}% ({checks_passed}/{total_checks} passed)")
    
    # Publish metrics
    publish_metrics(quality_results)
    
    # Determine pass/fail
    passed = quality_score >= QUALITY_THRESHOLD
    
    # Alert if below threshold
    if not passed:
        send_alert(quality_results, silver_key)
    
    return {
        'statusCode': 200,
        'passed': passed,
        'quality_score': quality_score,
        'quality_results': quality_results
    }


def check_nulls(records: List[Dict]) -> Dict:
    """Check for null values in critical fields."""
    critical_fields = ['match_id', 'account_id', 'hero_id', 'kills', 'deaths', 'assists']
    null_counts = {field: 0 for field in critical_fields}
    
    for record in records:
        for field in critical_fields:
            if record.get(field) is None:
                null_counts[field] += 1
    
    total_nulls = sum(null_counts.values())
    total_checks = len(records) * len(critical_fields)
    null_rate = (total_nulls / total_checks * 100) if total_checks > 0 else 0
    
    return {
        'passed': null_rate < 1,
        'null_counts': null_counts,
        'total_nulls': total_nulls,
        'null_rate_percent': round(null_rate, 2)
    }


def check_ranges(records: List[Dict]) -> Dict:
    """Check that numeric values are within expected ranges."""
    violations = []
    
    for record in records:
        match_id = record.get('match_id', 'unknown')
        
        # Non-negative checks
        for field in ['kills', 'deaths', 'assists']:
            value = record.get(field, 0)
            if value is not None and value < 0:
                violations.append(f"Negative {field} ({value}) in match {match_id}")
        
        # GPM range (0-2000 reasonable)
        gpm = record.get('gold_per_min', 0) or 0
        if gpm < 0 or gpm > 2000:
            violations.append(f"Invalid GPM ({gpm}) in match {match_id}")
        
        # KDA non-negative
        kda = record.get('kda_ratio', 0) or 0
        if kda < 0:
            violations.append(f"Negative KDA ({kda}) in match {match_id}")
    
    violation_rate = (len(violations) / len(records) * 100) if records else 0
    
    return {
        'passed': violation_rate < 1,
        'violation_count': len(violations),
        'violation_rate_percent': round(violation_rate, 2),
        'sample_violations': violations[:5]
    }


def check_duplicates(records: List[Dict]) -> Dict:
    """Check for duplicate match_id + account_id combinations."""
    seen = set()
    duplicates = []
    
    for record in records:
        key = (record.get('match_id'), record.get('account_id'))
        if None not in key:
            if key in seen:
                duplicates.append(key)
            seen.add(key)
    
    duplicate_rate = (len(duplicates) / len(records) * 100) if records else 0
    
    return {
        'passed': len(duplicates) == 0,
        'duplicate_count': len(duplicates),
        'duplicate_rate_percent': round(duplicate_rate, 2)
    }


def check_freshness(records: List[Dict]) -> Dict:
    """Check that data is recent (within last 7 days)."""
    if not records:
        return {'passed': False, 'reason': 'No records'}
    
    date_keys = [r.get('date_key', 0) for r in records if r.get('date_key')]
    
    if not date_keys:
        return {
            'passed': False,
            'reason': 'No valid date_key found',
            'most_recent_date': None,
            'days_old': None
        }
    
    max_date_key = max(date_keys)
    today_key = int(datetime.utcnow().strftime('%Y%m%d'))
    days_old = today_key - max_date_key
    
    return {
        'passed': days_old <= 7,
        'most_recent_date': max_date_key,
        'today': today_key,
        'days_old': days_old
    }


def check_consistency(records: List[Dict]) -> Dict:
    """Check logical consistency between related fields."""
    inconsistencies = []
    
    for record in records:
        match_id = record.get('match_id', 'unknown')
        
        # Radiant/slot consistency
        is_radiant = record.get('is_radiant')
        player_slot = record.get('player_slot')
        
        if is_radiant is not None and player_slot is not None:
            if is_radiant and player_slot >= 128:
                inconsistencies.append(f"is_radiant=True but slot={player_slot}")
            elif not is_radiant and player_slot < 128:
                inconsistencies.append(f"is_radiant=False but slot={player_slot}")
    
    inconsistency_rate = (len(inconsistencies) / len(records) * 100) if records else 0
    
    return {
        'passed': inconsistency_rate < 1,
        'inconsistency_count': len(inconsistencies),
        'inconsistency_rate_percent': round(inconsistency_rate, 2),
        'sample_inconsistencies': inconsistencies[:5]
    }


def publish_metrics(results: Dict) -> None:
    """Publish data quality metrics to CloudWatch."""
    try:
        cloudwatch.put_metric_data(
            Namespace='EsportsDataPlatform',
            MetricData=[
                {
                    'MetricName': 'DataQualityScore',
                    'Value': results['quality_score'],
                    'Unit': 'Percent'
                },
                {
                    'MetricName': 'RecordsProcessed',
                    'Value': results['total_records'],
                    'Unit': 'Count'
                },
                {
                    'MetricName': 'NullValueCount',
                    'Value': results['null_checks']['total_nulls'],
                    'Unit': 'Count'
                },
                {
                    'MetricName': 'DuplicateCount',
                    'Value': results['duplicate_check']['duplicate_count'],
                    'Unit': 'Count'
                }
            ]
        )
        print("Published metrics to CloudWatch")
    except Exception as e:
        print(f"Error publishing metrics: {e}")


def send_alert(results: Dict, silver_key: str) -> None:
    """Send SNS alert for quality issues."""
    if not SNS_TOPIC_ARN:
        print("No SNS topic configured, skipping alert")
        return
    
    message = f"""
⚠️ Data Quality Alert

Quality Score: {results['quality_score']}% (threshold: {QUALITY_THRESHOLD}%)
Total Records: {results['total_records']}
File: {silver_key}

Check Results:
• Null Checks: {'✅ PASSED' if results['null_checks']['passed'] else '❌ FAILED'}
• Range Checks: {'✅ PASSED' if results['range_checks']['passed'] else '❌ FAILED'}
• Duplicate Check: {'✅ PASSED' if results['duplicate_check']['passed'] else '❌ FAILED'}
• Freshness Check: {'✅ PASSED' if results['freshness_check']['passed'] else '❌ FAILED'}
• Consistency Check: {'✅ PASSED' if results['consistency_check']['passed'] else '❌ FAILED'}

Please investigate in CloudWatch Logs.
"""
    
    try:
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=f'⚠️ Esports Data Quality Alert: {results["quality_score"]}%',
            Message=message
        )
        print("Sent SNS alert")
    except Exception as e:
        print(f"Error sending alert: {e}")


# Local testing
if __name__ == '__main__':
    test_event = {
        'silver_key': 'silver/player_performance/2024/01/15/120000_players.json'
    }
    result = lambda_handler(test_event, None)
    print(json.dumps(result, indent=2))
