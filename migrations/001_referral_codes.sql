-- 001_referral_codes.sql — PostgreSQL schema for the personal referral code
-- (task-22zWGrim6ls, project RE-001). This migration creates two tables and
-- one trigger function. referral_codes keeps one permanent row per user: the
-- opaque user id as primary key and the 8-character code under a unique
-- constraint, with a check on its length and alphabet. referral_code_audit is
-- the time-stamped trail of actions that create referral code records. The
-- function referral_reject_update() raises an error, and two triggers call it
-- before any UPDATE on either table, so an issued code and a written audit
-- row cannot be altered. Deleting rows is left to database privileges so an
-- erasure process stays possible. Apply once with psql inside a transaction.

BEGIN;

CREATE TABLE referral_codes (
    user_id    VARCHAR(64) PRIMARY KEY,
    code       VARCHAR(8)  NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_referral_codes_code UNIQUE (code),
    CONSTRAINT ck_referral_codes_code_length CHECK (length(code) = 8),
    CONSTRAINT ck_referral_codes_code_alphabet
        CHECK (code ~ '^[23456789ABCDEFGHJKMNPQRSTUVWXYZ]{8}$')
);

CREATE TABLE referral_code_audit (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     VARCHAR(64) NOT NULL,
    action      VARCHAR(64) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_referral_code_audit_user_id ON referral_code_audit (user_id);

CREATE FUNCTION referral_reject_update() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION '% rows are immutable', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER referral_codes_no_update
    BEFORE UPDATE ON referral_codes
    FOR EACH ROW EXECUTE FUNCTION referral_reject_update();

CREATE TRIGGER referral_code_audit_no_update
    BEFORE UPDATE ON referral_code_audit
    FOR EACH ROW EXECUTE FUNCTION referral_reject_update();

COMMIT;
