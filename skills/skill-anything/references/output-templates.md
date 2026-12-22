# Output Templates

Use these templates to keep generated study guides and exported child skills consistent and cleanly formatted.

## 1. 12-Section Study Guide (`<slug>.md`)

```markdown
# <Title>

> <Source Label>: `<source_ref>`

---

## Table of Contents

1. [Overview](#overview)
2. [Concept Map](#concept-map)
3. [Outline](#outline)
4. [Detailed Notes](#detailed-notes)
5. [Key Concepts](#key-concepts)
6. [Glossary](#glossary)
7. [Cheat Sheet](#cheat-sheet)
8. [Takeaways](#takeaways)
9. [Quiz (<N>q)](#quiz)
10. [Flashcards (<M>)](#flashcards)
11. [Exercises (<K>)](#exercises)
12. [Learning Path](#learning-path)

---

## Overview

<300-500 word global summary>

---

## Concept Map

<!-- Either Flux image or Mermaid diagram (or both) -->
![Concept Map](<slug>-concept-map.png)

```mermaid
flowchart TD
    A["Core Topic"] --> B["Concept 1"]
    A --> C["Concept 2"]
```

---

## Outline

| Position | Topic | Summary |
|:---------|:------|:--------|
| `sec-001` | **Section 1** | One-line summary |

---

## Detailed Notes

### Section 1

<Self-contained structured notes>

---

## Key Concepts

**1.** **Concept Name**: Explanation.

---

## Glossary

| Term | Definition | Related |
|:-----|:-----------|:--------|
| **Term** | Precise definition | Related A, Related B |

---

## Cheat Sheet

<Dense Markdown tables / formulas / quick reference>

---

## Takeaways

- Actionable takeaway 1
- Actionable takeaway 2

---

## Quiz

### Q1 [MCQ] (M)

**Question text?**

- A. Option 1
- B. Option 2
- C. Option 3
- D. Option 4

<details><summary>Answer</summary>

**A. Option 1**

_Explanation of why A is correct and why distractors fail._

</details>

---

## Flashcards

**1. Front question?** `tag1` `tag2`
> Concise back answer.

---

## Exercises

### Exercise 1: Title (M)

Task description with concrete deliverables.

**Hints:**
- Hint 1

<details><summary>Solution</summary>

Reference solution or rubric.

</details>

---

## Learning Path

### Prerequisites
- ...

### Next Steps
- ...

### Recommended Resources
- ...

---

*Generated with [Skill-Anything](https://github.com/SYuan03/Skill-Anything)*
```

## 2. Exported Child Skill Directory (`<slug>/`)

When the user requests `--format skill` or `--format all`, emit a standards-compliant Agent Skill directory:

```text
<slug>/
├── SKILL.md                   # Valid YAML frontmatter (name <= 64 chars, description <= 1024 chars, version) + core knowledge
├── references/
│   ├── detailed-notes.md      # Full section-by-section notes
│   ├── glossary.md            # Markdown table of domain terms
│   └── learning-path.md       # Prerequisites, next steps, recommended resources
└── assets/
    ├── quiz.yaml              # Structured quiz questions
    ├── flashcards.yaml        # Structured flashcards
    ├── exercises.yaml         # Structured practice exercises
    └── concept-map.png        # Optional Flux-generated concept map
```

### Child `SKILL.md` Frontmatter Checklist
- `name`: Lowercase alphanumeric and single hyphens only (`^[a-z0-9]+(?:-[a-z0-9]+)*$`), matching the folder name `<slug>`, max 64 characters.
- `description`: Clear summary of what the skill covers and when an agent should trigger it, max 1024 characters.
- `version`: Semantic version string (e.g., `"1.0.0"`).
- Escape any literal `|` characters inside Markdown table cells as `\|`.

## 3. Automated Multi-Format Rendering (`scripts/render_outputs.py`)

Prefer running the bundled zero-dependency renderer once `<slug>.json` passes `scripts/validate_pack.py --strict`:

```bash
python scripts/render_outputs.py "<output-dir>/<slug>.json" --output "<output-dir>" --format all
```

Supported `--format` targets:
- `study` -> `<slug>.md` (12-section Markdown study guide with embedded source citations)
- `web` -> `<slug>-site/index.html` (single-file offline interactive site: clickable auto-graded quiz, missed-question retry, flip flashcards with tag/due filters, Markdown tables & code blocks, search, dark mode)
- `anki` -> `<slug>-anki.tsv` (UTF-8 Anki deck with HTML fields, tags, and verified citations)
- `skill` -> `<slug>/` (child Agent Skill folder with `SKILL.md`, `references/`, and `assets/`)
- `all` -> all four targets together

### Citation Line Format

Whenever an item includes a verified `source` object (`section`, optional `locator`, `excerpt`), preserve it in rendered outputs:

```markdown
> Source: <section> · <locator> — "<verbatim excerpt>"
```
