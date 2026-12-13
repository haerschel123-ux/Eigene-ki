"""Offline tests for uploads inside a Brigarde AI chat message."""
import base64
import io
import json
import unittest
import zipfile

from chat_attachments import build_chat_attachments, MAX_FILES, MAX_ONE_IMAGE, MAX_ONE_PDF, MAX_ONE_TEXT, MAX_RAW_TOTAL


def payload(name, raw, mime="application/octet-stream"):
    return {"name": name, "data": "data:" + mime + ";base64," + base64.b64encode(raw).decode()}


class ChatAttachmentTests(unittest.TestCase):
    def test_text_source_is_passed_without_executing_it(self):
        parts, names, pdf = build_chat_attachments(
            [payload("bot.py", b"print('SAFE_TEST_NO_EXECUTION')\n", "text/x-python")], "local"
        )
        self.assertEqual(names, ["bot.py"])
        self.assertFalse(pdf)
        self.assertIn("SAFE_TEST_NO_EXECUTION", parts[0]["text"])
        self.assertEqual(parts[0]["type"], "text")

    def test_dayz_rpt_and_adm_logs(self):
        files = [
            payload("DayZServer_PS4_x64_2026-12-10.RPT", b"Server started 2026-12-10.\n"),
            payload("server.ADM", b"Player position 101 202 303.\n"),
        ]
        parts, names, pdf = build_chat_attachments(files, "openrouter")
        self.assertEqual(len(parts), 2)
        self.assertEqual(len(names), 2)
        self.assertFalse(pdf)

    def test_image_multimodal_payload(self):
        raw = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        item = payload("screenshot.png", raw, "image/png")
        parts, names, pdf = build_chat_attachments([item], "openrouter")
        self.assertEqual(names, ["screenshot.png"])
        self.assertFalse(pdf)
        self.assertEqual(parts[0]["type"], "image_url")
        self.assertEqual(parts[0]["image_url"]["url"], item["data"])

    def test_pdf_openrouter_file_input(self):
        pdf = payload("manual.pdf", b"%PDF-1.6\n" + b"x" * 100, "application/pdf")
        parts, names, is_pdf = build_chat_attachments([pdf], "openrouter")
        self.assertTrue(is_pdf)
        self.assertEqual(parts[0]["type"], "file")
        self.assertEqual(parts[0]["file"]["filename"], "manual.pdf")
        with self.assertRaises(ValueError):
            build_chat_attachments([pdf], "local")

    def test_zip_source_list_not_extracted(self):
        file = io.BytesIO()
        with zipfile.ZipFile(file, "w") as archive:
            archive.writestr("source/engine.py", "def useful():\n    return 42\n")
            archive.writestr("../danger.txt", "secret should be skipped")
            archive.writestr("binary.exe", "ignored")
        parts, names, _ = build_chat_attachments(
            [payload("project.zip", file.getvalue(), "application/zip")], "openrouter"
        )
        text = parts[0]["text"]
        self.assertIn("source/engine.py", text)
        self.assertNotIn("danger.txt", text)
        self.assertNotIn("binary.exe", text)

    def test_docx_text_extraction(self):
        file = io.BytesIO()
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Dokumentinhalt</w:t></w:r></w:p></w:body></w:document>'
        with zipfile.ZipFile(file, "w") as archive:
            archive.writestr("word/document.xml", xml)
        parts, _, _ = build_chat_attachments([payload("anleitung.docx", file.getvalue())], "openrouter")
        self.assertIn("Dokumentinhalt", parts[0]["text"])

    def test_limits_and_disallowed_files(self):
        with self.assertRaises(ValueError):
            build_chat_attachments([payload("tool.exe", b"not allowed")], "openrouter")
        with self.assertRaises(ValueError):
            build_chat_attachments([payload("credentials.json", b"secret")], "openrouter")
        with self.assertRaises(ValueError):
            build_chat_attachments([payload("test.py", b"hi")] * 11, "openrouter")
        with self.assertRaises(ValueError):
            build_chat_attachments([payload("massive.txt", b"a" * 1000001)], "openrouter")

    def test_new_chat_limits(self):
        self.assertEqual(MAX_FILES, 10)
        self.assertEqual(MAX_RAW_TOTAL, 25_000_000)
        self.assertEqual(MAX_ONE_IMAGE, 8_000_000)
        self.assertEqual(MAX_ONE_PDF, 10_000_000)
        self.assertEqual(MAX_ONE_TEXT, 1_000_000)
        documents = [payload("log_{}.txt".format(i), b"Simple readable text.") for i in range(10)]
        parts, names, pdf = build_chat_attachments(documents, "openrouter")
        self.assertEqual(len(parts), 10)
        self.assertEqual(len(names), 10)
        self.assertFalse(pdf)

    def test_large_dayz_log_is_accepted_with_marked_excerpt(self):
        raw = b"START\n" + b"DayZ event entry\n" * 20000 + b"\nCRITICAL END ERROR\n"
        parts, names, _ = build_chat_attachments([payload("script.RPT", raw)], "openrouter")
        message = parts[0]["text"]
        self.assertIn("START", message)
        self.assertIn("CRITICAL END ERROR", message)
        self.assertIn("Zeichen aus der Dateimitte ausgelassen", message)
        self.assertLess(len(message), 31000)

    def test_image_larger_than_original_limit_accepted(self):
        data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 3_000_000
        parts, names, _ = build_chat_attachments(
            [payload("screenshot.png", data, "image/png")], "openrouter"
        )
        self.assertEqual(len(names), 1)
        self.assertEqual(parts[0]["type"], "image_url")

    def test_pdf_larger_than_original_limit_accepted(self):
        raw = b"%PDF-1.6\n" + b"X" * 3_000_000
        parts, names, is_pdf = build_chat_attachments(
            [payload("manual.pdf", raw, "application/pdf")], "openrouter"
        )
        self.assertTrue(is_pdf)
        self.assertEqual(parts[0]["type"], "file")

    def test_total_size_limit_enforced(self):
        from unittest.mock import patch
        import chat_attachments
        entry = payload("sample.png", b"\x89PNG\r\n\x1a\n" + b"x" * 4500, "image/png")
        with patch.object(chat_attachments, "MAX_RAW_TOTAL", 8000):
            with self.assertRaises(ValueError):
                build_chat_attachments([entry, entry], "openrouter")

    def test_invalid_images_rejected(self):
        with self.assertRaises(ValueError):
            build_chat_attachments([payload("picture.jpg", b"not-a-jpeg" * 20, "image/jpeg")], "openrouter")

    def test_empty_files_list(self):
        self.assertEqual(build_chat_attachments([], "local"), ([], [], False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
