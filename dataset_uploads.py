"""Resumable HTTP uploads for Brigarde AI knowledge datasets.

The web browser sends small binary chunks. Uploads and import jobs operate
on temporary disk files so a large ZIP is never JSON/base64-decoded in RAM.
All API endpoints must be protected by the bot.py session + CSRF checks.
Python standard library only. Temporary uploads are discarded after import.
"""
import json
import re
import secrets
import threading
import time
from pathlib import Path

MAX_UPLOAD_BYTES = 100_000_000
CHUNK_BYTES = 512_000
MAX_ACTIVE_UPLOADS = 1
UPLOAD_TTL = 2 * 60 * 60
STATE_LOCK = threading.RLock()
SESSIONS = {}


def _public(state):
    return {key: state.get(key) for key in (
        "id", "name", "phase", "size", "uploaded", "message", "packages_imported",
        "packages_total", "knowledge_added", "examples_added", "error", "created_at"
    )}


def _staging_dir(base):
    folder = Path(base) / "dataset_uploads"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _clean_stale(base):
    now = time.time()
    for ident, state in list(SESSIONS.items()):
        if state["phase"] in ("uploading", "done", "error") and now - state["created_at"] > UPLOAD_TTL:
            if state["phase"] == "uploading":
                try:
                    state["path"].unlink(missing_ok=True)
                except OSError:
                    pass
            del SESSIONS[ident]
    for item in _staging_dir(base).glob("*.zip"):
        if now - item.stat().st_mtime > UPLOAD_TTL:
            try:
                item.unlink()
            except OSError:
                pass


def start_upload(base, filename, size):
    if not isinstance(filename, str):
        raise ValueError("ZIP-Dateiname fehlt.")
    if not (1 <= len(filename) <= 150 and filename.lower().endswith(".zip")):
        raise ValueError("Nur ZIP-Dateien sind zulässig.")
    if any(ord(c) < 32 for c in filename):
        raise ValueError("Dateiname enthält Steuerzeichen.")
    if not isinstance(size, int) or isinstance(size, bool) or not 1 <= size <= MAX_UPLOAD_BYTES:
        raise ValueError("Einzelne ZIP darf höchstens 100 MB groß sein.")
    with STATE_LOCK:
        _clean_stale(base)
        active = sum(state["phase"] in ("uploading", "processing") for state in SESSIONS.values())
        if active >= MAX_ACTIVE_UPLOADS:
            raise ValueError("Es läuft bereits ein Upload oder Import. Bitte dessen Abschluss abwarten.")
        ident = secrets.token_urlsafe(24)
        path = _staging_dir(base) / (ident + ".zip")
        with path.open("xb"):
            pass
        state = {
            "id": ident, "path": path, "name": filename, "size": size,
            "uploaded": 0, "phase": "uploading", "created_at": time.time(),
            "message": "Datei wird übertragen.", "error": None,
            "packages_imported": 0, "packages_total": 0,
            "knowledge_added": 0, "examples_added": 0,
        }
        SESSIONS[ident] = state
        return _public(state)


def append_chunk(ident, offset, raw):
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= CHUNK_BYTES:
        raise ValueError("Upload-Teil muss 1 bis 512 KB enthalten.")
    with STATE_LOCK:
        state = SESSIONS.get(ident)
        if not state or state["phase"] != "uploading":
            raise ValueError("Upload-Sitzung existiert nicht oder wurde beendet.")
        if offset != state["uploaded"] or offset < 0:
            raise ValueError("Falsche Upload-Position. Bereits empfangen: {}".format(state["uploaded"]))
        if offset + len(raw) > state["size"]:
            raise ValueError("Upload überschreitet die angekündigte Dateigröße.")
        with state["path"].open("ab") as stream:
            stream.write(raw)
        state["uploaded"] += len(raw)
        return _public(state)


def _history_path(base):
    return Path(base) / "training" / "import_history.json"


def import_history(base):
    path = _history_path(base)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data[:20] if isinstance(data, list) else []
    except (ValueError, OSError):
        return []


def _save_history(base, state):
    path = _history_path(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "name": state["name"],
        "size": state["size"],
        "phase": state["phase"],
        "packages_imported": state["packages_imported"],
        "knowledge_added": state["knowledge_added"],
        "examples_added": state["examples_added"],
        "message": state["message"],
        "completed_at": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
    }
    data = [record] + import_history(base)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data[:20], ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def finish_upload(ident, base, db_path, storage_dir):
    with STATE_LOCK:
        state = SESSIONS.get(ident)
        if not state or state["phase"] != "uploading":
            raise ValueError("Upload-Sitzung nicht gefunden.")
        if state["uploaded"] != state["size"]:
            raise ValueError("Datei ist noch nicht vollständig: {} von {} Bytes.".format(
                state["uploaded"], state["size"]))
        state["phase"] = "processing"
        state["message"] = "ZIP übertragen. Lizenz und Datensätze werden geprüft."

    def work():
        from studio_addons import import_public_dataset_file
        try:
            def progress(result):
                with STATE_LOCK:
                    state.update(result)
                    state["message"] = "Erkannt: {} von {} Paketen, {} Wissenseinträge, {} Trainingsbeispiele.".format(
                        result["packages_imported"], result["packages_total"],
                        result["knowledge_added"], result["examples_added"]
                    )
            result = import_public_dataset_file(
                state["path"], db_path, storage_dir, progress=progress
            )
            with STATE_LOCK:
                state.update({
                    "phase": "done",
                    "packages_imported": result["packages_imported"],
                    "knowledge_added": result["knowledge_added"],
                    "examples_added": result["examples_added"],
                    "message": "Import bestätigt: {} Pakete, {} neue Wissenseinträge, {} neue Trainingsbeispiele.".format(
                        result["packages_imported"], result["knowledge_added"], result["examples_added"]),
                })
                _save_history(base, state)
        except Exception as exc:
            with STATE_LOCK:
                state.update({
                    "phase": "error",
                    "error": "{}: {}".format(type(exc).__name__, str(exc)[:200]),
                    "message": "Import fehlgeschlagen: {}".format(str(exc)[:200]),
                })
                _save_history(base, state)
        finally:
            try:
                state["path"].unlink(missing_ok=True)
            except OSError:
                pass

    threading.Thread(target=work, daemon=True, name="BrigardeDatasetImport").start()
    return get_status(ident)


def get_status(ident):
    if not isinstance(ident, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{20,60}", ident):
        raise ValueError("Ungültige Upload-ID.")
    with STATE_LOCK:
        state = SESSIONS.get(ident)
        if not state:
            raise ValueError("Upload-Sitzung nicht gefunden oder abgelaufen.")
        return _public(state)
