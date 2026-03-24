"""
Lambda: Transform Match Data

This Lambda function:
1. Reads raw match data from S3 landing zone
2. Validates data structure and quality
3. Flattens nested JSON to player-level records
4. Calculates derived fields (KDA ratio, win flag)
5. Writes to bronze and silver layers

Trigger: Step Functions (after ingest completes)
"""

import json
import boto3
import os
from datetime import datetime
from typing import Dict, List, Tuple, Any

s3 = boto3.client('s3')

# Configuration
RAW_BUCKET = os.environ.get('RAW_BUCKET', 'esports-data-platform-dev-raw')
PROCESSED_BUCKET = os.environ.get('PROCESSED_BUCKET', 'esports-data-platform-dev-processed')


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda entry point.
    
    Args:
        event: Contains 's3_key' from previous step (ingest Lambda)
        context: Lambda context object
        
    Returns:
        Dict with processed counts and output keys
    """
    print(f"Starting transformation at {datetime.utcnow().isoformat()}")
    print(f"Event received: {json.dumps(event)}")
    
    # Extract S3 key from event (handle multiple formats)
    s3_key = extract_s3_key(event)
    
    if not s3_key:
        return {
            'statusCode': 400,
            'error': 'No s3_key provided in event',
            'processed_count': 0
        }
    
    print(f"Processing file: s3://{RAW_BUCKET}/{s3_key}")
    
    # Read raw data from S3
    try:
        response = s3.get_object(Bucket=RAW_BUCKET, Key=s3_key)
        matches = json.loads(response['Body'].read().decode('utf-8'))
        print(f"Loaded {len(matches)} matches from S3")
    except Exception as e:
        print(f"Error reading from S3: {e}")
        return {
            'statusCode': 500,
            'error': str(e),
            'processed_count': 0
        }
    
    # Validate and transform
    validated_matches = []
    validation_errors = []
    
    for match in matches:
        is_valid, errors = validate_match(match)
        
        if is_valid:
            transformed = transform_match(match)
            validated_matches.append(transformed)
        else:
            validation_errors.append({
                'match_id': match.get('match_id', 'unknown'),
                'errors': errors
            })
    
    print(f"Validated: {len(validated_matches)}, Errors: {len(validation_errors)}")
    
    if validation_errors:
        print(f"Sample validation errors: {validation_errors[:3]}")
    
    # Write to bronze layer
    bronze_key = write_to_bronze(validated_matches, s3_key)
    
    # Flatten to player records and write to silver layer
    player_records = flatten_matches_to_player_records(validated_matches)
    silver_key = write_to_silver(player_records, s3_key)
    
    return {
        'statusCode': 200,
        'processed_count': len(validated_matches),
        'error_count': len(validation_errors),
        'player_records': len(player_records),
        'bronze_key': bronze_key,
        'silver_key': silver_key,
        'validation_errors': validation_errors[:10]
    }


def extract_s3_key(event: Dict) -> str:
    """Extract S3 key from various event formats."""
    # Direct invocation
    if 's3_key' in event:
        return event['s3_key']
    
    # From Step Functions with body
    if 'body' in event:
        body = event['body']
        if isinstance(body, str):
            body = json.loads(body)
        return body.get('s3_key')
    
    return None


def validate_match(match: Dict) -> Tuple[bool, List[str]]:
    """
    Validate match data completeness and quality.
    
    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    errors = []
    
    # Check required fields
    required_fields = ['match_id', 'duration', 'start_time', 'players']
    for field in required_fields:
        if field not in match or match[field] is None:
            errors.append(f'Missing required field: {field}')
    
    # Validate players array
    if 'players' in match and match['players']:
        player_count = len(match['players'])
        if player_count != 10:
            errors.append(f'Expected 10 players, got {player_count}')
        
        for i, player in enumerate(match['players']):
            if 'hero_id' not in player or player['hero_id'] is None:
                errors.append(f'Player {i} missing hero_id')
    
    # Validate duration
    if 'duration' in match and match['duration'] is not None:
        duration = match['duration']
        if duration < 0:
            errors.append(f'Negative duration: {duration}')
        elif duration > 10800:  # 3 hours
            errors.append(f'Duration too long: {duration}s')
    
    return len(errors) == 0, errors


