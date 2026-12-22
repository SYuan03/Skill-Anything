# Study Pack Schema & Quality Rubric

This reference defines the exact data model, 12-section study guide structure, and assessment standards used by **Skill-Anything**.

## 1. Structured Pack Schema (YAML / JSON)

Every generated study pack stores structured data in `<slug>.yaml` (or `<slug>.json`) with these top-level keys:

```yaml
title: "Distributed Systems Fundamentals"
source_type: pdf  # pdf | video | webpage | text | audio | repo | skill | topic
source_ref: "distributed-systems.pdf"
summary: "300-500 word synthesis of thesis, core mechanisms, and conclusions."
detailed_notes: |
  ## Section 1 Title
  ### Core Idea
  ...
key_concepts:
  - "Concept Name: precise one-sentence explanation"
glossary:
  - term: "Linearizability"
    definition: "Strongest single-object consistency guarantee where every operation appears atomic between invocation and response."
    related_terms: ["Sequential Consistency", "Consensus"]
timeline:
  - position: "pp.1-18"  # or "00:00-05:00", file path, or section id
    title: "Consistency Models"
    summary: "One-line preview of what this section covers."
cheat_sheet: |
  | Concept | Guarantee | Trade-off |
  |:--------|:----------|:----------|
  | ...     | ...       | ...       |
takeaways:
  - "Verify whether your workload needs linearizability or causal consistency before paying coordination latency."
learning_path:
  prerequisites:
    - "Basic networking and concurrency"
  next_steps:
    - "Implement Raft leader election and log replication"
  resources:
    - "Designing Data-Intensive Applications — Martin Kleppmann"
quiz_questions:
  - question: "What is the primary role of a quorum intersection (R + W > N)?"
    type: multiple_choice  # multiple_choice | true_false | fill_blank | short_answer | scenario | comparison
    options:
      - "A. Guarantees every read overlaps with at least one replica holding the latest write"
      - "B. Eliminates the need for timestamps or version vectors"
      - "C. Prevents network partitions from occurring"
      - "D. Ensures zero write latency across regions"
    answer: "A. Guarantees every read overlaps with at least one replica holding the latest write"
    explanation: "By pigeonhole principle, R + W > N forces at least one overlapping node between any write quorum and read quorum."
    difficulty: medium  # easy | medium | hard
    source:
      section: "Replication"
      locator: "pp.41-58"
      excerpt: "R + W > N guarantees that every read quorum intersects with the latest write quorum"
flashcards:
  - front: "Why does CAP force a choice between Consistency and Availability during a partition?"
    back: "When nodes cannot communicate across a split, serving a response risks returning stale state (AP), while refusing to respond preserves consistency (CP)."
    tags: ["cap-theorem", "consistency"]
    source:
      section: "CAP and PACELC"
      locator: "pp.28-34"
      excerpt: "During a network partition a distributed store must choose between linearizable consistency and availability"
practice_exercises:
  - title: "Design a Multi-Region Feature Flag Store"
    description: "Specify the replication model, read/write quorums, and failure behavior under a region split."
    type: design  # analysis | design | implementation | critique | research
    difficulty: hard
    hints:
      - "Clarify whether stale reads for 5 seconds are acceptable."
      - "Separate control-plane writes from data-plane reads."
    solution: "Use asynchronous replication with local read caches (AP/EL) and versioned snapshots..."
    source:
      section: "CAP and PACELC"
      locator: "pp.28-34"
      excerpt: "PACELC extends CAP to capture latency versus consistency trade-offs during normal operation"
metadata:
  total_sections: 12
  total_questions: 30
  total_flashcards: 40
  total_exercises: 10
  total_glossary: 35
  sources: []  # optional cited URLs when researched via Perplexity/Exa
```

## 2. Coverage & Quota Rules (Map-Reduce)

When a source has $N$ sections, **every section must be represented** in notes, quiz, flashcards, and exercises:

- **Default budgets** (adjust if the user requests a smaller/larger pack):
  - Key Concepts: 10–15 globally ranked items (foundational -> advanced)
  - Glossary: 15–40 deduplicated domain terms
  - Quiz Questions: ~20–30 total (minimum 1 per section when $N \le 30$; remaining budget weighted by section size)
  - Flashcards: ~25–40 total (minimum 1 per section; atomic, one concept per card)
  - Practice Exercises: ~6–10 total across the most substantive sections
- **Detailed Notes**: Assemble section notes in reading order with zero silent truncation. Never drop later chapters.

## 3. Quiz Design Rubric (6 Types)

Target difficulty mix: **20% easy, 50% medium, 30% hard**.

| Type | Cognitive Level | Requirements |
|:-----|:----------------|:-------------|
| `multiple_choice` | Remember / Understand | Exactly 4 options (`A.`–`D.`), plausible distractors, 1 unambiguous correct option |
| `true_false` | Understand | Precise, testable claim; `answer` is `"True"` or `"False"` |
| `fill_blank` | Remember | Exact key term, formula, or value |
| `short_answer` | Analyze | 2–3 sentence reference answer testing comprehension |
| `scenario` | Apply | Realistic engineering/domain scenario with constraints; include 4 options (`A.`–`D.`) or open rubric |
| `comparison` | Evaluate | Compare/contrast two methods, models, or trade-offs with clear decision criteria |

Every question **must** include an `explanation` explaining *why* the answer is correct (not merely restating it).

## 4. Flashcard Design Rubric

- **Front**: One unambiguous prompt (definition, "why", "how", trade-off, or formula).
- **Back**: Crisp 1–3 sentence answer; never copy an entire paragraph verbatim.
- **Tags**: 1–3 lowercase topic tags for filtering.

## 5. Practice Exercise Rubric (5 Types)

- `analysis`: Inspect a case/dataset/trace and derive conclusions.
- `design`: Architect a system, schema, workflow, or experiment.
- `implementation`: Write concrete code, query, or artifact.
- `critique`: Evaluate strengths, blind spots, and concrete improvements of an approach.
- `research`: Investigate open questions and synthesize evidence.

Each exercise must specify concrete deliverables, 1–3 progressive hints, and a reference solution or grading checklist.
