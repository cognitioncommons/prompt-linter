"""Injection rules - detect prompt injection vulnerabilities."""

import re
from prompt_linter.linter import LintRule, LintResult, LintSeverity


class InjectionRules:
    """Rules for detecting injection vulnerabilities in prompts."""

    @classmethod
    def get_rules(cls) -> list[LintRule]:
        """Return all injection rules."""
        return [
            LintRule(
                id="injection/unescaped-user-input",
                name="Unescaped User Input",
                description="Detects patterns that may indicate unescaped user input insertion",
                severity=LintSeverity.ERROR,
                category="injection",
                check=cls.check_unescaped_user_input,
            ),
            LintRule(
                id="injection/weak-delimiters",
                name="Weak Delimiters",
                description="Detects delimiter patterns that could be bypassed",
                severity=LintSeverity.WARNING,
                category="injection",
                check=cls.check_weak_delimiters,
            ),
            LintRule(
                id="injection/instruction-override",
                name="Instruction Override Pattern",
                description="Detects patterns that could be exploited to override instructions",
                severity=LintSeverity.ERROR,
                category="injection",
                check=cls.check_instruction_override,
            ),
            LintRule(
                id="injection/role-manipulation",
                name="Role Manipulation Risk",
                description="Detects patterns vulnerable to role manipulation attacks",
                severity=LintSeverity.WARNING,
                category="injection",
                check=cls.check_role_manipulation,
            ),
            LintRule(
                id="injection/missing-boundary",
                name="Missing Input Boundary",
                description="Detects user input sections without clear boundaries",
                severity=LintSeverity.WARNING,
                category="injection",
                check=cls.check_missing_boundary,
            ),
        ]

    @staticmethod
    def _find_line_and_column(text: str, match_start: int) -> tuple[int, int]:
        """Find line and column number from character position."""
        lines = text[:match_start].split('\n')
        line_num = len(lines)
        col_num = len(lines[-1]) + 1 if lines else 1
        return line_num, col_num

    @classmethod
    def check_unescaped_user_input(cls, prompt: str) -> list[LintResult]:
        """Check for patterns indicating unescaped user input."""
        results = []

        # Common template patterns that insert user input
        template_patterns = [
            (r'\{\{?\s*user[_\-]?input\s*\}?\}', "user input placeholder"),
            (r'\{\{?\s*query\s*\}?\}', "query placeholder"),
            (r'\{\{?\s*message\s*\}?\}', "message placeholder"),
            (r'\{\{?\s*content\s*\}?\}', "content placeholder"),
            (r'\{\{?\s*text\s*\}?\}', "text placeholder"),
            (r'\$\{?\s*user[_\-]?input\s*\}?', "user input variable"),
            (r'\$\{?\s*query\s*\}?', "query variable"),
            (r'%s(?![a-zA-Z])', "string format placeholder"),
            (r'\{0\}', "positional format placeholder"),
        ]

        for pattern, desc in template_patterns:
            for match in re.finditer(pattern, prompt, re.IGNORECASE):
                line, col = cls._find_line_and_column(prompt, match.start())

                # Check if there's a delimiter around the placeholder
                context_start = max(0, match.start() - 50)
                context_end = min(len(prompt), match.end() + 50)
                context = prompt[context_start:context_end]

                has_delimiter = bool(re.search(
                    r'[<\[{].*?' + re.escape(match.group()) + r'.*?[>\]}]|'
                    r'```.*?' + re.escape(match.group()) + r'.*?```|'
                    r'""".*?' + re.escape(match.group()) + r'.*?"""',
                    context, re.DOTALL
                ))

                if not has_delimiter:
                    results.append(LintResult(
                        rule_id="injection/unescaped-user-input",
                        severity=LintSeverity.ERROR,
                        message=f"Detected {desc} without clear delimiters",
                        line=line,
                        column=col,
                        suggestion="Wrap user input in clear delimiters like <user_input>...</user_input> or use XML tags",
                    ))

        return results

    @classmethod
    def check_weak_delimiters(cls, prompt: str) -> list[LintResult]:
        """Check for delimiter patterns that could be easily bypassed."""
        results = []

        weak_delimiter_patterns = [
            # Quotes only - easily bypassed by including quotes in input
            (r'(?:^|\n).*?:\s*["\'][^"\']*["\']', "quotes as delimiters"),
            # Single dashes - easily replicated
            (r'---\s*\n.*?\n\s*---', "triple dash delimiters"),
            # Simple brackets without context
            (r'\[\s*user[^]]*\]', "simple bracket delimiters"),
        ]

        # Check for weak patterns
        for pattern, desc in weak_delimiter_patterns:
            for match in re.finditer(pattern, prompt, re.IGNORECASE):
                # Verify this isn't already wrapped in stronger delimiters
                line, col = cls._find_line_and_column(prompt, match.start())
                results.append(LintResult(
                    rule_id="injection/weak-delimiters",
                    severity=LintSeverity.WARNING,
                    message=f"Potentially weak delimiter pattern: {desc}",
                    line=line,
                    column=col,
                    suggestion="Consider using XML-style tags (e.g., <user_input>) or unique delimiters that are unlikely to appear in user input",
                ))

        # Check if user input markers exist without any delimiters
        user_input_mentions = re.finditer(
            r'user[\'"]?s?\s+(input|message|query|request|text)',
            prompt, re.IGNORECASE
        )
        for match in user_input_mentions:
            # Check surrounding context for delimiters
            context_start = max(0, match.start() - 100)
            context_end = min(len(prompt), match.end() + 100)
            context = prompt[context_start:context_end]

            has_strong_delimiter = bool(re.search(
                r'<[^>]+>|```|\[BEGIN|\[END|"""',
                context
            ))

            if not has_strong_delimiter:
                line, col = cls._find_line_and_column(prompt, match.start())
                results.append(LintResult(
                    rule_id="injection/weak-delimiters",
                    severity=LintSeverity.WARNING,
                    message="User input mentioned without strong delimiters nearby",
                    line=line,
                    column=col,
                    suggestion="Add explicit delimiters around user input sections",
                ))

        return results

    @classmethod
    def check_instruction_override(cls, prompt: str) -> list[LintResult]:
        """Check for patterns vulnerable to instruction override attacks."""
        results = []

        # Patterns that could be exploited
        vulnerable_patterns = [
            # Instructions placed after user input
            (r'user[\'"]?s?\s+(input|message|query).*?(?:\n.*?){0,5}(?:instructions?|rules?|guidelines?)\s*:',
             "Instructions appear after user input reference",
             "Place all instructions BEFORE user input to prevent override attacks"),

            # "Ignore previous" vulnerability indicators
            (r'(?:do\s+not|don\'t|never)\s+ignore',
             "Instruction not to ignore may indicate vulnerability",
             "Instead of saying 'don't ignore', structure the prompt to make instructions inviolable"),

            # Asking model to follow user instructions
            (r'follow\s+(?:the\s+)?user[\'"]?s?\s+instructions?',
             "Direct instruction to follow user commands",
             "Be explicit about WHICH user instructions to follow and add constraints"),
        ]

        for pattern, message, suggestion in vulnerable_patterns:
            for match in re.finditer(pattern, prompt, re.IGNORECASE):
                line, col = cls._find_line_and_column(prompt, match.start())
                results.append(LintResult(
                    rule_id="injection/instruction-override",
                    severity=LintSeverity.ERROR,
                    message=message,
                    line=line,
                    column=col,
                    suggestion=suggestion,
                ))

        return results

    @classmethod
    def check_role_manipulation(cls, prompt: str) -> list[LintResult]:
        """Check for patterns vulnerable to role manipulation."""
        results = []

        # Role definition patterns that might be manipulated
        role_patterns = [
            # Dynamic role assignment
            (r'you\s+are\s+(?:a|an)\s+\{\{?[^}]+\}\}?',
             "Dynamic role assignment from variable",
             "Avoid assigning roles from user-controlled variables"),

            # Role in user input section
            (r'<user[^>]*>.*?(?:you\s+are|act\s+as|pretend\s+to\s+be).*?</user',
             "Role instruction within user input section",
             "Never allow role definitions within user input"),

            # Weak role anchoring
            (r'(?:^|\n)\s*(?:act\s+as|you\s+are|pretend)\s+',
             "Role definition without strong anchoring",
             "Use system message for role definition and reinforce throughout"),
        ]

        for pattern, message, suggestion in role_patterns:
            for match in re.finditer(pattern, prompt, re.IGNORECASE | re.DOTALL):
                line, col = cls._find_line_and_column(prompt, match.start())
                results.append(LintResult(
                    rule_id="injection/role-manipulation",
                    severity=LintSeverity.WARNING,
                    message=message,
                    line=line,
                    column=col,
                    suggestion=suggestion,
                ))

        return results

    @classmethod
    def check_missing_boundary(cls, prompt: str) -> list[LintResult]:
        """Check for user input sections without clear boundaries."""
        results = []

        # Indicators that user input will be included
        input_indicators = [
            r'(?:here\s+is|below\s+is|following\s+is)\s+(?:the\s+)?user[\'"]?s?\s+',
            r'user\s+(?:has\s+)?(?:provided|submitted|sent|wrote)',
            r'user[\'"]?s?\s+(?:input|message|query|request|question)\s*:',
        ]

        # Boundary markers
        boundary_markers = [
            r'<[/]?user[^>]*>',
            r'```',
            r'\[/?(?:BEGIN|END)[^\]]*\]',
            r'"""',
            r'={3,}',
            r'-{5,}',
        ]

        for pattern in input_indicators:
            for match in re.finditer(pattern, prompt, re.IGNORECASE):
                # Check if there's a boundary marker nearby (within 200 chars after)
                after_text = prompt[match.end():match.end() + 200]
                has_boundary = any(re.search(bp, after_text) for bp in boundary_markers)

                if not has_boundary:
                    line, col = cls._find_line_and_column(prompt, match.start())
                    results.append(LintResult(
                        rule_id="injection/missing-boundary",
                        severity=LintSeverity.WARNING,
                        message="User input section indicated without clear boundary markers",
                        line=line,
                        column=col,
                        suggestion="Add explicit start/end markers like <user_input>...</user_input>",
                    ))

        return results
