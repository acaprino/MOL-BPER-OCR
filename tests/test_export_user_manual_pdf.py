"""Unit tests for offline Markdown-to-PDF user manual export and release packaging."""

from __future__ import annotations

import base64
from pathlib import Path
import subprocess
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from tools.export_user_manual_pdf import (
    ManualPdfExportError,
    RenderConfig,
    export_user_manual_pdf,
    render_markdown_document,
    slugify_heading,
)
from tools.package_portable import package_portable

ROOT = Path(__file__).resolve().parents[1]

_ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC"
)


# ============================================================
# Markdown-to-HTML Rendering Behavior
# ============================================================


def test_heading_slugs_match_gfm_punctuation_stripping() -> None:
    seen: dict[str, int] = {}

    first = slugify_heading("8. Uso della GUI desktop (`gui_app.py`): estrazione", seen)
    italian = slugify_heading("4.2 Scheda «Cattura» e velocità", seen)
    duplicate = slugify_heading("4.2 Scheda «Cattura» e velocità", seen)

    assert first == "8-uso-della-gui-desktop-gui_apppy-estrazione"
    assert italian == "42-scheda-cattura-e-velocità"
    assert duplicate == "42-scheda-cattura-e-velocità-1"


def test_markdown_renderer_embeds_local_png_as_data_uri_inside_figure(tmp_path: Path) -> None:
    img_dir = tmp_path / "img"
    img_dir.mkdir()
    (img_dir / "shot.png").write_bytes(_ONE_PIXEL_PNG)
    markdown = "# Titolo\n\n![Schermata iniziale](img/shot.png)\n\n*Didascalia con **enfasi**.*\n"

    rendered = render_markdown_document(
        markdown,
        RenderConfig(base_dir=tmp_path, allowed_root=tmp_path),
    )

    assert '<figure class="manual-figure">' in rendered
    assert "data:image/png;base64," in rendered
    assert "<figcaption>Didascalia con <strong>enfasi</strong>.</figcaption>" in rendered


def test_markdown_renderer_preserves_backslashes_inside_table_code_cells(tmp_path: Path) -> None:
    markdown = (
        "| Variabile | Predefinito | Percorso |\n"
        "|---|---|---|\n"
        "| `EDGE_DIR` | `models\\` | `%LOCALAPPDATA%\\App\\backup\\` |\n"
    )

    rendered = render_markdown_document(
        markdown,
        RenderConfig(base_dir=tmp_path, allowed_root=tmp_path),
    )

    assert "<code>models\\</code>" in rendered
    assert "<code>%LOCALAPPDATA%\\App\\backup\\</code>" in rendered


def test_markdown_renderer_rejects_image_paths_outside_allowed_root(tmp_path: Path) -> None:
    allowed = tmp_path / "docs"
    allowed.mkdir()
    (tmp_path / "outside.png").write_bytes(_ONE_PIXEL_PNG)

    with pytest.raises(ManualPdfExportError, match="escapes allowed directory"):
        render_markdown_document(
            "![Out](../outside.png)\n",
            RenderConfig(base_dir=allowed, allowed_root=allowed),
        )


def test_markdown_renderer_omits_local_file_hrefs_for_relative_markdown_links(tmp_path: Path) -> None:
    markdown = "Premi `F9`, vai a [Quickstart](#2-quickstart) oppure leggi [Guida PEF](guida-pef.md).\n"

    rendered = render_markdown_document(
        markdown,
        RenderConfig(base_dir=tmp_path, allowed_root=tmp_path),
    )

    assert "<kbd>F9</kbd>" in rendered
    assert '<a href="#2-quickstart">Quickstart</a>' in rendered
    assert '<span class="doc-ref">Guida PEF</span>' in rendered
    assert "guida-pef.md" not in rendered


