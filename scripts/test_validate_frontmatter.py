"""Testes para o validador de frontmatter."""

import os
import tempfile
import unittest

from validate_frontmatter import (
    extract_frontmatter,
    check_frontmatter_fields,
    check_type_consistency,
    scan_notes,
)


class TestValidateFrontmatter(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write(self, rel_path, content):
        full = os.path.join(self.tmpdir, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return full

    def test_extract_frontmatter_retorna_campos(self):
        content = "---\nstatus: active\ntype: concept\ndate: 2026-12-16\n---\n\n# Título\nConteúdo."
        fm = extract_frontmatter(content)
        self.assertEqual(fm.get("status"), "active")
        self.assertEqual(fm.get("type"), "concept")
        self.assertEqual(fm.get("date"), "2026-12-16")

    def test_extract_frontmatter_retorna_vazio_sem_frontmatter(self):
        content = "# Título apenas\nSem frontmatter."
        fm = extract_frontmatter(content)
        self.assertEqual(fm, {})

    def test_check_frontmatter_fields_reporta_campos_faltando(self):
        fm = {"status": "active"}
        faltando = check_frontmatter_fields(fm)
        self.assertIn("type", faltando)
        self.assertIn("date", faltando)
        self.assertIn("project", faltando)
        self.assertNotIn("status", faltando)

    def test_check_frontmatter_fields_nenhum_faltando(self):
        fm = {
            "status": "active",
            "tags": ["conceito"],
            "type": "concept",
            "date": "2026-12-16",
            "project": "n/a",
        }
        faltando = check_frontmatter_fields(fm)
        self.assertEqual(faltando, [])

    def test_check_type_consistencia_concept_em_wiki_concepts(self):
        inconsistente = check_type_consistency(
            "Wiki/Concepts/minha-nota.md", {"type": "entity"}
        )
        self.assertTrue(inconsistente)

    def test_check_type_consistencia_concept_correto(self):
        inconsistente = check_type_consistency(
            "Wiki/Concepts/minha-nota.md", {"type": "concept"}
        )
        self.assertFalse(inconsistente)

    def test_check_type_consistencia_entity_em_wiki_entities(self):
        inconsistente = check_type_consistency(
            "Wiki/Entities/minha-entidade.md", {"type": "entity"}
        )
        self.assertFalse(inconsistente)

    def test_check_type_consistencia_task_em_tasks(self):
        inconsistente = check_type_consistency(
            "Tasks/minha-tarefa.md", {"type": "task"}
        )
        self.assertFalse(inconsistente)

    def test_scan_notes_retorna_notas_sem_frontmatter(self):
        self._write("sem-fm.md", "# Nota sem frontmatter")
        self._write("com-fm.md", "---\nstatus: active\ntype: concept\ndate: 2026-12-16\nproject: n/a\ntags: [teste]\n---\n\n# Título")
        resultado = scan_notes(self.tmpdir)
        self.assertIn("sem-fm.md", resultado)
        self.assertNotIn("com-fm.md", resultado)


if __name__ == "__main__":
    unittest.main()
