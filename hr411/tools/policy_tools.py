"""Policy tools for the agentic engine.

4 tools for handbook template management and policy generation.
"""
from __future__ import annotations

from hr411.tools.registry import register
from hr411.knowledge import state_law
from hr411.db import supabase as db

# ── Tool Definitions ────────────────────────────────────────────────

TOOLS = [
    {
        "name": "get_handbook_template",
        "description": "Retrieve an employee handbook section template by name. Templates contain markdown with {{placeholders}} for company-specific values. Available templates: anti-harassment, equal-employment, pto, sick-leave, remote-work, drug-free-workplace, social-media, confidentiality, at-will, attendance.",
        "input_schema": {
            "type": "object",
            "properties": {
                "template_name": {
                    "type": "string",
                    "description": "Template name (e.g., 'anti-harassment', 'pto', 'remote-work')",
                },
            },
            "required": ["template_name"],
        },
    },
    {
        "name": "generate_policy_section",
        "description": "Generate a complete, jurisdiction-aware policy section for an employee handbook. Combines the template with state-specific requirements. Output is ready-to-use markdown.",
        "input_schema": {
            "type": "object",
            "properties": {
                "section": {
                    "type": "string",
                    "description": "Policy section name (e.g., 'anti-harassment', 'pto', 'remote-work')",
                },
                "state": {
                    "type": "string",
                    "description": "Two-letter state code for jurisdiction-specific language",
                },
                "company_name": {
                    "type": "string",
                    "description": "Company name to insert into the policy",
                },
                "employee_count": {
                    "type": "integer",
                    "description": "Number of employees (affects which laws apply)",
                },
            },
            "required": ["section", "state"],
        },
    },
    {
        "name": "list_required_policies",
        "description": "List all policies that are required or strongly recommended for an employee handbook in a given state. Returns categorized list: required by law, strongly recommended, and optional.",
        "input_schema": {
            "type": "object",
            "properties": {
                "state": {
                    "type": "string",
                    "description": "Two-letter state code",
                },
                "employee_count": {
                    "type": "integer",
                    "description": "Number of employees",
                },
            },
            "required": ["state"],
        },
    },
    {
        "name": "get_state_requirements",
        "description": "Get a comprehensive summary of all employment law requirements for a specific state. Use this for a full picture of what an employer needs to know in a state.",
        "input_schema": {
            "type": "object",
            "properties": {
                "state": {
                    "type": "string",
                    "description": "Two-letter state code",
                },
            },
            "required": ["state"],
        },
    },
]


# ── Built-in Templates ──────────────────────────────────────────────
# WHY: Seed templates for Phase 1. Phase 2 moves these to Supabase
# policy_templates table for dynamic management.

