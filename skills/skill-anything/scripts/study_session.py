#!/usr/bin/env python3
"""Spaced-repetition (SM-2) flashcard & quiz session engine for Skill-Anything.

Works both interactively in a terminal and as a stateless JSON helper for AI
agents (Claude Code, Codex, Cursor, Agensi) running chat-based study sessions.

Progress is persisted next to the pack file as `<pack-stem>.progress.json`.

Usage:
    python scripts/study_session.py stats output/pack.yaml
    python scripts/study_session.py next-card output/pack.yaml --json
    python scripts/study_session.py record-review output/pack.yaml --card-index 0 --rating good
    python scripts/study_session.py quiz-list output/pack.yaml --count 5 --difficulty hard --json
    python scripts/study_session.py grade output/pack.yaml --question-index 0 --answer "A"
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any


def load_pack(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Pack file not found: {path}")
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        try:
            import yaml  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError(
                "PyYAML is required to read .yaml packs (or save the pack as .json)."
            ) from exc
        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a mapping at top level of {path}")
    return data


def progress_path_for(pack_path: Path) -> Path:
    return pack_path.with_name(f"{pack_path.stem}.progress.json")


def load_progress(pack_path: Path) -> dict[str, Any]:
    p = progress_path_for(pack_path)
    if not p.exists():
        return {"cards": {}, "quiz_history": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("cards", {})
            data.setdefault("quiz_history", [])
            return data
    except Exception:
        pass
    return {"cards": {}, "quiz_history": []}


def save_progress(pack_path: Path, state: dict[str, Any]) -> Path:
    p = progress_path_for(pack_path)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def sm2_update(
    card_state: dict[str, Any], rating: str, today: date | None = None
) -> dict[str, Any]:
    """Update a card's SM-2 schedule given rating: again | hard | good | easy."""
    quality_map = {"again": 1, "hard": 3, "good": 4, "easy": 5}
    if rating not in quality_map:
        raise ValueError(f"Unsupported rating '{rating}'. Choose from: again, hard, good, easy.")
    q = quality_map[rating]
    today = today or date.today()

    reps = int(card_state.get("repetitions", 0))
    interval = int(card_state.get("interval", 0))
    ease = float(card_state.get("ease_factor", 2.5))

    if q < 3:
        reps = 0
        interval = 1
    else:
        if reps == 0:
            interval = 1
        elif reps == 1:
            interval = 6
        else:
            interval = max(1, round(interval * ease))
        if rating == "hard":
            interval = max(1, round(interval * 0.8))
        elif rating == "easy":
            interval = max(interval + 1, round(interval * 1.3))
        reps += 1

    ease = max(1.3, round(ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)), 2))
    due = (today + timedelta(days=interval)).isoformat()

    return {
        "repetitions": reps,
        "interval": interval,
        "ease_factor": ease,
        "due": due,
        "last_rating": rating,
        "last_reviewed": today.isoformat(),
    }


def check_quiz_answer(question: dict[str, Any], user_answer: str) -> dict[str, Any]:
    q_type = str(question.get("type", "multiple_choice"))
    options = question.get("options") or []
    expected = str(question.get("answer", "")).strip()
    user = user_answer.strip()

    is_open = q_type in ("short_answer", "comparison") or (q_type == "scenario" and not options)
    if is_open:
        return {
            "auto_graded": False,
            "correct": None,
            "reference_answer": expected,
            "explanation": question.get("explanation", ""),
        }

    u_up = user.upper()
    correct = False
    if u_up == expected.upper():
        correct = True
    elif len(u_up) == 1 and options:
        for opt in options:
            opt_up = str(opt).strip().upper()
            if (
                opt_up.startswith(u_up + ".")
                or opt_up.startswith(u_up + ")")
                or opt_up.startswith(u_up + " ")
            ):
                correct = str(opt).strip().lower() == expected.lower()
                break
    elif q_type == "true_false":
        truthy = {"A", "TRUE", "T", "YES", "Y"}
        falsy = {"B", "FALSE", "F", "NO", "N"}
        ans_true = expected.upper() in {"TRUE", "T", "YES"}
        correct = (u_up in truthy and ans_true) or (u_up in falsy and not ans_true)

    return {
        "auto_graded": True,
        "correct": correct,
        "reference_answer": expected,
        "explanation": question.get("explanation", ""),
    }


def cmd_stats(pack_path: Path, as_json: bool) -> int:
    pack = load_pack(pack_path)
    state = load_progress(pack_path)
    cards = pack.get("flashcards") or []
    questions = pack.get("quiz_questions") or []
    today_iso = date.today().isoformat()

    due_count = 0
    mastered = 0
    for idx in range(len(cards)):
        cs = state["cards"].get(str(idx))
        if not cs or cs.get("due", today_iso) <= today_iso:
            due_count += 1
        if cs and cs.get("repetitions", 0) >= 2 and cs.get("interval", 0) >= 6:
            mastered += 1

    payload = {
        "title": pack.get("title", pack_path.stem),
        "total_flashcards": len(cards),
        "due_flashcards": due_count,
        "mastered_flashcards": mastered,
        "total_quiz_questions": len(questions),
        "total_exercises": len(pack.get("practice_exercises") or []),
        "progress_file": str(progress_path_for(pack_path)),
    }
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Pack: {payload['title']}")
        print(
            f"Flashcards: {payload['total_flashcards']} total | "
            f"{payload['due_flashcards']} due | {payload['mastered_flashcards']} mastered"
        )
        print(f"Quiz questions: {payload['total_quiz_questions']}")
        print(f"Exercises: {payload['total_exercises']}")
    return 0


