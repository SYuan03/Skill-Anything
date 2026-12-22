"""Shared test fixtures for Skill-Anything."""

from pathlib import Path

import pytest

from skill_anything import llm as llm_module
from skill_anything.models import (
    Difficulty,
    Flashcard,
    GlossaryEntry,
    KnowledgeChunk,
    PracticeExercise,
    QuestionType,
    QuizQuestion,
    SkillPack,
    SourceCitation,
    SourceType,
    TimelineEntry,
)


@pytest.fixture(autouse=True)
def isolate_llm_and_cache(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Prevent unit tests from loading local .env API keys or polluting ./output/."""
    for var in (
        "SKILL_ANYTHING_API_KEY",
        "OPENAI_API_KEY",
        "DEEPSEEK_API_KEY",
        "DASHSCOPE_API_KEY",
        "MOONSHOT_API_KEY",
        "OPENROUTER_API_KEY",
        "SKILL_ANYTHING_API_BASE",
        "OPENAI_API_BASE",
        "SKILL_ANYTHING_MODEL",
        "SKILL_ANYTHING_MODEL_FAST",
        "SKILL_ANYTHING_MODEL_SMART",
        "SKILL_ANYTHING_FAST_MODEL",
        "SKILL_ANYTHING_SMART_MODEL",
        "SKILL_ANYTHING_PROXY",
        "SKILL_ANYTHING_DISABLE_THINKING",
        "SKILL_ANYTHING_MAX_RETRIES",
        "SKILL_ANYTHING_IMAGE_API_BASE",
        "SKILL_ANYTHING_IMAGE_MODEL",
        "SKILL_ANYTHING_LANG",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("SKILL_ANYTHING_CACHE_DIR", str(tmp_path / ".skill-anything-cache"))
    monkeypatch.setattr(llm_module, "_env_loaded", True)
    llm_module._CLIENT_CACHE.clear()
    llm_module._JSON_MODE_UNSUPPORTED.clear()
    llm_module._EXTRA_BODY_UNSUPPORTED.clear()
    llm_module._IMAGE_API_UNSUPPORTED.clear()
    llm_module.reset_usage()


@pytest.fixture
def sample_chunks() -> list[KnowledgeChunk]:
    return [
        KnowledgeChunk(
            content="Machine learning is a branch of artificial intelligence that enables "
            "computers to learn from data without being explicitly programmed. "
            "Supervised learning uses labeled training data to learn a mapping from "
            "inputs to outputs. Unsupervised learning discovers hidden patterns in "
            "unlabeled data.",
            section="Chapter 1",
            chunk_index=0,
            source_page=1,
        ),
        KnowledgeChunk(
            content="Deep learning is a subset of machine learning that uses multi-layer "
            "neural networks to learn hierarchical representations of data. "
            "Convolutional Neural Networks (CNNs) are particularly suited for image "
            "processing tasks. Recurrent Neural Networks (RNNs) handle sequential "
            "data like text and time series.",
            section="Chapter 2",
            chunk_index=1,
            source_page=5,
        ),
    ]


@pytest.fixture
def sample_pack() -> SkillPack:
    chapter_one = SourceCitation(
        section="Chapter 1",
        locator="p.1",
        excerpt="Supervised learning uses labeled training data",
        chunk_index=0,
    )
    chapter_two = SourceCitation(
        section="Chapter 2",
        locator="p.5",
        excerpt="Convolutional Neural Networks (CNNs) are particularly suited for image processing tasks",
        chunk_index=1,
    )
    return SkillPack(
        title="Machine Learning Basics",
        source_type=SourceType.TEXT,
        source_ref="test.md",
        summary="A comprehensive overview of machine learning concepts.",
        detailed_notes="## Chapter 1\n\nML is a branch of AI...\n\n## Chapter 2\n\nDeep learning...",
        key_concepts=["Supervised Learning: uses labeled data",
                       "Unsupervised Learning: discovers patterns",
                       "Deep Learning: multi-layer neural networks"],
        glossary=[
            GlossaryEntry(term="CNN", definition="Convolutional Neural Network", related_terms=["DL", "CV"]),
            GlossaryEntry(term="RNN", definition="Recurrent Neural Network", related_terms=["NLP"]),
        ],
        timeline=[
            TimelineEntry(position="p.1", title="Introduction to ML", summary="Overview"),
            TimelineEntry(position="p.5", title="Deep Learning", summary="Neural networks"),
        ],
        cheat_sheet="| Algorithm | Type | Use Case |\n|-----------|------|----------|\n| CNN | DL | Images |",
        takeaways=["Start with supervised learning", "Use CNN for image tasks"],
        learning_path={
            "prerequisites": ["Linear Algebra", "Statistics"],
            "next_steps": ["NLP", "Computer Vision"],
            "resources": ["Deep Learning Book by Goodfellow"],
        },
        citations=[chapter_one, chapter_two],
        quiz_questions=[
            QuizQuestion(
                question="What is supervised learning?",
                options=["A. Learning with labels", "B. Learning without labels",
                         "C. Reinforcement learning", "D. None of the above"],
                answer="A. Learning with labels",
                explanation="Supervised learning uses labeled data.",
                difficulty=Difficulty.EASY,
                question_type=QuestionType.MULTIPLE_CHOICE,
                citation=chapter_one,
            ),
            QuizQuestion(
                question="You have 10k unlabeled images. What approach would you use?",
                options=[
                    "A. Unsupervised learning",
                    "B. Ordinary supervised learning",
                    "C. Manual sorting only",
                    "D. No learning method",
                ],
                answer="A. Unsupervised learning",
                explanation="Without labels, supervised learning is not directly possible.",
                difficulty=Difficulty.HARD,
                question_type=QuestionType.SCENARIO,
                citation=chapter_one,
            ),
        ],
        flashcards=[
            Flashcard(
                front="What is ML?", back="A branch of AI.", tags=["ML"],
                citation=chapter_one,
            ),
            Flashcard(
                front="What is CNN?", back="Convolutional Neural Network.", tags=["DL"],
                citation=chapter_two,
            ),
        ],
        practice_exercises=[
            PracticeExercise(
                title="Build a Simple Classifier",
                description="Implement a logistic regression classifier on the Iris dataset.",
                difficulty=Difficulty.MEDIUM,
                hints=["Use sklearn", "Split data 80/20"],
                solution="from sklearn.linear_model import LogisticRegression...",
                exercise_type="implementation",
                citation=chapter_one,
            ),
        ],
    )
