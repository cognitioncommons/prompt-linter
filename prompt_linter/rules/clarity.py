"""Clarity rules - detect vague instructions and missing context."""

import re
from typing import Optional
from prompt_linter.linter import LintRule, LintResult, LintSeverity


class ClarityRules:
    """Rules for detecting clarity issues in prompts."""

    @classmethod
    def get_rules(cls) -> list[LintRule]:
        """Return all clarity rules."""
        return [
            LintRule(
                id="clarity/vague-instruction",
                name="Vague Instruction",
                description="Detects vague or ambiguous instructions that lack specificity",
                severity=LintSeverity.WARNING,
                category="clarity",
                check=cls.check_vague_instructions,
            ),
            LintRule(
                id="clarity/missing-context",
                name="Missing Context",
                description="Detects prompts that lack necessary context or background",
                severity=LintSeverity.WARNING,
                category="clarity",
                check=cls.check_missing_context,
            ),
            LintRule(
                id="clarity/unclear-output-format",
                name="Unclear Output Format",
                description="Detects when output format expectations are not specified",
                severity=LintSeverity.INFO,
                category="clarity",
                check=cls.check_unclear_output_format,
            ),
            LintRule(
                id="clarity/ambiguous-pronoun",
                name="Ambiguous Pronoun",
                description="Detects ambiguous pronouns that could cause confusion",
                severity=LintSeverity.INFO,
                category="clarity",
                check=cls.check_ambiguous_pronouns,
            ),
            LintRule(
                id="clarity/missing-examples",
                name="Missing Examples",
                description="Suggests adding examples for complex tasks",
                severity=LintSeverity.INFO,
                category="clarity",
                check=cls.check_missing_examples,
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
    def check_vague_instructions(cls, prompt: str) -> list[LintResult]:
        """Check for vague or ambiguous instructions."""
        results = []

        vague_patterns = [
            (r'\bdo\s+your\s+best\b', "do your best", "Specify exact criteria for success"),
            (r'\bdo\s+a\s+good\s+job\b', "do a good job", "Define what 'good' means in this context"),
            (r'\btry\s+to\b', "try to", "Be direct - say 'do' instead of 'try to'"),
            (r'\bmaybe\b', "maybe", "Be decisive about what you want"),
            (r'\bsomething\s+like\b', "something like", "Provide specific examples or requirements"),
            (r'\bwhatever\s+you\s+think\b', "whatever you think", "Provide specific guidance or constraints"),
            (r'\bjust\s+be\s+creative\b', "just be creative", "Specify the type of creativity or style expected"),
            (r'\bmake\s+it\s+good\b', "make it good", "Define quality criteria"),
            (r'\bmake\s+it\s+nice\b', "make it nice", "Specify aesthetic or quality requirements"),
            (r'\bdo\s+something\b', "do something", "Specify exactly what action to take"),
            (r'\bfigure\s+it\s+out\b', "figure it out", "Provide necessary context or constraints"),
            (r'\byou\s+know\s+what\s+I\s+mean\b', "you know what I mean", "Be explicit about your requirements"),
            (r'\betc\.?\b', "etc", "List all relevant items explicitly"),
            (r'\band\s+so\s+on\b', "and so on", "Complete the list explicitly"),
            (r'\bstuff\s+like\s+that\b', "stuff like that", "Be specific about what you mean"),
        ]

        for pattern, phrase, suggestion in vague_patterns:
            for match in re.finditer(pattern, prompt, re.IGNORECASE):
                line, col = cls._find_line_and_column(prompt, match.start())
                results.append(LintResult(
                    rule_id="clarity/vague-instruction",
                    severity=LintSeverity.WARNING,
                    message=f"Vague instruction detected: '{phrase}'",
                    line=line,
                    column=col,
                    suggestion=suggestion,
                ))

        return results

    @classmethod
    def check_missing_context(cls, prompt: str) -> list[LintResult]:
        """Check for prompts that may be missing necessary context."""
        results = []
        prompt_lower = prompt.lower()

        # Check for very short prompts
        word_count = len(prompt.split())
        if word_count < 10 and len(prompt) > 0:
            results.append(LintResult(
                rule_id="clarity/missing-context",
                severity=LintSeverity.WARNING,
                message="Prompt is very short and may lack necessary context",
                line=1,
                suggestion="Consider adding background information, constraints, or examples",
            ))

        # Check for task requests without context
        task_indicators = [
            r'\b(write|create|generate|build|make)\s+a\b',
            r'\b(analyze|review|evaluate|assess)\b',
            r'\b(summarize|explain|describe)\b',
        ]

        context_indicators = [
            r'\bcontext\b', r'\bbackground\b', r'\bpurpose\b',
            r'\baudience\b', r'\bgoal\b', r'\bobjective\b',
            r'\brequirement\b', r'\bconstraint\b', r'\bexample\b',
        ]

        has_task = any(re.search(p, prompt_lower) for p in task_indicators)
        has_context = any(re.search(p, prompt_lower) for p in context_indicators)

        if has_task and not has_context and word_count < 30:
            results.append(LintResult(
                rule_id="clarity/missing-context",
                severity=LintSeverity.INFO,
                message="Task request detected without explicit context markers",
                line=1,
                suggestion="Consider specifying: purpose, audience, constraints, or desired outcome",
            ))

        # Check for references to external content without inclusion
        external_refs = [
            (r'\bthe\s+(above|following|below)\b', "reference to external content"),
            (r'\bthis\s+(code|text|document|file)\b', "reference to unspecified content"),
            (r'\bmy\s+(code|text|document|file)\b', "reference to external content"),
        ]

        for pattern, ref_type in external_refs:
            if re.search(pattern, prompt_lower):
                # Check if there's actual content (code blocks, quotes, etc.)
                has_content = bool(re.search(r'```|\n\n.{50,}|"[^"]{20,}"', prompt))
                if not has_content:
                    results.append(LintResult(
                        rule_id="clarity/missing-context",
                        severity=LintSeverity.WARNING,
                        message=f"Detected {ref_type} but content may not be included",
                        line=1,
                        suggestion="Ensure referenced content is included in the prompt",
                    ))
                break

        return results

    @classmethod
    def check_unclear_output_format(cls, prompt: str) -> list[LintResult]:
        """Check if output format expectations are specified."""
        results = []
        prompt_lower = prompt.lower()

        # Format specification indicators
        format_indicators = [
            r'\b(json|xml|yaml|csv|markdown|html)\b',
            r'\bformat\b',
            r'\bstructure\b',
            r'\boutput\s+as\b',
            r'\breturn\s+as\b',
            r'\bin\s+the\s+form\s+of\b',
            r'\blist\b',
            r'\btable\b',
            r'\bbullet\s*points?\b',
            r'\bnumbered\b',
        ]

        # Task indicators that usually need format specification
        format_needed = [
            r'\b(write|create|generate|produce)\b',
            r'\b(list|enumerate|outline)\b',
            r'\bsummarize\b',
            r'\bexplain\b',
        ]

        has_task_needing_format = any(re.search(p, prompt_lower) for p in format_needed)
        has_format_spec = any(re.search(p, prompt_lower) for p in format_indicators)

        if has_task_needing_format and not has_format_spec:
            results.append(LintResult(
                rule_id="clarity/unclear-output-format",
                severity=LintSeverity.INFO,
                message="Output format is not explicitly specified",
                line=1,
                suggestion="Consider specifying desired format (e.g., JSON, bullet points, paragraph)",
            ))

        return results

    @classmethod
    def check_ambiguous_pronouns(cls, prompt: str) -> list[LintResult]:
        """Check for ambiguous pronoun usage."""
        results = []

        # Check for 'it' without clear antecedent
        sentences = re.split(r'[.!?]\s+', prompt)

        for i, sentence in enumerate(sentences):
            # Look for 'it' at the start of a sentence that's not clearly defined
            if re.match(r'^\s*it\s+', sentence, re.IGNORECASE):
                # Check if previous sentence establishes clear subject
                if i == 0:
                    line, col = cls._find_line_and_column(prompt, 0)
                    results.append(LintResult(
                        rule_id="clarity/ambiguous-pronoun",
                        severity=LintSeverity.INFO,
                        message="Sentence starts with 'it' without established antecedent",
                        line=line,
                        column=col,
                        suggestion="Consider naming the subject explicitly",
                    ))

            # Check for 'they' without plural antecedent
            if re.search(r'\bthey\b', sentence, re.IGNORECASE):
                if i == 0 and not re.search(r'\b\w+s\b', sentence):
                    match = re.search(r'\bthey\b', sentence, re.IGNORECASE)
                    if match:
                        pos = prompt.find(sentence) + match.start()
                        line, col = cls._find_line_and_column(prompt, pos)
                        results.append(LintResult(
                            rule_id="clarity/ambiguous-pronoun",
                            severity=LintSeverity.INFO,
                            message="Pronoun 'they' used without clear plural antecedent",
                            line=line,
                            column=col,
                            suggestion="Specify who or what 'they' refers to",
                        ))

        return results

    @classmethod
    def check_missing_examples(cls, prompt: str) -> list[LintResult]:
        """Check if examples might be beneficial for complex tasks."""
        results = []
        prompt_lower = prompt.lower()

        # Indicators of complex tasks that benefit from examples
        complex_task_indicators = [
            r'\bconvert\b.*\bto\b',
            r'\btransform\b',
            r'\brewrite\b',
            r'\btranslate\b',
            r'\bformat\b.*\bas\b',
            r'\bclassify\b',
            r'\bcategorize\b',
            r'\bextract\b.*\bfrom\b',
            r'\bparse\b',
        ]

        # Example indicators
        example_indicators = [
            r'\bexample\b',
            r'\bfor\s+instance\b',
            r'\bsuch\s+as\b',
            r'\be\.g\.\b',
            r'\blike\s+this\b',
            r'\binput\s*:\s*.*output\s*:',
            r'```',  # Code blocks often serve as examples
        ]

        has_complex_task = any(re.search(p, prompt_lower) for p in complex_task_indicators)
        has_examples = any(re.search(p, prompt_lower) for p in example_indicators)

        if has_complex_task and not has_examples:
            results.append(LintResult(
                rule_id="clarity/missing-examples",
                severity=LintSeverity.INFO,
                message="Complex transformation task detected without examples",
                line=1,
                suggestion="Consider adding input/output examples to clarify expectations",
            ))

        return results
