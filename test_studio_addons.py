"""Offline checks for ZIP import and image APIs (real API not called)."""
import base64
import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import studio_addons as addon


class ExtrasTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.db = self.base / "db.sqlite3"
        with sqlite3.connect(self.db) as con:
            con.execute("CREATE TABLE knowledge(title TEXT,content TEXT,source TEXT,source_url TEXT UNIQUE,updated_at TEXT)")

    def pack(self):
        manifest = {"license": "PSF-2.0", "training_not_performed": True}
        note = {"id": "python-test-001", "title": "Python reference",
                "content": "This public Python programming reference describes types, functions, loops and values in detailed tutorial form.",
                "source_url": "https://docs.python.org/3/reference/", "license": "PSF-2.0"}
        answer = {"messages": [
            {"role": "user", "content": "Explain Python syntax basics"},
            {"role": "assistant", "content": "Python syntax describes how to write variables and functions, including loops and other expressions."}],
            "meta": {"id": "python-test-001", "source": "python_docs_psf",
                     "license": "PSF-2.0", "public_documentation": True, "reviewed": False}}
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("knowledge.jsonl", json.dumps(note))
            archive.writestr("sft_examples.jsonl", json.dumps(answer))
        return base64.b64encode(out.getvalue()).decode()

    def test_import_idempotent(self):
        data = self.pack()
        first = addon.import_public_dataset(data, self.db, self.base / "training")
        again = addon.import_public_dataset(data, self.db, self.base / "training")
        self.assertEqual((first["knowledge_added"], first["examples_added"]), (1, 1))
        self.assertEqual((again["knowledge_added"], again["examples_added"]), (0, 0))

    def test_import_additional_document_licenses(self):
        for license_id, source_id in [
            ("Apache-2.0", "typescript_docs_apache"),
            ("BSD-3-Clause", "go_docs_bsd"),
        ]:
            with self.subTest(license=license_id):
                manifest = {"license": license_id, "training_not_performed": True}
                note = {
                    "id": "test-license-" + license_id.replace(".", "-"),
                    "title": license_id + " test",
                    "content": "This is a permissively licensed API documentation passage used to validate import behavior and provenance.",
                    "source_url": "https://example.org/" + license_id,
                    "license": license_id,
                }
                example = {
                    "messages": [
                        {"role": "user", "content": "Explain a public API."},
                        {"role": "assistant", "content": "A public API describes callable programming operations and their documented usage."},
                    ],
                    "meta": {"id": note["id"], "source": source_id,
                             "license": license_id, "public_documentation": True},
                }
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as archive:
                    archive.writestr("manifest.json", json.dumps(manifest))
                    archive.writestr("knowledge.jsonl", json.dumps(note))
                    archive.writestr("sft_examples.jsonl", json.dumps(example))
                payload = base64.b64encode(buf.getvalue()).decode()
                result = addon.import_public_dataset(payload, self.db, self.base / "training")
                self.assertEqual(result["knowledge_added"], 1)
                self.assertEqual(result["examples_added"], 1)

    def test_25_mb_limit_accepts_more_than_four_mb(self):
        # The old 4 MB upload limit incorrectly rejected our public bundle.
        raw = base64.b64decode(self.pack())
        result = io.BytesIO()
        with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_STORED) as archive:
            with zipfile.ZipFile(io.BytesIO(raw)) as original:
                for member in original.infolist():
                    archive.writestr(member.filename, original.read(member.filename))
            archive.writestr("padding.txt", b"X" * 4_200_000)
        self.assertGreater(len(result.getvalue()), 4_000_000)
        output = addon.import_public_dataset(
            base64.b64encode(result.getvalue()).decode(), self.db, self.base / "train"
        )
        self.assertEqual(output["knowledge_added"], 1)
        self.assertEqual(output["examples_added"], 1)
        self.assertEqual(output["packages_imported"], 1)

    def test_32_inner_zips_can_be_imported_from_one_outer_zip(self):
        # Generate 32 small, valid packages with unique provenance keys.
        master = io.BytesIO()
        with zipfile.ZipFile(master, "w", compression=zipfile.ZIP_STORED) as bundle:
            bundle.writestr("README_ALLE_ZIPS.md", "Metadata only; never executed.")
            for index in range(32):
                data = io.BytesIO()
                ident = "public-topic-{:03d}".format(index)
                note = {
                    "id": ident, "title": "Public programming topic " + str(index),
                    "content": "Public source code documentation and explanations about Python syntax and APIs.",
                    "source_url": "https://docs.python.org/3/library/{}".format(index),
                    "license": "PSF-2.0",
                }
                example = {
                    "meta": {"id": ident, "license": "PSF-2.0",
                             "source": "python_docs_psf"},
                    "messages": [
                        {"role": "user", "content": "Explain Python topic {}".format(index)},
                        {"role": "assistant", "content": "A complete public API explanation about this topic, with examples and details."},
                    ],
                }
                with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as child:
                    child.writestr("manifest.json", json.dumps({
                        "license": "PSF-2.0", "training_not_performed": True
                    }))
                    child.writestr("knowledge.jsonl", json.dumps(note))
                    child.writestr("sft_examples.jsonl", json.dumps(example))
                bundle.writestr("Brigarde_Training_{:02d}.zip".format(index), data.getvalue())
        encoded = base64.b64encode(master.getvalue()).decode()
        first = addon.import_public_dataset(encoded, self.db, self.base / "train")
        self.assertEqual(first["packages_imported"], 32)
        self.assertEqual(first["knowledge_added"], 32)
        self.assertEqual(first["examples_added"], 32)
        repeated = addon.import_public_dataset(encoded, self.db, self.base / "train")
        self.assertEqual(repeated["packages_imported"], 32)
        self.assertEqual(repeated["knowledge_added"], 0)
        self.assertEqual(repeated["examples_added"], 0)

    def test_reject_corrupt_child_zip(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as parent:
            parent.writestr("broken-data.zip", "not a ZIP file")
        with self.assertRaises(ValueError):
            addon.import_public_dataset(base64.b64encode(archive.getvalue()).decode(),
                                        self.db, self.base / "train")

    def test_reject_invalid_zip(self):
        with self.assertRaises(ValueError):
            addon.import_public_dataset("not-base64", self.db, self.base)

    def test_image_magic_validation(self):
        png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"a" * 100).decode()
        self.assertTrue(addon.validate_image("data:image/png;base64," + png))
        with self.assertRaises(ValueError):
            addon.validate_image("data:image/jpeg;base64," + png)

    def test_vision_request_shape(self):
        png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"a" * 100).decode()
        def mock(endpoint, payload, key, **kwargs):
            self.assertEqual(endpoint, "https://openrouter.ai/api/v1/chat/completions")
            self.assertEqual(payload["messages"][0]["content"][1]["type"], "image_url")
            return {"choices": [{"message": {"content": "Ein rotes Haus."}}]}
        with patch.object(addon, "_post_json", side_effect=mock):
            result = addon.analyze_image("sk-or-dummy", "google/gemini-3-flash-preview",
                                         "Erkenne das Bild", "data:image/png;base64," + png)
        self.assertEqual(result["analysis"], "Ein rotes Haus.")

    def test_image_selection_requires_paid_opt_in(self):
        catalog = [{"id": "bytedance-seed/seedream-4.5", "supported_parameters": {}}]
        with self.assertRaises(ValueError):
            addon.choose_image_model("sk-or-test", "auto", "openrouter/free",
                                     False, "1:1", catalog=catalog)
        chosen = addon.choose_image_model("sk-or-test", "auto", "openrouter/free",
                                         True, "1:1", catalog=catalog)
        self.assertEqual(chosen, "bytedance-seed/seedream-4.5")

    def test_auto_prefers_current_image_model(self):
        catalog = [
            {"id": "generic/image:free", "supported_parameters": {}},
            {"id": "paid/image-model", "supported_parameters": {}},
        ]
        self.assertEqual(addon.choose_image_model(
            "sk-or-test", "auto", "paid/image-model", True, "1:1", catalog=catalog),
            "paid/image-model")
        self.assertEqual(addon.choose_image_model(
            "sk-or-test", "auto", "openrouter/free", False, "1:1", catalog=catalog),
            "generic/image:free")

    def test_generate_request_shape(self):
        def mock(endpoint, payload, key, **kwargs):
            self.assertEqual(endpoint, "https://openrouter.ai/api/v1/images")
            self.assertEqual(payload["response_format"], "b64_json")
            return {"data": [{"media_type": "image/png",
                              "b64_json": base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x" * 150).decode()}]}
        catalog = [{"id": "bytedance-seed/seedream-4.5", "supported_parameters": {}}]
        with patch.object(addon, "_post_json", side_effect=mock), patch.object(
                addon, "image_models_catalog", return_value=catalog):
            result = addon.generate_image("sk-or-dummy", "bytedance-seed/seedream-4.5",
                                          "Ein rotes Haus", "1:1", allow_paid=True)
        self.assertTrue(result["image"].startswith("data:image/png;base64,"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
