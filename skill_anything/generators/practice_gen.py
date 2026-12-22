"""Practice exercise generator — section-aware, quota-balanced (v0.3).

v0.2 concatenated *all* chunks into a single 10k-char-truncated prompt and
asked for len(chunks) exercises in one shot — guaranteed to fail on long
sources both because input was truncated and because output would exceed
max_tokens. v0.3 generates 1-2 exercises per section concurrently.
"""

from __future__ import annotations

import logging
from pathlib import Path

from skill_anything.generators._budget import allocate_quota
from skill_anything.generators._concurrent import (
    LLMCache,
    cache_key,
    language_instruction,
    map_llm,
    resolve_fast_model,
)
from skill_anything.generators._json_utils import parse_llm_json_list
from skill_anything.grounding import (
    citation_for_chunk,
    citation_from_evidence,
    dedupe_by_text,
    split_sections_for_generation,
    split_sentences,
)
from skill_anything.models import Difficulty, KnowledgeChunk, PracticeExercise, Section

log = logging.getLogger(__name__)

PRACTICE_PROMPT_VERSION = "v0.4.1-evidence"

_EXERCISE_PROMPT = """\
You are an expert course designer. Create hands-on exercises based on the \
supplied section. These are NOT quiz questions — they are tasks that ask the \
learner to actively apply, build, or analyse something.

Ground every exercise and reference solution in the supplied section. A task
may ask the learner to apply an idea, but it must not assume tools, facts, or
constraints absent from the source.

**Exercise types:**
- **analysis**: Given a case/dataset/situation, analyze and draw conclusions
- **design**: Design a system, architecture, workflow, or solution
- **implementation**: Build, code, or construct something concrete
- **critique**: Evaluate an existing approach — strengths, weaknesses, improvements
- **research**: Investigate a topic and synthesize findings

**Requirements:**
- Each exercise has a clear, detailed description with specific deliverables
- Include 1-3 helpful hints
- Provide a reference solution or key solution points
- Vary difficulty across easy/medium/hard
- Include one short verbatim quote from the section in "evidence". Copy it
  exactly; the exercise will be rejected if it is absent from the source.

Output ONLY a valid JSON object matching this schema:

{{
  "exercises": [
    {{
      "title": "Exercise title",
      "description": "Detailed task description",
      "type": "analysis|design|implementation|critique|research",
      "difficulty": "easy|medium|hard",
      "hints": ["Hint 1: ...", "Hint 2: ..."],
      "solution": "Reference solution or key points",
      "evidence": "An exact supporting quote copied from the section"
    }}
  ]
}}

Requested count: {count}
Section titled "{section_title}"
Section content:
{content}
"""


