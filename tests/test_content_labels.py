"""The content label of a Gestione Fidi guarantee tooltip: the field it fills, never its row."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.content_labels import DROPPED, Relabel, content_label, read_labels, write_labels

CORPUS = {"source": "bper-emulator-window-shapes", "version": 2}


def test_names_a_tooltip_that_fills_the_mortgage_field_view_eight() -> None:
    assert content_label(["importo_euro", "tooltip_descrizione_ipoteca"]) == "8"


def test_names_a_tooltip_that_fills_the_dr_bis_field_view_seven() -> None:
    assert content_label(["tooltip_descrizione_consap_dr_bis"]) == "7"


def test_drops_a_guarantee_tooltip_that_fills_no_field() -> None:
    assert content_label(["importo_euro", "scadenza"]) == DROPPED


def test_refuses_a_frame_that_fills_both_guarantee_fields() -> None:
    with pytest.raises(ValueError, match="both"):
        content_label(["tooltip_descrizione_consap_dr_bis", "tooltip_descrizione_ipoteca"])


def test_reads_back_the_labels_it_wrote(tmp_path: Path) -> None:
    frames = [Relabel("a/fidi-07.png", "sha-a", "7", "8"), Relabel("a/fidi-08.png", "sha-b", "8", DROPPED)]
    write_labels(tmp_path / "labels.json", CORPUS, frames)

    assert read_labels(tmp_path / "labels.json", CORPUS) == {frame.file: frame for frame in frames}


def test_refuses_the_labels_of_another_corpus(tmp_path: Path) -> None:
    write_labels(tmp_path / "labels.json", CORPUS, [Relabel("a/fidi-07.png", "sha-a", "7", "8")])

    with pytest.raises(ValueError, match="corpus"):
        read_labels(tmp_path / "labels.json", {**CORPUS, "version": 1})
