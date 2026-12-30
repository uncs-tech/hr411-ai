"""State employment law knowledge base.

Phase 1 covers: Florida, California, New York, Texas.
WHY: FL = Sinai Perinatal's state. CA/NY/TX = top 3 states for small business.
States are added as clients onboard.
"""
from __future__ import annotations

STATE_LAWS = {
    "FL": {
        "name": "Florida",
        "minimum_wage": "$13.00/hour (effective Sept 30, 2024; increases $1/year until $15 in 2026)",
        "overtime": "Federal FLSA rules apply (no state overtime law)",
        "meal_breaks": "No state requirement for adult employees (federal: no requirement)",
        "pto_payout": "No state requirement to pay out unused PTO unless company policy or contract requires it",
        "at_will": True,
        "state_income_tax": False,
        "anti_discrimination": {
            "statute": "Florida Civil Rights Act (FCRA), Fla. Stat. §§ 760.01-760.11",
            "threshold": 15,
            "protected_classes": "Race, color, religion, sex, pregnancy, national origin, age, disability, marital status, AIDS/HIV",
        },
        "workers_comp": {
            "required": True,
            "threshold": "4+ employees (1+ in construction)",
            "statute": "Fla. Stat. §§ 440.01-440.60",
        },
        "unemployment_insurance": {
            "required": True,
            "statute": "Fla. Stat. §§ 443.011-443.231",
        },
        "posting_requirements": [
            "Florida Minimum Wage (state)",
            "Workers' Compensation (state)",
            "Unemployment Compensation (state)",
            "OSHA (federal)",
            "FLSA (federal)",
            "FMLA (federal, if 50+ employees)",
            "EEO (federal, if 15+ employees)",
            "USERRA (federal)",
        ],
        "paid_leave": {
            "paid_sick_leave": False,
            "paid_family_leave": False,
            "domestic_violence_leave": "Up to 3 days unpaid for victims (Fla. Stat. § 741.313, 25+ employees)",
        },
        "harassment_training": "Not required by state law (recommended as best practice)",
        "pay_transparency": "No state requirement",
        "ban_the_box": "Public employers only (Fla. Exec. Order 11-116)",
        "drug_testing": "Drug-Free Workplace Program available for workers' comp premium discounts (Fla. Stat. § 440.102)",
        "non_compete": "Enforceable under Fla. Stat. § 542.335 (must be reasonable in time, area, and scope)",
    },
    "CA": {
        "name": "California",
        "minimum_wage": "$16.00/hour (2024); $16.50 (2025 projected)",
        "overtime": "Daily overtime: 1.5x after 8 hours/day, 2x after 12 hours/day. Weekly: 1.5x after 40 hours/week. 7th consecutive day: 1.5x first 8 hours, 2x after 8 hours.",
        "meal_breaks": "30-min unpaid meal break before 5th hour. Second meal break before 10th hour. 10-min paid rest break per 4 hours.",
        "pto_payout": "Required. Unused PTO must be paid out at termination (vested wages under Labor Code § 227.3)",
        "at_will": True,
        "state_income_tax": True,
        "anti_discrimination": {
            "statute": "Fair Employment and Housing Act (FEHA), Cal. Gov. Code §§ 12900-12996",
            "threshold": 5,
            "protected_classes": "Race, color, religion, sex, gender, gender identity, gender expression, sexual orientation, marital status, national origin, ancestry, mental/physical disability, medical condition, age (40+), genetic information, military/veteran status, reproductive health decision-making",
        },
        "workers_comp": {
            "required": True,
            "threshold": "1+ employees",
            "statute": "Cal. Labor Code §§ 3200-6208",
        },
        "posting_requirements": [
            "California Minimum Wage (state)",
            "Payday Notice (state)",
            "Workers' Compensation (state)",
            "DFEH (state anti-discrimination)",
            "Paid Sick Leave (state)",
            "Cal/OSHA (state)",
            "Whistleblower Protections (state)",
            "Transgender Rights (state)",
            "Plus all federal postings",
        ],
        "paid_leave": {
            "paid_sick_leave": "5 days / 40 hours per year (SB 616, effective Jan 1, 2024)",
            "paid_family_leave": "Up to 8 weeks through SDI/PFL (60-70% of wages, state-funded)",
            "pregnancy_disability_leave": "Up to 4 months (5+ employees)",
        },
        "harassment_training": "Required: 2 hours for supervisors, 1 hour for all employees, within 6 months of hire, every 2 years (SB 1343, 5+ employees)",
        "pay_transparency": "Salary range required in job postings (SB 1162, 15+ employees). Pay data reporting to CRD (100+ employees).",
        "ban_the_box": "Yes (AB 1008, Fair Chance Act). Cannot ask about convictions before conditional offer.",
        "drug_testing": "Limited restrictions. Cannot test for off-duty marijuana use (AB 2188, effective Jan 1, 2024).",
        "non_compete": "Generally unenforceable (Cal. Bus. & Prof. Code § 16600). SB 699 (2024) strengthened prohibition.",
    },
    "NY": {
        "name": "New York",
        "minimum_wage": "$16.00/hour NYC (2024); $15.00 rest of state (increasing to $16 by 2026)",
        "overtime": "Federal FLSA rules apply (no state daily overtime)",
        "meal_breaks": "30-min meal break for shifts 6+ hours that extend over noonday period (NY Labor Law § 162)",
        "pto_payout": "No state requirement unless company policy requires it",
        "at_will": True,
        "state_income_tax": True,
        "anti_discrimination": {
            "statute": "New York State Human Rights Law (NYSHRL), NY Exec. Law §§ 290-301",
            "threshold": 1,
            "protected_classes": "Age (18+), race, creed, color, national origin, sexual orientation, gender identity, military status, sex, disability, marital status, domestic violence victim status, arrest/conviction record, familial status, genetic characteristics, reproductive health decisions",
        },
        "workers_comp": {
            "required": True,
            "threshold": "1+ employees (including part-time)",
            "statute": "NY Workers' Comp. Law §§ 1-390",
        },
        "posting_requirements": [
            "New York Minimum Wage (state)",
            "Workers' Compensation (state)",
            "Disability Benefits (state)",
            "Paid Family Leave (state)",
            "Sexual Harassment Prevention (state)",
            "Whistleblower Protection (state)",
            "Equal Pay (state)",
            "Plus all federal postings",
            "NYC: additional 31 city-level posting requirements",
        ],
        "paid_leave": {
            "paid_sick_leave": "40-56 hours/year depending on employer size (NY Labor Law § 196-b)",
            "paid_family_leave": "Up to 12 weeks at 67% of average weekly wage (capped, employee-funded through payroll deductions)",
        },
        "harassment_training": "Required annually for all employees (NY Labor Law § 201-g). Must include interactive component.",
        "pay_transparency": "Salary range required in job postings (SB S9427A, effective Sept 17, 2023, 4+ employees)",
        "ban_the_box": "Yes (NY Correction Law Art. 23-A). NYC: Fair Chance Act (broader protections).",
        "non_compete": "Proposed ban (pending). Currently enforceable if reasonable.",
    },
    "TX": {
        "name": "Texas",
        "minimum_wage": "$7.25/hour (federal minimum, no state minimum above federal)",
        "overtime": "Federal FLSA rules apply",
        "meal_breaks": "No state requirement",
        "pto_payout": "No state requirement unless company policy requires it",
        "at_will": True,
        "state_income_tax": False,
        "anti_discrimination": {
            "statute": "Texas Commission on Human Rights Act (TCHRA), Tex. Lab. Code §§ 21.001-21.556",
            "threshold": 15,
            "protected_classes": "Race, color, disability, religion, sex, national origin, age (40+), genetic information",
        },
        "workers_comp": {
            "required": False,
            "threshold": "Voluntary (but most employers carry it)",
            "statute": "Tex. Lab. Code §§ 401.001-506.002",
            "note": "Texas is the only state where workers' comp is fully voluntary for private employers",
        },
        "posting_requirements": [
            "Workers' Compensation (state, if elected)",
            "Payday Law (state)",
            "Unemployment Compensation (state)",
            "Plus all federal postings",
        ],
        "paid_leave": {
            "paid_sick_leave": "No state requirement (Austin, San Antonio, Dallas ordinances preempted by state)",
            "paid_family_leave": "No state requirement",
        },
        "harassment_training": "Not required by state law",
        "pay_transparency": "No state requirement",
        "ban_the_box": "Public employers in some cities only",
        "non_compete": "Enforceable if ancillary to an otherwise enforceable agreement and reasonable (Tex. Bus. & Com. Code § 15.50)",
    },
}


