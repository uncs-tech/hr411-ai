"""Federal employment law knowledge base.

WHY: Structured index of federal employment laws. Each entry includes
the statute name, citation, applicability threshold, key provisions,
and common employer obligations. This is the foundation the Compliance
Agent searches when answering federal law questions.

Phase 2 will add RAG with pgvector for deeper, full-text search.
"""
from __future__ import annotations

FEDERAL_LAWS = {
    "flsa": {
        "name": "Fair Labor Standards Act (FLSA)",
        "citation": "29 U.S.C. §§ 201-219",
        "agency": "Department of Labor (DOL), Wage and Hour Division",
        "applies_to": "Employers with $500K+ annual gross sales or engaged in interstate commerce",
        "employee_threshold": 1,
        "topics": ["wage_hour", "overtime", "minimum_wage", "child_labor"],
        "key_provisions": [
            "Federal minimum wage: $7.25/hour (many states higher)",
            "Overtime: 1.5x regular rate for hours over 40/week for non-exempt employees",
            "Salary threshold for exempt status: $43,888/year ($844/week) effective July 1, 2024",
            "Exempt categories: executive, administrative, professional, computer, outside sales",
            "Child labor restrictions: 14+ for non-hazardous work, 18+ for hazardous",
            "Record-keeping: employers must maintain time and pay records for 3 years",
            "Tip credit: employers may pay tipped employees $2.13/hour if tips bring total to minimum wage",
        ],
        "common_violations": [
            "Misclassifying employees as exempt when they don't meet duties test",
            "Not paying overtime to non-exempt salaried employees",
            "Off-the-clock work (pre/post shift prep, emails)",
            "Improper tip pooling",
        ],
        "penalties": "Back wages + liquidated damages (double). Willful violations: criminal penalties up to $10K fine and 6 months imprisonment.",
    },
    "fmla": {
        "name": "Family and Medical Leave Act (FMLA)",
        "citation": "29 U.S.C. §§ 2601-2654",
        "agency": "Department of Labor (DOL), Wage and Hour Division",
        "applies_to": "Employers with 50+ employees within 75 miles for 20+ workweeks",
        "employee_threshold": 50,
        "topics": ["leave", "family_leave", "medical_leave"],
        "key_provisions": [
            "12 weeks unpaid, job-protected leave per 12-month period",
            "Qualifying reasons: birth/adoption, serious health condition (self or family), military family",
            "26 weeks for military caregiver leave",
            "Employee must have worked 12 months and 1,250 hours to be eligible",
            "Employer must maintain health insurance during leave",
            "Employee must be restored to same or equivalent position",
            "Intermittent leave allowed for medical necessity",
            "Employer may require medical certification",
        ],
        "common_violations": [
            "Retaliating against employee for taking FMLA leave",
            "Failing to notify eligible employees of FMLA rights",
            "Not counting toward FMLA when employee's leave qualifies",
            "Requiring employee to find replacement before granting leave",
        ],
        "penalties": "Back pay, benefits, actual damages, attorney fees. No cap on damages.",
    },
    "ada": {
        "name": "Americans with Disabilities Act (ADA)",
        "citation": "42 U.S.C. §§ 12101-12213",
        "agency": "Equal Employment Opportunity Commission (EEOC)",
        "applies_to": "Employers with 15+ employees",
        "employee_threshold": 15,
        "topics": ["discrimination", "disability", "accommodation"],
        "key_provisions": [
            "Prohibits discrimination against qualified individuals with disabilities",
            "Requires reasonable accommodation unless undue hardship",
            "Covers all employment practices: hiring, firing, pay, promotion, training",
            "Disability: physical or mental impairment that substantially limits major life activity",
            "Interactive process required: employer and employee must discuss accommodation options",
            "Medical exams allowed only after conditional job offer, and must be required of all employees",
            "Genetic information protected under GINA (companion law)",
        ],
        "common_violations": [
            "Failing to engage in interactive accommodation process",
            "Blanket policies that screen out disabled applicants",
            "Asking about disabilities before conditional offer",
            "Not considering reassignment as a reasonable accommodation",
        ],
        "penalties": "Compensatory and punitive damages up to $300K (based on employer size). Back pay, reinstatement, attorney fees.",
    },
    "title_vii": {
        "name": "Title VII of the Civil Rights Act",
        "citation": "42 U.S.C. §§ 2000e-2000e-17",
        "agency": "Equal Employment Opportunity Commission (EEOC)",
        "applies_to": "Employers with 15+ employees",
        "employee_threshold": 15,
        "topics": ["discrimination", "harassment", "equal_employment"],
        "key_provisions": [
            "Prohibits discrimination based on race, color, religion, sex, national origin",
            "Sex includes pregnancy (Pregnancy Discrimination Act), sexual orientation, gender identity (Bostock v. Clayton County, 2020)",
            "Covers disparate treatment (intentional) and disparate impact (facially neutral but discriminatory effect)",
            "Sexual harassment: quid pro quo and hostile work environment",
            "Religious accommodation required unless undue hardship",
            "Retaliation for opposing discrimination or filing a charge is prohibited",
            "EEOC charge required before filing lawsuit (300 days in deferral states)",
        ],
        "common_violations": [
            "Hostile work environment (pervasive harassment that employer fails to address)",
            "Pregnancy discrimination in hiring or termination",
            "Systemic pay discrimination by race or sex",
            "Retaliation against employees who complain about discrimination",
        ],
        "penalties": "Compensatory + punitive damages (capped by employer size: $50K for 15-100 employees, $300K for 500+). Back pay, front pay, reinstatement.",
    },
    "adea": {
        "name": "Age Discrimination in Employment Act (ADEA)",
        "citation": "29 U.S.C. §§ 621-634",
        "agency": "Equal Employment Opportunity Commission (EEOC)",
        "applies_to": "Employers with 20+ employees",
        "employee_threshold": 20,
        "topics": ["discrimination", "age"],
        "key_provisions": [
            "Protects employees age 40 and older from age-based discrimination",
            "Covers hiring, firing, pay, promotions, benefits, training",
            "No cap on compensatory damages (unlike Title VII)",
            "OWBPA: waivers of ADEA claims require specific disclosures and 21-day consideration period",
            "Disparate impact claims allowed",
        ],
    },
    "cobra": {
        "name": "Consolidated Omnibus Budget Reconciliation Act (COBRA)",
        "citation": "29 U.S.C. §§ 1161-1168",
        "agency": "Department of Labor (DOL) + IRS",
        "applies_to": "Employers with 20+ employees offering group health plans",
        "employee_threshold": 20,
        "topics": ["benefits", "health_insurance", "continuation"],
        "key_provisions": [
            "Requires continuation of group health coverage after qualifying event",
            "Qualifying events: termination (not gross misconduct), reduction in hours, divorce, death, Medicare eligibility",
            "Coverage period: 18 months (termination/hours reduction), 36 months (other events)",
            "Employee pays up to 102% of premium (100% + 2% admin fee)",
            "Employer must provide COBRA election notice within 44 days of qualifying event",
            "60-day election period for qualified beneficiary",
        ],
        "penalties": "Excise tax of $100/day per affected individual. ERISA penalties. Potential personal liability for plan administrators.",
    },
    "osha": {
        "name": "Occupational Safety and Health Act (OSHA)",
        "citation": "29 U.S.C. §§ 651-678",
        "agency": "Occupational Safety and Health Administration (OSHA)",
        "applies_to": "Nearly all private employers",
        "employee_threshold": 1,
        "topics": ["safety", "workplace_safety", "health"],
        "key_provisions": [
            "General Duty Clause: employer must provide workplace free from recognized hazards",
            "OSHA 300 log: employers with 10+ employees must record work-related injuries/illnesses",
            "Poster requirement: OSHA 'Job Safety and Health' poster must be displayed",
            "Employee right to refuse dangerous work under specific conditions",
            "Whistleblower protection: cannot retaliate against employees who report safety concerns",
            "Annual reporting of severe injuries (hospitalization, amputation, eye loss) within 24 hours",
        ],
        "penalties": "Serious: up to $16,131/violation. Willful: up to $161,323/violation. Repeat violations: same as willful.",
    },
    "irca": {
        "name": "Immigration Reform and Control Act (IRCA) / I-9",
        "citation": "8 U.S.C. § 1324a",
        "agency": "USCIS / ICE / Department of Justice",
        "applies_to": "All employers",
        "employee_threshold": 1,
        "topics": ["immigration", "employment_verification"],
        "key_provisions": [
            "Form I-9 required for all new hires within 3 business days of start date",
            "E-Verify: voluntary for most private employers, mandatory for federal contractors",
            "Anti-discrimination: cannot discriminate based on citizenship or national origin in I-9 process",
            "Re-verification required for employees with temporary work authorization",
            "I-9 records must be retained for 3 years after hire or 1 year after termination, whichever is later",
        ],
        "penalties": "First offense: $252-$2,507 per I-9 violation. Pattern/practice: criminal penalties.",
    },
    "hipaa": {
        "name": "Health Insurance Portability and Accountability Act (HIPAA)",
        "citation": "42 U.S.C. §§ 1320d-1320d-9",
        "agency": "HHS Office for Civil Rights",
        "applies_to": "Covered entities (health plans, clearinghouses, providers) and their business associates",
        "employee_threshold": 1,
        "topics": ["privacy", "health_information", "benefits"],
        "key_provisions": [
            "Protects individually identifiable health information (PHI)",
            "Employers as plan sponsors must establish firewalls between plan admin and employment functions",
            "Minimum necessary standard: only access/disclose minimum PHI needed",
            "Employee health data from workplace wellness programs has specific rules",
            "Breach notification required within 60 days of discovery",
        ],
    },
    "warn_act": {
        "name": "Worker Adjustment and Retraining Notification Act (WARN)",
        "citation": "29 U.S.C. §§ 2101-2109",
        "agency": "Department of Labor (DOL)",
        "applies_to": "Employers with 100+ employees",
        "employee_threshold": 100,
        "topics": ["layoffs", "plant_closing", "mass_layoff"],
        "key_provisions": [
            "60 days advance written notice required for plant closings or mass layoffs",
            "Plant closing: 50+ employees at a single site lose employment",
            "Mass layoff: 500+ employees or 50-499 employees if 33% of workforce",
            "Notice to affected employees, state dislocated worker unit, and local government",
            "Exceptions: faltering company, unforeseeable business circumstances, natural disaster",
        ],
        "penalties": "Back pay + benefits for each day of violation, up to 60 days. Civil penalty up to $500/day to local government.",
    },
    "pump_act": {
        "name": "Providing Urgent Maternal Protections for Nursing Mothers Act (PUMP Act)",
        "citation": "29 U.S.C. § 218d",
        "agency": "Department of Labor (DOL)",
        "applies_to": "All employers (some exemptions for <50 employees if undue hardship)",
        "employee_threshold": 1,
        "topics": ["nursing", "lactation", "accommodation"],
        "key_provisions": [
            "Reasonable break time to express breast milk for up to 1 year after birth",
            "Private space (not a bathroom) shielded from view and free from intrusion",
            "Covers all employees (not just exempt as under prior law)",
            "Small employer exemption: <50 employees if compliance would impose undue hardship",
        ],
    },
    "pwfa": {
        "name": "Pregnant Workers Fairness Act (PWFA)",
        "citation": "42 U.S.C. §§ 2000gg et seq.",
        "agency": "Equal Employment Opportunity Commission (EEOC)",
        "applies_to": "Employers with 15+ employees",
        "employee_threshold": 15,
        "topics": ["pregnancy", "accommodation", "discrimination"],
        "key_provisions": [
            "Requires reasonable accommodations for known limitations related to pregnancy, childbirth, or related medical conditions",
            "Interactive process required (similar to ADA)",
            "Cannot require employee to take leave if another accommodation is available",
            "Covers temporary conditions: morning sickness, gestational diabetes, preeclampsia",
            "Cannot deny employment opportunities based on need for accommodation",
        ],
    },
    "userra": {
        "name": "Uniformed Services Employment and Reemployment Rights Act (USERRA)",
        "citation": "38 U.S.C. §§ 4301-4335",
        "agency": "Department of Labor (DOL), Veterans' Employment and Training Service",
        "applies_to": "All employers regardless of size",
        "employee_threshold": 1,
        "topics": ["military", "reemployment", "leave"],
        "key_provisions": [
            "Job protection for employees who serve in the military",
            "Up to 5 years cumulative military leave with reemployment rights",
            "Must be reemployed in position they would have attained (escalator principle)",
            "Cannot be discharged without cause for 1 year after reemployment (180 days if service < 181 days)",
            "Health insurance continuation during military leave (up to 24 months)",
            "No prior notice requirement (though notice is encouraged)",
        ],
    },
    "eppa": {
        "name": "Employee Polygraph Protection Act (EPPA)",
        "citation": "29 U.S.C. §§ 2001-2009",
        "agency": "Department of Labor (DOL)",
        "applies_to": "Most private employers",
        "employee_threshold": 1,
        "topics": ["polygraph", "lie_detector", "testing"],
        "key_provisions": [
            "Generally prohibits private employers from using lie detector tests",
            "Exceptions: pharmaceutical companies, security firms, ongoing investigations with reasonable suspicion",
            "Cannot discharge, discipline, or discriminate based on refusal to take polygraph",
        ],
    },
}


