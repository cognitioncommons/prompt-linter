"""Consistency rules - detect role mismatches and format inconsistencies."""

import re
from collections import Counter
from prompt_linter.linter import LintRule, LintResult, LintSeverity


class ConsistencyRules:
    """Rules for detecting consistency issues in prompts."""

    @classmethod
    def get_rules(cls) -> list[LintRule]:
        """Return all consistency rules."""
        return [
            LintRule(
                id="consistency/role-mismatch",
                name="Role Mismatch",
                description="Detects conflicting or inconsistent role definitions",
                severity=LintSeverity.ERROR,
                category="consistency",
                check=cls.check_role_mismatch,
            ),
            LintRule(
                id="consistency/format-inconsistency",
                name="Format Inconsistency",
                description="Detects inconsistent formatting patterns",
                severity=LintSeverity.WARNING,
                category="consistency",
                check=cls.check_format_inconsistency,
            ),
            LintRule(
                id="consistency/mixed-instructions",
                name="Mixed Instruction Styles",
                description="Detects mixing of imperative and descriptive instruction styles",
                severity=LintSeverity.INFO,
                category="consistency",
                check=cls.check_mixed_instructions,
            ),
            LintRule(
                id="consistency/contradictory-constraints",
                name="Contradictory Constraints",
                description="Detects potentially contradictory instructions",
                severity=LintSeverity.WARNING,
                category="consistency",
                check=cls.check_contradictory_constraints,
            ),
            LintRule(
                id="consistency/persona-drift",
                name="Persona Drift",
                description="Detects shifts in the defined persona or role",
                severity=LintSeverity.WARNING,
                category="consistency",
                check=cls.check_persona_drift,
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
    def check_role_mismatch(cls, prompt: str) -> list[LintResult]:
        """Check for conflicting role definitions."""
        results = []

        # Find all role definitions
        role_patterns = [
            (r'you\s+are\s+(?:a|an)\s+([a-zA-Z][a-zA-Z\s]{2,30}?)(?:\.|,|\n|$)', 'identity'),
            (r'act\s+(?:as|like)\s+(?:a|an)?\s*([a-zA-Z][a-zA-Z\s]{2,30}?)(?:\.|,|\n|$)', 'acting'),
            (r'pretend\s+(?:to\s+be|you\'re)\s+(?:a|an)?\s*([a-zA-Z][a-zA-Z\s]{2,30}?)(?:\.|,|\n|$)', 'pretending'),
            (r'your\s+role\s+is\s+(?:a|an|to\s+be)?\s*([a-zA-Z][a-zA-Z\s]{2,30}?)(?:\.|,|\n|$)', 'role'),
        ]

        roles_found = []
        for pattern, role_type in role_patterns:
            for match in re.finditer(pattern, prompt, re.IGNORECASE):
                role_name = match.group(1).strip().lower()
                position = match.start()
                roles_found.append((role_name, role_type, position))

        # Check for conflicting roles
        if len(roles_found) > 1:
            unique_roles = set(r[0] for r in roles_found)
            if len(unique_roles) > 1:
                # Multiple different roles defined
                first_role = roles_found[0]
                for role_name, role_type, position in roles_found[1:]:
                    if role_name != first_role[0]:
                        line, col = cls._find_line_and_column(prompt, position)
                        results.append(LintResult(
                            rule_id="consistency/role-mismatch",
                            severity=LintSeverity.ERROR,
                            message=f"Conflicting role definition: '{role_name}' vs earlier '{first_role[0]}'",
                            line=line,
                            column=col,
                            suggestion="Use a single, consistent role definition throughout the prompt",
                        ))

        return results

    @classmethod
    def check_format_inconsistency(cls, prompt: str) -> list[LintResult]:
        """Check for inconsistent formatting patterns."""
        results = []

        lines = prompt.split('\n')

        # Check for mixed bullet styles
        bullet_styles = []
        for i, line in enumerate(lines):
            stripped = line.lstrip()
            if stripped.startswith('- '):
                bullet_styles.append(('dash', i + 1))
            elif stripped.startswith('* '):
                bullet_styles.append(('asterisk', i + 1))
            elif stripped.startswith('+ '):
                bullet_styles.append(('plus', i + 1))
            elif re.match(r'^\d+\.\s', stripped):
                bullet_styles.append(('numbered', i + 1))
            elif re.match(r'^\d+\)\s', stripped):
                bullet_styles.append(('numbered_paren', i + 1))

        if bullet_styles:
            style_types = set(s[0] for s in bullet_styles)
            # Numbered and unnumbered is fine, but mixing unnumbered styles is inconsistent
            unnumbered = {s for s in style_types if s not in ('numbered', 'numbered_paren')}
            if len(unnumbered) > 1:
                results.append(LintResult(
                    rule_id="consistency/format-inconsistency",
                    severity=LintSeverity.WARNING,
                    message=f"Mixed bullet styles detected: {', '.join(sorted(unnumbered))}",
                    line=bullet_styles[0][1],
                    suggestion="Use a consistent bullet style throughout (recommend '-' for unordered lists)",
                ))

        # Check for mixed header styles
        header_styles = []
        for i, line in enumerate(lines):
            if re.match(r'^#+\s', line):
                header_styles.append(('markdown', i + 1))
            elif re.match(r'^[A-Z][^:]*:\s*$', line) and len(line) < 50:
                header_styles.append(('colon', i + 1))
            elif re.match(r'^[A-Z][A-Z\s]{2,}$', line):
                header_styles.append(('caps', i + 1))

        if header_styles:
            header_types = set(s[0] for s in header_styles)
            if len(header_types) > 1:
                results.append(LintResult(
                    rule_id="consistency/format-inconsistency",
                    severity=LintSeverity.INFO,
                    message=f"Mixed header styles detected: {', '.join(sorted(header_types))}",
                    line=header_styles[0][1],
                    suggestion="Use a consistent header style (recommend markdown # headers)",
                ))

        # Check for inconsistent indentation
        indents = []
        for i, line in enumerate(lines):
            if line and not line.isspace():
                leading_space = len(line) - len(line.lstrip())
                if leading_space > 0:
                    # Check if it's spaces or tabs
                    if line[0] == '\t':
                        indents.append(('tab', leading_space, i + 1))
                    else:
                        indents.append(('space', leading_space, i + 1))

        if indents:
            indent_types = set(i[0] for i in indents)
            if len(indent_types) > 1:
                results.append(LintResult(
                    rule_id="consistency/format-inconsistency",
                    severity=LintSeverity.WARNING,
                    message="Mixed tabs and spaces for indentation",
                    line=indents[0][2],
                    suggestion="Use consistent indentation (recommend spaces)",
                ))

        return results

    @classmethod
    def check_mixed_instructions(cls, prompt: str) -> list[LintResult]:
        """Check for mixing imperative and descriptive instruction styles."""
        results = []

        sentences = re.split(r'(?<=[.!?])\s+', prompt)

        imperative_count = 0
        descriptive_count = 0
        first_imperative = None
        first_descriptive = None

        imperative_starters = [
            r'^(?:please\s+)?(?:do|make|create|write|generate|provide|list|explain|analyze|summarize|describe|ensure|always|never|use|avoid|include)',
            r'^(?:you\s+)?(?:should|must|need\s+to|have\s+to)',
        ]

        descriptive_starters = [
            r'^(?:the\s+(?:assistant|model|ai)|you)\s+(?:will|would|is\s+expected\s+to)',
            r'^(?:this\s+)?(?:prompt|task|instruction)',
            r'^(?:your\s+(?:task|job|goal|role)\s+is)',
        ]

        for i, sentence in enumerate(sentences):
            sentence_stripped = sentence.strip()
            if not sentence_stripped:
                continue

            is_imperative = any(re.match(p, sentence_stripped, re.IGNORECASE) for p in imperative_starters)
            is_descriptive = any(re.match(p, sentence_stripped, re.IGNORECASE) for p in descriptive_starters)

            if is_imperative:
                imperative_count += 1
                if first_imperative is None:
                    first_imperative = sentence_stripped[:50]
            elif is_descriptive:
                descriptive_count += 1
                if first_descriptive is None:
                    first_descriptive = sentence_stripped[:50]

        if imperative_count > 0 and descriptive_count > 0:
            results.append(LintResult(
                rule_id="consistency/mixed-instructions",
                severity=LintSeverity.INFO,
                message=f"Mixed instruction styles: {imperative_count} imperative, {descriptive_count} descriptive",
                line=1,
                suggestion="Choose one style: imperative ('Do X') or descriptive ('You will X') and use consistently",
            ))

        return results

    @classmethod
    def check_contradictory_constraints(cls, prompt: str) -> list[LintResult]:
        """Check for potentially contradictory instructions."""
        results = []

        # Pairs of potentially contradictory patterns (simple patterns without backreferences)
        simple_contradictions = [
            (r'\b(?:be\s+)?(?:brief|concise|short)\b', r'\b(?:be\s+)?(?:detailed|comprehensive|thorough|exhaustive)\b',
             "brevity", "detail"),
            (r'\b(?:be\s+)?(?:formal|professional)\b', r'\b(?:be\s+)?(?:casual|informal|friendly|conversational)\b',
             "formal tone", "casual tone"),
            (r'\b(?:be\s+)?(?:creative|imaginative)\b', r'\b(?:be\s+)?(?:factual|accurate|precise|exact)\b',
             "creativity", "factual accuracy"),
        ]

        for pattern1, pattern2, desc1, desc2 in simple_contradictions:
            matches1 = list(re.finditer(pattern1, prompt, re.IGNORECASE))
            matches2 = list(re.finditer(pattern2, prompt, re.IGNORECASE))

            if matches1 and matches2:
                line, col = cls._find_line_and_column(prompt, matches2[0].start())
                results.append(LintResult(
                    rule_id="consistency/contradictory-constraints",
                    severity=LintSeverity.WARNING,
                    message=f"Potentially contradictory constraints: {desc1} vs {desc2}",
                    line=line,
                    column=col,
                    suggestion="Clarify which constraint takes priority or reconcile the contradiction",
                ))

        # Check for "always X" / "never X" contradictions
        always_matches = list(re.finditer(r'\balways\s+(\w+)\b', prompt, re.IGNORECASE))
        never_matches = list(re.finditer(r'\bnever\s+(\w+)\b', prompt, re.IGNORECASE))

        if always_matches and never_matches:
            always_words = {m.group(1).lower(): m for m in always_matches}
            never_words = {m.group(1).lower(): m for m in never_matches}
            contradicted = set(always_words.keys()) & set(never_words.keys())

            for word in contradicted:
                match = never_words[word]
                line, col = cls._find_line_and_column(prompt, match.start())
                results.append(LintResult(
                    rule_id="consistency/contradictory-constraints",
                    severity=LintSeverity.WARNING,
                    message=f"Contradictory constraints: 'always {word}' vs 'never {word}'",
                    line=line,
                    column=col,
                    suggestion="Remove one of the contradictory instructions",
                ))

        return results

    @classmethod
    def check_persona_drift(cls, prompt: str) -> list[LintResult]:
        """Check for shifts in the defined persona."""
        results = []

        # Find persona markers
        persona_patterns = [
            (r'\byou\s+are\b', 'second person'),
            (r'\bthe\s+assistant\b', 'third person'),
            (r'\bI\s+am\b', 'first person'),
            (r'\bwe\s+are\b', 'first person plural'),
        ]

        persona_uses = []
        for pattern, perspective in persona_patterns:
            for match in re.finditer(pattern, prompt, re.IGNORECASE):
                persona_uses.append((perspective, match.start(), match.group()))

        # Sort by position
        persona_uses.sort(key=lambda x: x[1])

        if persona_uses:
            perspectives = [p[0] for p in persona_uses]
            unique_perspectives = set(perspectives)

            # First and second person can mix (you are... I want you to...)
            # But third person shouldn't mix with second person in role definition
            if 'third person' in unique_perspectives and 'second person' in unique_perspectives:
                # Find where third person appears
                for perspective, position, text in persona_uses:
                    if perspective == 'third person':
                        line, col = cls._find_line_and_column(prompt, position)
                        results.append(LintResult(
                            rule_id="consistency/persona-drift",
                            severity=LintSeverity.WARNING,
                            message=f"Persona drift detected: mixing 'you are' with 'the assistant'",
                            line=line,
                            column=col,
                            suggestion="Use consistent persona reference (recommend 'you are' for direct address)",
                        ))
                        break

        # Check for role changes mid-prompt
        role_definitions = list(re.finditer(
            r'(?:you\s+are|act\s+as|pretend\s+to\s+be)\s+(?:a|an)?\s*([a-zA-Z][a-zA-Z\s]{2,30}?)(?:\.|,|\n)',
            prompt, re.IGNORECASE
        ))

        if len(role_definitions) > 1:
            roles = [m.group(1).strip().lower() for m in role_definitions]
            if len(set(roles)) > 1:
                # Multiple different roles - already caught by role-mismatch
                # But check if they're sequential (valid) vs scattered (drift)
                first_role_end = role_definitions[0].end()
                for i, match in enumerate(role_definitions[1:], 1):
                    # If there's substantial text between role definitions, it's drift
                    text_between = prompt[role_definitions[i-1].end():match.start()]
                    if len(text_between.strip()) > 100:
                        line, col = cls._find_line_and_column(prompt, match.start())
                        results.append(LintResult(
                            rule_id="consistency/persona-drift",
                            severity=LintSeverity.WARNING,
                            message="Role redefinition found after substantial prompt content",
                            line=line,
                            column=col,
                            suggestion="Define the role once at the beginning; use role reinforcement sparingly",
                        ))
                        break

        return results
