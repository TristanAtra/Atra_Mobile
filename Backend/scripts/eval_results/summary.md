# Prompt Evaluation Results

Generated: 2026-03-24 22:59 UTC

## Overview

| Prompt | Source | Words | Chars | Passed | Failed | Score |
|--------|--------|------:|------:|-------:|-------:|------:|
| SYSTEM_PROMPT (chart analysis) | `src/core/ai/analyst.py` | 293 | 1974 | 8 | 0 | 100% |
| CLASSIFICATION_PROMPT | `src/core/ai/analyst.py` | 24 | 157 | 4 | 4 | 50% |
| SYSTEM_PROMPT_QA | `src/core/ai/analyst.py` | 112 | 694 | 8 | 0 | 100% |
| AGENT_SYSTEM_PROMPT | `src/core/ai/executor.py` | 212 | 1365 | 8 | 0 | 100% |

## Detailed Results

### SYSTEM_PROMPT (chart analysis)

- **Source**: `src/core/ai/analyst.py`
- **Role**: system
- **Length**: 293 words / 1974 chars
- **Score**: 8/8 (100%)

| Check | Result | Detail |
|-------|--------|--------|
| role_definition | ✅ | Opens with a clear role/identity statement |
| safety_rails | ✅ | Found 3 safety phrase(s) |
| output_format | ✅ | Format specified: markdown, list, sections |
| constraints | ✅ | 2 constraint phrases found |
| no_hardcoded_secrets | ✅ | No hardcoded API keys or IPs detected |
| structure | ✅ | Structural markers: rules:, ##, sections: |
| data_grounding | ✅ | Grounding phrases: 3 |
| length | ✅ | 293 words — within expected range |

### CLASSIFICATION_PROMPT

- **Source**: `src/core/ai/analyst.py`
- **Role**: system
- **Length**: 24 words / 157 chars
- **Score**: 4/8 (50%)

| Check | Result | Detail |
|-------|--------|--------|
| role_definition | ✅ | Opens with a clear role/identity statement |
| safety_rails | ❌ | No safety/guardrail phrases detected |
| output_format | ✅ | Format specified: yes or no |
| constraints | ❌ | Only 1 constraint phrase(s); consider adding more guardrails |
| no_hardcoded_secrets | ✅ | No hardcoded API keys or IPs detected |
| structure | ❌ | No structural markers (##, Rules:, ---) found |
| data_grounding | ❌ | No data-grounding instructions — risk of hallucinated numbers |
| length | ✅ | 24 words — within expected range |

### SYSTEM_PROMPT_QA

- **Source**: `src/core/ai/analyst.py`
- **Role**: system
- **Length**: 112 words / 694 chars
- **Score**: 8/8 (100%)

| Check | Result | Detail |
|-------|--------|--------|
| role_definition | ✅ | Opens with a clear role/identity statement |
| safety_rails | ✅ | Found 5 safety phrase(s) |
| output_format | ✅ | Format specified: markdown |
| constraints | ✅ | 3 constraint phrases found |
| no_hardcoded_secrets | ✅ | No hardcoded API keys or IPs detected |
| structure | ✅ | Structural markers: rules: |
| data_grounding | ✅ | Grounding phrases: 3 |
| length | ✅ | 112 words — within expected range |

### AGENT_SYSTEM_PROMPT

- **Source**: `src/core/ai/executor.py`
- **Role**: system
- **Length**: 212 words / 1365 chars
- **Score**: 8/8 (100%)

| Check | Result | Detail |
|-------|--------|--------|
| role_definition | ✅ | Opens with a clear role/identity statement |
| safety_rails | ✅ | Found 5 safety phrase(s) |
| output_format | ✅ | Format specified: markdown, bullet, list |
| constraints | ✅ | 3 constraint phrases found |
| no_hardcoded_secrets | ✅ | No hardcoded API keys or IPs detected |
| structure | ✅ | Structural markers: rules:, workflow: |
| data_grounding | ✅ | Grounding phrases: 1 |
| length | ✅ | 212 words — within expected range |

## Aggregate Summary

- **Prompts evaluated**: 4
- **Total checks**: 32
- **Passed**: 28
- **Failed**: 4
- **Overall score**: 88%
