"""--model-bubbles: the answer sheet has a box per model, which the student marks, instead of the
model number printed; the correction reads the marked box."""
import csv

import cv2
import numpy as np
import pytest

from pexams import layout
from pexams.correct_exams import PX_PER_MM, _read_model_boxes, annotate_answer_sheet
from pexams.generate_exams import _box_style, _generate_answer_sheet_html
from pexams.header_reading import read_header_llm
from pexams.schemas import PexamOption, PexamQuestion


def _questions(n=5):
    return [PexamQuestion(id=i, text=f"Q{i}", options=[PexamOption(text=t, is_correct=(t == "a")) for t in "abcd"])
            for i in range(1, n + 1)]


def _blank_sheet():
    return np.full((int(layout.PRINTABLE_HEIGHT * PX_PER_MM), int(layout.PRINTABLE_WIDTH * PX_PER_MM), 3), 255, np.uint8)


def _fill(image, box):
    (x0, y0), (x1, y1) = box.top_left, box.bottom_right
    image[int(y0 * PX_PER_MM):int(y1 * PX_PER_MM), int(x0 * PX_PER_MM):int(x1 * PX_PER_MM)] = 20


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.images = reply, []

    def complete(self, prompt, images=(), **kwargs):
        self.images.append(len(images))
        return self.reply, {}


def test_model_boxes_sit_between_the_exam_info_and_the_student_id():
    data = layout.get_answer_sheet_layout(_questions(), model_choices=4)
    assert sorted(data.model_boxes) == [1, 2, 3, 4] == sorted(data.model_numbers)
    for box in data.model_boxes.values():
        assert box.top_left[1] > layout.MODEL_NUMBERS_TOP and box.bottom_right[1] < layout.STUDENT_ID_LABEL_POS[1]
    assert data.model_boxes[10 if 10 in data.model_boxes else 4].bottom_right[0] < layout.INSTRUCTIONS_POS[0]
    assert layout.get_answer_sheet_layout(_questions(), model_choices=layout.MAX_MODEL_BOXES) \
        .model_boxes[layout.MAX_MODEL_BOXES].bottom_right[0] < layout.INSTRUCTIONS_POS[0]
    assert layout.get_answer_sheet_layout(_questions()).model_boxes == {}
    with pytest.raises(ValueError):
        layout.get_answer_sheet_layout(_questions(), model_choices=layout.MAX_MODEL_BOXES + 1)


def test_the_answer_sheet_is_the_same_for_every_model():
    sheets = [_generate_answer_sheet_html(_questions(), model, "T", "C", "2026-01-01", lang="es", model_choices=4)
              for model in (1, 2)]
    assert sheets[0] == sheets[1]
    assert "<b>Modelo</b>" in sheets[0] and "model-id-text" not in sheets[0]
    data = layout.get_answer_sheet_layout(_questions(), model_choices=4)
    assert sheets[0].count('class="option-box"') == 4 + sum(len(v) for v in data.answer_boxes.values())
    # Without the option, the model number is printed as before.
    assert 'class="model-id-text"' in _generate_answer_sheet_html(_questions(), 2, "T", None, None, lang="es")


def test_the_choice_is_recorded_next_to_the_exams(tmp_path):
    assert layout.read_model_choices(str(tmp_path)) == 0
    layout.write_model_choices(str(tmp_path), 4)
    assert layout.read_model_choices(str(tmp_path)) == 4
    layout.write_model_choices(str(tmp_path), 0)  # regenerated without --model-bubbles
    assert layout.read_model_choices(str(tmp_path)) == 0


def test_the_marked_box_gives_the_model():
    data = layout.get_answer_sheet_layout(_questions(), model_choices=4)
    image = _blank_sheet()
    assert _read_model_boxes(image, data, None, PX_PER_MM) == ""
    _fill(image, data.model_boxes[3])
    assert _read_model_boxes(image, data, None, PX_PER_MM) == "3"


def test_two_marked_boxes_are_resolved_by_the_llm_or_left_unread():
    data = layout.get_answer_sheet_layout(_questions(), model_choices=4)
    image = _blank_sheet()
    _fill(image, data.model_boxes[2])
    _fill(image, data.model_boxes[3])
    assert _read_model_boxes(image, data, None, PX_PER_MM) == ""
    assert _read_model_boxes(image, data, FakeLLM('{"model": "3", "reason": "2 is crossed out"}'), PX_PER_MM) == "3"
    assert _read_model_boxes(image, data, FakeLLM('{"model": "1", "reason": "?"}'), PX_PER_MM) == ""  # not marked
    assert _read_model_boxes(image, data, FakeLLM('{"model": "", "reason": "?"}'), PX_PER_MM) == ""


def test_the_llm_header_reading_skips_the_model_box():
    data = layout.get_answer_sheet_layout(_questions(), model_choices=4)
    llm = FakeLLM('{"model_id": "", "student_id": "ABC123", "student_name": "Ana"}')
    header = read_header_llm(_blank_sheet(), data, data, PX_PER_MM, llm, with_model=False)
    assert llm.images == [2] and header["student_id"] == "ABC123"


