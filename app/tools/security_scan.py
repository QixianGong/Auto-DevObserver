import logging
import re

logger = logging.getLogger("auto_devobserver.tools.security_scan")

SECURITY_RULES = [
    {
        "id": "SEC-001",
        "name": "Missing backend input validation",
        "pattern": r"(request\.(form|json|args|data|body)|params\[|query\[)",
        "context_check": lambda diff, match_pos: _check_validation_present(diff, match_pos),
        "severity": "HIGH",
        "description": "Input received from request without visible backend validation. "
                       "Risk: frontend-only validation can be bypassed by attackers.",
    },
    {
        "id": "SEC-002",
        "name": "Potential SQL injection",
        "pattern": r"(execute\(|cursor\.|query\(|raw\()",
        "context_check": lambda diff, match_pos: _check_parameterized(diff, match_pos),
        "severity": "CRITICAL",
        "description": "Raw SQL execution detected. Ensure parameterized queries are used.",
    },
    {
        "id": "SEC-003",
        "name": "Potential command injection",
        "pattern": r"(os\.system\(|subprocess\.(call|run|Popen)\(|eval\(|exec\()",
        "context_check": None,
        "severity": "CRITICAL",
        "description": "Dynamic code or command execution detected. "
                       "Ensure all inputs are sanitized and avoid shell=True.",
    },
    {
        "id": "SEC-004",
        "name": "Potential XSS via unescaped output",
        "pattern": r"(innerHTML|dangerouslySetInnerHTML|v-html|\|safe|\{\!\!)",
        "context_check": None,
        "severity": "HIGH",
        "description": "Unescaped HTML rendering detected. Ensure output is properly sanitized.",
    },
    {
        "id": "SEC-005",
        "name": "Hardcoded secrets or credentials",
        "pattern": r"(password\s*=\s*['\"][^'\"]+['\"]|api_key\s*=\s*['\"][^'\"]+['\"]|secret\s*=\s*['\"][^'\"]+['\"])",
        "context_check": None,
        "severity": "CRITICAL",
        "description": "Hardcoded credentials detected. Use environment variables instead.",
    },
    {
        "id": "SEC-006",
        "name": "Missing authorization check",
        "pattern": r"(def\s+(create|update|delete|admin|manage))",
        "context_check": lambda diff, match_pos: _check_auth_decorator(diff, match_pos),
        "severity": "HIGH",
        "description": "Write/admin endpoint may lack authorization decorator. "
                       "Risk: privilege escalation via missing access control.",
    },
]


def _check_validation_present(diff: str, match_pos: int) -> bool:
    context_window = diff[max(0, match_pos - 500) : match_pos + 500]
    validation_indicators = [
        r"(validate|validator|sanitize|escape|is_valid|required|max_length|min_length|range|assert|raise\s+HTTPException|raise\s+ValueError)",
    ]
    for pattern in validation_indicators:
        if re.search(pattern, context_window, re.IGNORECASE):
            return True
    return False


def _check_parameterized(diff: str, match_pos: int) -> bool:
    context_window = diff[max(0, match_pos - 300) : match_pos + 300]
    if re.search(r"(%s|\?|:\w+|params=|param|bind)", context_window):
        return True
    return False


def _check_auth_decorator(diff: str, match_pos: int) -> bool:
    context_before = diff[max(0, match_pos - 500) : match_pos]
    auth_patterns = [
        r"@login_required", r"@auth", r"@permission", r"@requires",
        r"@jwt_required", r"@token_required", r"Depends\(get_current_user\)",
        r"permission_classes", r"IsAuthenticated",
    ]
    for pattern in auth_patterns:
        if re.search(pattern, context_before, re.IGNORECASE):
            return True
    return False


def apply_security_rules(diff_content: str) -> list[str]:
    findings = []

    for rule in SECURITY_RULES:
        matches = list(re.finditer(rule["pattern"], diff_content, re.IGNORECASE))
        for match in matches:
            is_vulnerable = True
            if rule["context_check"]:
                is_vulnerable = not rule["context_check"](diff_content, match.start())

            if is_vulnerable:
                line_num = diff_content[: match.start()].count("\n") + 1
                findings.append(
                    f"[{rule['severity']}] {rule['id']} - {rule['name']} "
                    f"(near line ~{line_num}): {rule['description']}"
                )

    logger.info("Security scan complete: %d findings", len(findings))
    return findings
