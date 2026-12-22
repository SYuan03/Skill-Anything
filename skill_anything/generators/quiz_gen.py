"""Quiz generator — section-aware, quota-balanced (v0.3).

v0.2 looped per-chunk with a hard max_questions=40 cap, which meant a 500-page
book hit the cap inside chapter 1 and produced zero questions for the rest.
v0.3 allocates a quota per section weighted by section size with a per-section
minimum, then fans out concurrent LLM calls with disk-cached results.
"""

from __future__ import annotations

import hashlib
import logging
import re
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
from skill_anything.models import Difficulty, KnowledgeChunk, QuestionType, QuizQuestion, Section

log = logging.getLogger(__name__)

QUIZ_PROMPT_VERSION = "v0.4.1-evidence"

_QUIZ_PROMPT = """\
You are an expert assessment designer creating questions that test deep \
understanding, not just surface recall.

Every question and answer must be supported by the section text alone. Do not
invent facts, tools, scenarios, constraints, or recommended behavior. If the
section is short, favor direct recall/comprehension and avoid artificial detail.

**Use a mix of these 6 question types when the requested count allows:**

1. **multiple_choice** — 4 options, only one correct. Distractors must be \
plausible (no obviously wrong answers).
2. **true_false** — A precise statement to evaluate. Answer must be "True" or "False".
3. **fill_blank** — Test exact recall of a key term, value, or name.
4. **short_answer** — Requires 2-3 sentences. Tests comprehension and synthesis.
5. **scenario** — Present a realistic situation and ask what would happen or \
what approach to take. Include 4 options.
6. **comparison** — Ask the learner to compare/contrast two concepts, methods, \
or approaches.

**Quality requirements:**
- Difficulty distribution: 20% easy, 50% medium, 30% hard
- Every question must have a thorough explanation (explain *why*, referring to concepts by name rather than option letters like "B is wrong")
- Only multiple_choice and scenario types need the "options" field; their "answer"
  MUST exactly match one of the 4 options (e.g. "B. ...")
- Distribute the correct option evenly across A, B, C, and D across questions
  (do NOT repeatedly put the right answer in A), and keep all 4 options similar
  in length and specificity
- Include one short verbatim quote from the section in "evidence". Copy it
  exactly; the item will be rejected if the quote cannot be found in the source.

Output ONLY a valid JSON object matching this schema:

{{
  "questions": [
    {{
      "question": "...",
      "type": "multiple_choice|true_false|fill_blank|short_answer|scenario|comparison",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "answer": "...",
      "explanation": "...",
      "difficulty": "easy|medium|hard",
      "evidence": "An exact supporting quote copied from the section"
    }}
  ]
}}

Requested count: {count}
Section titled "{section_title}"
Section content:
{content}
"""


