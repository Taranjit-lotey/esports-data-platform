"""
Unit tests for the transform Lambda function.

Run with: pytest tests/test_transform.py -v
"""

import pytest
import sys
import os

# Add lambdas to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lambdas', 'transform_matches'))

from lambda_function import (
    validate_match,
    transform_match,
    flatten_matches_to_player_records
)


class TestValidateMatch:
    """Tests for validate_match function."""
    
    def test_valid_match_passes(self):
        """A complete, valid match should pass validation."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'players': [{'hero_id': i} for i in range(10)]
        }
        is_valid, errors = validate_match(match)
        assert is_valid is True
        assert len(errors) == 0
    
    def test_missing_match_id_fails(self):
        """Match without match_id should fail validation."""
        match = {
            'duration': 2400,
            'start_time': 1704067200,
            'players': [{'hero_id': i} for i in range(10)]
        }
        is_valid, errors = validate_match(match)
        assert is_valid is False
        assert 'Missing required field: match_id' in errors
    
    def test_missing_duration_fails(self):
        """Match without duration should fail validation."""
        match = {
            'match_id': 123456,
            'start_time': 1704067200,
            'players': [{'hero_id': i} for i in range(10)]
        }
        is_valid, errors = validate_match(match)
        assert is_valid is False
        assert 'Missing required field: duration' in errors
    
    def test_wrong_player_count_fails(self):
        """Match with wrong number of players should fail."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'players': [{'hero_id': i} for i in range(5)]  # Only 5 players
        }
        is_valid, errors = validate_match(match)
        assert is_valid is False
        assert any('Expected 10 players' in e for e in errors)
    
    def test_negative_duration_fails(self):
        """Negative duration should fail validation."""
        match = {
            'match_id': 123456,
            'duration': -100,
            'start_time': 1704067200,
            'players': [{'hero_id': i} for i in range(10)]
        }
        is_valid, errors = validate_match(match)
        assert is_valid is False
        assert any('Negative duration' in e for e in errors)
    
    def test_excessive_duration_fails(self):
        """Duration over 3 hours should fail validation."""
        match = {
            'match_id': 123456,
            'duration': 15000,  # Over 4 hours
            'start_time': 1704067200,
            'players': [{'hero_id': i} for i in range(10)]
        }
        is_valid, errors = validate_match(match)
        assert is_valid is False
        assert any('Duration too long' in e for e in errors)
    
    def test_missing_hero_id_fails(self):
        """Player without hero_id should fail validation."""
        players = [{'hero_id': i} for i in range(9)]
        players.append({'account_id': 123})  # Missing hero_id
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'players': players
        }
        is_valid, errors = validate_match(match)
        assert is_valid is False
        assert any('missing hero_id' in e for e in errors)


