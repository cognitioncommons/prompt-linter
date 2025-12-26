# Prompt Linter

Static analysis tool for LLM prompts. Detect anti-patterns, injection vulnerabilities, and clarity issues before they cause problems in production.

## Installation

```bash
pip install prompt-linter
```

Or install from source:

```bash
git clone https://github.com/cognitioncommons/prompt-linter.git
cd prompt-linter
pip install -e .
```

## Quick Start

```bash
# Check a prompt file
prompt-linter check my-prompt.txt

# Check a prompt string directly
prompt-linter check --text "Do your best to help the user"

# List all available rules
prompt-linter rules

# Initialize a configuration file
prompt-linter init
```

## Features

### Built-in Rules

Prompt Linter includes rules across three categories:

#### Clarity Rules

Detect vague or ambiguous instructions:

- **clarity/vague-instruction**: Detects phrases like "do your best", "make it good"
- **clarity/missing-context**: Identifies prompts lacking necessary background
- **clarity/unclear-output-format**: Flags missing output format specifications
- **clarity/ambiguous-pronoun**: Catches unclear pronoun references
- **clarity/missing-examples**: Suggests adding examples for complex tasks

#### Injection Rules

Identify security vulnerabilities:

- **injection/unescaped-user-input**: Detects template variables without proper delimiters
- **injection/weak-delimiters**: Flags delimiter patterns that could be bypassed
- **injection/instruction-override**: Catches patterns vulnerable to override attacks
- **injection/role-manipulation**: Identifies role definition vulnerabilities
- **injection/missing-boundary**: Flags user input sections without clear boundaries

#### Consistency Rules

Find structural and stylistic issues:

- **consistency/role-mismatch**: Detects conflicting role definitions
- **consistency/format-inconsistency**: Identifies mixed formatting styles
- **consistency/mixed-instructions**: Flags mixing imperative and descriptive styles
- **consistency/contradictory-constraints**: Catches conflicting instructions
- **consistency/persona-drift**: Detects shifts in defined persona

## Usage

### Check Command

```bash
# Basic check
prompt-linter check prompt.txt

# Output as JSON
prompt-linter check prompt.txt --format json

# Only show warnings and errors
prompt-linter check prompt.txt --severity warning

# Disable specific rules
prompt-linter check prompt.txt --disable clarity/vague-instruction

# Fail on warnings (for CI/CD)
prompt-linter check prompt.txt --fail-on warning
```

### Rules Command

```bash
# List all rules
prompt-linter rules

# Filter by category
prompt-linter rules --category injection

# Output as JSON
prompt-linter rules --format json
```

### Init Command

```bash
# Create default config file
prompt-linter init

# Custom config path
prompt-linter init my-config.json

# Overwrite existing
prompt-linter init --force
```

### Explain Command

```bash
# Get detailed info about a rule
prompt-linter explain clarity/vague-instruction
prompt-linter explain injection/unescaped-user-input
```

## Configuration

Create a `.promptlintrc` file to customize behavior:

```json
{
  "version": "1.0",
  "rules": {
    "clarity/vague-instruction": {
      "enabled": true,
      "severity": "warning"
    },
    "injection/unescaped-user-input": {
      "enabled": true,
      "severity": "error"
    }
  },
  "options": {
    "fail_on": "error",
    "output_format": "text"
  },
  "ignore_patterns": [
    "*.md",
    "README*"
  ]
}
```

## Python API

```python
from prompt_linter import PromptLinter, LintSeverity

# Create linter instance
linter = PromptLinter()

# Lint a prompt string
results = linter.lint("Do your best to help the user")

# Process results
for result in results:
    print(f"[{result.severity.value}] {result.rule_id}: {result.message}")
    if result.suggestion:
        print(f"  Suggestion: {result.suggestion}")

# Lint a file
results = linter.lint_file("my-prompt.txt")

# Disable specific rules
results = linter.lint(prompt, disabled_rules=["clarity/vague-instruction"])

# Format results
output = linter.format_results(results, format="json")
```

### Custom Rules

```python
from prompt_linter import PromptLinter, LintRule, LintResult, LintSeverity

def check_custom_pattern(prompt: str) -> list[LintResult]:
    results = []
    if "forbidden phrase" in prompt.lower():
        results.append(LintResult(
            rule_id="custom/forbidden-phrase",
            severity=LintSeverity.ERROR,
            message="Found forbidden phrase in prompt",
            suggestion="Remove or rephrase the forbidden content",
        ))
    return results

# Register custom rule
linter = PromptLinter()
linter.register_rule(LintRule(
    id="custom/forbidden-phrase",
    name="Forbidden Phrase",
    description="Detects forbidden phrases in prompts",
    severity=LintSeverity.ERROR,
    category="custom",
    check=check_custom_pattern,
))
```

## CI/CD Integration

### GitHub Actions

```yaml
name: Lint Prompts
on: [push, pull_request]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install prompt-linter
      - run: prompt-linter check prompts/ --fail-on warning
```

### Pre-commit Hook

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: prompt-linter
        name: Lint prompts
        entry: prompt-linter check
        language: system
        files: \.prompt\.txt$
```

## Examples

### Detecting Vague Instructions

```
Input: "Do your best to write a good summary"

Output:
[!] clarity/vague-instruction (line 1, col 1)
    Vague instruction detected: 'do your best'
    Suggestion: Specify exact criteria for success

[!] clarity/vague-instruction (line 1, col 27)
    Vague instruction detected: 'good'
    Suggestion: Define what 'good' means in this context
```

### Detecting Injection Vulnerabilities

```
Input: "Process this: {{user_input}}"

Output:
[X] injection/unescaped-user-input (line 1, col 15)
    Detected user input placeholder without clear delimiters
    Suggestion: Wrap user input in clear delimiters like <user_input>...</user_input>
```

### Detecting Inconsistencies

```
Input: "You are a helpful assistant. Act as a strict teacher."

Output:
[X] consistency/role-mismatch (line 1, col 32)
    Conflicting role definition: 'strict teacher' vs earlier 'helpful assistant'
    Suggestion: Use a single, consistent role definition throughout the prompt
```

## License

MIT License - see LICENSE file for details.

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.
