-- ============================================
-- ESPORTS DATA PLATFORM - SAMPLE ANALYTICS
-- Example queries to demonstrate the data model
-- ============================================

-- ============================================
-- PLAYER PERFORMANCE ANALYTICS
-- ============================================

-- 1. Top 10 players by average KDA (minimum 10 games)
SELECT 
    p.player_name,
    p.current_team_name,
    COUNT(*) AS games_played,
    ROUND(AVG(f.kda_ratio), 2) AS avg_kda,
    ROUND(AVG(f.kills), 1) AS avg_kills,
    ROUND(AVG(f.deaths), 1) AS avg_deaths,
    ROUND(AVG(f.assists), 1) AS avg_assists
FROM fact_player_match_performance f
JOIN dim_player p ON f.player_key = p.player_key
WHERE p.is_current = TRUE
GROUP BY p.player_name, p.current_team_name
HAVING COUNT(*) >= 10
ORDER BY avg_kda DESC
LIMIT 10;

-- 2. Player win rate by hero (for a specific player)
SELECT 
    p.player_name,
    h.hero_name,
    COUNT(*) AS games,
    SUM(CASE WHEN f.win THEN 1 ELSE 0 END) AS wins,
    ROUND(100.0 * SUM(CASE WHEN f.win THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_rate,
    ROUND(AVG(f.kda_ratio), 2) AS avg_kda
FROM fact_player_match_performance f
JOIN dim_player p ON f.player_key = p.player_key
JOIN dim_hero h ON f.hero_key = h.hero_key
WHERE p.player_name = 'Miracle-'  -- Replace with any player
GROUP BY p.player_name, h.hero_name
HAVING COUNT(*) >= 3
ORDER BY win_rate DESC, games DESC;

-- ============================================
-- HERO META ANALYTICS
-- ============================================

-- 3. Hero win rates (current patch)
SELECT 
    h.hero_name,
    h.primary_attribute,
    COUNT(*) AS picks,
    SUM(CASE WHEN f.win THEN 1 ELSE 0 END) AS wins,
    ROUND(100.0 * SUM(CASE WHEN f.win THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_rate,
    ROUND(AVG(f.kda_ratio), 2) AS avg_kda,
    ROUND(AVG(f.gold_per_min), 0) AS avg_gpm
FROM fact_player_match_performance f
JOIN dim_hero h ON f.hero_key = h.hero_key
-- JOIN dim_patch pa ON f.patch_key = pa.patch_key
-- WHERE pa.patch_name = '7.35'  -- Filter by patch
GROUP BY h.hero_name, h.primary_attribute
HAVING COUNT(*) >= 20
ORDER BY win_rate DESC;

-- 4. Most picked heroes by role
SELECT 
    h.hero_name,
    h.roles,
    COUNT(*) AS total_picks,
    ROUND(100.0 * SUM(CASE WHEN f.win THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_rate
FROM fact_player_match_performance f
JOIN dim_hero h ON f.hero_key = h.hero_key
WHERE h.roles LIKE '%Carry%'  -- Change role: Support, Nuker, etc.
GROUP BY h.hero_name, h.roles
ORDER BY total_picks DESC
LIMIT 10;

-- ============================================
-- TEAM ANALYTICS
-- ============================================

-- 5. Team performance summary
SELECT 
    t.team_name,
    COUNT(DISTINCT f.match_id) AS matches_played,
    SUM(CASE WHEN f.win THEN 1 ELSE 0 END) AS player_wins,
    ROUND(AVG(f.kda_ratio), 2) AS team_avg_kda,
    ROUND(AVG(f.gold_per_min), 0) AS team_avg_gpm
FROM fact_player_match_performance f
JOIN dim_team t ON f.team_key = t.team_key
WHERE t.is_current = TRUE
GROUP BY t.team_name
HAVING COUNT(DISTINCT f.match_id) >= 5
ORDER BY player_wins DESC;

-- 6. Head-to-head: Team vs Team
SELECT 
    rt.team_name AS radiant_team,
    dt.team_name AS dire_team,
    COUNT(*) AS matches,
    SUM(CASE WHEN ms.radiant_win THEN 1 ELSE 0 END) AS radiant_wins,
    SUM(CASE WHEN NOT ms.radiant_win THEN 1 ELSE 0 END) AS dire_wins
FROM fact_match_summary ms
JOIN dim_team rt ON ms.radiant_team_key = rt.team_key
JOIN dim_team dt ON ms.dire_team_key = dt.team_key
WHERE rt.team_name = 'Team Liquid'  -- Change teams
  AND dt.team_name = 'OG'
GROUP BY rt.team_name, dt.team_name;

-- ============================================
-- TIME-BASED ANALYTICS
-- ============================================

-- 7. Daily match volume
SELECT 
    d.full_date,
    COUNT(DISTINCT f.match_id) AS matches,
    COUNT(*) AS player_records,
    ROUND(AVG(f.kda_ratio), 2) AS avg_kda
FROM fact_player_match_performance f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.full_date
ORDER BY d.full_date DESC
LIMIT 30;

-- 8. Performance trends by week
SELECT 
    d.year,
    d.week_of_year,
    COUNT(DISTINCT f.match_id) AS matches,
    ROUND(AVG(f.kills), 1) AS avg_kills,
    ROUND(AVG(f.deaths), 1) AS avg_deaths,
    ROUND(AVG(f.gold_per_min), 0) AS avg_gpm
FROM fact_player_match_performance f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year, d.week_of_year
ORDER BY d.year DESC, d.week_of_year DESC
LIMIT 12;

-- ============================================
-- ADVANCED ANALYTICS
-- ============================================

-- 9. Player consistency (standard deviation of KDA)
SELECT 
    p.player_name,
    COUNT(*) AS games,
    ROUND(AVG(f.kda_ratio), 2) AS avg_kda,
    ROUND(STDDEV(f.kda_ratio), 2) AS kda_stddev,
    -- Lower stddev = more consistent
    ROUND(AVG(f.kda_ratio) / NULLIF(STDDEV(f.kda_ratio), 0), 2) AS consistency_score
FROM fact_player_match_performance f
JOIN dim_player p ON f.player_key = p.player_key
WHERE p.is_current = TRUE
GROUP BY p.player_name
HAVING COUNT(*) >= 15
ORDER BY consistency_score DESC
LIMIT 10;

-- 10. Hero synergy: Heroes often picked together on winning teams
WITH winning_teams AS (
    SELECT match_id, hero_key
    FROM fact_player_match_performance
    WHERE win = TRUE AND is_radiant = TRUE
)
SELECT 
    h1.hero_name AS hero_1,
    h2.hero_name AS hero_2,
    COUNT(*) AS games_together,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(DISTINCT match_id) FROM winning_teams), 2) AS pick_rate
FROM winning_teams w1
JOIN winning_teams w2 ON w1.match_id = w2.match_id AND w1.hero_key < w2.hero_key
JOIN dim_hero h1 ON w1.hero_key = h1.hero_key
JOIN dim_hero h2 ON w2.hero_key = h2.hero_key
GROUP BY h1.hero_name, h2.hero_name
HAVING COUNT(*) >= 5
ORDER BY games_together DESC
LIMIT 20;
