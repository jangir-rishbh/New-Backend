-- ==============================================================================
-- Migration: 001_add_auth_indexes.sql
-- Purpose: Optimize refresh_tokens and profiles tables for high concurrency & security
-- Compatibility: Supabase PostgreSQL & Local SQLite
-- ==============================================================================

-- 1. Refresh Tokens Indexes
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_token_hash 
    ON refresh_tokens (token_hash);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_id 
    ON refresh_tokens (user_id);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_revoked 
    ON refresh_tokens (user_id, revoked_at);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_exp_revoked 
    ON refresh_tokens (expires_at, revoked_at);

-- 2. Profiles Indexes
CREATE INDEX IF NOT EXISTS idx_profiles_email_status 
    ON profiles (email, status);

CREATE INDEX IF NOT EXISTS idx_profiles_status 
    ON profiles (status);

