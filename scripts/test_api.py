#!/usr/bin/env python3
"""
Test script to verify OpenDota API connectivity.

Run this FIRST before deploying anything to make sure the API works.

Usage:
    python scripts/test_api.py
"""

import requests
import json
import sys

BASE_URL = 'https://api.opendota.com/api'


def test_pro_matches():
    """Test fetching pro matches list."""
    print("Testing /proMatches endpoint...")
    try:
        response = requests.get(f'{BASE_URL}/proMatches', timeout=30)
        
        if response.status_code == 200:
            matches = response.json()
            print(f"  ✅ Success! Got {len(matches)} matches")
            if matches:
                print(f"     Latest match_id: {matches[0]['match_id']}")
                return matches[0]['match_id']
        else:
            print(f"  ❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"  ❌ Exception: {e}")
    return None


def test_match_details(match_id):
    """Test fetching detailed match data."""
    print(f"\nTesting /matches/{match_id} endpoint...")
    try:
        response = requests.get(f'{BASE_URL}/matches/{match_id}', timeout=30)
        
        if response.status_code == 200:
            match = response.json()
            print(f"  ✅ Success! Got match details")
            print(f"     Duration: {match.get('duration', 0) // 60} minutes")
            print(f"     Players: {len(match.get('players', []))}")
            print(f"     Radiant win: {match.get('radiant_win')}")
            return True
        else:
            print(f"  ❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"  ❌ Exception: {e}")
    return False


def test_heroes():
    """Test fetching hero list."""
    print("\nTesting /heroes endpoint...")
    try:
        response = requests.get(f'{BASE_URL}/heroes', timeout=30)
        
        if response.status_code == 200:
            heroes = response.json()
            print(f"  ✅ Success! Got {len(heroes)} heroes")
            return True
        else:
            print(f"  ❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"  ❌ Exception: {e}")
    return False


def test_pro_players():
    """Test fetching pro players list."""
    print("\nTesting /proPlayers endpoint...")
    try:
        response = requests.get(f'{BASE_URL}/proPlayers', timeout=30)
        
        if response.status_code == 200:
            players = response.json()
            print(f"  ✅ Success! Got {len(players)} pro players")
            return True
        else:
            print(f"  ❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"  ❌ Exception: {e}")
    return False


def test_teams():
    """Test fetching teams list."""
    print("\nTesting /teams endpoint...")
    try:
        response = requests.get(f'{BASE_URL}/teams', timeout=30)
        
        if response.status_code == 200:
            teams = response.json()
            print(f"  ✅ Success! Got {len(teams)} teams")
            return True
        else:
            print(f"  ❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"  ❌ Exception: {e}")
    return False


def main():
    print("=" * 50)
    print("OpenDota API Connectivity Test")
    print("=" * 50)
    
    results = []
    
    # Test pro matches
    match_id = test_pro_matches()
    results.append(match_id is not None)
    
    # Test match details
    if match_id:
        results.append(test_match_details(match_id))
    else:
        print("\n⚠️  Skipping match details test (no match_id)")
        results.append(False)
    
    # Test heroes
    results.append(test_heroes())
    
    # Test pro players
    results.append(test_pro_players())
    
    # Test teams
    results.append(test_teams())
    
    # Summary
    print("\n" + "=" * 50)
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print(f"✅ All {total} tests passed!")
        print("You're ready to build the pipeline!")
        return 0
    else:
        print(f"⚠️  {passed}/{total} tests passed")
        print("Check your internet connection and try again.")
        return 1


if __name__ == '__main__':
    sys.exit(main())
