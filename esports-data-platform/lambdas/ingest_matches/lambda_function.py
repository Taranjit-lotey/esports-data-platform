"""
Lambda: Ingest Pro Matches from OpenDota API

This Lambda function:
1. Fetches recent professional Dota 2 matches from OpenDota API
2. Implements incremental loading (only new matches since last run)
3. Handles rate limiting with exponential backoff
4. Stores raw JSON in S3 landing zone

Trigger: EventBridge Schedule (every 6 hours) or Step Functions
"""

import json
import boto3
import os
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

# Try to import requests - handle both local and Lambda environments
try:
    import requests
except ImportError:
    import urllib.request
    import urllib.error
    
    class requests:
        """Minimal requests-like interface using urllib for Lambda."""
        @staticmethod
        def get(url, timeout=30):
            class Response:
                def __init__(self, data, status_code):
                    self._data = data
                    self.status_code = status_code
                def json(self):
                    return json.loads(self._data)
            try:
                req = urllib.request.urlopen(url, timeout=timeout)
                return Response(req.read().decode('utf-8'), req.getcode())
            except urllib.error.HTTPError as e:
                return Response('', e.code)

# Initialize AWS clients
s3 = boto3.client('s3')

# Configuration from environment variables
BUCKET = os.environ.get('RAW_BUCKET', 'esports-data-platform-dev-raw')
BASE_URL = 'https://api.opendota.com/api'


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda entry point.
    
    Args:
        event: Lambda event (can be empty for scheduled runs)
        context: Lambda context object
        
    Returns:
        Dict with statusCode, processed count, and S3 key
    """
    print(f"Starting ingestion at {datetime.utcnow().isoformat()}")
    print(f"Using bucket: {BUCKET}")
    
    # Get last processed match_id for incremental loading
    last_match_id = get_last_processed_match_id()
    print(f"Last processed match_id: {last_match_id}")
    
    # Fetch list of recent pro matches
    pro_matches = fetch_pro_matches_with_retry()
    
    if not pro_matches:
        print("No matches returned from API")
        return create_response(200, 'No matches found', 0, None)
    
    # Filter to only new matches (incremental load)
    new_matches = [m for m in pro_matches if m.get('match_id', 0) > last_match_id]
    print(f"Found {len(new_matches)} new matches out of {len(pro_matches)} total")
    
    if not new_matches:
        return create_response(200, 'No new matches to process', 0, None)
    
    # Fetch detailed data for each new match
    # Limit to 20 per run to stay within Lambda timeout
    detailed_matches = []
    matches_to_process = new_matches[:20]
    
    for i, match in enumerate(matches_to_process):
        match_id = match.get('match_id')
        print(f"Fetching details for match {match_id} ({i+1}/{len(matches_to_process)})")
        
        details = fetch_match_details_with_retry(match_id)
        if details:
            detailed_matches.append(details)
        
        # Respect rate limits (60 requests/min)
        time.sleep(1)
    
    # Write to S3 landing zone
    s3_key = None
    if detailed_matches:
        s3_key = write_to_s3(detailed_matches)
        
        # Update state with highest match_id processed
        max_match_id = max(m.get('match_id', 0) for m in detailed_matches)
        update_last_processed_match_id(max_match_id)
        print(f"Updated last_match_id to {max_match_id}")
    
    return create_response(
        200, 
        f'Processed {len(detailed_matches)} matches', 
        len(detailed_matches), 
        s3_key
    )


def create_response(status_code: int, message: str, count: int, s3_key: Optional[str]) -> Dict:
    """Create standardized Lambda response."""
    return {
        'statusCode': status_code,
        'body': json.dumps({
            'message': message,
            'count': count,
            's3_key': s3_key,
            'timestamp': datetime.utcnow().isoformat()
        })
    }


def fetch_pro_matches_with_retry(max_retries: int = 3) -> Optional[List[Dict]]:
    """
    Fetch list of pro matches with exponential backoff retry.
    
    OpenDota rate limit: 60 requests/minute
    """
    for attempt in range(max_retries):
        try:
            print(f"Fetching pro matches (attempt {attempt + 1})")
            response = requests.get(f'{BASE_URL}/proMatches', timeout=30)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 429:
                # Rate limited - exponential backoff
                wait_time = (2 ** attempt) * 5
                print(f"Rate limited (429), waiting {wait_time}s before retry")
                time.sleep(wait_time)
            else:
                print(f"API error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Exception fetching pro matches: {e}")
            time.sleep(2 ** attempt)
    
    print("Max retries exceeded for pro matches")
    return None


def fetch_match_details_with_retry(match_id: int, max_retries: int = 3) -> Optional[Dict]:
    """
    Fetch detailed match data with exponential backoff retry.
    
    The detailed endpoint provides player stats, items, and events.
    """
    for attempt in range(max_retries):
        try:
            response = requests.get(f'{BASE_URL}/matches/{match_id}', timeout=30)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 429:
                wait_time = (2 ** attempt) * 5
                print(f"Rate limited on match {match_id}, waiting {wait_time}s")
                time.sleep(wait_time)
            elif response.status_code == 404:
                print(f"Match {match_id} not found (404)")
                return None
            else:
                print(f"Error fetching match {match_id}: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Exception fetching match {match_id}: {e}")
            time.sleep(2 ** attempt)
    
    return None


def get_last_processed_match_id() -> int:
    """
    Retrieve the last processed match_id from S3 state file.
    
    Enables incremental loading - only fetch newer matches.
    """
    try:
        response = s3.get_object(
            Bucket=BUCKET,
            Key='state/last_match_id.json'
        )
        state = json.loads(response['Body'].read().decode('utf-8'))
        return state.get('last_match_id', 0)
    except s3.exceptions.NoSuchKey:
        print("No state file found, starting from scratch")
        return 0
    except Exception as e:
        print(f"Error reading state: {e}")
        return 0


def update_last_processed_match_id(match_id: int) -> None:
    """Update the last processed match_id in S3 state file."""
    try:
        s3.put_object(
            Bucket=BUCKET,
            Key='state/last_match_id.json',
            Body=json.dumps({
                'last_match_id': match_id,
                'updated_at': datetime.utcnow().isoformat()
            }),
            ContentType='application/json'
        )
    except Exception as e:
        print(f"Error updating state: {e}")


def write_to_s3(matches: List[Dict]) -> str:
    """
    Write match data to S3 landing zone.
    
    Path structure: landing/matches/YYYY/MM/DD/HHMMSS_batch.json
    Partitioned by date for efficient querying.
    """
    timestamp = datetime.utcnow()
    key = (
        f"landing/matches/"
        f"{timestamp.strftime('%Y/%m/%d')}/"
        f"{timestamp.strftime('%H%M%S')}_batch.json"
    )
    
    try:
        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=json.dumps(matches, indent=2),
            ContentType='application/json'
        )
        print(f"Wrote {len(matches)} matches to s3://{BUCKET}/{key}")
        return key
    except Exception as e:
        print(f"Error writing to S3: {e}")
        raise


# Local testing
if __name__ == '__main__':
    # Load environment variables for local testing
    from dotenv import load_dotenv
    load_dotenv()
    
    result = lambda_handler({}, None)
    print(json.dumps(result, indent=2))
