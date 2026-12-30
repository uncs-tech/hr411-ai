-- 006_compliance_log.sql — Audit trail for compliance queries
-- WHY: Every compliance question and answer is logged for defensibility.
-- If a client is ever audited, we can show exactly what guidance was given.

CREATE TABLE IF NOT EXISTS compliance_log (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_email TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    statutes_cited TEXT[],                        -- {'FLSA 7(a)', 'FL 448.110'}
    agent_used TEXT NOT NULL DEFAULT 'compliance',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_comp_log_tenant ON compliance_log(tenant_id);
CREATE INDEX IF NOT EXISTS idx_comp_log_date ON compliance_log(created_at DESC);
