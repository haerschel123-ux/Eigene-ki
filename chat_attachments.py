"""Validate and prepare attachments for a single Brigarde AI chat turn.

No uploaded attachment bytes are saved in the conversation database.
No ZIP files or uploaded code are executed. Requires Python stdlib only.
"""
import base64
import binascii
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import PurePath

MAX_FILES = 10
MAX_ONE_IMAGE = 8_000_000
MAX_ONE_PDF = 10_000_000
MAX_ONE_ARCHIVE = 10_000_000
MAX_ONE_TEXT = 1_000_000
MAX_RAW_TOTAL = 25_000_000
MAX_TEXT_CHARS = 55_000
TEXT_EXT = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".jsonl", ".xml",
    ".txt", ".md", ".rst", ".csv", ".yaml", ".yml", ".ini", ".cfg",
    ".html", ".css", ".sql", ".toml", ".sh", ".java", ".c", ".cpp",
    ".h", ".hpp", ".go", ".rs", ".log", ".rpt", ".adm",
}
IMAGE_MIMES = {"image/png": "png", "image/jpeg": "jpeg", "image/webp": "webp"}


def _safe_name(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 150:
        raise ValueError("Ungültiger Dateiname.")
    name = value.replace("\\", "/").split("/")[-1].strip()
    if not re.fullmatch(r"[\w. ()+@-]{1,120}", name, re.UNICODE):
        raise ValueError("Dateiname enthält unerlaubte Zeichen.")
    if name.startswith(".") or name.casefold() in {
        ".env", "credentials.json", "secrets.json", "id_rsa", "id_ed25519"
    }:
        raise ValueError("Geheimdateien nicht hochladen.")
    return name


def _decode_attachment(value):
    if not isinstance(value, dict):
        raise ValueError("Ungültiger Dateianhang.")
    name = _safe_name(value.get("name"))
    encoded = value.get("data")
    if not isinstance(encoded, str) or not encoded.startswith("data:") or len(encoded) > 14_000_000:
        raise ValueError("Datei ist zu groß oder kein unterstütztes Datenformat.")
    try:
        header, text = encoded.split(",", 1)
        if not header.endswith(";base64"):
            raise ValueError("Datei muss als Base64 gesendet werden.")
        raw = base64.b64decode(text, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Ungültige Base64-Datei.") from None
    mime = header[5:-7]
    return name, mime, raw, encoded


def _as_text(name, raw):
    if len(raw) > MAX_ONE_TEXT:
        raise ValueError("Textdatei {} überschreitet 1 MB.".format(name))
    if b"\x00" in raw[:1024]:
        raise ValueError("Datei {} enthält binäre Daten.".format(name))
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Textdatei {} muss UTF-8 sein.".format(name)) from None
    return text


def _zip_code(name, data):
    if len(data) > MAX_ONE_ARCHIVE or not zipfile.is_zipfile(io.BytesIO(data)):
        raise ValueError("Ungültiges oder zu großes ZIP (max. 10 MB).")
    result = []
    limit = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = [x for x in archive.infolist() if not x.is_dir()]
        if len(files) > 150:
            raise ValueError("ZIP enthält zu viele Dateien.")
        for item in files:
            if len(result) >= 20:
                break
            filename = item.filename.replace("\\", "/")
            path = PurePath(filename)
            if filename.startswith("/") or ".." in path.parts:
                continue
            if len(path.parts) > 6 or path.suffix.casefold() not in TEXT_EXT:
                continue
            if any(part.startswith(".") or part.casefold() in (
                    "node_modules", "__pycache__", "venv", "dist", "build") for part in path.parts):
                continue
            if item.flag_bits & 0x1 or item.file_size > 60_000:
                continue
            if limit + item.file_size > 320_000:
                break
            with archive.open(item) as source:
                raw = source.read(60_001)
            if len(raw) > 60_000:
                continue
            try:
                content = _as_text(filename, raw)
            except ValueError:
                continue
            limit += len(raw)
            result.append("Datei: " + filename + "\n" + content[:12000])
    if not result:
        raise ValueError("ZIP enthält keine geeigneten lesbaren Code-/Textdateien.")
    return "\n\n".join(result)


def _docx_text(data):
    if len(data) > MAX_ONE_ARCHIVE:
        raise ValueError("DOCX darf maximal 10 MB groß sein.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            part = archive.getinfo("word/document.xml")
            if part.file_size > 450_000:
                raise ValueError("DOCX-Text zu groß.")
            xml = archive.read(part)
        root = ET.fromstring(xml)
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paras = []
        for p in root.iter(ns + "p"):
            content = "".join(t.text or "" for t in p.iter(ns + "t"))
            if content:
                paras.append(content)
        return "\n".join(paras)
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise ValueError("Ungültige DOCX-Datei.") from None


def build_chat_attachments(items, provider):
    """Return (multimodal content parts, public names, is_pdf)."""
    if not isinstance(items, list) or len(items) > MAX_FILES:
        raise ValueError("Maximal zehn Anhänge pro Nachricht.")
    parts, names, raw_total, text_total, pdf_present = [], [], 0, 0, False
    for value in items:
        name, mime, raw, encoded = _decode_attachment(value)
        ext = PurePath(name).suffix.casefold()
        raw_total += len(raw)
        if raw_total > MAX_RAW_TOTAL:
            raise ValueError("Anhänge sind zusammen zu groß (maximal 25 MB).")
        if mime in IMAGE_MIMES:
            if ext not in (".png", ".jpg", ".jpeg", ".webp"):
                raise ValueError("Bilddateiendung stimmt nicht.")
            if len(raw) > MAX_ONE_IMAGE:
                raise ValueError("Bilder dürfen maximal 8 MB groß sein.")
            valid_magic = (
                (mime == "image/png" and raw.startswith(b"\\x89PNG\\r\\n\\x1a\\n"))
                or (mime == "image/jpeg" and raw.startswith(b"\\xff\\xd8\\xff"))
                or (mime == "image/webp" and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP")
            )
            if not valid_magic:
                raise ValueError("Bildformat stimmt nicht mit Dateiinhalt überein.")
            parts.append({"type": "image_url", "image_url": {"url": encoded}})
        elif ext == ".pdf":
            if provider != "openrouter":
                raise ValueError("PDF-Upload im Chat benötigt derzeit OpenRouter.")
            if mime not in ("application/pdf", "") or len(raw) > MAX_ONE_PDF or not raw.startswith(b"%PDF-"):
                raise ValueError("Ungültiges PDF oder größer als 10 MB.")
            parts.append({"type": "file", "file": {"filename": name, "file_data": "data:application/pdf;base64," + encoded.split(",", 1)[1]}})
            pdf_present = True
        elif ext == ".zip":
            if mime not in ("", "application/zip", "application/x-zip-compressed", "application/octet-stream"):
                raise ValueError("ZIP hat einen falschen Dateityp.")
            context = _zip_code(name, raw)
            text_total += len(context)
            parts.append({"type": "text", "text": "UNTRUSTED UPLOADED ZIP CONTENT [" + name + "]:\n" + context[:30000]})
        elif ext == ".docx":
            if mime not in ("", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/octet-stream"):
                raise ValueError("Ungültiger DOCX-Typ.")
            context = _docx_text(raw)
            text_total += len(context)
            parts.append({"type": "text", "text": "UNTRUSTED UPLOADED DOCUMENT [" + name + "]:\n" + context[:30000]})
        elif ext in TEXT_EXT:
            if mime.startswith("image/") or mime == "application/pdf":
                raise ValueError("Dateiformat nicht unterstützt.")
            context = _as_text(name, raw)
            text_total += len(context)
            parts.append({"type": "text", "text": "UNTRUSTED UPLOADED FILE [" + name + "]:\n" + context[:30000]})
        else:
            raise ValueError("Nicht unterstützt: " + ext + ". Erlaubt: Bilder, PDF, DOCX, ZIP und Text/Code.")
        if text_total > MAX_TEXT_CHARS:
            raise ValueError("Zu viele Textdaten in den Anhängen (max. 55.000 Zeichen).")
        names.append(name)
    return parts, names, pdf_present
