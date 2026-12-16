"""Testes para o validador de wikilinks quebrados."""

import os
import tempfile
import unittest

from validate_wikilinks import find_wikilinks, check_broken_links


class TestValidateWikilinks(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write(self, rel_path, content):
        full = os.path.join(self.tmpdir, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return full

    def test_find_wikilinks_extracts_simple_links(self):
        content = "# Nota\nVeja [[Outra Nota]] e [[Wiki/Concepts/modelo-nota]]."
        links = find_wikilinks(content)
        self.assertIn("Outra Nota", links)
        self.assertIn("Wiki/Concepts/modelo-nota", links)

    def test_find_wikilinks_extracts_piped_links(self):
        content = "# Nota\nVeja [[Outra Nota|texto da nota]]."
        links = find_wikilinks(content)
        self.assertIn("Outra Nota", links)

    def test_check_broken_links_reports_missing_file(self):
        self._write("nota.md", "# Nota\nVeja [[Inexistente]].")
        broken = check_broken_links(self.tmpdir, "nota.md")
        self.assertIn("Inexistente", broken)

    def test_check_broken_links_accepts_existing_file(self):
        self._write("nota.md", "# Nota\nVeja [[Outra]].")
        self._write("Outra.md", "# Outra\nConteúdo.")
        broken = check_broken_links(self.tmpdir, "nota.md")
        self.assertNotIn("Outra", broken)

    def test_check_broken_links_ignores_raw_folder(self):
        self._write("Raw/fonte.md", "# Fonte\nVeja [[Qualquer Coisa]].")
        broken = check_broken_links(self.tmpdir, "Raw/fonte.md")
        # Raw/ é fonte bruta imutável; não validamos links dentro dela
        self.assertEqual(broken, [])

    def test_check_broken_links_resolves_relative_to_note_folder(self):
        self._write("Wiki/Concepts/nota.md", "# Nota\nVeja [[modelo-nota]].")
        self._write("Wiki/Concepts/modelo-nota.md", "# Modelo\nConteúdo.")
        broken = check_broken_links(self.tmpdir, "Wiki/Concepts/nota.md")
        self.assertNotIn("modelo-nota", broken)


if __name__ == "__main__":
    unittest.main()
