-- ============================================
-- ESPORTS DATA PLATFORM - FACT TABLES
-- Run this script AFTER creating dimension tables
-- ============================================

-- fact_match_summary: Match-level aggregates (grain: one row per match)
CREATE TABLE IF NOT EXISTS fact_match_summary (
    match_key BIGINT PRIMARY KEY IDENTITY(1,1),
    match_id BIGINT NOT NULL UNIQUE,
    
    -- Dimension keys
    date_key INT REFERENCES dim_date(date_key),
    league_key INT REFERENCES dim_league(league_key),
    patch_key INT REFERENCES dim_patch(patch_key),
    radiant_team_key INT REFERENCES dim_team(team_key),
    dire_team_key INT REFERENCES dim_team(team_key),
    
    -- Match facts
    duration_seconds INT,
    radiant_win BOOLEAN,
    radiant_score INT,
    dire_score INT,
    first_blood_time INT,
    
    -- Aggregated metrics
    total_kills INT,
    total_tower_kills INT,
    total_roshan_kills INT,
    
    -- Metadata
    start_time TIMESTAMP,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- fact_player_match_performance: Main analytical fact table
-- Grain: one row per player per match
CREATE TABLE IF NOT EXISTS fact_player_match_performance (
    performance_key BIGINT PRIMARY KEY IDENTITY(1,1),
    match_id BIGINT NOT NULL,
    
    -- Dimension keys
    date_key INT REFERENCES dim_date(date_key),
    player_key INT REFERENCES dim_player(player_key),
    hero_key INT REFERENCES dim_hero(hero_key),
    team_key INT REFERENCES dim_team(team_key),
    league_key INT REFERENCES dim_league(league_key),
    patch_key INT REFERENCES dim_patch(patch_key),
    
    -- Player position
    player_slot INT,
    is_radiant BOOLEAN,
    
    -- Core performance metrics
    kills INT,
    deaths INT,
    assists INT,
    kda_ratio DECIMAL(5,2),
    
    -- Farming metrics
    last_hits INT,
    denies INT,
    gold_per_min DECIMAL(8,2),
    xp_per_min DECIMAL(8,2),
    net_worth INT,
    
    -- Impact metrics
    hero_damage BIGINT,
    tower_damage BIGINT,
    hero_healing BIGINT,
    
    -- Team contribution
    teamfight_participation DECIMAL(4,2),
    obs_placed INT,
    sen_placed INT,
    
    -- Outcome
    win BOOLEAN,
    
    -- Metadata
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Uniqueness constraint
    UNIQUE(match_id, player_key)
);

-- fact_match_events: Event-level detail (optional, high volume)
-- Grain: one row per event (kill, objective, item purchase)
CREATE TABLE IF NOT EXISTS fact_match_events (
    event_key BIGINT PRIMARY KEY IDENTITY(1,1),
    match_id BIGINT NOT NULL,
    date_key INT REFERENCES dim_date(date_key),
    
    -- Event details
    event_type VARCHAR(50),               -- kill, tower_destroy, roshan, item_purchase
    event_time_seconds INT,               -- game time
    
    -- Actor (who did it)
    actor_player_key INT REFERENCES dim_player(player_key),
    actor_hero_key INT REFERENCES dim_hero(hero_key),
    
    -- Target (who/what was affected)
    target_player_key INT REFERENCES dim_player(player_key),
    target_hero_key INT REFERENCES dim_hero(hero_key),
    target_type VARCHAR(50),              -- hero, tower, roshan, item
    
    -- Event-specific data
    event_data VARCHAR(MAX),              -- JSON for flexibility
    
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- INDEXES FOR QUERY PERFORMANCE
-- ============================================

-- fact_player_match_performance indexes
CREATE INDEX idx_fpm_date ON fact_player_match_performance(date_key);
CREATE INDEX idx_fpm_player ON fact_player_match_performance(player_key);
CREATE INDEX idx_fpm_hero ON fact_player_match_performance(hero_key);
CREATE INDEX idx_fpm_team ON fact_player_match_performance(team_key);
CREATE INDEX idx_fpm_match ON fact_player_match_performance(match_id);
CREATE INDEX idx_fpm_league ON fact_player_match_performance(league_key);
CREATE INDEX idx_fpm_win ON fact_player_match_performance(win);

-- fact_match_summary indexes
CREATE INDEX idx_fms_date ON fact_match_summary(date_key);
CREATE INDEX idx_fms_league ON fact_match_summary(league_key);
CREATE INDEX idx_fms_radiant ON fact_match_summary(radiant_team_key);
CREATE INDEX idx_fms_dire ON fact_match_summary(dire_team_key);

-- fact_match_events indexes
CREATE INDEX idx_fme_match ON fact_match_events(match_id);
CREATE INDEX idx_fme_type ON fact_match_events(event_type);
CREATE INDEX idx_fme_actor ON fact_match_events(actor_player_key);