_TEMPLATES = {
    "anti-harassment": {
        "name": "Anti-Harassment Policy",
        "category": "required",
        "content": """## Anti-Harassment Policy

### Purpose
{{company_name}} is committed to maintaining a work environment that is free from harassment, discrimination, and retaliation. This policy applies to all employees, contractors, vendors, and visitors.

### Prohibited Conduct
Harassment based on any protected characteristic — including race, color, religion, sex (including pregnancy, sexual orientation, and gender identity), national origin, age, disability, genetic information, or any other characteristic protected by law — is strictly prohibited.

Sexual harassment includes:
- **Quid pro quo**: Conditioning employment benefits on sexual favors
- **Hostile work environment**: Unwelcome conduct that is severe or pervasive enough to create an intimidating, hostile, or offensive work environment

Examples include but are not limited to: unwelcome sexual advances, requests for sexual favors, offensive jokes, slurs, epithets, name-calling, intimidation, ridicule, mockery, insults, put-downs, offensive objects or pictures, and physical assault or threats.

### Reporting Procedures
Any employee who experiences or witnesses harassment must report it immediately to:
1. Their direct supervisor (unless the supervisor is the subject of the complaint)
2. Human Resources
3. Any member of management

Reports can be made verbally or in writing. {{company_name}} encourages reporting and will not tolerate retaliation against anyone who reports harassment or participates in an investigation.

### Investigation
All complaints will be investigated promptly, thoroughly, and impartially. Confidentiality will be maintained to the extent possible consistent with a thorough investigation.

### Consequences
Employees found to have engaged in harassment will be subject to disciplinary action, up to and including termination. Retaliation against anyone who reports harassment or participates in an investigation is itself a violation of this policy and will result in disciplinary action.

### Training
{{training_requirement}}

*Effective Date: {{effective_date}}*""",
    },
    "pto": {
        "name": "Paid Time Off (PTO) Policy",
        "category": "recommended",
        "content": """## Paid Time Off (PTO) Policy

### Eligibility
All regular full-time employees of {{company_name}} are eligible for PTO benefits beginning on their date of hire.

### PTO Accrual
- **0-2 years of service**: {{pto_accrual_0_2}} days per year
- **3-5 years of service**: {{pto_accrual_3_5}} days per year
- **6+ years of service**: {{pto_accrual_6_plus}} days per year

PTO accrues on a per-pay-period basis. Part-time employees accrue PTO on a prorated basis.

### Requesting PTO
Employees must request PTO in advance through {{request_method}}. Requests should be submitted at least {{advance_notice}} in advance for planned absences. Emergency or sick leave should be reported as soon as possible.

### Approval
PTO requests are subject to manager approval based on business needs and department coverage. {{company_name}} will make reasonable efforts to accommodate all PTO requests.

### Carryover
{{carryover_policy}}

### PTO Payout at Termination
{{payout_policy}}

*Effective Date: {{effective_date}}*""",
    },
    "remote-work": {
        "name": "Remote Work Policy",
        "category": "recommended",
        "content": """## Remote Work Policy

### Purpose
{{company_name}} recognizes that remote work arrangements can benefit both the company and its employees. This policy establishes guidelines for remote work.

### Eligibility
Remote work eligibility is determined by the employee's role, performance, and business needs. Not all positions are suitable for remote work. Eligibility is determined by the employee's manager in consultation with HR.

### Work Schedule
Remote employees are expected to maintain their regular work schedule and be available during core business hours ({{core_hours}}). Employees must be reachable by phone, email, and company messaging platforms during these hours.

### Workspace Requirements
Remote employees must maintain a safe, ergonomic, and distraction-free workspace. The workspace must have reliable internet access and comply with {{company_name}}'s information security policies.

### Equipment
{{equipment_policy}}

### Communication
Remote employees must attend all required meetings (virtual or in-person as specified) and respond to communications in a timely manner. Regular check-ins with managers are expected.

### Data Security
All company data must be handled according to {{company_name}}'s information security policy. This includes using VPN when accessing company systems, locking screens when away, and not sharing access credentials.

### Termination of Remote Work
{{company_name}} reserves the right to modify or terminate any remote work arrangement at any time based on business needs, performance, or policy changes.

*Effective Date: {{effective_date}}*""",
    },
    "at-will": {
        "name": "At-Will Employment",
        "category": "required",
        "content": """## At-Will Employment

Employment with {{company_name}} is "at-will." This means that either the employee or {{company_name}} may terminate the employment relationship at any time, with or without cause or advance notice.

No manager, supervisor, or representative of {{company_name}} has the authority to enter into any agreement for employment for a specified period of time, or to make any promises or commitments contrary to the at-will nature of the employment relationship, unless such agreement is in writing and signed by the {{authorized_signer}}.

This handbook does not constitute an employment contract or guarantee of continued employment.

*Effective Date: {{effective_date}}*""",
    },
    "equal-employment": {
        "name": "Equal Employment Opportunity",
        "category": "required",
        "content": """## Equal Employment Opportunity

{{company_name}} is an equal opportunity employer and is committed to providing equal employment opportunities to all employees and applicants without regard to race, color, religion, sex (including pregnancy, sexual orientation, and gender identity), national origin, age, disability, genetic information, marital status, veteran status, or any other characteristic protected by applicable federal, state, or local law.

This policy applies to all terms and conditions of employment, including but not limited to hiring, placement, promotion, termination, layoff, recall, transfer, leaves of absence, compensation, and training.

{{company_name}} will make reasonable accommodations for qualified individuals with disabilities in accordance with the Americans with Disabilities Act (ADA) and applicable state laws.

Employees who believe they have been subjected to discrimination should report their concerns to HR or management immediately. {{company_name}} prohibits retaliation against any employee who reports discrimination or participates in an investigation.

*Effective Date: {{effective_date}}*""",
    },
    "confidentiality": {
        "name": "Confidentiality and Non-Disclosure",
        "category": "recommended",
        "content": """## Confidentiality and Non-Disclosure

### Scope
During employment with {{company_name}}, employees may have access to confidential and proprietary information. This includes but is not limited to: business strategies, financial data, customer lists, vendor information, trade secrets, employee information, and any other information not generally available to the public.

### Obligations
Employees must:
- Keep all confidential information strictly confidential during and after employment
- Use confidential information only for legitimate business purposes
- Not disclose confidential information to unauthorized persons
- Return all company materials and information upon termination

### Exceptions
This policy does not prohibit employees from discussing wages, benefits, or working conditions with other employees, as protected by the National Labor Relations Act (NLRA).

*Effective Date: {{effective_date}}*""",
    },
}


# ── Tool Handlers ───────────────────────────────────────────────────

@register("get_handbook_template")
async def get_handbook_template_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    template_name = tool_input.get("template_name", "").lower().replace(" ", "-")

    template = _TEMPLATES.get(template_name)
    if template:
        return {
            "template": template,
            "row_count": 1,
            "source": f"Policy Template: {template_name}",
        }

    return {
        "error": f"Template '{template_name}' not found",
        "available_templates": list(_TEMPLATES.keys()),
        "row_count": 0,
    }