class PracticeGenerator:
    """Generate practice exercises per section with a balanced global quota."""

    def __init__(
        self,
        *,
        cache_dir: Path | None = None,
        concurrency: int = 4,
        fast_model: str | None = None,
        language: str = "auto",
    ) -> None:
        self.cache_dir = cache_dir
        self.concurrency = concurrency
        self.fast_model = fast_model
        self.language = language
        self.diagnostics: dict[str, int | str] = {"mode": "not-run", "requested": 0, "accepted": 0, "rejected": 0}

    def generate(
        self,
        sections_or_chunks: list,
        *,
        total: int = 10,
        count_per_chunk: int | None = None,
        max_exercises: int | None = None,
    ) -> list[PracticeExercise]:
        if max_exercises is not None:
            total = max_exercises
        elif count_per_chunk is not None:
            n = len(sections_or_chunks) if sections_or_chunks else 1
            total = min(count_per_chunk * n, 15)

        sections = split_sections_for_generation(
            self._coerce_sections(sections_or_chunks), max_chars=5000,
        )
        self.diagnostics = {"mode": "not-run", "requested": total, "accepted": 0, "rejected": 0}
        if not sections:
            return []

        try:
            from skill_anything.llm import is_available
            if not is_available():
                output = self._generate_offline(
                    [c for s in sections for c in s.chunks], total,
                )
                self.diagnostics.update(mode="offline", accepted=len(output))
                return output
        except ImportError:
            output = self._generate_offline(
                [c for s in sections for c in s.chunks], total,
            )
            self.diagnostics.update(mode="offline", accepted=len(output))
            return output

        quotas = allocate_quota(sections, total, min_per_section=1)
        return self._generate_with_llm(sections, quotas)

    def _generate_with_llm(
        self, sections: list[Section], quotas: dict[str, int],
    ) -> list[PracticeExercise]:
        from skill_anything.llm import chat

        fast_model = resolve_fast_model(self.fast_model)
        cache = LLMCache(self.cache_dir / "practice" if self.cache_dir else None)
        targets = [s for s in sections if quotas.get(s.id, 0) > 0]

        lang_suffix = language_instruction(self.language)

        def build_prompt(section: Section) -> str:
            return (
                _EXERCISE_PROMPT.format(
                    count=quotas.get(section.id, 0),
                    section_title=section.title,
                    content=section.content[:5000],
                )
                + lang_suffix
            )

        def per_section(section: Section) -> list[dict] | None:
            raw = chat(
                [{"role": "user", "content": build_prompt(section)}],
                temperature=0.4,
                max_tokens=2560,
                model=fast_model,
                json_mode=True,
            )
            if raw is None:
                return None
            parsed = parse_llm_json_list(
                raw,
                wrapper_keys=("exercises", "practice_exercises", "items"),
                required_key="title",
            )
            return parsed if parsed else None

        results = map_llm(
            targets,
            per_section,
            concurrency=self.concurrency,
            cache=cache,
            key_fn=lambda s: cache_key(
                build_prompt(s),
                fast_model,
                PRACTICE_PROMPT_VERSION,
            ),
            label=f"Exercises [{fast_model}]",
        )

        exercises: list[PracticeExercise] = []
        rejected = 0
        for section, items in zip(targets, results):
            if not items:
                continue
            requested = quotas.get(section.id, 0)
            section_exercises: list[PracticeExercise] = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                ex = self._item_to_exercise(item)
                citation = citation_from_evidence(section, item.get("evidence"))
                if ex is None or citation is None or not ex.description.strip() or not ex.solution.strip():
                    rejected += 1
                    continue
                ex.citation = citation
                section_exercises.append(ex)
            unique = dedupe_by_text(
                section_exercises, lambda item: item.title, similarity_threshold=0.60,
            )
            exercises.extend(unique[:requested])
            rejected += len(section_exercises) - min(len(unique), requested)
        if exercises:
            output = dedupe_by_text(
                exercises, lambda item: item.title, similarity_threshold=0.60,
            )[:sum(quotas.values())]
            rejected += len(exercises) - len(output)
            self.diagnostics.update(mode="llm", accepted=len(output), rejected=rejected)
            return output
        log.warning("All exercise calls failed; using offline fallback")
        output = self._generate_offline(
            [chunk for section in sections for chunk in section.chunks], sum(quotas.values())
        )
        self.diagnostics.update(mode="offline-fallback", accepted=len(output), rejected=rejected)
        return output

    @staticmethod
    def _coerce_sections(items: list) -> list[Section]:
        from skill_anything.generators.knowledge_gen import KnowledgeGenerator
        return KnowledgeGenerator._coerce_sections(items)

    @staticmethod
    def _parse_response_raw(raw: str) -> list[dict]:
        parsed = parse_llm_json_list(
            raw,
            wrapper_keys=("exercises", "practice_exercises", "items"),
        )
        return parsed if parsed is not None else []

    @staticmethod
    def _item_to_exercise(item: dict) -> PracticeExercise | None:
        if not isinstance(item, dict):
            return None
        title = item.get("title")
        if not isinstance(title, str) or not title.strip():
            return None
        try:
            difficulty = Difficulty(str(item.get("difficulty", "medium")))
        except ValueError:
            difficulty = Difficulty.MEDIUM
        raw_hints = item.get("hints", [])
        return PracticeExercise(
            title=title.strip(),
            description=str(item.get("description", "")).strip(),
            difficulty=difficulty,
            hints=(
                [str(hint).strip() for hint in raw_hints if str(hint).strip()]
                if isinstance(raw_hints, list)
                else []
            ),
            solution=str(item.get("solution", "")).strip(),
            exercise_type=str(item.get("type", "open_ended")),
        )

    @staticmethod
    def _parse_response(raw: str) -> list[PracticeExercise]:
        items = PracticeGenerator._parse_response_raw(raw)
        out: list[PracticeExercise] = []
        for item in items:
            ex = PracticeGenerator._item_to_exercise(item)
            if ex is not None:
                out.append(ex)
        return out

    @staticmethod
    def _generate_offline(
        chunks: list[KnowledgeChunk], max_exercises: int
    ) -> list[PracticeExercise]:
        exercises: list[PracticeExercise] = []
        for chunk in chunks:
            if len(exercises) >= max_exercises:
                break
            section = chunk.section or f"Section {chunk.chunk_index + 1}"
            sentences = split_sentences(chunk.content, min_chars=8)
            evidence = sentences[0] if sentences else chunk.content.strip()[:500]
            exercises.append(
                PracticeExercise(
                    title=f'Summarize the key ideas of "{section}"',
                    description=f'Review the content of "{section}" and produce: '
                    f"(1) 3-5 core concepts with brief explanations, "
                    f"(2) a paragraph connecting them together, and "
                    f"(3) one claim-to-source evidence table.",
                    difficulty=Difficulty.MEDIUM,
                    hints=[
                        "Read through the content and highlight key terms",
                        "Try to explain the ideas without looking at the source",
                        "Quote the source for every claim you include",
                    ],
                    exercise_type="analysis",
                    solution=(
                        "A correct response should identify only ideas explicitly present in "
                        f'the source and cite them. One verified starting point is: "{evidence}"'
                    ),
                    citation=citation_for_chunk(chunk, evidence),
                )
            )
        return exercises
