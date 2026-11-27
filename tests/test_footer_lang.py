"""The running footer of every page is printed in the language of --lang."""
from pexams.generate_exams import footer_template
from pexams.translations import LANG_STRINGS


def test_every_language_has_the_footer_strings():
    for lang, strings in LANG_STRINGS.items():
        assert strings.get("model"), lang
        assert "{page}" in strings["page_of"] and "{pages}" in strings["page_of"], lang


def test_footer_template_is_translated():
    assert footer_template(2, "en") == "Model 2 - Page {page} of {pages}"
    assert footer_template(2, "es") == "Modelo 2 - Página {page} de {pages}"
    assert footer_template(3, "xx") == "Model 3 - Page {page} of {pages}"  # unknown language: English
