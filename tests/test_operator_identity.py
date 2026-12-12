"""The operator's name, entered at every start and recorded with each grab, edit and export (ADR 0057)."""

import pytest

from operator_identity import NOT_RECORDED, clean_operator_name, display_operator


def test_operator_name_is_trimmed_and_collapsed() -> None:
    assert clean_operator_name("  Mario   Rossi ") == "Mario Rossi"


def test_blank_operator_name_is_refused() -> None:
    with pytest.raises(ValueError, match="nome e cognome"):
        clean_operator_name("   ")


def test_operator_name_needs_a_letter() -> None:
    with pytest.raises(ValueError, match="nome e cognome"):
        clean_operator_name("1234")


def test_operator_name_drops_control_characters() -> None:
    assert clean_operator_name("Ma\x00rio") == "Mario"


def test_tab_between_names_becomes_one_space() -> None:
    assert clean_operator_name("Mario\t\nRossi") == "Mario Rossi"


def test_operator_name_is_stored_in_composed_form() -> None:
    assert clean_operator_name("Nicolò Bianchi") == "Nicolò Bianchi"


def test_operator_name_of_80_characters_is_kept() -> None:
    assert clean_operator_name("a" * 80) == "a" * 80


def test_operator_name_over_80_characters_is_refused() -> None:
    with pytest.raises(ValueError, match="nome e cognome"):
        clean_operator_name("a" * 81)


def test_missing_operator_displays_non_registrato() -> None:
    assert display_operator(None) == NOT_RECORDED == "non registrato"


def test_recorded_operator_displays_as_recorded() -> None:
    assert display_operator("Mario Rossi") == "Mario Rossi"
