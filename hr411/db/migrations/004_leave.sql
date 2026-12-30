-- 004_leave.sql — Leave tracking per tenant

CREATE TABLE IF NOT EXISTS leave_balances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    employee_email TEXT NOT NULL,
    leave_type TEXT NOT NULL DEFAULT 'pto',       -- 'pto', 'sick', 'personal', 'fmla'
    balance_hours DECIMAL(8,2) NOT NULL DEFAULT 0,
    accrual_rate_hours DECIMAL(8,2),              -- hours per pay period
    max_carryover_hours DECIMAL(8,2),
    synced_at TIMESTAMPTZ,
    UNIQUE(tenant_id, employee_email, leave_type)
);

CREATE TABLE IF NOT EXISTS leave_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    employee_email TEXT NOT NULL,
    employee_name TEXT NOT NULL,
    leave_type TEXT NOT NULL DEFAULT 'pto',
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',       -- 'pending', 'approved', 'denied', 'cancelled'
    hours_requested DECIMAL(8,2),
    approved_by TEXT,
    portal_request_id TEXT,                       -- ID from the employee portal (if synced)
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_leave_tenant ON leave_requests(tenant_id);
CREATE INDEX IF NOT EXISTS idx_leave_dates ON leave_requests(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_leave_emp ON leave_requests(tenant_id, employee_email);
CREATE INDEX IF NOT EXISTS idx_bal_tenant ON leave_balances(tenant_id);