@register("generate_policy_section")
async def generate_policy_section_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    section = tool_input.get("section", "").lower().replace(" ", "-")
    state_code = tool_input.get("state", "FL")
    company_name = tool_input.get("company_name", "[Company Name]")
    employee_count = tool_input.get("employee_count", 0)

    template = _TEMPLATES.get(section)
    if not template:
        return {
            "error": f"Template '{section}' not found",
            "available": list(_TEMPLATES.keys()),
            "row_count": 0,
        }

    # Get state-specific context
    state_info = state_law.search(state_code)

    # Build context for the agent to use when filling in the template
    context = {
        "template_content": template["content"],
        "company_name": company_name,
        "state": state_code,
        "employee_count": employee_count,
        "state_specific_notes": [],
    }

    # Add state-specific notes based on section
    if state_info and "error" not in state_info:
        if section == "anti-harassment" and state_info.get("harassment_training"):
            context["state_specific_notes"].append(
                f"Training requirement in {state_code}: {state_info['harassment_training']}"
            )
        if section == "pto" and state_info.get("pto_payout"):
            context["state_specific_notes"].append(
                f"PTO payout at termination in {state_code}: {state_info['pto_payout']}"
            )
        if section == "pto" and state_info.get("paid_leave", {}).get("paid_sick_leave"):
            context["state_specific_notes"].append(
                f"Paid sick leave in {state_code}: {state_info['paid_leave']['paid_sick_leave']}"
            )

    return {
        "context": context,
        "row_count": 1,
        "source": f"Policy Generator: {section} ({state_code})",
        "instructions": "Use this template and state-specific notes to generate a complete, jurisdiction-aware policy. Replace all {{placeholders}} with appropriate values.",
    }


@register("list_required_policies")
async def list_required_policies_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    state_code = tool_input.get("state", "FL")
    employee_count = tool_input.get("employee_count", 0)

    required = [
        {"name": "At-Will Employment Statement", "reason": "Legal protection — establishes employment relationship"},
        {"name": "Equal Employment Opportunity", "reason": "Required by Title VII (15+ employees) and state anti-discrimination laws"},
        {"name": "Anti-Harassment Policy", "reason": "Required in many states; essential for legal defense in harassment claims"},
    ]

    recommended = [
        {"name": "PTO / Leave Policy", "reason": "Sets expectations and ensures compliance with state leave laws"},
        {"name": "Confidentiality / Non-Disclosure", "reason": "Protects trade secrets and proprietary information"},
        {"name": "Code of Conduct", "reason": "Establishes behavioral expectations"},
        {"name": "Attendance / Punctuality", "reason": "Provides basis for disciplinary action"},
        {"name": "Drug-Free Workplace", "reason": "May be required for federal contractors; FL offers workers' comp discounts"},
        {"name": "Social Media Policy", "reason": "Protects company reputation while respecting NLRA rights"},
        {"name": "Remote Work Policy", "reason": "Essential if any employees work remotely"},
    ]

    optional = [
        {"name": "Dress Code", "reason": "Company culture"},
        {"name": "Company Property / Technology Use", "reason": "Sets boundaries for personal use"},
        {"name": "Grievance / Complaint Procedure", "reason": "Formal dispute resolution"},
        {"name": "Performance Review Process", "reason": "Transparency in evaluations"},
    ]

    # State-specific additions
    state_info = state_law.search(state_code)
    if state_info and "error" not in state_info:
        if state_info.get("harassment_training") and "Not required" not in str(state_info.get("harassment_training", "")):
            required.append({
                "name": f"Harassment Training Program ({state_code})",
                "reason": state_info["harassment_training"],
            })
        if state_info.get("paid_leave", {}).get("paid_sick_leave") and state_info["paid_leave"]["paid_sick_leave"] is not False:
            required.append({
                "name": f"Paid Sick Leave Policy ({state_code})",
                "reason": str(state_info["paid_leave"]["paid_sick_leave"]),
            })

    if employee_count >= 50:
        required.append({"name": "FMLA Policy", "reason": "Required for employers with 50+ employees"})

    return {
        "state": state_code,
        "employee_count": employee_count,
        "required": required,
        "recommended": recommended,
        "optional": optional,
        "total": len(required) + len(recommended) + len(optional),
        "row_count": len(required) + len(recommended) + len(optional),
        "source": f"Required Policies: {state_code}",
    }


@register("get_state_requirements")
async def get_state_requirements_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    state_code = tool_input.get("state", "FL")
    result = state_law.search(state_code)
    if result:
        result["row_count"] = 1
        result["source"] = f"State Requirements: {state_code}"
    return result or {"error": f"State {state_code} not found", "row_count": 0}
