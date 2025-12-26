"""Command-line interface for prompt-linter."""

import sys
import json
from pathlib import Path
from typing import Optional

import click

from prompt_linter import PromptLinter, LintSeverity


@click.group()
@click.version_option(version="0.1.0", prog_name="prompt-linter")
def cli():
    """Prompt Linter - Static analysis for LLM prompts.

    Detect anti-patterns, injection vulnerabilities, and clarity issues in your prompts.
    """
    pass


@cli.command()
@click.argument("path", type=click.Path(exists=True), required=False)
@click.option("--text", "-t", help="Lint a prompt string directly")
@click.option("--format", "-f", "output_format",
              type=click.Choice(["text", "json", "compact"]),
              default="text",
              help="Output format")
@click.option("--disable", "-d", multiple=True, help="Disable specific rules (can be repeated)")
@click.option("--severity", "-s",
              type=click.Choice(["error", "warning", "info"]),
              default="info",
              help="Minimum severity to report")
@click.option("--fail-on",
              type=click.Choice(["error", "warning", "info"]),
              default="error",
              help="Exit with error code if issues of this severity or higher are found")
def check(path: Optional[str], text: Optional[str], output_format: str,
          disable: tuple, severity: str, fail_on: str):
    """Check a prompt file or text for issues.

    Examples:

        prompt-linter check prompt.txt

        prompt-linter check --text "Do your best to help"

        prompt-linter check prompt.txt --format json

        prompt-linter check prompt.txt --disable clarity/vague-instruction
    """
    if not path and not text:
        click.echo("Error: Provide either a PATH or use --text to specify prompt content", err=True)
        sys.exit(1)

    if path and text:
        click.echo("Error: Provide either PATH or --text, not both", err=True)
        sys.exit(1)

    linter = PromptLinter()

    # Disable specified rules
    for rule_id in disable:
        linter.disable_rule(rule_id)

    # Get prompt content
    if text:
        prompt_content = text
        source_name = "<text>"
    else:
        filepath = Path(path)
        prompt_content = filepath.read_text(encoding='utf-8')
        source_name = str(filepath)

    # Run linting
    results = linter.lint(prompt_content, disabled_rules=list(disable))

    # Filter by severity
    severity_order = {
        LintSeverity.ERROR: 0,
        LintSeverity.WARNING: 1,
        LintSeverity.INFO: 2,
    }
    min_severity = LintSeverity(severity)
    min_severity_value = severity_order[min_severity]

    filtered_results = [
        r for r in results
        if severity_order[r.severity] <= min_severity_value
    ]

    # Output results
    if output_format == "json":
        output = {
            "source": source_name,
            "issues": [r.to_dict() for r in filtered_results],
            "summary": {
                "total": len(filtered_results),
                "errors": sum(1 for r in filtered_results if r.severity == LintSeverity.ERROR),
                "warnings": sum(1 for r in filtered_results if r.severity == LintSeverity.WARNING),
                "info": sum(1 for r in filtered_results if r.severity == LintSeverity.INFO),
            }
        }
        click.echo(json.dumps(output, indent=2))
    else:
        if filtered_results:
            click.echo(f"\n{source_name}:\n")
            click.echo(linter.format_results(filtered_results, format=output_format))

            error_count = sum(1 for r in filtered_results if r.severity == LintSeverity.ERROR)
            warning_count = sum(1 for r in filtered_results if r.severity == LintSeverity.WARNING)
            info_count = sum(1 for r in filtered_results if r.severity == LintSeverity.INFO)

            summary_parts = []
            if error_count:
                summary_parts.append(f"{error_count} error(s)")
            if warning_count:
                summary_parts.append(f"{warning_count} warning(s)")
            if info_count:
                summary_parts.append(f"{info_count} info")

            click.echo(f"Found {', '.join(summary_parts)}")
        else:
            click.echo(f"\n{source_name}: No issues found!")

    # Determine exit code
    fail_severity = LintSeverity(fail_on)
    fail_severity_value = severity_order[fail_severity]

    should_fail = any(
        severity_order[r.severity] <= fail_severity_value
        for r in filtered_results
    )

    if should_fail:
        sys.exit(1)


@cli.command()
@click.option("--category", "-c", help="Filter rules by category")
@click.option("--format", "-f", "output_format",
              type=click.Choice(["text", "json"]),
              default="text",
              help="Output format")
