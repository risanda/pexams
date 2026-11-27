"""Options in a fixed order: ``## id {shuffle=false correct=C}``.

For questions whose options name parts of a figure ('Figure A' to 'Figure D' for panels A-D):
shuffled, option A could read 'Figure C'. With ``shuffle=false`` the options keep the written
order in every model and export, and ``correct`` says which one is right.
"""
import textwrap
from xml.dom import minidom

import pytest

from pexams import utils
from pexams.generate_exams import _shuffle_model_options
from pexams.io import gift_converter, moodle_xml_converter
from pexams.io.md_converter import (load_questions_from_md, options_in_print_order, parse_questions_markdown,
                                    save_questions_to_md)

MD = textwrap.dedent("""\
    ## fig {shuffle=false correct=C}
    Which panel shows the impulse response?
    * Figure A
    * Figure B
    * Figure C
    * Figure D

    **Explanation:**
    The poles are complex.

    ## free
    Free question
    * Right
    * Wrong 1
    * Wrong 2
    """)


def _load(tmp_path, text=MD):
    path = tmp_path / "q.md"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return {str(q.id): q for q in load_questions_from_md(str(path))}


def test_parsed_options_keep_the_correct_one_first_and_its_position():
    fig, free = parse_questions_markdown(MD)
    assert fig.options == ["Figure C", "Figure A", "Figure B", "Figure D"]
    assert fig.correct_position == 2
    assert options_in_print_order(fig.options, fig.correct_position) == ["Figure A", "Figure B", "Figure C", "Figure D"]
    assert free.correct_position is None
    assert options_in_print_order(free.options, None) == ["Right", "Wrong 1", "Wrong 2"]


def test_loaded_question_keeps_the_written_order(tmp_path):
    questions = _load(tmp_path)
    fig = questions["fig"]
    assert [o.text for o in fig.options] == ["Figure A", "Figure B", "Figure C", "Figure D"]
    assert fig.correct_answer_index == 2 and fig.shuffle_options is False
    assert questions["free"].shuffle_options is True and questions["free"].correct_answer_index == 0


@pytest.mark.parametrize("attrs, index", [
    ("shuffle=false", 0),            # without 'correct', the first option is the correct one
    ("shuffle=false correct=b", 1),  # letters ignore case
    ("shuffle=false correct=4", 3),  # or a 1-based number
    ("shuffle=no correct=A", 0),
])
def test_correct_attribute(tmp_path, attrs, index):
    fig = _load(tmp_path, f"## fig {{{attrs}}}\nQ\n* A\n* B\n* C\n* D\n")["fig"]
    assert [o.text for o in fig.options] == ["A", "B", "C", "D"]
    assert fig.correct_answer_index == index


def test_correct_outside_the_options_skips_the_question(tmp_path, caplog):
    assert _load(tmp_path, "## fig {shuffle=false correct=E}\nQ\n* A\n* B\n* C\n* D\n") == {}
    assert "correct=E" in caplog.text


def test_correct_without_shuffle_false_is_ignored(tmp_path, caplog):
    q = _load(tmp_path, "## q {correct=C}\nQ\n* A\n* B\n* C\n")["q"]
    assert q.shuffle_options is True and q.correct_answer_index == 0
    assert "only applies with shuffle=false" in caplog.text


def test_models_do_not_shuffle_fixed_questions(tmp_path):
    utils.set_seeds(seed_questions=None, seed_answers=3)
    questions = list(_load(tmp_path).values())
    for _ in range(5):
        _shuffle_model_options(questions)
        fig = questions[0]
        assert [o.text for o in fig.options] == ["Figure A", "Figure B", "Figure C", "Figure D"]
        assert [o.is_correct for o in fig.options] == [False, False, True, False]


def test_save_and_load_round_trip(tmp_path):
    out = tmp_path / "saved.md"
    save_questions_to_md(list(_load(tmp_path).values()), str(out))
    text = out.read_text(encoding="utf-8")
    assert "## fig {shuffle=false correct=C}" in text
    assert text.index("Figure A") < text.index("Figure B") < text.index("Figure C")
    again = {str(q.id): q for q in load_questions_from_md(str(out))}
    assert [o.text for o in again["fig"].options] == ["Figure A", "Figure B", "Figure C", "Figure D"]
    assert again["fig"].correct_answer_index == 2


def test_moodle_and_gift_keep_the_order(tmp_path):
    questions = list(_load(tmp_path).values())
    xml = tmp_path / "q.xml"
    moodle_xml_converter.convert_to_moodle_xml(questions, str(xml))
    fig = minidom.parse(str(xml)).getElementsByTagName("question")[0]
    assert fig.getElementsByTagName("shuffleanswers")[0].firstChild.data == "false"
    answers = fig.getElementsByTagName("answer")
    assert [a.getElementsByTagName("text")[0].firstChild.data for a in answers] == [
        "<p>Figure A</p>", "<p>Figure B</p>", "<p>Figure C</p>", "<p>Figure D</p>"]
    assert [a.getAttribute("fraction") for a in answers] == ["0", "0", "100", "0"]

    gift = tmp_path / "q.gift"
    gift_converter.convert_to_gift(questions, str(gift))
    first = gift.read_text(encoding="utf-8").split("\n\n")[0]
    assert [line.strip()[:1] for line in first.splitlines() if line.startswith("\t") and "Figure" in line] == \
        ["~", "~", "=", "~"]
