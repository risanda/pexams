"""--pack-questions: the order that fills the columns, and an exam that takes fewer pages with it."""
import json

from pexams import utils
from pexams.generate_exams import generate_exams
from pexams.packing import pack_columns
from pexams.schemas import PexamOption, PexamQuestion


def test_fewest_pages_and_tallest_first():
    heights = {"a": 60, "b": 50, "c": 40, "d": 40, "e": 30, "f": 20}
    cols = pack_columns(heights, columns=2, column_height=100, first_column_height=80)
    assert sorted(k for col in cols for k in col) == sorted(heights)
    caps = [80, 80, 100, 100]
    for col, cap in zip(cols, caps):
        assert sum(heights[k] for k in col) <= cap
        assert [heights[k] for k in col] == sorted((heights[k] for k in col), reverse=True)
    assert len(cols) <= 4  # 240 in 2 pages (160 + 200 of room)


def test_a_question_taller_than_a_column_cannot_be_packed():
    assert pack_columns({"a": 120, "b": 10}, columns=2, column_height=100, first_column_height=80) is None
    assert pack_columns({}, columns=2, column_height=100, first_column_height=80) == []


def test_deterministic():
    heights = {str(i): 10 + (i * 37) % 60 for i in range(20)}
    assert pack_columns(heights, 2, 200, 150) == pack_columns(heights, 2, 200, 150)


def _questions():
    # Alternating tall and short questions: in this order a column often ends with room wasted.
    out = []
    for i in range(1, 25):
        lines = 14 if i % 3 == 0 else 1
        text = f"Question {i}." + " <br> line" * lines
        out.append(PexamQuestion(id=i, text=text, options=[PexamOption(text=f"q{i} right", is_correct=True),
                                                         PexamOption(text=f"q{i} wrong", is_correct=False)]))
    return out


def test_packed_exam_is_shorter_and_same_order_in_every_model(tmp_path):
    from pypdf import PdfReader

    pages = {}
    for pack in (False, True):
        out = tmp_path / str(pack)
        utils.set_seeds(seed_questions=None, seed_answers=3)
        generate_exams(_questions(), str(out), num_models=2, columns=2, lang="en", pack_questions=pack)
        pages[pack] = len(PdfReader(str(out / "exam_model_1.pdf")).pages)
        orders = [[q["original_id"] for q in json.loads((out / f"exam_model_{m}_questions.json").read_text())["questions"]]
                  for m in (1, 2)]
        assert orders[0] == orders[1]
        assert [q["id"] for q in json.loads((out / "exam_model_1_questions.json").read_text())["questions"]] == \
            list(range(1, 25))
        assert not (out / "_pack_questions.html").exists() and not (out / "_pack_questions.pdf").exists()
    assert pages[True] < pages[False]