class TestTransformMatch:
    """Tests for transform_match function."""
    
    def test_kda_calculation(self):
        """KDA ratio should be calculated correctly."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'radiant_win': True,
            'players': [{
                'hero_id': 1,
                'player_slot': 0,
                'kills': 10,
                'deaths': 2,
                'assists': 5
            }]
        }
        result = transform_match(match)
        player = result['players'][0]
        
        # KDA = (kills + assists) / deaths = (10 + 5) / 2 = 7.5
        assert player['kda_ratio'] == 7.5
    
    def test_kda_with_zero_deaths(self):
        """KDA with zero deaths should not cause division by zero."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'radiant_win': True,
            'players': [{
                'hero_id': 1,
                'player_slot': 0,
                'kills': 10,
                'deaths': 0,
                'assists': 5
            }]
        }
        result = transform_match(match)
        player = result['players'][0]
        
        # Should use 1 as minimum: (10 + 5) / 1 = 15.0
        assert player['kda_ratio'] == 15.0
    
    def test_kda_with_none_values(self):
        """KDA should handle None values gracefully."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'radiant_win': True,
            'players': [{
                'hero_id': 1,
                'player_slot': 0,
                'kills': None,
                'deaths': None,
                'assists': None
            }]
        }
        result = transform_match(match)
        player = result['players'][0]
        
        # Should handle None as 0: (0 + 0) / 1 = 0.0
        assert player['kda_ratio'] == 0.0
    
    def test_radiant_player_identification(self):
        """Players with slot 0-4 should be marked as Radiant."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'radiant_win': True,
            'players': [
                {'hero_id': 1, 'player_slot': 0, 'kills': 0, 'deaths': 1, 'assists': 0},
                {'hero_id': 2, 'player_slot': 4, 'kills': 0, 'deaths': 1, 'assists': 0},
                {'hero_id': 3, 'player_slot': 128, 'kills': 0, 'deaths': 1, 'assists': 0},
                {'hero_id': 4, 'player_slot': 132, 'kills': 0, 'deaths': 1, 'assists': 0}
            ]
        }
        result = transform_match(match)
        
        assert result['players'][0]['is_radiant'] is True   # slot 0
        assert result['players'][1]['is_radiant'] is True   # slot 4
        assert result['players'][2]['is_radiant'] is False  # slot 128
        assert result['players'][3]['is_radiant'] is False  # slot 132
    
    def test_win_flag_radiant_wins(self):
        """Win flag should be correct when Radiant wins."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'radiant_win': True,
            'players': [
                {'hero_id': 1, 'player_slot': 0, 'kills': 0, 'deaths': 1, 'assists': 0},
                {'hero_id': 2, 'player_slot': 128, 'kills': 0, 'deaths': 1, 'assists': 0}
            ]
        }
        result = transform_match(match)
        
        assert result['players'][0]['win'] is True   # Radiant player wins
        assert result['players'][1]['win'] is False  # Dire player loses
    
    def test_win_flag_dire_wins(self):
        """Win flag should be correct when Dire wins."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'radiant_win': False,
            'players': [
                {'hero_id': 1, 'player_slot': 0, 'kills': 0, 'deaths': 1, 'assists': 0},
                {'hero_id': 2, 'player_slot': 128, 'kills': 0, 'deaths': 1, 'assists': 0}
            ]
        }
        result = transform_match(match)
        
        assert result['players'][0]['win'] is False  # Radiant player loses
        assert result['players'][1]['win'] is True   # Dire player wins
    
    def test_date_key_generation(self):
        """Date key should be generated in YYYYMMDD format."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,  # 2024-01-01 00:00:00 UTC
            'radiant_win': True,
            'players': []
        }
        result = transform_match(match)
        
        assert result['date_key'] == 20240101
    
    def test_processed_at_added(self):
        """Transform should add processed_at timestamp."""
        match = {
            'match_id': 123456,
            'duration': 2400,
            'start_time': 1704067200,
            'radiant_win': True,
            'players': []
        }
        result = transform_match(match)
        
        assert 'processed_at' in result
        assert result['processed_at'] is not None


class TestFlattenMatches:
    """Tests for flatten_matches_to_player_records function."""
    
    def test_flattening_creates_correct_count(self):
        """Flattening should create one record per player."""
        matches = [{
            'match_id': 123456,
            'date_key': 20240115,
            'duration': 2400,
            'players': [
                {'hero_id': i, 'kills': i, 'deaths': 1, 'assists': 0}
                for i in range(10)
            ]
        }]
        records = flatten_matches_to_player_records(matches)
        
        assert len(records) == 10
    
    def test_flattening_multiple_matches(self):
        """Flattening multiple matches should create correct total."""
        matches = [
            {
                'match_id': 1,
                'date_key': 20240115,
                'players': [{'hero_id': i} for i in range(10)]
            },
            {
                'match_id': 2,
                'date_key': 20240115,
                'players': [{'hero_id': i} for i in range(10)]
            }
        ]
        records = flatten_matches_to_player_records(matches)
        
        assert len(records) == 20
    
    def test_flattening_preserves_match_context(self):
        """Flattened records should include match-level data."""
        matches = [{
            'match_id': 123456,
            'date_key': 20240115,
            'duration': 2400,
            'radiant_win': True,
            'leagueid': 789,
            'patch': 54,
            'players': [{'hero_id': 1, 'kills': 5, 'deaths': 2, 'assists': 3}]
        }]
        records = flatten_matches_to_player_records(matches)
        
        assert records[0]['match_id'] == 123456
        assert records[0]['date_key'] == 20240115
        assert records[0]['duration'] == 2400
        assert records[0]['league_id'] == 789
        assert records[0]['patch'] == 54
    
    def test_flattening_handles_empty_players(self):
        """Flattening should handle matches with no players."""
        matches = [{
            'match_id': 123456,
            'date_key': 20240115,
            'players': []
        }]
        records = flatten_matches_to_player_records(matches)
        
        assert len(records) == 0
    
    def test_flattening_handles_missing_fields(self):
        """Flattening should handle missing optional fields."""
        matches = [{
            'match_id': 123456,
            'date_key': 20240115,
            'players': [{'hero_id': 1}]  # Minimal player data
        }]
        records = flatten_matches_to_player_records(matches)
        
        assert len(records) == 1
        assert records[0]['kills'] == 0
        assert records[0]['deaths'] == 0
        assert records[0]['assists'] == 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
