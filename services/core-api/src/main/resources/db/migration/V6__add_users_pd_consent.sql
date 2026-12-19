ALTER TABLE users
    ADD COLUMN pd_consent_at      TIMESTAMPTZ,
    ADD COLUMN pd_consent_version VARCHAR(20);
