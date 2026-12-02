"""Options that are one image each are laid out in a 2 x 2 grid, and their statistics keep the whole text."""
import pandas as pd

from pexams import analysis
from pexams.generate_exams import _generate_questions_markdown
from pexams.markdown_render import is_image_only
from pexams.schemas import PexamOption, PexamQuestion


def test_is_image_only():
    assert is_image_only("![w:40mm center|panel a](figs/q_a.png)")
    assert is_image_only("  ![](q.png)\n")
    assert not is_image_only("The panel ![](q.png)")
    assert not is_image_only("$x(t)$")
    assert not is_image_only("")


def test_image_options_go_in_a_grid():
    panels = PexamQuestion(id=1, text="Which panel?", options=[
        PexamOption(text=f"![panel {n}](q_{n}.png)", is_correct=n == "a") for n in "abcd"])
    plain = PexamQuestion(id=2, text="Which number?", options=[
        PexamOption(text="1", is_correct=True), PexamOption(text="![](q.png) or 2", is_correct=False)])
    html = _generate_questions_markdown([panels, plain])
    assert html.count('class="options-block options-grid"') == 1
    assert html.count('class="options-block"') == 1


def test_statistics_keep_image_options_whole(tmp_path):
    options = [{"text": f"![w:40mm center|panel {n}](../cuestiones/figuras/QUESTION_01_{n}.png)"} for n in "abcd"]
    solutions = {"1": {1: {"original_id": "Q1", "text": "Which panel?", "options": options}}}
    df = pd.DataFrame([{"model_id": 1, "answer_1": "B"}])
    analysis._save_answer_stats_csv(analysis._get_translated_answers(df, solutions), solutions, str(tmp_path))
    stats = pd.read_csv(tmp_path / "question_stats.csv")
    texts = [stats.loc[0, f"option_{x}_text"] for x in "ABCD"]
    assert texts == [o["text"] for o in options]
    assert stats.loc[0, "option_B_count"] == 1
