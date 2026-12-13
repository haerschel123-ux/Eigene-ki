"""Brigarde AI add-ons: licensed ZIP importer, image understanding and image creation.
Requires Python 3.9+. No third-party packages. No GPU training on PebbleHost.
"""
import base64
import binascii
import io
import json
import re
import sqlite3
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

MAX_ZIP_BYTES = 25_000_000
MAX_STREAMED_ZIP_BYTES = 100_000_000
MAX_ZIP_BASE64_CHARS = 34_000_000
MAX_IMAGE_BYTES = 3_000_000
MAX_BUNDLE_PACKAGES = 128
MAX_OUTER_ENTRIES = 512
MAX_OUTER_UNPACKED_BYTES = 110_000_000
MAX_SINGLE_PACK_UNPACKED_BYTES = 8_000_000
MAX_TOTAL_DATA_UNPACKED_BYTES = 150_000_000
MAX_DATASET_NOTES = 100_000
MAX_DATASET_EXAMPLES = 100_000
MEDIA_LOCK = threading.BoundedSemaphore(1)
DATASET_IMPORT_LOCK = threading.RLock()
ALLOWED_LICENSES = {"PSF-2.0", "CC0-1.0", "MIT", "Apache-2.0", "BSD-3-Clause"}
TRAINING_LICENSES = {
    "python_docs_psf": "PSF-2.0",
    "original_cc0": "CC0-1.0",
    "typescript_docs_apache": "Apache-2.0",
    "go_docs_bsd": "BSD-3-Clause",
}


def _parse_licensed_package(archive):
    """Validate all JSONL and licensing before writing one package to disk."""
    required = ("manifest.json", "knowledge.jsonl", "sft_examples.jsonl")
    files = {item.filename: item for item in archive.infolist()}
    if len(files) > 160 or any(key not in files for key in required):
        raise ValueError("ZIP benötigt manifest.json, knowledge.jsonl und sft_examples.jsonl.")
    if any(files[key].file_size > 5_000_000 for key in required):
        raise ValueError("Ein Datensatz ist zu groß entpackt.")
    size = sum(files[key].file_size for key in required)
    if size > MAX_SINGLE_PACK_UNPACKED_BYTES:
        raise ValueError("Zu viele entpackte Daten im Einzelpaket.")
    try:
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("Ungültiges Manifest.")
        if manifest.get("license") not in (ALLOWED_LICENSES | {"Python Software Foundation License Version 2"}):
            raise ValueError("Unzulässige Paketlizenz.")
        if manifest.get("training_not_performed") is not True:
            raise ValueError("Der Datensatz muss fehlendes Modelltraining ausdrücklich kennzeichnen.")
        notes = [
            json.loads(line) for line in archive.read("knowledge.jsonl").decode("utf-8").splitlines()
            if line.strip()
        ]
        examples = [
            json.loads(line) for line in archive.read("sft_examples.jsonl").decode("utf-8").splitlines()
            if line.strip()
        ]
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Ungültige JSON/JSONL-Daten.") from None
    if len(notes) > 2000 or len(examples) > 1000:
        raise ValueError("Ein Einzelpaket überschreitet das Limit von 2000 Wissens-/1000 Trainingsbeispielen.")
    knowledge = []
    for item in notes:
        if not isinstance(item, dict) or item.get("license") not in ALLOWED_LICENSES:
            raise ValueError("Ungültige oder nicht lizenzierte Wissensquelle.")
        title, content, identifier = item.get("title"), item.get("content"), item.get("id")
        if (not isinstance(title, str) or not 1 <= len(title) <= 180
                or not isinstance(content, str) or not 50 <= len(content) <= 5000
                or not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9._-]{5,150}", identifier)):
            raise ValueError("Ungültiger Wissenseintrag.")
        url = item.get("source_url", "")
        if not isinstance(url, str) or not url.startswith("https://") or len(url) > 400:
            raise ValueError("Ein Wissenseintrag enthält keine HTTPS-Quelle.")
        knowledge.append((title, content, "imported:" + item["license"],
                          url.split("#")[0] + "#brigarde-" + identifier))
    eligible = []
    for item in examples:
        if not isinstance(item, dict):
            raise ValueError("Ungültiges Trainingsbeispiel.")
        meta, messages = item.get("meta") or {}, item.get("messages") or []
        if (not isinstance(meta, dict) or meta.get("source") not in TRAINING_LICENSES
                or meta.get("license") != TRAINING_LICENSES.get(meta.get("source"))):
            raise ValueError("Trainingsbeispiel ohne erlaubte Herkunft.")
        if (not isinstance(messages, list) or len(messages) != 2
                or not all(isinstance(m, dict) for m in messages)):
            raise ValueError("Ungültige Trainingsnachrichten.")
        if messages[0].get("role") != "user" or messages[1].get("role") != "assistant":
            raise ValueError("Trainingsnachrichten müssen Benutzer und Assistent enthalten.")
        if not all(isinstance(m.get("content"), str) and 10 <= len(m["content"]) <= 6000 for m in messages):
            raise ValueError("Trainingsbeispiel ist zu groß oder ungültig.")
        if not isinstance(meta.get("id"), str) or not meta["id"].strip():
            raise ValueError("Trainingsbeispiel ohne eindeutige ID.")
        eligible.append(item)
    return knowledge, eligible, size


