#!/usr/bin/env python3
"""Brigarde AI - licensed teacher-data collection. Standard library only.

This script does NOT train weights on PebbleHost. It creates private,
supervised training examples using OpenRouter routing restricted to
models that explicitly allow text distillation.
"""
import hashlib
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

MAX_ITEMS_PER_RUN = 8
MAX_OUTPUT_TOKENS = 1000


def _safe_prompt(value):
    text = " ".join(str(value).split())
    if not 28 <= len(text) <= 1800:
        return None
    if re.search(r"(?i)(?:api[_ -]?key|passwor[dt]|bearer\s|secret|token|zugangsschl|sk-(?:or-|proj-)|private[_ -]?key)", text):
        return None
    if re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text):
        return None
    if re.search(r"(?i)^(?:brigarde[, ]+)?lerne alles\b", text):
        return None
    if text.count("http") > 3 or len(text.split()) < 4:
        return None
    return text


def _load_existing(path):
    fingerprints = set()
    if not path.exists():
        return fingerprints
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            try:
                record = json.loads(line)
                digest = record.get("meta", {}).get("prompt_sha256")
                if isinstance(digest, str):
                    fingerprints.add(digest)
            except (ValueError, TypeError):
                continue
    return fingerprints


def _get_prompts(db_path):
    with sqlite3.connect(str(db_path), timeout=15) as conn:
        return [r[0] for r in conn.execute(
            "SELECT content FROM messages WHERE role='user' ORDER BY id DESC LIMIT 300"
        ).fetchall()]


def choose_training_model(selected_model):
    """For openrouter/free, find a free, distillable chat model.

    Never silently change to a paid model or a model without distillation rights.
    """
    if selected_model != "openrouter/free":
        return selected_model
    endpoint = ("https://openrouter.ai/api/v1/models?"
                "distillable=true&max_price=0&max_output_price=0")
    request = urllib.request.Request(
        endpoint, headers={"User-Agent": "BrigardeAI/5.6", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise RuntimeError("Die kostenlosen, destillierbaren Modelle konnten nicht abgefragt werden.") from None
    candidates = []
    for model in payload.get("data", []):
        if not isinstance(model, dict) or not model.get("id"):
            continue
        prices = model.get("pricing") or {}
        try:
            if float(prices.get("prompt", -1)) > 0 or float(prices.get("completion", -1)) > 0:
                continue
        except (ValueError, TypeError):
            continue
        if float(prices.get("prompt", -1)) < 0 or float(prices.get("completion", -1)) < 0:
            continue
        if model.get("endpoints") and "/api/v1/chat/completions" not in model["endpoints"]:
            continue
        candidates.append(model)
    if not candidates:
        raise RuntimeError(
            "Derzeit kein kostenloses Modell mit erlaubter Text-Destillation verfügbar. "
            "Wähle ein geeignetes Modell aus dem OpenRouter-Distillable-Katalog."
        )
    candidates.sort(key=lambda item: int(item.get("context_length") or 0), reverse=True)
    return str(candidates[0]["id"])


def ask_licensed_teacher(api_key, model, prompt, timeout=60):
    """Fail closed: only responses routed to distillable model endpoints."""
    request_body = {
        "model": model,
        "temperature": 0.2,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "provider": {"enforce_distillable_text": True},
        "messages": [
            {"role": "system", "content": (
                "Write a high quality, accurate response to this programming request. "
                "Explain in German. Produce complete runnable code if requested, with "
                "English identifiers. Do not invent tests, API access or runtime results. "
                "If uncertain, explicitly say so. No greetings or secrets."
            )},
            {"role": "user", "content": prompt},
        ],
    }
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(request_body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
            "HTTP-Referer": "https://github.com/haerschel123-ux/Eigene-ki",
            "X-Title": "Brigarde AI Licensed Learning",
            "User-Agent": "BrigardeAI/5.6",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read(700).decode("utf-8", errors="replace")
        # Never include the API key or raw prompts in errors.
        raise RuntimeError("OpenRouter HTTP {}: {}".format(error.code, detail[:200])) from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError("OpenRouter ist momentan nicht erreichbar.") from None
    choices = payload.get("choices") or []
    if not choices or not isinstance(choices[0].get("message"), dict):
        raise RuntimeError("Kein Text von einem für Training zugelassenen Modell erhalten.")
    answer = choices[0]["message"].get("content", "")
    if not isinstance(answer, str) or not 50 <= len(answer) <= 12000:
        raise RuntimeError("Leere oder ungeeignete Modellantwort.")
    model_used = str(payload.get("model", model))
    if not model_used:
        raise RuntimeError("Keine Modellkennung zurückgegeben.")
    return answer, model_used


def run_learning_session(db_path, storage_dir, api_key, model, status=None, max_items=MAX_ITEMS_PER_RUN,
                         teacher=ask_licensed_teacher):
    if not api_key or not api_key.startswith("sk-or-"):
        raise ValueError("Für 'Lerne alles' ist ein OpenRouter-Key nötig.")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Ein OpenRouter-Modell muss ausgewählt sein.")
    max_items = max(1, min(int(max_items), MAX_ITEMS_PER_RUN))
    teacher_model = choose_training_model(model)
    storage = Path(storage_dir)
    storage.mkdir(parents=True, exist_ok=True)
    file_path = storage / "examples.jsonl"
    seen = _load_existing(file_path)
    pending = []
    for raw in _get_prompts(db_path):
        prompt = _safe_prompt(raw)
        if prompt is None:
            continue
        digest = hashlib.sha256(prompt.casefold().encode("utf-8")).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        pending.append((prompt, digest))
        if len(pending) >= max_items:
            break

    if not pending:
        return {"created": 0, "failed": 0, "dataset": str(file_path), "message": "Keine neuen geeigneten eigenen Aufgaben."}

    created = 0
    failed = []
    for index, (prompt, digest) in enumerate(pending, 1):
        if status:
            status("Trainingsbeispiele sammeln", "OpenRouter: Aufgabe {} von {} (nur destillierbare Modelle)".format(index, len(pending)))
        try:
            answer, model_used = teacher(api_key, teacher_model, prompt)
            record = {
                "messages": [
                    {"role": "user", "content": prompt},
                    {"role": "assistant", "content": answer},
                ],
                "meta": {
                    "source": "openrouter_distillable_text",
                    "model": model_used,
                    "enforced": True,
                    "reviewed": False,
                    "prompt_sha256": digest,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
            }
            with file_path.open("a", encoding="utf-8") as output:
                output.write(json.dumps(record, ensure_ascii=False) + "\n")
            created += 1
        except (RuntimeError, ValueError, OSError) as exc:
            failed.append(str(exc)[:180])
        # Do not flood endpoints even when a short batch was requested.
        if index < len(pending):
            time.sleep(0.35)
    return {
        "created": created,
        "failed": len(failed),
        "first_error": failed[0] if failed else None,
        "dataset": str(file_path),
        "message": (
            "Trainingsbeispiele gesammelt. Noch KEIN neuronales Modell trainiert. "
            "Gewichte können ausschließlich auf einem separaten GPU-Rechner angepasst werden."
        ),
    }


if __name__ == "__main__":
    raise SystemExit("Das Modul wird durch bot.py gestartet. GPU-Training: train_gpu.py.")
