"""Static reference data exposed via GET /api/v1/email-template/config so consuming
teams can build their own UI (dropdowns, button groups, etc.) without hardcoding these
values on their side.
"""

SCENARIOS = [
    {"id": "password-reset", "label": "Password Reset Request"},
    {"id": "payroll-issue", "label": "Payroll Details Update"},
    {"id": "it-alert", "label": "IT Security Alert"},
    {"id": "hr-policy", "label": "HR Policy Signature"},
    {"id": "invoice", "label": "Unpaid Invoice"},
    {"id": "custom", "label": "Custom Scenario"},
]
SCENARIO_IDS = {s["id"] for s in SCENARIOS}

TONES = ["Urgent", "Professional", "Casual", "Alarmist", "Helpful"]

LANGUAGES = [
    {"id": "english", "label": "English"},
    {"id": "arabic", "label": "Arabic"},
    {"id": "bilingual", "label": "Bilingual (En/Ar)"},
]
LANGUAGE_IDS = {l["id"] for l in LANGUAGES}

DESIGN_STYLES = [
    {"id": "simple", "label": "Simple", "description": "Clean, minimal design with basic layout"},
    {"id": "professional", "label": "Professional", "description": "Corporate standard with structured layout"},
    {"id": "sophisticated", "label": "Sophisticated", "description": "Premium design with gradients, overlays, and complex layouts"},
    {"id": "modern", "label": "Modern", "description": "Contemporary design with bold visuals and creative layouts"},
    {"id": "premium", "label": "Premium", "description": "Luxury design with rich graphics and sophisticated styling"},
]
DESIGN_STYLE_IDS = {s["id"] for s in DESIGN_STYLES}

DESIGN_COMPLEXITY = [
    {"id": "minimal", "label": "Minimal", "level": 1},
    {"id": "standard", "label": "Standard", "level": 2},
    {"id": "enhanced", "label": "Enhanced", "level": 3},
    {"id": "advanced", "label": "Advanced", "level": 4},
    {"id": "premium", "label": "Premium", "level": 5},
]
DESIGN_COMPLEXITY_IDS = {c["id"] for c in DESIGN_COMPLEXITY}