def cmd_next_card(pack_path: Path, tag: str | None, as_json: bool) -> int:
    pack = load_pack(pack_path)
    state = load_progress(pack_path)
    cards = pack.get("flashcards") or []
    today_iso = date.today().isoformat()

    due_candidates: list[tuple[str, int, dict[str, Any]]] = []
    for idx, card in enumerate(cards):
        if tag and tag.lower() not in [str(t).lower() for t in card.get("tags", [])]:
            continue
        cs = state["cards"].get(str(idx))
        due = cs.get("due", "0000-01-01") if cs else "0000-01-01"
        if due <= today_iso:
            due_candidates.append((due, idx, card))

    if not due_candidates:
        result: dict[str, Any] = {"due": False, "message": "All flashcards are caught up for today."}
        print(json.dumps(result, ensure_ascii=False, indent=2) if as_json else result["message"])
        return 0

    due_candidates.sort(key=lambda x: (x[0], x[1]))
    _, idx, card = due_candidates[0]
    payload = {
        "due": True,
        "remaining_due": len(due_candidates),
        "card_index": idx,
        "front": card.get("front", ""),
        "back": card.get("back", ""),
        "tags": card.get("tags", []),
        "schedule": state["cards"].get(str(idx), {"repetitions": 0, "interval": 0, "ease_factor": 2.5}),
    }
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"[Card #{idx}] ({len(due_candidates)} due)")
        print(f"Front: {payload['front']}")
        print(f"Back:  {payload['back']}")
    return 0


def cmd_record_review(pack_path: Path, card_index: int, rating: str) -> int:
    pack = load_pack(pack_path)
    cards = pack.get("flashcards") or []
    if not (0 <= card_index < len(cards)):
        raise IndexError(f"card_index {card_index} out of range (0..{max(0, len(cards) - 1)})")

    state = load_progress(pack_path)
    prev = state["cards"].get(str(card_index), {})
    updated = sm2_update(prev, rating)
    state["cards"][str(card_index)] = updated
    save_progress(pack_path, state)
    print(json.dumps({"card_index": card_index, "schedule": updated}, ensure_ascii=False, indent=2))
    return 0


def cmd_quiz_list(
    pack_path: Path,
    count: int | None,
    difficulty: str | None,
    shuffle: bool,
    as_json: bool,
) -> int:
    pack = load_pack(pack_path)
    indexed = list(enumerate(pack.get("quiz_questions") or []))
    if difficulty:
        indexed = [(i, q) for i, q in indexed if str(q.get("difficulty", "")).lower() == difficulty.lower()]
    if shuffle:
        random.shuffle(indexed)
    if count is not None:
        indexed = indexed[:count]

    items = [
        {
            "question_index": i,
            "type": q.get("type", "multiple_choice"),
            "difficulty": q.get("difficulty", "medium"),
            "question": q.get("question", ""),
            "options": q.get("options", []),
            "answer": q.get("answer", ""),
            "explanation": q.get("explanation", ""),
        }
        for i, q in indexed
    ]
    if as_json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
    else:
        for num, item in enumerate(items, 1):
            print(f"Q{num} [#{item['question_index']}] ({item['difficulty']}, {item['type']}): {item['question']}")
            for opt in item["options"]:
                print(f"  {opt}")
    return 0


def cmd_grade(pack_path: Path, question_index: int, answer: str) -> int:
    pack = load_pack(pack_path)
    questions = pack.get("quiz_questions") or []
    if not (0 <= question_index < len(questions)):
        raise IndexError(f"question_index {question_index} out of range")
    result = check_quiz_answer(questions[question_index], answer)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="SM-2 flashcard review and quiz session helper for Skill-Anything."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_stats = sub.add_parser("stats", help="Show study pack & SM-2 progress stats")
    p_stats.add_argument("pack", type=Path)
    p_stats.add_argument("--json", action="store_true")

    p_next = sub.add_parser("next-card", help="Get the next due flashcard")
    p_next.add_argument("pack", type=Path)
    p_next.add_argument("--tag", help="Filter by tag")
    p_next.add_argument("--json", action="store_true")

    p_rec = sub.add_parser("record-review", help="Record an SM-2 review rating")
    p_rec.add_argument("pack", type=Path)
    p_rec.add_argument("--card-index", type=int, required=True)
    p_rec.add_argument("--rating", choices=["again", "hard", "good", "easy"], required=True)

    p_qlist = sub.add_parser("quiz-list", help="List quiz questions")
    p_qlist.add_argument("pack", type=Path)
    p_qlist.add_argument("-n", "--count", type=int)
    p_qlist.add_argument("-d", "--difficulty", choices=["easy", "medium", "hard"])
    p_qlist.add_argument("--no-shuffle", action="store_true")
    p_qlist.add_argument("--json", action="store_true")

    p_grade = sub.add_parser("grade", help="Grade an answer for a quiz question")
    p_grade.add_argument("pack", type=Path)
    p_grade.add_argument("--question-index", type=int, required=True)
    p_grade.add_argument("--answer", required=True)

    args = parser.parse_args()
    try:
        if args.command == "stats":
            return cmd_stats(args.pack, args.json)
        if args.command == "next-card":
            return cmd_next_card(args.pack, args.tag, args.json)
        if args.command == "record-review":
            return cmd_record_review(args.pack, args.card_index, args.rating)
        if args.command == "quiz-list":
            return cmd_quiz_list(args.pack, args.count, args.difficulty, not args.no_shuffle, args.json)
        if args.command == "grade":
            return cmd_grade(args.pack, args.question_index, args.answer)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
