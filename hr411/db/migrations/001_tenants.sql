-- 001_tenants.sql — Multi-tenant foundation
-- WHY: Every piece of data in hr411 is scoped to a tenant (client company).
-- This is the root of the data model.

CREATE TABLE IF NOT EXISTS tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    domain TEXT UNIQUE NOT NULL,                -- 'sinai', 'acme', etc.
    portal_url TEXT,                            -- 'https://employees.sinai...'
    state TEXT NOT NULL DEFAULT 'FL',           -- primary state for compliance
    industry TEXT,
    employee_count INTEGER NOT NULL DEFAULT 0,
    auth_provider TEXT NOT NULL DEFAULT 'azure_ad',  -- 'azure_ad' | 'google'
    auth_tenant_id TEXT,                        -- Azure tenant ID or Google domain
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tenant_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'employee',       -- 'employee', 'manager', 'hr_admin', 'platform_admin'
    access_level INTEGER NOT NULL DEFAULT 1,     -- L1=employee, L2=manager, L3=hr_admin, L4=platform_admin
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(tenant_id, email)
);

CREATE INDEX IF NOT EXISTS idx_members_email ON tenant_members(email);
CREATE INDEX IF NOT EXISTS idx_members_tenant ON tenant_members(tenant_id);