def search(state: str, topic: str = "") -> dict | None:
    """Get state law info. Returns None if state not in Phase 1 coverage."""
    state_upper = state.upper()
    if state_upper not in STATE_LAWS:
        return {
            "error": f"State '{state}' is not yet in our coverage. Phase 1 covers: FL, CA, NY, TX.",
            "covered_states": list(STATE_LAWS.keys()),
        }

    law = STATE_LAWS[state_upper]

    if topic:
        # Return specific topic if it exists as a key
        topic_lower = topic.lower().replace(" ", "_")
        if topic_lower in law:
            return {
                "state": state_upper,
                "state_name": law["name"],
                "topic": topic,
                "data": law[topic_lower],
            }

    return {"state": state_upper, "state_name": law["name"], **law}


def get_all_states() -> list[str]:
    """List all states in the knowledge base."""
    return list(STATE_LAWS.keys())


def compare_states(states: list[str], topic: str) -> list[dict]:
    """Compare a specific topic across multiple states."""
    results = []
    topic_lower = topic.lower().replace(" ", "_")
    for state in states:
        state_upper = state.upper()
        if state_upper in STATE_LAWS:
            law = STATE_LAWS[state_upper]
            results.append({
                "state": state_upper,
                "state_name": law["name"],
                "topic": topic,
                "value": law.get(topic_lower, "Not specified"),
            })
    return results