def transform_match(match: Dict) -> Dict:
    """
    Apply transformations to match data.
    
    Transformations:
    - Convert Unix timestamp to ISO datetime
    - Add date_key for partitioning
    - Calculate player-level derived fields
    """
    # Convert timestamp
    if 'start_time' in match and match['start_time']:
        timestamp = match['start_time']
        dt = datetime.utcfromtimestamp(timestamp)
        match['start_datetime'] = dt.isoformat()
        match['date_key'] = int(dt.strftime('%Y%m%d'))
    
    # Transform player data
    if 'players' in match and match['players']:
        radiant_win = match.get('radiant_win', False)
        
        for player in match['players']:
            # Calculate KDA ratio
            kills = player.get('kills', 0) or 0
            deaths = player.get('deaths', 1) or 1  # Avoid division by zero
            assists = player.get('assists', 0) or 0
            player['kda_ratio'] = round((kills + assists) / deaths, 2)
            
            # Determine team side
            player_slot = player.get('player_slot', 0)
            player['is_radiant'] = player_slot < 128
            
            # Determine win
            player['win'] = player['is_radiant'] == radiant_win
    
    # Add metadata
    match['processed_at'] = datetime.utcnow().isoformat()
    
    return match


def flatten_matches_to_player_records(matches: List[Dict]) -> List[Dict]:
    """
    Flatten match data to one record per player per match.
    
    This is the grain of our fact_player_match_performance table.
    """
    records = []
    
    for match in matches:
        match_context = {
            'match_id': match.get('match_id'),
            'date_key': match.get('date_key'),
            'duration': match.get('duration'),
            'radiant_win': match.get('radiant_win'),
            'radiant_team_id': match.get('radiant_team_id'),
            'dire_team_id': match.get('dire_team_id'),
            'league_id': match.get('leagueid'),
            'patch': match.get('patch')
        }
        
        for player in match.get('players', []):
            record = {
                # Match context
                **match_context,
                
                # Player identifiers
                'account_id': player.get('account_id'),
                'hero_id': player.get('hero_id'),
                'player_slot': player.get('player_slot'),
                'is_radiant': player.get('is_radiant'),
                
                # Performance metrics
                'kills': player.get('kills', 0),
                'deaths': player.get('deaths', 0),
                'assists': player.get('assists', 0),
                'kda_ratio': player.get('kda_ratio', 0),
                
                # Farming
                'last_hits': player.get('last_hits', 0),
                'denies': player.get('denies', 0),
                'gold_per_min': player.get('gold_per_min', 0),
                'xp_per_min': player.get('xp_per_min', 0),
                'net_worth': player.get('net_worth', 0),
                
                # Impact
                'hero_damage': player.get('hero_damage', 0),
                'tower_damage': player.get('tower_damage', 0),
                'hero_healing': player.get('hero_healing', 0),
                
                # Team contribution
                'teamfight_participation': player.get('teamfight_participation', 0),
                'obs_placed': player.get('obs_placed', 0),
                'sen_placed': player.get('sen_placed', 0),
                
                # Outcome
                'win': player.get('win', False),
                
                # Metadata
                'processed_at': datetime.utcnow().isoformat()
            }
            records.append(record)
    
    return records


def write_to_bronze(matches: List[Dict], original_key: str) -> str:
    """Write validated matches to bronze layer."""
    bronze_key = original_key.replace('landing/', 'bronze/')
    
    try:
        s3.put_object(
            Bucket=RAW_BUCKET,
            Key=bronze_key,
            Body=json.dumps(matches, indent=2),
            ContentType='application/json'
        )
        print(f"Wrote {len(matches)} matches to bronze: {bronze_key}")
        return bronze_key
    except Exception as e:
        print(f"Error writing to bronze: {e}")
        raise


def write_to_silver(records: List[Dict], original_key: str) -> str:
    """Write flattened player records to silver layer."""
    timestamp = datetime.utcnow().strftime('%Y/%m/%d/%H%M%S')
    silver_key = f"silver/player_performance/{timestamp}_players.json"
    
    try:
        s3.put_object(
            Bucket=PROCESSED_BUCKET,
            Key=silver_key,
            Body=json.dumps(records, indent=2),
            ContentType='application/json'
        )
        print(f"Wrote {len(records)} records to silver: {silver_key}")
        return silver_key
    except Exception as e:
        print(f"Error writing to silver: {e}")
        raise


# Local testing
if __name__ == '__main__':
    test_event = {
        's3_key': 'landing/matches/2024/01/15/120000_batch.json'
    }
    result = lambda_handler(test_event, None)
    print(json.dumps(result, indent=2))
