-- ============================================
-- ESPORTS DATA PLATFORM - DIMENSION TABLES
-- Run this script to create dimension tables
-- ============================================

-- dim_date: Standard date dimension
CREATE TABLE IF NOT EXISTS dim_date (
    date_key INT PRIMARY KEY,              -- YYYYMMDD format
    full_date DATE NOT NULL,
    day_of_week INT,
    day_name VARCHAR(10),
    day_of_month INT,
    day_of_year INT,
    week_of_year INT,
    month_num INT,
    month_name VARCHAR(10),
    quarter INT,
    year INT,
    is_weekend BOOLEAN
);

-- dim_hero: Dota 2 heroes (Type 1 SCD - heroes rarely change)
CREATE TABLE IF NOT EXISTS dim_hero (
    hero_key INT PRIMARY KEY IDENTITY(1,1),
    hero_id INT NOT NULL UNIQUE,           -- OpenDota hero_id
    hero_name VARCHAR(100),
    primary_attribute VARCHAR(20),         -- str, agi, int, uni
    attack_type VARCHAR(20),               -- melee, ranged
    roles VARCHAR(500),                    -- Carry, Support, etc
    complexity INT,                        -- 1-3
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- dim_player: Professional players (SCD Type 2 - players change teams!)
CREATE TABLE IF NOT EXISTS dim_player (
    player_key INT PRIMARY KEY IDENTITY(1,1),
    account_id BIGINT NOT NULL,            -- Steam account ID
    player_name VARCHAR(200),
    real_name VARCHAR(200),
    current_team_id INT,
    current_team_name VARCHAR(200),
    country_code VARCHAR(10),
    -- SCD Type 2 fields
    effective_from DATE NOT NULL,
    effective_to DATE,                     -- NULL = current record
    is_current BOOLEAN DEFAULT TRUE,
    -- Metadata
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- dim_team: Professional teams (SCD Type 2 - rosters change)
CREATE TABLE IF NOT EXISTS dim_team (
    team_key INT PRIMARY KEY IDENTITY(1,1),
    team_id INT NOT NULL,                  -- OpenDota team_id
    team_name VARCHAR(200),
    team_tag VARCHAR(50),
    team_logo_url VARCHAR(500),
    region VARCHAR(50),
    -- SCD Type 2 fields
    effective_from DATE NOT NULL,
    effective_to DATE,
    is_current BOOLEAN DEFAULT TRUE,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- dim_league: Tournament information
CREATE TABLE IF NOT EXISTS dim_league (
    league_key INT PRIMARY KEY IDENTITY(1,1),
    league_id INT NOT NULL UNIQUE,
    league_name VARCHAR(300),
    tier VARCHAR(50),                      -- premium, professional, amateur
    prize_pool DECIMAL(15,2),
    start_date DATE,
    end_date DATE,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- dim_patch: Game version tracking
CREATE TABLE IF NOT EXISTS dim_patch (
    patch_key INT PRIMARY KEY IDENTITY(1,1),
    patch_id INT NOT NULL UNIQUE,
    patch_name VARCHAR(50),
    release_date DATE,
    major_changes TEXT,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- INDEXES
-- ============================================
CREATE INDEX idx_dim_player_account ON dim_player(account_id);
CREATE INDEX idx_dim_player_current ON dim_player(is_current);
CREATE INDEX idx_dim_team_id ON dim_team(team_id);
CREATE INDEX idx_dim_team_current ON dim_team(is_current);
CREATE INDEX idx_dim_hero_id ON dim_hero(hero_id);

-- ============================================
-- POPULATE dim_date (Example for 2024-2025)
-- ============================================
-- This would typically be done with a script/procedure
-- INSERT INTO dim_date SELECT ... for each date