class QuizGenerator:
    """Generate quiz questions per section with a balanced global quota."""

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
        total: int = 30,
        count_per_chunk: int | None = None,
        max_questions: int | None = None,
    ) -> list[QuizQuestion]:
        # Back-compat: callers that pass count_per_chunk/max_questions get the
        # legacy total budget = max_questions (or len * count_per_chunk).
        if max_questions is not None:
            total = max_questions
        elif count_per_chunk is not None:
            n = len(sections_or_chunks) if sections_or_chunks else 1
            total = min(count_per_chunk * n, 40)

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
    ) -> list[QuizQuestion]:
        from skill_anything.llm import chat

        fast_model = resolve_fast_model(self.fast_model)
        cache = LLMCache(self.cache_dir / "quiz" if self.cache_dir else None)

        # Skip sections with quota 0.
        targets = [s for s in sections if quotas.get(s.id, 0) > 0]

        lang_suffix = language_instruction(self.language)

        def build_prompt(section: Section) -> str:
            return (
                _QUIZ_PROMPT.format(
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
                max_tokens=3072,
                model=fast_model,
                json_mode=True,
            )
            if raw is None:
                return None
            parsed = parse_llm_json_list(
                raw,
                wrapper_keys=("questions", "quiz_questions", "items"),
                required_key="question",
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
                QUIZ_PROMPT_VERSION,
            ),
            label=f"Quiz [{fast_model}]",
        )

        questions: list[QuizQuestion] = []
        rejected = 0
        for section, items in zip(targets, results):
            if not items:
                continue
            requested = quotas.get(section.id, 0)
            section_questions: list[QuizQuestion] = []
            for item in items:
                q = self._item_to_question(item)
                citation = citation_from_evidence(section, item.get("evidence"))
                if q is None or citation is None or not self._is_well_formed(q):
                    rejected += 1
                    continue
                q.citation = citation
                q.source_chunk = citation.chunk_index or 0
                section_questions.append(q)
            unique = dedupe_by_text(section_questions, lambda item: item.question)
            questions.extend(unique[:requested])
            rejected += len(section_questions) - min(len(unique), requested)
        if questions:
            output = dedupe_by_text(
                questions, lambda item: item.question, similarity_threshold=0.80,
            )[:sum(quotas.values())]
            self._balance_option_positions(output)
            rejected += len(questions) - len(output)
            self.diagnostics.update(mode="llm", accepted=len(output), rejected=rejected)
            return output
        log.warning("All quiz calls failed; using offline fallback")
        output = self._generate_offline(
            [chunk for section in sections for chunk in section.chunks], sum(quotas.values())
        )
        self.diagnostics.update(mode="offline-fallback", accepted=len(output), rejected=rejected)
        return output

    # ------------------------------------------------------------------
    # Parsing helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _coerce_sections(items: list) -> list[Section]:
        from skill_anything.generators.knowledge_gen import KnowledgeGenerator
        return KnowledgeGenerator._coerce_sections(items)

    @staticmethod
    def _parse_response_raw(raw: str) -> list[dict]:
        parsed = parse_llm_json_list(
            raw,
            wrapper_keys=("questions", "quiz_questions", "items"),
            required_key="question",
        )
        return parsed if parsed is not None else []

    @staticmethod
    def _match_option(answer: str, options: list[str]) -> str | None:
        """Return the canonical option text matching ``answer``, or ``None``."""
        norm_ans = " ".join(answer.split()).strip()
        if not norm_ans:
            return None
        ans_cf = norm_ans.casefold()
        for opt in options:
            if " ".join(opt.split()).strip().casefold() == ans_cf:
                return opt
        # Match bare option letter ("B", "B.", "B)", "Option B")
        m = re.match(r"^(?:option\s+)?([a-d])(?:[.)]|\s*$)", ans_cf)
        if m:
            letter = m.group(1)
            for opt in options:
                opt_cf = opt.strip().casefold()
                if opt_cf.startswith((f"{letter}.", f"{letter})")) or opt_cf == letter:
                    return opt
        # Match option body without leading "A. " / "A) "
        ans_body = re.sub(r"^[a-d][.)]\s*", "", ans_cf)
        for opt in options:
            opt_body = re.sub(r"^[a-d][.)]\s*", "", " ".join(opt.split()).strip().casefold())
            if ans_body and opt_body == ans_body:
                return opt
        return None

    @staticmethod
    def _item_to_question(item: dict) -> QuizQuestion | None:
        if not isinstance(item, dict):
            return None
        question = item.get("question")
        if not isinstance(question, str) or not question.strip():
            return None
        try:
            question_type = QuestionType(str(item.get("type", "multiple_choice")))
        except ValueError:
            question_type = QuestionType.MULTIPLE_CHOICE
        try:
            difficulty = Difficulty(str(item.get("difficulty", "medium")))
        except ValueError:
            difficulty = Difficulty.MEDIUM
        raw_options = item.get("options", [])
        options = (
            [str(option).strip() for option in raw_options if str(option).strip()]
            if isinstance(raw_options, list)
            else []
        )
        answer = str(item.get("answer", "")).strip()
        if question_type in {QuestionType.MULTIPLE_CHOICE, QuestionType.SCENARIO} and options:
            matched = QuizGenerator._match_option(answer, options)
            if matched is not None:
                answer = matched
        elif question_type == QuestionType.TRUE_FALSE:
            low = answer.casefold()
            if low in {"true", "t", "yes", "正确", "对"}:
                answer = "True"
            elif low in {"false", "f", "no", "错误", "错"}:
                answer = "False"
        return QuizQuestion(
            question=question.strip(),
            options=options,
            answer=answer,
            explanation=str(item.get("explanation", "")).strip(),
            difficulty=difficulty,
            question_type=question_type,
        )

    @staticmethod
    def _explanation_mentions_option_letters(explanation: str) -> bool:
        """Return True if an explanation refers to options by letter (A/B/C/D)."""
        return bool(
            re.search(
                r"(?:option\s+[A-D]\b|(?:^|[\s，。；、:：(（])[A-D](?:\s*(?:is|are|was|were|错|对|正确|错误|选项|项|不|与|把|将|仅|只|[.)、])))",
                explanation,
            )
        )

    @classmethod
    def _balance_option_positions(cls, questions: list[QuizQuestion]) -> None:
        """Deterministically redistribute MCQ/scenario option positions to remove Option-A bias.

        Skips any question whose explanation references options by letter so
        explanations never become inconsistent with option labels.
        """
        letters = ("A", "B", "C", "D")
        for q in questions:
            if q.question_type not in {QuestionType.MULTIPLE_CHOICE, QuestionType.SCENARIO}:
                continue
            if len(q.options) != 4:
                continue
            if cls._explanation_mentions_option_letters(q.explanation):
                continue
            matched = cls._match_option(q.answer, q.options)
            if matched is None:
                continue

            bodies = [re.sub(r"^[A-Da-d][.)]\s*", "", opt.strip()) for opt in q.options]
            correct_idx = q.options.index(matched)
            digest = hashlib.sha256(q.question.encode("utf-8")).digest()
            # Build a deterministic permutation of [0, 1, 2, 3] seeded by the question.
            order = sorted(range(4), key=lambda idx: (digest[idx], idx))
            if order == [0, 1, 2, 3]:
                shift = (digest[4] % 3) + 1
                order = order[shift:] + order[:shift]

            new_options = [f"{letters[pos]}. {bodies[orig]}" for pos, orig in enumerate(order)]
            new_correct_pos = order.index(correct_idx)
            q.options = new_options
            q.answer = new_options[new_correct_pos]

    @staticmethod
    def _is_well_formed(question: QuizQuestion) -> bool:
        if not question.answer.strip() or not question.explanation.strip():
            return False
        if question.question_type in {
            QuestionType.MULTIPLE_CHOICE,
            QuestionType.SCENARIO,
        }:
            options = question.options
            if len(options) != 4 or len({option.casefold() for option in options}) != 4:
                return False
            if QuizGenerator._match_option(question.answer, options) is None:
                return False
        if question.question_type == QuestionType.TRUE_FALSE:
            return question.answer.strip().casefold() in {"true", "false"}
        return True

    # Back-compat for tests calling QuizGenerator._parse_response(raw)
    @staticmethod
    def _parse_response(raw: str) -> list[QuizQuestion]:
        items = QuizGenerator._parse_response_raw(raw)
        out: list[QuizQuestion] = []
        for item in items:
            q = QuizGenerator._item_to_question(item)
            if q is not None:
                out.append(q)
        return out

    # ------------------------------------------------------------------
    # Offline fallback (unchanged behaviour, takes total as cap)
    # ------------------------------------------------------------------

    @staticmethod
    def _generate_offline(
        chunks: list[KnowledgeChunk], max_questions: int
    ) -> list[QuizQuestion]:
        questions: list[QuizQuestion] = []
        for chunk in chunks:
            if len(questions) >= max_questions:
                break
            sentences = split_sentences(chunk.content, min_chars=12)
            for sentence in sentences[:2]:
                if len(questions) >= max_questions:
                    break
                questions.append(
                    QuizQuestion(
                        question=f'Which of the following best describes this statement?\n"{sentence[:120]}"',
                        options=[
                            "A. The statement above is accurate",
                            "B. The statement above is inaccurate",
                            "C. Cannot be determined",
                            "D. None of the above",
                        ],
                        answer="A. The statement above is accurate",
                        explanation=f"Source: {sentence[:150]}",
                        difficulty=Difficulty.EASY,
                        question_type=QuestionType.MULTIPLE_CHOICE,
                        source_chunk=chunk.chunk_index,
                        citation=citation_for_chunk(chunk, sentence),
                    )
                )
        return questions