def import_public_dataset(zip_base64, db_path, storage_dir):
    """Import one licensed ZIP or the official ZIP-of-ZIPs bundle safely.

    Maximum compressed upload: 25 MB. No extraction to disk and no
    execution of untrusted archive contents. Imported knowledge is searchable,
    but NO neural network weights are trained by an upload.
    """
    if not isinstance(zip_base64, str) or not zip_base64:
        raise ValueError("Bitte eine Datensatz-ZIP-Datei auswählen.")
    if len(zip_base64) > MAX_ZIP_BASE64_CHARS:
        raise ValueError("Datensatz-ZIP ist zu groß (maximal 25 MB).")
    try:
        raw = base64.b64decode(zip_base64, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Ungültige ZIP-Datei.") from None
    if len(raw) > MAX_ZIP_BYTES:
        raise ValueError("Datensatz-ZIP darf maximal 25 MB groß sein.")
    try:
        outer = zipfile.ZipFile(io.BytesIO(raw))
    except (ValueError, zipfile.BadZipFile, OverflowError):
        raise ValueError("Ungültige ZIP-Datei.") from None

    return _import_archive(outer, db_path, storage_dir)


def import_public_dataset_file(path, db_path, storage_dir, progress=None):
    """Import a ZIP from disk without decoding it into a huge base64 request.

    Uploaded bytes have already been checked and streamed into a temporary
    server-side file. Only a bounded amount of each nested ZIP is in memory.
    """
    path = Path(path)
    if not path.is_file() or path.stat().st_size <= 0 or path.stat().st_size > MAX_STREAMED_ZIP_BYTES:
        raise ValueError("Trainingsdaten-ZIP darf maximal 100 MB groß sein.")
    try:
        archive = zipfile.ZipFile(path)
    except (ValueError, zipfile.BadZipFile, OverflowError):
        raise ValueError("Ungültige Datensatz-ZIP-Datei.") from None
    return _import_archive(archive, db_path, storage_dir, progress=progress)


def _import_archive(outer, db_path, storage_dir, progress=None):
    with DATASET_IMPORT_LOCK, outer:
        entries = outer.infolist()
        if len(entries) > MAX_OUTER_ENTRIES:
            raise ValueError("ZIP enthält zu viele Einträge.")
        if sum(item.file_size for item in entries) > MAX_OUTER_UNPACKED_BYTES:
            raise ValueError("Das äußere ZIP ist entpackt zu groß.")
        required = {"manifest.json", "knowledge.jsonl", "sft_examples.jsonl"}
        names = {item.filename for item in entries}
        is_single = required.issubset(names)
        children = [] if is_single else [
            item for item in entries
            if not item.is_dir() and item.filename.lower().endswith(".zip")
        ]
        if not is_single and not children:
            raise ValueError("ZIP enthält weder einen Datensatz noch einzelne Datensatz-ZIPs.")
        if len(children) > MAX_BUNDLE_PACKAGES:
            raise ValueError("Sammel-ZIP enthält zu viele Unterpakete (maximal 64).")
        if any(item.file_size > 15_000_000 for item in children):
            raise ValueError("Ein Unterpaket ist größer als 15 MB.")
        total_unpacked = 0
        total_notes = 0
        total_examples = 0
        imported_packages = 0
        knowledge_added = 0
        examples_added = 0

        storage = Path(storage_dir)
        storage.mkdir(parents=True, exist_ok=True)
        target_file = storage / "imported_examples.jsonl"
        seen = set()
        if target_file.exists():
            with target_file.open("r", encoding="utf-8") as existing:
                for line in existing:
                    try:
                        meta = json.loads(line).get("meta") or {}
                        ident = meta.get("id")
                        if isinstance(ident, str):
                            seen.add(ident)
                    except (ValueError, AttributeError):
                        continue

        def apply_package(archive):
            nonlocal total_unpacked, total_notes, total_examples
            nonlocal imported_packages, knowledge_added, examples_added
            knowledge, examples, uncompressed = _parse_licensed_package(archive)
            total_unpacked += uncompressed
            total_notes += len(knowledge)
            total_examples += len(examples)
            if (total_unpacked > MAX_TOTAL_DATA_UNPACKED_BYTES
                    or total_notes > MAX_DATASET_NOTES
                    or total_examples > MAX_DATASET_EXAMPLES):
                raise ValueError("Sammel-ZIP überschreitet die Gesamtlimits.")
            # Each package is imported transactionally; repeating the upload
            # after an interruption safely skips already imported records.
            with sqlite3.connect(str(db_path), timeout=30) as conn:
                for record in knowledge:
                    cursor = conn.execute(
                        "INSERT OR IGNORE INTO knowledge"
                        "(title,content,source,source_url,updated_at) "
                        "VALUES(?,?,?,?,datetime('now'))", record
                    )
                    knowledge_added += max(0, cursor.rowcount)
            with target_file.open("a", encoding="utf-8") as stream:
                for item in examples:
                    ident = item["meta"]["id"]
                    if ident in seen:
                        continue
                    seen.add(ident)
                    stream.write(json.dumps(item, ensure_ascii=False) + "\n")
                    examples_added += 1
            imported_packages += 1
            if progress:
                progress({
                    "packages_imported": imported_packages,
                    "packages_total": 1 if is_single else len(children),
                    "knowledge_added": knowledge_added,
                    "examples_added": examples_added,
                })

        try:
            if is_single:
                apply_package(outer)
            else:
                for member in children:
                    # Nested ZIP compressed size is never trusted as an
                    # uncompressed budget. Outer file_size is checked above.
                    with zipfile.ZipFile(io.BytesIO(outer.read(member))) as inner:
                        apply_package(inner)
        except (zipfile.BadZipFile, EOFError, RuntimeError):
            raise ValueError("Ein Unterpaket im Sammel-ZIP ist ungültig.") from None
        return {
            "knowledge_added": knowledge_added,
            "examples_added": examples_added,
            "packages_imported": imported_packages,
            "training_weights_updated": False,
        }


def validate_image(data_url):
    if not isinstance(data_url, str) or len(data_url) > MAX_IMAGE_BYTES * 1.4:
        raise ValueError("Bild darf maximal 3 MB groß sein.")
    match = re.match(r"^data:image/(png|jpeg|webp);base64,", data_url)
    if not match:
        raise ValueError("Nur PNG, JPG und WebP werden unterstützt.")
    try:
        raw = base64.b64decode(data_url.split(",", 1)[1], validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Ungültige Bilddaten.") from None
    if not 80 <= len(raw) <= MAX_IMAGE_BYTES:
        raise ValueError("Bildgröße ungültig.")
    kind = match.group(1)
    if ((kind == "png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"))
            or (kind == "jpeg" and not raw.startswith(b"\xff\xd8\xff"))
            or (kind == "webp" and not (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"))):
        raise ValueError("Bildformat stimmt nicht mit Dateiinhalt überein.")
    return data_url


def _post_json(endpoint, body, key, timeout=100, limit=12_000_000):
    request = urllib.request.Request(
        endpoint, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                 "User-Agent": "Brigarde-AI-Studio/5.7",
                 "HTTP-Referer": "https://github.com/haerschel123-ux/Eigene-ki",
                 "X-Title": "Brigarde AI Studio"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(limit + 1)
    except urllib.error.HTTPError as error:
        raise RuntimeError("Modellanbieter HTTP {}. Prüfe Modell und Guthaben.".format(error.code)) from None
    except (urllib.error.URLError, TimeoutError):
        raise RuntimeError("Der Bilddienst ist derzeit nicht erreichbar.") from None
    if len(data) > limit:
        raise RuntimeError("Antwort übersteigt Größenlimit.")
    try:
        result = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeError):
        raise RuntimeError("Ungültige Modellantwort.") from None
    if result.get("error"):
        raise RuntimeError("Modellanbieter meldet Fehler; prüfe Modell und Guthaben.")
    return result


def analyze_image(api_key, model, prompt, data_url):
    if not api_key or not api_key.startswith("sk-or-"):
        raise ValueError("Für Bilderkennung brauchst du einen OpenRouter-Key.")
    if not isinstance(model, str) or not re.fullmatch(r"[\w./:@-]{3,140}", model):
        raise ValueError("Ungültiges Vision-Modell.")
    if not isinstance(prompt, str) or not 1 <= len(prompt) <= 3000:
        raise ValueError("Bitte einen Analyse-Prompt eingeben.")
    validate_image(data_url)
    payload = {"model": model, "max_tokens": 1200, "messages": [
        {"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]}
    ]}
    response = _post_json("https://openrouter.ai/api/v1/chat/completions", payload, api_key, timeout=110)
    choices = response.get("choices") or []
    content = (choices[0].get("message") or {}).get("content") if choices else None
    if isinstance(content, list):
        content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Keine Analyse erhalten. Bitte ein bildfähiges Modell wählen.")
    return {"analysis": content[:16000], "model": model}


def image_models_catalog(api_key):
    """Fetch current Image API catalog; model slugs change over time."""
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/images/models",
        headers={"Authorization": "Bearer " + api_key,
                 "Accept": "application/json", "User-Agent": "BrigardeAI/6.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read(5_000_001).decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, UnicodeError):
        raise RuntimeError("Die OpenRouter-Bildmodellliste ist nicht erreichbar.") from None
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        raise RuntimeError("Der Bildmodell-Katalog hat ein ungültiges Format.")
    return [item for item in data if isinstance(item, dict)
            and isinstance(item.get("id"), str) and len(item["id"]) <= 140]


def _accepts_aspect(model, aspect):
    param = (model.get("supported_parameters") or {}).get("aspect_ratio")
    if not param:
        return aspect == "1:1"
    if not isinstance(param, dict):
        return aspect == "1:1"
    choices = param.get("values")
    return not isinstance(choices, list) or aspect in choices


def choose_image_model(api_key, requested, chat_model, paid_allowed, aspect, catalog=None):
    """No separate image model field is required in the Brigarde UI.

    Prefer user's chat model if image output capable, otherwise a free
    image model. A paid fallback requires an explicit user opt-in.
    """
    if catalog is None:
        catalog = image_models_catalog(api_key)
    by_id = {entry["id"]: entry for entry in catalog}
    if requested not in ("auto", "", None):
        entry = by_id.get(requested)
        if not entry:
            raise ValueError("Das ausgewählte Bildmodell steht nicht mehr im Katalog.")
        if not _accepts_aspect(entry, aspect):
            raise ValueError("Dieses Bildmodell unterstützt das Seitenverhältnis nicht.")
        if not requested.endswith(":free") and not paid_allowed:
            raise ValueError("Kostenpflichtige Bildgenerierung zuerst ausdrücklich aktivieren.")
        return requested
    if isinstance(chat_model, str) and chat_model in by_id:
        if (paid_allowed or chat_model.endswith(":free")) and _accepts_aspect(by_id[chat_model], aspect):
            return chat_model
    free = sorted(entry["id"] for entry in catalog
                  if entry["id"].endswith(":free") and _accepts_aspect(entry, aspect))
    if free:
        return free[0]
    if not paid_allowed:
        raise ValueError(
            "Aktuell ist kein kostenloses Bildmodell für dieses Format verfügbar. "
            "Du kannst die kostenpflichtige Bildgenerierung ausdrücklich erlauben "
            "oder später einen eigenen GPU-Bildserver verbinden."
        )
    # Prefer a known general-purpose text-to-image model only if it exists
    # in the current live catalog, rather than relying on an outdated slug.
    preferred = ("bytedance-seed/seedream-4.5", "google/gemini-2.5-flash-image")
    for ident in preferred:
        if ident in by_id and _accepts_aspect(by_id[ident], aspect):
            return ident
    eligible = sorted(entry["id"] for entry in catalog if _accepts_aspect(entry, aspect))
    if eligible:
        return eligible[0]
    raise ValueError("Kein derzeitiges Bildmodell unterstützt das gewünschte Format.")


def generate_image(api_key, model, prompt, aspect="1:1", chat_model=None, allow_paid=False):
    if not api_key or not api_key.startswith("sk-or-"):
        raise ValueError("Für Bildgenerierung brauchst du einen OpenRouter-Key.")
    if not isinstance(model, str) or not re.fullmatch(r"[\w./:@-]{0,140}", model):
        raise ValueError("Ungültiges Bildmodell.")
    if not isinstance(prompt, str) or not 3 <= len(prompt) <= 3000:
        raise ValueError("Bitte eine Bildbeschreibung eingeben.")
    if aspect not in ("1:1", "16:9", "9:16", "4:3", "3:4"):
        raise ValueError("Ungültiges Seitenverhältnis.")
    if not MEDIA_LOCK.acquire(blocking=False):
        raise RuntimeError("Eine Bildgenerierung läuft bereits.")
    try:
        chosen = choose_image_model(api_key, model, chat_model, allow_paid, aspect)
        payload = {"model": chosen, "prompt": prompt, "response_format": "b64_json", "n": 1}
        if aspect != "1:1":
            payload["aspect_ratio"] = aspect
        response = _post_json("https://openrouter.ai/api/v1/images", payload, api_key, timeout=160, limit=11_000_000)
        data = response.get("data") or []
        if not data or not isinstance(data[0], dict):
            raise RuntimeError("Modell hat kein Bild zurückgegeben.")
        result = data[0]
        mime = result.get("media_type", "image/png")
        encoded = result.get("b64_json")
        if mime not in ("image/png", "image/jpeg", "image/webp") or not isinstance(encoded, str):
            raise RuntimeError("Bildformat oder Antwort wird nicht unterstützt.")
        if not 60 <= len(encoded) <= 9_000_000:
            raise RuntimeError("Bild ist zu groß.")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise RuntimeError("Bild enthält ungültige Daten.") from None
        if len(raw) > 6_000_000:
            raise RuntimeError("Bild übersteigt 6 MB.")
        return {"image": "data:" + mime + ";base64," + encoded,
                "model": chosen, "automatic": model in ("auto", "", None),
                "cost": (response.get("usage") or {}).get("cost")}
    finally:
        MEDIA_LOCK.release()
