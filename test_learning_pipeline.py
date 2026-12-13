#!/usr/bin/env python3
"""Offline tests for collecting licensed training examples; no API calls."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import learning_pipeline as engine


class LearningPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.db = self.base / "studio.sqlite3"
        with sqlite3.connect(self.db) as con:
            con.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, content TEXT)")
            for text in [
                "Erstelle einen vollständigen Discord Economy Bot mit SQLite und Slash Commands.",
                "Schreibe ein Python Programm das JSON-Dateien validiert und Fehler zeigt.",
                "Baue eine HTML Seite mit Vanilla JavaScript und einem responsiven Menü.",
                "Schreibe einen DayZ types.xml Validator für meine privaten Spieldaten.",
                "Erstelle ein Snake Spiel in Python mit Spielstand und Steuerung.",
                "Mein Passwort ist 123456 und der API-Key soll hier erscheinen.",
            ]:
                con.execute("INSERT INTO messages(role,content) VALUES('user',?)", (text,))
            con.commit()

    def teacher(self, api_key, model, prompt):
        self.assertEqual(api_key, "sk-or-test")
        self.assertEqual(model, "licensed/model")
        self.assertNotIn("Passwort", prompt)
        return ("Hier ist eine vollständige, geprüfte Beschreibung deiner "
                "Programmieraufgabe mit einer Schritt-für-Schritt-Lösung."), model

    def test_create_and_deduplicate_examples(self):
        with patch.object(engine, "choose_training_model", return_value="licensed/model"):
            result = engine.run_learning_session(
                self.db, self.base / "training", "sk-or-test",
                "openrouter/free", teacher=self.teacher,
            )
            self.assertEqual(result["created"], 5)
            self.assertEqual(result["failed"], 0)
            path = self.base / "training" / "examples.jsonl"
            lines = [json.loads(l) for l in path.read_text().splitlines()]
            self.assertEqual(len(lines), 5)
            self.assertTrue(all(x["meta"]["enforced"] for x in lines))
            self.assertTrue(all(x["meta"]["reviewed"] is False for x in lines))
            repeat = engine.run_learning_session(
                self.db, self.base / "training", "sk-or-test",
                "openrouter/free", teacher=self.teacher,
            )
            self.assertEqual(repeat["created"], 0)
            self.assertEqual(len(path.read_text().splitlines()), 5)

    def test_secret_filter(self):
        self.assertIsNone(engine._safe_prompt(
            "Benutze meinen api_key=sk-or-secretphrase für dieses Python Script"
        ))
        self.assertIsNone(engine._safe_prompt(
            "Meine Mailadresse ist someone@example.com, schicke da alle Infos."
        ))
        self.assertIsNone(engine._safe_prompt(
            "Brigarde, lerne alles was du zu lernen hast"
        ))

    def test_no_key(self):
        with self.assertRaises(ValueError):
            engine.run_learning_session(self.db, self.base / "training", "", "openrouter/free")

    def test_teacher_failure_does_not_create_poisoned_dataset(self):
        with patch.object(engine, "choose_training_model", return_value="licensed/model"):
            def fail(*args):
                raise RuntimeError("No compatible model")
            result = engine.run_learning_session(
                self.db, self.base / "training", "sk-or-test",
                "openrouter/free", teacher=fail, max_items=1,
            )
            self.assertEqual(result["created"], 0)
            self.assertEqual(result["failed"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
