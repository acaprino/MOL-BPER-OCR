"""Durability contracts for the edge agent's two independently readable copies."""

from __future__ import annotations

import errno
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from recovery_store import RecoveryError, RecoveryStore, publish_new_file


PRIMARY = "sessions.sqlite3"
BACKUP = "sessions-backup.sqlite3"
WITNESS = "sessions-state.sqlite3"
EDGE = Path(__file__).resolve().parents[1] / "src" / "edge-agent"
PAYLOAD = b"PRIVATE SYNTHETIC CUSTOMER - pending frame\x00\xff"


def _child(directory: Path, code: str) -> subprocess.CompletedProcess[str]:
    setup = (
        "import os, sys\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(EDGE)!r})\n"
        "from recovery_store import RecoveryStore, RecoveryError\n"
        f"directory = Path({str(directory)!r})\n"
    )
    return subprocess.run([sys.executable, "-c", setup + code], capture_output=True,
                          text=True, timeout=30, check=False)


def _generations(directory: Path) -> tuple[int, int, int]:
    """Committed generation number of the primary, the replica and the witness."""
    numbers = []
    for name in (PRIMARY, BACKUP, WITNESS):
        with closing(sqlite3.connect(directory / name)) as db:
            numbers.append(db.execute("SELECT number FROM state").fetchone()[0])
    return numbers[0], numbers[1], numbers[2]


def _replica_keys(directory: Path) -> list[str]:
    with closing(sqlite3.connect(directory / BACKUP)) as db:
        return [row[0] for row in db.execute("SELECT key FROM records ORDER BY key")]


def _links_unsupported(source: object, destination: object) -> None:
    raise PermissionError(errno.EPERM, "Operation not permitted")


def test_acknowledged_generation_survives_abrupt_process_exit(tmp_path: Path) -> None:
    result = _child(tmp_path, f"""store = RecoveryStore(directory)
store.put("frame", b"old")
store.put("frame", {PAYLOAD!r})
store.put("gone", b"obsolete")
store.delete("gone")
os._exit(19)
""")
    assert result.returncode == 19, result.stderr
    with closing(RecoveryStore(tmp_path)) as store:
        assert store.keys() == ["frame"]
        assert store.read("frame") == PAYLOAD


@pytest.mark.parametrize("damage", ["removed", "overwritten", "truncated"])
def test_backup_recovers_a_damaged_primary(tmp_path: Path, damage: str) -> None:
    primary, backup = tmp_path / "work", tmp_path / "copy"
    with closing(RecoveryStore(primary, backup_directory=backup)) as store:
        store.put("frame", PAYLOAD)
    assert (backup / BACKUP).is_file()
    if damage == "removed":
        (primary / PRIMARY).unlink()
    else:
        (primary / PRIMARY).write_bytes(b"" if damage == "truncated" else b"bad database")
    with closing(RecoveryStore(primary, backup_directory=backup)) as restored:
        assert restored.recovered_from_backup
        assert restored.read("frame") == PAYLOAD
    (backup / BACKUP).unlink()
    with closing(RecoveryStore(primary, backup_directory=backup)) as rebuilt:
        assert not rebuilt.recovered_from_backup
        assert rebuilt.read("frame") == PAYLOAD
    assert (backup / BACKUP).is_file()


