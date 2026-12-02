"""Models with different question orders: export, statistics and voids match questions by original_id."""
import json

import pandas as pd

from pexams import analysis, utils
from pexams.generate_exams import generate_exams
from pexams.schemas import PexamOption, PexamQuestion


def _questions(n=6):
    return [PexamQuestion(id=i, text=f"Question {i}", options=[PexamOption(text=f"q{i} right", is_correct=True),
                                                                PexamOption(text=f"q{i} wrong", is_correct=False)])
            for i in range(1, n + 1)]


def _model(order, correct_first=True):
    """Solutions of a model as load_solutions gives them: number -> dump, with original_id."""
    out = {}
    for number, original in enumerate(order, 1):
        options = [{"text": f"q{original} right"}, {"text": f"q{original} wrong"}]
        out[number] = {"original_id": original, "options": options if correct_first else options[::-1],
                       "correct_answer_index": 0 if correct_first else 1, "points": 1.0}
    return out


def test_each_model_has_its_own_order(tmp_path):
    utils.set_seeds(seed_questions=1, seed_answers=1)
    generate_exams(_questions(8), str(tmp_path), num_models=4, lang="en")
    orders = []
    for m in range(1, 5):
        data = json.loads((tmp_path / f"exam_model_{m}_questions.json").read_text())
        orders.append(tuple(q["original_id"] for q in data["questions"]))
        assert [q["id"] for q in data["questions"]] == list(range(1, 9))
    assert len(set(orders)) == 4
    assert all(sorted(o) == list(range(1, 9)) for o in orders)


def test_statistics_and_voids_follow_original_id():
    solutions = {"1": _model([1, 2, 3]), "2": _model([3, 1, 2], correct_first=False)}
    # Model 2, number 1 is original question 3; the student picks its right option (letter B).
    df = pd.DataFrame([{"model_id": 2, "answer_1": "B", "answer_2": "NA", "answer_3": "A"}])
    translated = analysis._get_translated_answers(df, solutions)
    rows = {r.question_id: r.ref_answer_idx for r in translated.itertuples()}
    assert rows == {3: 0, 1: "NA", 2: 1}

    assert analysis.voids_per_model(solutions, [3]) == {"1": [3], "2": [1]}
    assert analysis.voids_per_model(solutions, []) == {"1": [], "2": []}


def test_voids_by_id_and_by_number_of_model_1():
    solutions = {"1": _model([1, 2, 3]), "2": _model([3, 1, 2], correct_first=False)}
    # By id: the same question in both models, whatever its number
    assert analysis.voids_per_model(solutions, ["3"]) == {"1": [3], "2": [1]}
    # Numbers are those of model 1; ids and numbers can be mixed, without repeats
    assert analysis.voids_per_model(solutions, [1, "2"]) == {"1": [1, 2], "2": [2, 3]}
    assert analysis.voids_per_model(solutions, [3, "3"]) == {"1": [3], "2": [1]}
    # An id that no question has is left out, and reported
    assert analysis.voids_per_model(solutions, ["Q_X"]) == {"1": [], "2": []}
    assert analysis.unknown_void_ids(solutions, [2, "Q_X", "1"]) == ["Q_X"]


def test_parse_void_list():
    assert analysis.parse_void_list("3, TF_000008,3,,7") == [3, "TF_000008", 7]
    assert analysis.parse_void_list(None) == []


def test_marks_with_a_void_by_id():
    solutions = {"1": _model([1, 2, 3]), "2": _model([3, 1, 2], correct_first=False)}
    # Model 2: number 1 is question 3 (right answer B), numbers 2 and 3 are questions 1 and 2.
    df = pd.DataFrame([{"model_id": 1, "answer_1": "A", "answer_2": "A", "answer_3": "B"},
                       {"model_id": 2, "answer_1": "A", "answer_2": "B", "answer_3": "B"}])
    analysis._add_marks(df, solutions, 3.0, ["3"], [], 0.0)
    assert list(df["max_score_adjusted"]) == [2.0, 2.0]
    assert list(df["score_adjusted"]) == [2.0, 2.0]
