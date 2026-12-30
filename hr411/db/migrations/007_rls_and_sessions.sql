-- 007_rls_and_sessions.sql — Row Level Security + sessions table

-- ── Sessions (platform-level, NOT tenant-scoped) ───────────────────
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    tenant_id UUID REFERENCES tenants(id),
    user_email TEXT NOT NULL,
    user_name TEXT NOT NULL,
    role TEXT NOT NULL,
    access_level INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);

-- ── Enable RLS on all tenant-scoped tables ─────────────────────────
-- WHY: Defense in depth. Even if application code has a bug, RLS prevents
-- cross-tenant data leakage. Service role bypasses RLS for backend queries.

ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE leave_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE leave_balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE compliance_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_members ENABLE ROW LEVEL SECURITY;

-- WHY: These policies use current_setting('app.tenant_id') which is set
-- per-request by the application. For the service role (which our backend uses),
-- RLS is bypassed entirely — the application enforces tenant isolation in code.

CREATE POLICY tenant_isolation_conversations ON conversations
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);

CREATE POLICY tenant_isolation_messages ON messages
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);

CREATE POLICY tenant_isolation_employees ON employees
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);

CREATE POLICY tenant_isolation_leave_requests ON leave_requests
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);

CREATE POLICY tenant_isolation_leave_balances ON leave_balances
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);

CREATE POLICY tenant_isolation_policies ON policies
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);

CREATE POLICY tenant_isolation_compliance_log ON compliance_log
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);

CREATE POLICY tenant_isolation_members ON tenant_members
    FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)::uuid);