def test_an_old_backup_cannot_resurrect_a_deleted_entry(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("discarded", PAYLOAD)
    old = (tmp_path / BACKUP).read_bytes()
    with closing(RecoveryStore(tmp_path)) as store:
        store.delete("discarded")
    (tmp_path / BACKUP).write_bytes(old)
    (tmp_path / PRIMARY).unlink()
    with pytest.raises(RecoveryError):
        RecoveryStore(tmp_path)
    assert (tmp_path / BACKUP).read_bytes() == old


def test_stale_primary_is_replaced_from_current_backup(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", b"before")
    old = (tmp_path / PRIMARY).read_bytes()
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
    (tmp_path / PRIMARY).write_bytes(old)
    with closing(RecoveryStore(tmp_path)) as store:
        assert store.recovered_from_backup
        assert store.read("frame") == PAYLOAD


def test_newer_copy_is_preserved_when_witness_and_backup_are_stale(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", b"old")
    old = {name: (tmp_path / name).read_bytes() for name in (WITNESS, BACKUP)}
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
    current = (tmp_path / PRIMARY).read_bytes()
    for name, content in old.items():
        (tmp_path / name).write_bytes(content)
    with pytest.raises(RecoveryError):
        RecoveryStore(tmp_path)
    assert (tmp_path / PRIMARY).read_bytes() == current


def test_store_publishes_paths_for_online_snapshots(tmp_path: Path) -> None:
    backup = tmp_path / "backup"
    with closing(RecoveryStore(tmp_path, backup_directory=backup)) as store:
        assert store.primary_path == tmp_path / PRIMARY
        assert store.replica_directory == backup


def test_empty_binary_value_is_distinct_from_an_absent_record(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("empty", b"")
        assert store.read("empty") == b""
        store.delete("empty")
        with pytest.raises(KeyError):
            store.read("empty")


def test_existing_backup_of_another_store_is_preserved(tmp_path: Path) -> None:
    original, other = tmp_path / "original", tmp_path / "other"
    with closing(RecoveryStore(original)) as store:
        store.put("original", PAYLOAD)
    with closing(RecoveryStore(other)) as store:
        store.put("other", b"belongs to another recovery directory")
    before = (other / BACKUP).read_bytes()
    with pytest.raises(RecoveryError):
        RecoveryStore(original, backup_directory=other)
    assert (other / BACKUP).read_bytes() == before


def test_divergent_copies_without_a_witness_are_preserved(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", b"before")
    old = (tmp_path / BACKUP).read_bytes()
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
    (tmp_path / BACKUP).write_bytes(old)
    (tmp_path / WITNESS).unlink()
    with pytest.raises(RecoveryError):
        RecoveryStore(tmp_path)
    assert (tmp_path / BACKUP).read_bytes() == old


def test_unrecoverable_databases_are_preserved(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
    for name in (PRIMARY, BACKUP):
        (tmp_path / name).write_bytes(b"damaged")
    with pytest.raises(RecoveryError):
        RecoveryStore(tmp_path)
    assert (tmp_path / PRIMARY).read_bytes() == b"damaged"
    assert (tmp_path / BACKUP).read_bytes() == b"damaged"


def test_new_owner_can_open_the_independent_backup(tmp_path: Path) -> None:
    original, relocated = tmp_path / "original", tmp_path / "relocated"
    with closing(RecoveryStore(original)) as store:
        store.put("frame", PAYLOAD)
    relocated.mkdir(mode=0o700)
    shutil.copy2(original / BACKUP, relocated / BACKUP)
    if os.name != "nt":
        shutil.copy2(original / "sessions.key", relocated / "sessions.key")
    with closing(RecoveryStore(relocated)) as store:
        assert store.recovered_from_backup
        assert store.read("frame") == PAYLOAD


def test_live_owner_excludes_another_process(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)):
        result = _child(tmp_path, """try:
    RecoveryStore(directory)
except RecoveryError:
    sys.exit(23)
""")
        assert result.returncode == 23, result.stderr


def test_two_primaries_cannot_share_a_live_backup(tmp_path: Path) -> None:
    backup = tmp_path / "backup"
    with closing(RecoveryStore(tmp_path / "one", backup_directory=backup)):
        with pytest.raises(RecoveryError):
            RecoveryStore(tmp_path / "two", backup_directory=backup)


def test_failed_write_keeps_last_acknowledged_value_in_both_copies(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
        with closing(sqlite3.connect(tmp_path / BACKUP)) as blocked:
            blocked.execute("BEGIN IMMEDIATE")
            with pytest.raises(RecoveryError):
                store.put("frame", b"unacknowledged")
            with pytest.raises(RecoveryError):
                store.delete("frame")
        assert store.read("frame") == PAYLOAD
    (tmp_path / PRIMARY).unlink()
    with closing(RecoveryStore(tmp_path)) as store:
        assert store.read("frame") == PAYLOAD


def test_kill_during_a_mirrored_transaction_preserves_acknowledged_work(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
    program = f"""
import sys
from pathlib import Path
sys.path.insert(0, {str(EDGE)!r})
from recovery_store import RecoveryStore
directory = Path({str(tmp_path)!r})
store = RecoveryStore(directory)
print("READY", flush=True)
sys.stdin.readline()
store.put("frame", b"interrupt me" * 65536)
"""
    with subprocess.Popen([sys.executable, "-c", program], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as child:
        assert child.stdin and child.stdout
        try:
            assert child.stdout.readline().strip() == "READY"
            with closing(sqlite3.connect(tmp_path / PRIMARY)) as reader:
                reader.execute("BEGIN")
                reader.execute("SELECT * FROM sqlite_master").fetchall()
                # The real reader holds the writer before commit. Kill only after a rollback
                # journal exists, so the interrupted child is inside a database transaction.
                child.stdin.write("start\n")
                child.stdin.flush()
                deadline = time.monotonic() + 10
                while not (tmp_path / (PRIMARY + "-journal")).exists():
                    assert child.poll() is None and time.monotonic() < deadline
                    time.sleep(0.005)
                child.kill()
                child.wait(timeout=10)
        finally:
            if child.poll() is None:
                child.kill()
    with closing(RecoveryStore(tmp_path)) as store:
        assert store.read("frame") == PAYLOAD
    (tmp_path / PRIMARY).unlink()
    with closing(RecoveryStore(tmp_path)) as backup:
        assert backup.read("frame") == PAYLOAD


def test_concurrent_frame_writes_can_be_recovered(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        keys = [f"frame/{i:03}" for i in range(24)]
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(store.put, keys, [key.encode() for key in keys]))
    (tmp_path / PRIMARY).unlink()
    with closing(RecoveryStore(tmp_path)) as store:
        assert store.keys() == keys
        assert all(store.read(key) == key.encode() for key in keys)


def test_private_payload_never_appears_in_recovery_files(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
    for path in tmp_path.iterdir():
        assert PAYLOAD not in path.read_bytes()


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_missing_protection_key_preserves_existing_data(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("frame", PAYLOAD)
    key = tmp_path / "sessions.key"
    key.unlink()
    with pytest.raises(RecoveryError):
        RecoveryStore(tmp_path)
    assert not key.exists()


def test_commit_writes_every_key_with_one_revision(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("earlier", b"acknowledged")
        before = _generations(tmp_path)
        store.commit({"a": PAYLOAD, "b": b"second"})
        assert (store.read("a"), store.read("b")) == (PAYLOAD, b"second")
        assert _generations(tmp_path) == tuple(number + 1 for number in before)


def test_commit_rolls_back_every_key_on_failure(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("kept", PAYLOAD)
        # The replica refuses the second key after the first is written to both copies.
        with closing(sqlite3.connect(tmp_path / BACKUP)) as replica:
            replica.execute("CREATE TRIGGER refuse_second BEFORE INSERT ON records WHEN NEW.key = 'b' "
                            "BEGIN SELECT RAISE(ABORT, 'injected failure'); END")
        with pytest.raises(RecoveryError):
            store.commit({"a": b"first", "b": b"second"})
        assert store.keys() == ["kept"]
        assert _replica_keys(tmp_path) == ["kept"]


def test_commit_deletes_and_puts_in_one_transaction(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("a", PAYLOAD)
        before = _generations(tmp_path)
        store.commit({"a": None, "b": b"second"})
        assert [(key, store.read(key)) for key in store.keys()] == [("b", b"second")]
        assert _generations(tmp_path) == tuple(number + 1 for number in before)


def test_replica_holds_a_multi_key_commit(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.commit({"a": PAYLOAD, "b": b"second"})
    (tmp_path / PRIMARY).unlink()
    with closing(RecoveryStore(tmp_path)) as restored:
        assert {key: restored.read(key) for key in restored.keys()} == {"a": PAYLOAD, "b": b"second"}


def test_empty_commit_changes_nothing(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path)) as store:
        store.put("a", PAYLOAD)
        before = _generations(tmp_path)
        store.commit({})
        assert _generations(tmp_path) == before


def test_publish_new_file_moves_the_temporary(tmp_path: Path) -> None:
    temporary, destination = tmp_path / ".new-workbook", tmp_path / "pratica-31_v1.xlsx"
    temporary.write_bytes(PAYLOAD)

    publish_new_file(temporary, destination)

    assert destination.read_bytes() == PAYLOAD
    assert not temporary.exists()


def test_publish_new_file_refuses_an_existing_destination(tmp_path: Path) -> None:
    temporary, destination = tmp_path / ".new-workbook", tmp_path / "pratica-31_v1.xlsx"
    temporary.write_bytes(PAYLOAD)
    destination.write_bytes(b"delivered earlier")

    with pytest.raises(FileExistsError):
        publish_new_file(temporary, destination)

    assert destination.read_bytes() == b"delivered earlier"


@pytest.mark.skipif(os.name == "nt", reason="POSIX hard links")
def test_publish_new_file_copies_where_links_are_unsupported(tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    temporary, destination = tmp_path / ".new-workbook", tmp_path / "pratica-31_v1.xlsx"
    temporary.write_bytes(PAYLOAD)
    monkeypatch.setattr(os, "link", _links_unsupported)

    publish_new_file(temporary, destination)

    assert destination.read_bytes() == PAYLOAD
    assert not temporary.exists()


@pytest.mark.skipif(os.name == "nt", reason="POSIX hard links")
def test_copy_without_links_refuses_an_existing_destination(tmp_path: Path,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    temporary, destination = tmp_path / ".new-workbook", tmp_path / "pratica-31_v1.xlsx"
    temporary.write_bytes(PAYLOAD)
    destination.write_bytes(b"delivered earlier")
    monkeypatch.setattr(os, "link", _links_unsupported)

    with pytest.raises(FileExistsError):
        publish_new_file(temporary, destination)

    assert destination.read_bytes() == b"delivered earlier"


# ============================================================
# The practice ledger is append-only (ADR 0057)
# ============================================================


def test_ledger_entry_cannot_be_replaced(tmp_path: Path) -> None:
    store = RecoveryStore(tmp_path / "recovery", backup_directory=tmp_path / "backup")
    try:
        store.commit({"practice/31/000000": b"prima"})
        with pytest.raises(RecoveryError):
            store.commit({"practice/31/000000": b"sostituita"})
        assert store.read("practice/31/000000") == b"prima"
    finally:
        store.close()


def test_ledger_entry_cannot_be_deleted(tmp_path: Path) -> None:
    store = RecoveryStore(tmp_path / "recovery", backup_directory=tmp_path / "backup")
    try:
        store.commit({"practice/31/000000": b"prima"})
        with pytest.raises(RecoveryError):
            store.delete("practice/31/000000")
        assert store.read("practice/31/000000") == b"prima"
    finally:
        store.close()


def test_refused_ledger_replacement_writes_nothing_else(tmp_path: Path) -> None:
    store = RecoveryStore(tmp_path / "recovery", backup_directory=tmp_path / "backup")
    try:
        store.commit({"practice/31/000000": b"prima"})
        with pytest.raises(RecoveryError):
            store.commit({"session/a": b"altro", "practice/31/000000": b"sostituita"})
        assert "session/a" not in store.keys()
    finally:
        store.close()