def test_the_annotated_sheet_frames_the_marked_model():
    data = layout.get_answer_sheet_layout(_questions(), model_choices=4)
    annotated = annotate_answer_sheet(_blank_sheet(), data, model_id="2")
    (x0, y0), (x1, y1) = data.model_boxes[2].top_left, data.model_boxes[2].bottom_right
    frame = annotated[int(y0 * PX_PER_MM) - 1:int(y1 * PX_PER_MM) + 2, int(x0 * PX_PER_MM) - 1:int(x1 * PX_PER_MM) + 2]
    assert (frame[:, :, 0] > 200).any() and (frame[:, :, 2] < 50).any()  # blue
    (mx0, my0), (mx1, my1) = data.model_id_box.top_left, data.model_id_box.bottom_right
    assert (annotated[int(my0 * PX_PER_MM):int(my1 * PX_PER_MM), int(mx0 * PX_PER_MM):int(mx1 * PX_PER_MM)] == 255).all()


class FakeHeaderReader:
    """Reads no header: the model comes from the marked box, the student is made up."""
    llm = None
    ready = True

    def __init__(self, *args, **kwargs):
        pass

    def read_model_id(self, warped_sheet, header_layout, page_number, read_model_box=True):
        assert not read_model_box
        return "", None

    def read_student(self, warped_sheet, sheet_layout, header, page_number):
        return f"ID{page_number:04d}", f"Student {page_number}"


def test_generate_and_correct_with_model_bubbles(tmp_path, monkeypatch):
    pytest.importorskip("pdf2image")
    from pexams import correct_exams, generate_exams, utils

    questions = _questions(8)
    exam_dir = tmp_path / "exam"
    # A one-letter title like "T" can pass for a fiducial cross when the scan is re-aligned.
    generate_exams.generate_exams(questions, str(exam_dir), num_models=3, exam_title="Examen parcial",
                                  exam_course="Signals", exam_date="2026-11-27", lang="en",
                                  model_bubbles=True, generate_references=True)
    if not (exam_dir / "reference_scans").exists():
        pytest.skip("poppler is needed to render the reference scans")
    assert layout.read_model_choices(str(exam_dir)) == 3

    # The answer sheet shows no model, not even in the footer; the questions are numbered from 1.
    from pypdf import PdfReader
    pages = [PdfReader(str(exam_dir / f"exam_model_{m}.pdf")).pages for m in (1, 2)]
    assert pages[0][0].extract_text() == pages[1][0].extract_text() and " - Page " not in pages[0][0].extract_text()
    assert pages[0][2].extract_text().rstrip().endswith(f"Model 1 - Page 1 of {len(pages[0]) - 2}")

    monkeypatch.setattr(correct_exams, "HeaderReader", FakeHeaderReader)
    _, solutions_simple, _ = utils.load_solutions(str(exam_dir))
    out = tmp_path / "correction"
    assert correct_exams.correct_exams(
        input_path=str(exam_dir / "reference_scans"), solutions_per_model=solutions_simple, output_dir=str(out),
        questions_dir=str(exam_dir))
    with open(out / "correction_results.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    # reference_scan_model_1.png ... _3.png, each with its model box and the correct answers marked.
    assert [row["model_id"] for row in rows] == ["1", "2", "3"]
    assert all(float(row["score"]) == float(row["total_points"]) == 8 for row in rows)


def test_mark_model_fills_the_box_of_each_model():
    sheets = {model: _generate_answer_sheet_html(_questions(), model, "T", None, None, lang="es", model_choices=4,
                                                 mark_model=True) for model in (1, 3)}
    assert sheets[1] != sheets[3]
    data = layout.get_answer_sheet_layout(_questions(), model_choices=4)
    for model, sheet in sheets.items():
        assert sheet.count('class="option-box marked"') == 1
        assert f'class="option-box marked" style="{_box_style(data.model_boxes[model])}"' in sheet


def test_the_printed_mark_is_read_as_the_model(tmp_path):
    """--mark-model: each model's sheet, as printed, already reads as its model."""
    pytest.importorskip("pdf2image")
    from pexams import generate_exams
    from pexams.simulated_scans import _warped_answer_sheet

    questions = _questions(8)
    exam_dir = tmp_path / "exam"
    generate_exams.generate_exams(questions, str(exam_dir), num_models=3, exam_title="Examen parcial",
                                  exam_date="2026-11-27", lang="en", mark_model=True)
    assert layout.read_model_choices(str(exam_dir)) == 3  # implies --model-bubbles
    data = layout.get_answer_sheet_layout(questions, model_choices=3)
    for model in (1, 2, 3):
        sheet = _warped_answer_sheet(str(exam_dir / f"exam_model_{model}.pdf"), "test")
        if sheet is None:
            pytest.skip("poppler is needed to render the answer sheet")
        assert _read_model_boxes(sheet, data, None, PX_PER_MM) == str(model)
