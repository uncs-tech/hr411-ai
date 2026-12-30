-- 005_policies.sql — Handbook templates and tenant-specific policies

CREATE TABLE IF NOT EXISTS policy_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,                          -- 'anti-harassment', 'pto', 'remote-work'
    category TEXT NOT NULL,                      -- 'required', 'recommended', 'optional'
    content_template TEXT NOT NULL,              -- Markdown with {{placeholders}}
    required_in_states TEXT[],                   -- {'CA', 'NY', 'ALL'}
    min_employee_count INTEGER DEFAULT 1,
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS policies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    template_id UUID REFERENCES policy_templates(id),
    name TEXT NOT NULL,
    content TEXT NOT NULL,                       -- Generated/customized markdown
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'draft',         -- 'draft', 'active', 'archived'
    effective_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_policies_tenant ON policies(tenant_id);
CREATE INDEX IF NOT EXISTS idx_policies_status ON policies(tenant_id, status);
