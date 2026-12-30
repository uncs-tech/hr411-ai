-- 003_employees.sql — Employee roster per tenant

CREATE TABLE IF NOT EXISTS employees (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    name TEXT NOT NULL,
    department TEXT,
    title TEXT,
    manager_email TEXT,
    start_date DATE,
    state TEXT,                                  -- employee's work state (for compliance)
    is_active BOOLEAN NOT NULL DEFAULT true,
    synced_at TIMESTAMPTZ,                       -- last sync from portal
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(tenant_id, email)
);

CREATE INDEX IF NOT EXISTS idx_emp_tenant ON employees(tenant_id);
CREATE INDEX IF NOT EXISTS idx_emp_dept ON employees(tenant_id, department);