def test_editorial_manual_layout_renders_cover_toc_and_active_chapter_sidebar(tmp_path: Path) -> None:
    markdown = (
        "# Manuale Sintetico\n\n"
        "Introduzione operativa.\n\n"
        "> **Nota:** dati sintetici.\n\n"
        "## Indice\n"
        "1. [1. Avvio](#1-avvio)\n"
        "2. [2. Configurazione IT](#2-configurazione-it)\n\n"
        "## Parte I: guida per l'operatore\n\n"
        "## 1. Avvio\n\n"
        "### 1.1 Apertura rapida\n\n"
        "Testo capitolo uno.\n\n"
        "## Parte II: appendice IT\n\n"
        "## 2. Configurazione IT\n\n"
        "Testo capitolo due.\n"
    )

    rendered = render_markdown_document(
        markdown,
        RenderConfig(base_dir=tmp_path, allowed_root=tmp_path),
    )

    assert '<section class="cover-page">' in rendered
    assert '<section class="toc-page" id="indice">' in rendered
    assert '<nav class="page-sidebar"' in rendered
    assert "Capitolo 1 di 2" in rendered
    assert "Capitolo 2 di 2" in rendered
    assert 'class="sb-chap is-active" href="#1-avvio"' in rendered
    assert 'class="sb-sub" href="#11-apertura-rapida"' in rendered


# ============================================================
# Headless PDF Export & Release Packaging
# ============================================================


def test_pdf_export_isolates_browser_profile_on_target_drive(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_md = tmp_path / "manuale.md"
    source_md.write_text("# Manuale\n\nContenuto sintetico.\n", encoding="utf-8")
    fake_browser = tmp_path / "msedge.exe"
    fake_browser.write_bytes(b"stub")
    out_pdf = tmp_path / "out" / "Manuale_Utente.pdf"
    captured: dict[str, Any] = {}

    def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        captured["command"] = command
        captured["env"] = kwargs["env"]
        pdf_arg = next(arg for arg in command if arg.startswith("--print-to-pdf="))
        staged_path = Path(pdf_arg.split("=", 1)[1])
        staged_path.write_bytes(b"%PDF-1.7\n1 0 obj<<>>endobj\n%%EOF\n")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    written = export_user_manual_pdf(
        out_pdf,
        source=source_md,
        allowed_root=tmp_path,
        browser=fake_browser,
    )

    assert written == out_pdf.resolve()
    assert out_pdf.read_bytes().startswith(b"%PDF-")
    env = captured["env"]
    for key in ("TMP", "TEMP", "TMPDIR", "LOCALAPPDATA", "APPDATA"):
        assert Path(env[key]).is_relative_to(tmp_path.resolve())
    user_data_arg = next(arg for arg in captured["command"] if arg.startswith("--user-data-dir="))
    assert Path(user_data_arg.split("=", 1)[1]).is_relative_to(tmp_path.resolve())
    assert "--generate-pdf-document-outline" in captured["command"]
    assert list(out_pdf.parent.glob(".manual-pdf-*")) == []


def test_portable_package_includes_user_manual_pdf_compressed(tmp_path: Path) -> None:
    dist = tmp_path / "EdgeAgent"
    dist.mkdir()
    (dist / "EdgeAgent.exe").write_bytes(b"exe-stub")
    (dist / "Manuale_Utente.pdf").write_bytes(b"%PDF-1.7\nsynthetic manual\n%%EOF\n")
    archive_path = tmp_path / "EdgeAgent_2026-12-11_OFFLINE.zip"

    package_portable(dist, archive_path)

    with ZipFile(archive_path) as archive:
        info = archive.getinfo("EdgeAgent/Manuale_Utente.pdf")
        assert info.compress_type == ZIP_DEFLATED
        assert archive.read("EdgeAgent/Manuale_Utente.pdf").startswith(b"%PDF-1.7")


def test_release_build_script_exports_user_manual_pdf_into_package() -> None:
    script = (ROOT / "build_exe.bat").read_text(encoding="utf-8")

    export_pos = script.find(r'"tools\export_user_manual_pdf.py" "%PACKAGE_DIR%\Manuale_Utente.pdf"')
    zip_pos = script.find(r'"tools\package_portable.py" "%PACKAGE_DIR%" "%ZIP_PATH%"')

    assert export_pos != -1
    assert zip_pos != -1
    assert export_pos < zip_pos