def rules(category: Optional[str], output_format: str):
    """List all available linting rules.

    Examples:

        prompt-linter rules

        prompt-linter rules --category injection

        prompt-linter rules --format json
    """
    linter = PromptLinter()
    all_rules = linter.get_rules()

    if category:
        all_rules = [r for r in all_rules if r.category == category]

    if output_format == "json":
        output = [r.to_dict() for r in all_rules]
        click.echo(json.dumps(output, indent=2))
    else:
        # Group by category
        categories = {}
        for rule in all_rules:
            if rule.category not in categories:
                categories[rule.category] = []
            categories[rule.category].append(rule)

        click.echo("\nAvailable Rules:\n")
        for cat_name in sorted(categories.keys()):
            click.echo(f"  {cat_name.upper()}")
            click.echo(f"  {'=' * len(cat_name)}")
            for rule in categories[cat_name]:
                severity_badge = {
                    LintSeverity.ERROR: "[ERR]",
                    LintSeverity.WARNING: "[WRN]",
                    LintSeverity.INFO: "[INF]",
                }.get(rule.severity, "[???]")

                status = "" if rule.enabled else " (disabled)"
                click.echo(f"    {severity_badge} {rule.id}{status}")
                click.echo(f"          {rule.description}")
            click.echo()

        click.echo(f"Total: {len(all_rules)} rules")


@cli.command()
@click.argument("path", type=click.Path(), default=".promptlintrc")
@click.option("--force", "-f", is_flag=True, help="Overwrite existing config")
def init(path: str, force: bool):
    """Initialize a prompt-linter configuration file.

    Creates a .promptlintrc file with default settings that you can customize.

    Examples:

        prompt-linter init

        prompt-linter init custom-config.json

        prompt-linter init --force
    """
    config_path = Path(path)

    if config_path.exists() and not force:
        click.echo(f"Error: {config_path} already exists. Use --force to overwrite.", err=True)
        sys.exit(1)

    linter = PromptLinter()
    all_rules = linter.get_rules()

    config = {
        "version": "1.0",
        "rules": {
            rule.id: {
                "enabled": True,
                "severity": rule.severity.value,
            }
            for rule in all_rules
        },
        "options": {
            "fail_on": "error",
            "output_format": "text",
        },
        "ignore_patterns": [
            "*.md",
            "README*",
        ],
    }

    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding='utf-8')
    click.echo(f"Created configuration file: {config_path}")
    click.echo("\nYou can customize this file to:")
    click.echo("  - Enable/disable specific rules")
    click.echo("  - Change severity levels")
    click.echo("  - Set default options")
    click.echo("  - Ignore certain file patterns")


@cli.command()
@click.argument("rule_id")
def explain(rule_id: str):
    """Get detailed information about a specific rule.

    Examples:

        prompt-linter explain clarity/vague-instruction

        prompt-linter explain injection/unescaped-user-input
    """
    linter = PromptLinter()
    rule = linter.get_rule(rule_id)

    if not rule:
        click.echo(f"Error: Rule '{rule_id}' not found", err=True)
        click.echo("\nUse 'prompt-linter rules' to see all available rules")
        sys.exit(1)

    click.echo(f"\nRule: {rule.id}")
    click.echo(f"{'=' * (len(rule.id) + 6)}")
    click.echo(f"\nName:        {rule.name}")
    click.echo(f"Category:    {rule.category}")
    click.echo(f"Severity:    {rule.severity.value}")
    click.echo(f"Enabled:     {'yes' if rule.enabled else 'no'}")
    click.echo(f"\nDescription:")
    click.echo(f"  {rule.description}")

    # Provide example based on rule category
    examples = {
        "clarity/vague-instruction": '''
Example of violation:
  "Please do your best to write a good response."

Better alternative:
  "Write a response that includes: 1) A summary in 2-3 sentences,
   2) Three specific recommendations, 3) A conclusion."
''',
        "injection/unescaped-user-input": '''
Example of violation:
  "Process this user input: {{user_input}}"

Better alternative:
  "Process this user input:
   <user_input>
   {{user_input}}
   </user_input>
   Only respond to the content within the user_input tags."
''',
        "consistency/role-mismatch": '''
Example of violation:
  "You are a helpful assistant. Act as a strict teacher."

Better alternative:
  "You are a helpful assistant who teaches users in a clear,
   structured way while maintaining an encouraging tone."
''',
    }

    if rule.id in examples:
        click.echo(examples[rule.id])


def main():
    """Entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()