def search(query: str, topic: str = "") -> list[dict]:
    """Search federal laws by keyword and optional topic.

    Returns matching law entries sorted by relevance.
    """
    query_lower = query.lower()
    results = []

    for key, law in FEDERAL_LAWS.items():
        score = 0

        # Topic match
        if topic and topic.lower() in [t.lower() for t in law.get("topics", [])]:
            score += 10

        # Name match
        if query_lower in law["name"].lower():
            score += 8

        # Key match
        if query_lower in key:
            score += 5

        # Provision match
        for provision in law.get("key_provisions", []):
            if query_lower in provision.lower():
                score += 3
                break

        # Citation match
        if query_lower in law.get("citation", "").lower():
            score += 5

        if score > 0:
            results.append({**law, "_score": score, "_key": key})

    results.sort(key=lambda x: x["_score"], reverse=True)
    return results[:5]


def get_by_key(key: str) -> dict | None:
    """Get a specific law by its key."""
    return FEDERAL_LAWS.get(key)


def get_by_threshold(employee_count: int) -> list[dict]:
    """Get all laws that apply at or below the given employee count."""
    results = []
    for key, law in FEDERAL_LAWS.items():
        if law.get("employee_threshold", 0) <= employee_count:
            results.append({**law, "_key": key})
    results.sort(key=lambda x: x.get("employee_threshold", 0))
    return results
