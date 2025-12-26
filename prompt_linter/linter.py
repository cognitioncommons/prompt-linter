"""Core linting engine for prompt analysis."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional
import re


class LintSeverity(Enum):
    """Severity levels for lint results."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class LintResult:
    """Result of a single lint check."""
    rule_id: str
    severity: LintSeverity
    message: str
    line: Optional[int] = None
    column: Optional[int] = None
    suggestion: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
            "line": self.line,
            "column": self.column,
            "suggestion": self.suggestion,
        }


@dataclass
class LintRule:
    """Definition of a lint rule."""
    id: str
    name: str
    description: str
    severity: LintSeverity
    category: str
    check: Callable[[str], list[LintResult]]
    enabled: bool = True

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "severity": self.severity.value,
            "category": self.category,
            "enabled": self.enabled,
        }


class PromptLinter:
    """Main linting engine for analyzing prompts."""

    def __init__(self):
        self._rules: dict[str, LintRule] = {}
        self._load_builtin_rules()

    def _load_builtin_rules(self) -> None:
        """Load all built-in rules from rule modules."""
        from prompt_linter.rules.clarity import ClarityRules
        from prompt_linter.rules.injection import InjectionRules
        from prompt_linter.rules.consistency import ConsistencyRules

        for rule_class in [ClarityRules, InjectionRules, ConsistencyRules]:
            for rule in rule_class.get_rules():
                self.register_rule(rule)

    def register_rule(self, rule: LintRule) -> None:
        """Register a new lint rule."""
        self._rules[rule.id] = rule

    def disable_rule(self, rule_id: str) -> None:
        """Disable a rule by ID."""
        if rule_id in self._rules:
            self._rules[rule_id].enabled = False

    def enable_rule(self, rule_id: str) -> None:
        """Enable a rule by ID."""
        if rule_id in self._rules:
            self._rules[rule_id].enabled = True

    def get_rules(self) -> list[LintRule]:
        """Get all registered rules."""
        return list(self._rules.values())

    def get_rule(self, rule_id: str) -> Optional[LintRule]:
        """Get a specific rule by ID."""
        return self._rules.get(rule_id)

    def lint(self, prompt: str, disabled_rules: Optional[list[str]] = None) -> list[LintResult]:
        """
        Lint a prompt and return all findings.

        Args:
            prompt: The prompt text to analyze
            disabled_rules: List of rule IDs to skip

        Returns:
            List of LintResult objects
        """
        disabled_rules = disabled_rules or []
        results = []

        for rule_id, rule in self._rules.items():
            if not rule.enabled or rule_id in disabled_rules:
                continue

            try:
                findings = rule.check(prompt)
                results.extend(findings)
            except Exception as e:
                results.append(LintResult(
                    rule_id=rule_id,
                    severity=LintSeverity.ERROR,
                    message=f"Rule execution failed: {str(e)}",
                ))

        return sorted(results, key=lambda r: (
            r.line or 0,
            r.column or 0,
            r.severity.value,
        ))

    def lint_file(self, filepath: str, disabled_rules: Optional[list[str]] = None) -> list[LintResult]:
        """
        Lint a prompt file.

        Args:
            filepath: Path to the prompt file
            disabled_rules: List of rule IDs to skip

        Returns:
            List of LintResult objects
        """
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        return self.lint(content, disabled_rules)

    def format_results(self, results: list[LintResult], format: str = "text") -> str:
        """
        Format lint results for output.

        Args:
            results: List of LintResult objects
            format: Output format ('text', 'json', 'compact')

        Returns:
            Formatted string
        """
        if format == "json":
            import json
            return json.dumps([r.to_dict() for r in results], indent=2)

        if format == "compact":
            lines = []
            for r in results:
                loc = f"{r.line}:{r.column}" if r.line else "-"
                lines.append(f"{loc} [{r.severity.value}] {r.rule_id}: {r.message}")
            return "\n".join(lines)

        # Default text format
        lines = []
        for r in results:
            severity_icon = {
                LintSeverity.ERROR: "X",
                LintSeverity.WARNING: "!",
                LintSeverity.INFO: "i",
            }.get(r.severity, "?")

            location = ""
            if r.line:
                location = f" (line {r.line}"
                if r.column:
                    location += f", col {r.column}"
                location += ")"

            lines.append(f"[{severity_icon}] {r.rule_id}{location}")
            lines.append(f"    {r.message}")
            if r.suggestion:
                lines.append(f"    Suggestion: {r.suggestion}")
            lines.append("")

        return "\n".join(lines)
