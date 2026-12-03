"""The instructions box of the answer sheet: --sheet-note and --no-incorrect-example."""
from pexams.generate_exams import _generate_answer_sheet_html
from pexams.schemas import PexamOption, PexamQuestion


def _questions(n=3):
    return [PexamQuestion(id=i, text=f"q{i}", options=[PexamOption(text="a", is_correct=True),
                                                         PexamOption(text="b", is_correct=False)])
            for i in range(1, n + 1)]


def test_default_box_has_both_examples_and_no_note():
    html = _generate_answer_sheet_html(_questions(), 1, "T", None, None, lang="en")
    assert 'class="example-box correct"' in html and 'class="example-box incorrect"' in html
    assert html.count("<li") == 3


def test_note_is_one_more_point_in_markdown():
    html = _generate_answer_sheet_html(_questions(), 1, "T", None, None, lang="en",
                                       sheet_note="**Data:** mark the model; without it the sheet is *not* corrected.")
    box = html[html.index('class="instructions-box"'):]
    assert html.count("<li") == 4
    assert "<li><strong>Data:</strong> mark the model; without it the sheet is <em>not</em> corrected.</li>" in box


def test_without_the_incorrect_example():
    html = _generate_answer_sheet_html(_questions(), 1, "T", None, None, lang="es", incorrect_example=False)
    assert 'class="example-box correct"' in html and 'class="example-box incorrect"' not in html
    assert "Incorrecto" not in html and "Correcto" in html


def test_header_only_ignores_the_box_options():
    html = _generate_answer_sheet_html(_questions(), 1, "T", None, None, header_only=True,
                                       sheet_note="note", incorrect_example=False)
    assert "instructions-box" not in html and "note" not in html


def test_cli_flags_reach_generate_exams():
    import argparse

    from pexams.main import add_generate_pdf_arguments
    parser = argparse.ArgumentParser()
    add_generate_pdf_arguments(parser)
    args = parser.parse_args(["--sheet-note", "x", "--no-incorrect-example"])
    assert args.sheet_note == "x" and args.no_incorrect_example
    args = parser.parse_args([])
    assert args.sheet_note is None and not args.no_incorrect_example
