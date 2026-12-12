"""The offline labelling tool maps a page name to its frame cluster (tools/build_frame_registry.py)."""

from __future__ import annotations

import pytest

from tools.build_frame_registry import _cluster_from_name


@pytest.mark.parametrize(("name", "cluster"), [
    ("Gestione Fidi e Garanzie - Tooltip CONSAP DR BIS", "7"),
    ("Gestione Fidi e Garanzie - Tooltip IPOTECA", "8"),
    # Labels written before the rename of 05/12/2026 still name the same clusters.
    ("Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie (riga 1)", "7"),
    ("Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie (riga 2)", "8"),
], ids=["consap", "ipoteca", "former-row-1", "former-row-2"])
def test_a_view_name_maps_to_its_cluster(name: str, cluster: str) -> None:
    assert _cluster_from_name(name) == cluster


def test_a_name_outside_the_process_is_a_negative() -> None:
    assert _cluster_from_name("Gestione Documentale") == "altro"
