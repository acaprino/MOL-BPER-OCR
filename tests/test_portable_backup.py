"""The source and portable launchers keep backups beside the application."""

from contextlib import closing
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest

import app_paths
from recovery_store import RecoveryStore


def test_source_uses_the_entry_script_directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("EDGE_AGENT_BACKUP_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    assert app_paths.backup_dir() == Path(app_paths.__file__).resolve().parent / "backup"


@pytest.mark.parametrize("setting", [None, "", "backup", "archivi/copie", "absolute"])
def test_portable_resolves_the_backup_from_the_installed_exe(
    setting: str | None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    install = tmp_path / "Edge Agent"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(install / "EdgeAgent.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(install / "_internal"), raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EDGE_AGENT_BACKUP_DIR", raising=False)
    value = str(tmp_path / "secondo disco") if setting == "absolute" else setting
    if value is not None:
        monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", value)
    assert app_paths.backup_dir() == install / (value or "backup")


def test_new_location_recovers_the_only_remaining_legacy_replica(tmp_path: Path) -> None:
    primary = tmp_path / "profile"
    target = tmp_path / "portable" / "backup"
    with closing(RecoveryStore(primary)) as previous:
        previous.put("frame/old", b"synthetic capture")
    (primary / "sessions.sqlite3").unlink()
    with closing(RecoveryStore(primary, target, create=False)) as upgraded:
        assert upgraded.recovered_from_backup
        assert upgraded.read("frame/old") == b"synthetic capture"
        upgraded.put("frame/new", b"after upgrade")
    (primary / "sessions.sqlite3").unlink()
    with closing(RecoveryStore(primary, target)) as reopened:
        assert reopened.read("frame/new") == b"after upgrade"


def test_desktop_and_offline_snapshot_use_the_same_installation_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import edge_agent
    from local_extraction_client import LocalExtractionClient

    install, primary = tmp_path / "portable", tmp_path / "profile"
    install.mkdir()
    monkeypatch.setattr(app_paths, "app_dir", lambda: install)
    monkeypatch.setenv("EDGE_AGENT_RECOVERY_DIR", str(primary))
    monkeypatch.delenv("EDGE_AGENT_BACKUP_DIR", raising=False)
    client = LocalExtractionClient(pipeline=object(), recovery_dir=primary)
    client.shutdown()
    assert (install / "backup" / "sessions-backup.sqlite3").is_file()
    assert edge_agent._recovery_command(["--recovery-snapshot"]) == 0
    assert len(list((install / "backup" / "history").glob("snapshot-*"))) == 1


def test_release_zip_ships_the_empty_backup_folder_and_excludes_its_contents(tmp_path: Path) -> None:
    tool = Path(__file__).resolve().parents[1] / "tools" / "package_portable.py"
    dist = tmp_path / "EdgeAgent"
    history = dist / "backup" / "history"
    history.mkdir(parents=True)
    (history / "private.sqlite3").write_bytes(b"synthetic")
    (dist / "EdgeAgent.exe").write_bytes(b"fixture")
    (dist / ".env").write_text("EDGE_AGENT_BACKUP_DIR=backup", encoding="utf8")
    package = tmp_path / "release.zip"
    subprocess.run([sys.executable, str(tool), str(dist), str(package)], check=True)
    with ZipFile(package) as archive:
        assert archive.getinfo("EdgeAgent/backup/").is_dir()
        assert archive.read("EdgeAgent/.env") == b"EDGE_AGENT_BACKUP_DIR=backup"
        assert archive.read("EdgeAgent/EdgeAgent.exe") == b"fixture"
        assert all(name == "EdgeAgent/backup/" or not name.startswith("EdgeAgent/backup/")
                   for name in archive.namelist())


def test_build_keeps_the_existing_portable_when_it_contains_a_backup(tmp_path: Path) -> None:
    tool = Path(__file__).resolve().parents[1] / "tools" / "package_portable.py"
    dist = tmp_path / "dist"
    previous = dist / "EdgeAgent"
    backup = previous / "backup" / "sessions-backup.sqlite3"
    backup.parent.mkdir(parents=True)
    backup.write_bytes(b"recoverable session")
    (previous / "EdgeAgent.exe").write_bytes(b"previous build")

    result = subprocess.run([sys.executable, str(tool), "--build-root", str(dist)],
                            capture_output=True, text=True, check=True)
    build_root = Path(result.stdout.strip())
    assert build_root.parent == dist
    new_app = build_root / "EdgeAgent"
    new_app.mkdir()
    (new_app / "EdgeAgent.exe").write_bytes(b"new build")
    package = dist / "release.zip"
    subprocess.run([sys.executable, str(tool), str(new_app), str(package)], check=True)

    assert backup.read_bytes() == b"recoverable session"
    assert (previous / "EdgeAgent.exe").read_bytes() == b"previous build"
    with ZipFile(package) as archive:
        assert archive.read("EdgeAgent/EdgeAgent.exe") == b"new build"
        assert archive.getinfo("EdgeAgent/backup/").is_dir()
        assert "EdgeAgent/backup/sessions-backup.sqlite3" not in archive.namelist()


def test_clean_portable_keeps_the_standard_build_root(tmp_path: Path) -> None:
    from tools.package_portable import portable_build_root

    dist = tmp_path / "dist"
    (dist / "EdgeAgent" / "backup").mkdir(parents=True)

    assert portable_build_root(dist) == dist


def test_release_refuses_missing_torchvision_ops_before_replacing_a_working_zip(tmp_path: Path) -> None:
    from tools.package_portable import package_portable

    dist = tmp_path / "EdgeAgent"
    vision = dist / "_internal" / "torchvision"
    vision.mkdir(parents=True)
    (vision / "image_stable.pyd").write_bytes(b"image decoder")
    package = tmp_path / "release.zip"
    package.write_bytes(b"previous release")

    with pytest.raises(ValueError, match="torchvision"):
        package_portable(dist, package)
    assert package.read_bytes() == b"previous release"


@pytest.mark.parametrize("extension", ["_C_stable.pyd", "_C.pyd"])
def test_release_includes_native_torchvision_ops(tmp_path: Path, extension: str) -> None:
    from tools.package_portable import package_portable

    dist = tmp_path / "EdgeAgent"
    vision = dist / "_internal" / "torchvision"
    vision.mkdir(parents=True)
    (vision / extension).write_bytes(b"native ops")
    package = tmp_path / "release.zip"

    package_portable(dist, package)

    with ZipFile(package) as archive:
        assert archive.read(f"EdgeAgent/_internal/torchvision/{extension}") == b"native ops"


def test_release_zip_stores_trained_model_weights_uncompressed_and_deflates_config(tmp_path: Path) -> None:
    from zipfile import ZIP_DEFLATED, ZIP_STORED

    tool = Path(__file__).resolve().parents[1] / "tools" / "package_portable.py"
    dist = tmp_path / "EdgeAgent"
    (dist / "models" / "lilt").mkdir(parents=True)
    (dist / "models" / "ocria-nano-rec").mkdir(parents=True)
    (dist / "models" / "det").mkdir(parents=True)
    (dist / "torch-cache" / "hub" / "checkpoints").mkdir(parents=True)

    (dist / "models" / "lilt" / "model.safetensors").write_bytes(b"\x01" * 2048)
    (dist / "models" / "lilt" / "config.json").write_text('{"model_type": "lilt"}', encoding="utf-8")
    (dist / "models" / "ocria-nano-rec" / "rec_latin.onnx").write_bytes(b"onnx-rec")
    (dist / "models" / "det" / "PP-OCRv6_det_small.onnx").write_bytes(b"onnx-det")
    (dist / "torch-cache" / "hub" / "checkpoints" / "dinov2.pth").write_bytes(b"pth-weights")
    (dist / "config.ini").write_text("[agent]\nrouter = ml\n", encoding="utf-8")

    package = tmp_path / "EdgeAgent_OFFLINE.zip"
    subprocess.run([sys.executable, str(tool), str(dist), str(package)], check=True)
    with ZipFile(package) as archive:
        assert archive.getinfo("EdgeAgent/models/lilt/model.safetensors").compress_type == ZIP_STORED
        assert archive.getinfo("EdgeAgent/models/ocria-nano-rec/rec_latin.onnx").compress_type == ZIP_STORED
        assert archive.getinfo("EdgeAgent/models/det/PP-OCRv6_det_small.onnx").compress_type == ZIP_STORED
        assert archive.getinfo("EdgeAgent/torch-cache/hub/checkpoints/dinov2.pth").compress_type == ZIP_STORED
        assert archive.getinfo("EdgeAgent/models/lilt/config.json").compress_type == ZIP_DEFLATED
        assert archive.getinfo("EdgeAgent/config.ini").compress_type == ZIP_DEFLATED
        assert archive.getinfo("EdgeAgent/backup/").is_dir()
