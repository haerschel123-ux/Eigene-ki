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

MAX_ZIP_BYTES = 4_000_000
MAX_IMAGE_BYTES = 3_000_000
MEDIA_LOCK = threading.BoundedSemaphore(1)
ALLOWED_LICENSES = {"PSF-2.0", "CC0-1.0", "MIT", "Apache-2.0", "BSD-3-Clause"}
TRAINING_LICENSES = {
    "python_docs_psf": "PSF-2.0",
    "original_cc0": "CC0-1.0",
    "typescript_docs_apache": "Apache-2.0",
    "go_docs_bsd": "BSD-3-Clause",
}


def import_public_dataset(zip_base64, db_path, storage_dir):
    """Import only JSONL data; never extract or run code from the archive."""
    if not isinstance(zip_base64, str) or not zip_base64 or len(zip_base64) > 5_500_000:
        raise ValueError("ZIP fehlt oder ist zu groß (maximal 4 MB).")
    try:
        raw = base64.b64decode(zip_base64, validate=True)
        if len(raw) > MAX_ZIP_BYTES:
            raise ValueError("ZIP darf maximal 4 MB groß sein.")
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except (ValueError, binascii.Error, zipfile.BadZipFile):
        raise ValueError("Ungültige ZIP-Datei.") from None
    with archive:
        members = {item.filename: item for item in archive.infolist()}
        required = ("manifest.json", "knowledge.jsonl", "sft_examples.jsonl")
        if any(name not in members for name in required):
            raise ValueError("ZIP benötigt manifest.json, knowledge.jsonl und sft_examples.jsonl.")
        if any(members[name].file_size > 5_000_000 for name in required):
            raise ValueError("Eine Datei im ZIP ist zu groß.")
        if sum(members[name].file_size for name in required) > 8_000_000:
            raise ValueError("Zu viele entpackte Daten.")
        try:
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            if manifest.get("license") not in (ALLOWED_LICENSES | {"Python Software Foundation License Version 2"}):
                raise ValueError("Unzulässige Paketlizenz.")
            if manifest.get("training_not_performed") is not True:
                raise ValueError("Paket muss klarstellen, dass kein Gewichtetraining stattfand.")
            notes = [json.loads(row) for row in archive.read("knowledge.jsonl").decode("utf-8").splitlines() if row.strip()]
            examples = [json.loads(row) for row in archive.read("sft_examples.jsonl").decode("utf-8").splitlines() if row.strip()]
        except (json.JSONDecodeError, UnicodeError):
            raise ValueError("Ungültige JSON/JSONL-Daten.") from None
    if len(notes) > 2000 or len(examples) > 1000:
        raise ValueError("Importlimit überschritten.")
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
        knowledge.append((title, content, "imported:" + item["license"], url.split("#")[0] + "#brigarde-" + identifier))
    eligible = []
    for item in examples:
        if not isinstance(item, dict):
            raise ValueError("Ungültiges Trainingsbeispiel.")
        meta, messages = item.get("meta") or {}, item.get("messages") or []
        if (not isinstance(meta, dict) or meta.get("source") not in TRAINING_LICENSES or meta.get("license") != TRAINING_LICENSES.get(meta.get("source"))):
            raise ValueError("Trainingsbeispiel ohne erlaubte Herkunft.")
        if not isinstance(messages, list) or len(messages) != 2 or not all(isinstance(m, dict) for m in messages):
            raise ValueError("Ungültige Trainingsnachrichten.")
        if messages[0].get("role") != "user" or messages[1].get("role") != "assistant":
            raise ValueError("Trainingsnachrichten müssen Benutzer und Assistent enthalten.")
        if not all(isinstance(m.get("content"), str) and 10 <= len(m["content"]) <= 6000 for m in messages):
            raise ValueError("Trainingsbeispiel ist zu groß oder ungültig.")
        eligible.append(item)

    inserted = 0
    with sqlite3.connect(str(db_path), timeout=20) as con:
        for record in knowledge:
            row = con.execute(
                "INSERT OR IGNORE INTO knowledge(title,content,source,source_url,updated_at) VALUES(?,?,?,?,datetime('now'))", record
            )
            inserted += max(0, row.rowcount)
        con.commit()
    folder = Path(storage_dir)
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "imported_examples.jsonl"
    seen = set()
    if file.exists():
        with file.open(encoding="utf-8") as existing:
            for line in existing:
                try:
                    seen.add(str(json.loads(line).get("meta", {}).get("id")))
                except ValueError:
                    pass
    added = 0
    with file.open("a", encoding="utf-8") as target:
        for item in eligible:
            unique_id = str(item["meta"].get("id", ""))
            if not unique_id or unique_id in seen:
                continue
            seen.add(unique_id)
            target.write(json.dumps(item, ensure_ascii=False) + "\n")
            added += 1
    return {"knowledge_added": inserted, "examples_added": added, "training_weights_updated": False}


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


def generate_image(api_key, model, prompt, aspect="1:1"):
    if not api_key or not api_key.startswith("sk-or-"):
        raise ValueError("Für Bildgenerierung brauchst du einen OpenRouter-Key.")
    if not isinstance(model, str) or not re.fullmatch(r"[\w./:@-]{3,140}", model):
        raise ValueError("Ungültiges Bildmodell.")
    if not isinstance(prompt, str) or not 3 <= len(prompt) <= 3000:
        raise ValueError("Bitte eine Bildbeschreibung eingeben.")
    if aspect not in ("1:1", "16:9", "9:16", "4:3", "3:4"):
        raise ValueError("Ungültiges Seitenverhältnis.")
    if not MEDIA_LOCK.acquire(blocking=False):
        raise RuntimeError("Eine Bildgenerierung läuft bereits.")
    try:
        payload = {"model": model, "prompt": prompt, "response_format": "b64_json", "aspect_ratio": aspect, "n": 1}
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
                "model": model, "cost": (response.get("usage") or {}).get("cost")}
    finally:
        MEDIA_LOCK.release()
