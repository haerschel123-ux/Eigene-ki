"""Offline tests for resumable Brigarde dataset uploads and import receipts."""
import io
import json
import sqlite3
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

import dataset_uploads as u


class ChunkedDatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.db = self.base / "db.sqlite3"
        self.training = self.base / "training"
        with sqlite3.connect(str(self.db)) as con:
            con.execute(
                "CREATE TABLE knowledge(title TEXT,content TEXT,source TEXT,"
                "source_url TEXT UNIQUE,updated_at TEXT)"
            )
        with u.STATE_LOCK:
            u.SESSIONS.clear()

    def pack(self, suffix="a"):
        buf = io.BytesIO()
        manifest = {"license": "PSF-2.0", "training_not_performed": True}
        note = {
            "id": "test-notes-" + suffix,
            "title": "Python sample " + suffix,
            "license": "PSF-2.0",
            "source_url": "https://docs.python.org/3/library/json.html",
            "content": "The Python standard library contains documented JSON and other "
                       "functions for working with text data, collections and files.",
        }
        example = {
            "messages": [
                {"role": "user", "content": "Explain the Python json library"},
                {"role": "assistant", "content": "The JSON library reads and writes JSON "
                 "documents using json.loads, json.dumps, json.load and json.dump."},
            ],
            "meta": {"id": "test-example-" + suffix, "source": "python_docs_psf",
                     "license": "PSF-2.0", "public_documentation": True},
        }
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest))
            z.writestr("knowledge.jsonl", json.dumps(note))
            z.writestr("sft_examples.jsonl", json.dumps(example))
        return buf.getvalue()

    def send(self, filename, data):
        started = u.start_upload(self.base, filename, len(data))
        ident = started["id"]
        for offset in range(0, len(data), 122):
            status = u.append_chunk(ident, offset, data[offset:offset+122])
        self.assertEqual(status["uploaded"], len(data))
        u.finish_upload(ident, self.base, self.db, self.training)
        for _ in range(100):
            result = u.get_status(ident)
            if result["phase"] in ("done", "error"):
                break
            time.sleep(0.02)
        return result

    def test_single_zip_has_real_receipt_and_history(self):
        result = self.send("single.zip", self.pack())
        self.assertEqual(result["phase"], "done", result)
        self.assertEqual(result["packages_imported"], 1)
        self.assertEqual(result["knowledge_added"], 1)
        self.assertEqual(result["examples_added"], 1)
        history = u.import_history(self.base)
        self.assertEqual(history[0]["phase"], "done")
        self.assertEqual(history[0]["packages_imported"], 1)
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0], 1)
        self.assertEqual(self.send("again.zip", self.pack())["knowledge_added"], 0)

    def test_nested_zip_recognizes_each_package(self):
        outer = io.BytesIO()
        with zipfile.ZipFile(outer, "w", zipfile.ZIP_DEFLATED) as out:
            out.writestr("training/first.zip", self.pack("first"))
            out.writestr("training/second.zip", self.pack("second"))
        result = self.send("collection.zip", outer.getvalue())
        self.assertEqual(result["phase"], "done", result)
        self.assertEqual(result["packages_total"], 2)
        self.assertEqual(result["packages_imported"], 2)
        self.assertEqual(result["knowledge_added"], 2)

    def test_corrupted_archive_gives_error_receipt(self):
        result = self.send("wrong.zip", b"not a zip at all")
        self.assertEqual(result["phase"], "error")
        self.assertIn("ZIP", result["message"])
        self.assertEqual(u.import_history(self.base)[0]["phase"], "error")

    def test_wrong_chunk_offset_rejected(self):
        state = u.start_upload(self.base, "data.zip", 20)
        with self.assertRaises(ValueError):
            u.append_chunk(state["id"], 2, b"hello")
        self.assertEqual(u.append_chunk(state["id"], 0, b"hello")["uploaded"], 5)
        with self.assertRaises(ValueError):
            u.append_chunk(state["id"], 0, b"hello")

    def test_total_limit_100mb_without_allocating_memory(self):
        with self.assertRaises(ValueError):
            u.start_upload(self.base, "huge.zip", 100_000_001)
        self.assertEqual(u.CHUNK_BYTES, 512_000)
        self.assertEqual(u.MAX_UPLOAD_BYTES, 100_000_000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
