"""Prompt Linter - Static analysis for LLM prompts."""

from prompt_linter.linter import PromptLinter, LintResult, LintSeverity, LintRule

__version__ = "0.1.0"
__all__ = ["PromptLinter", "LintResult", "LintSeverity", "LintRule"]
