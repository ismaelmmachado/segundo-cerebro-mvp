"""Testes para o roteador do Inbox/."""

import os
import tempfile
import unittest

from roteador_inbox import (
    extrair_frontmatter,
    tipo_para_pasta_destino,
    sugerir_destino,
    escanear_inbox,
)


class TestRoteadorInbox(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write(self, rel_path, content):
        full = os.path.join(self.tmpdir, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return full

    def test_extrair_frontmatter_retorna_dicionario(self):
        content = "---\nstatus: draft\ntags: [ideia]\ntype: capture\ndate: 2026-12-16\nproject: n/a\n---\n\n# Título\nConteúdo."
        fm = extrair_frontmatter(content)
        self.assertEqual(fm.get("status"), "draft")
        self.assertEqual(fm.get("type"), "capture")

    def test_extrair_frontmatter_retorna_vazio_sem_frontmatter(self):
        content = "# Título apenas\nSem frontmatter."
        fm = extrair_frontmatter(content)
        self.assertEqual(fm, {})

    def test_tipo_para_pasta_destino_concept(self):
        self.assertEqual(tipo_para_pasta_destino("concept"), "Wiki/Concepts/")

    def test_tipo_para_pasta_destino_entity(self):
        self.assertEqual(tipo_para_pasta_destino("entity"), "Wiki/Entities/")

    def test_tipo_para_pasta_destino_project(self):
        self.assertEqual(tipo_para_pasta_destino("project"), "Projects/{nome}/")

    def test_tipo_para_pasta_destino_tarefa(self):
        self.assertEqual(tipo_para_pasta_destino("task"), "Tasks/")

    def test_tipo_para_pasta_destino_desconhecido(self):
        self.assertIsNone(tipo_para_pasta_destino("tipo_inexistente"))

    def test_sugerir_destino_usa_tipo_do_frontmatter(self):
        self._write("Inbox/minha-ideia.md", "---\nstatus: draft\ntags: [ideia]\ntype: concept\ndate: 2026-12-16\nproject: n/a\n---\n\n# Ideia\nConteúdo da ideia.")
        sugestoes = sugerir_destino(self.tmpdir, "Inbox/minha-ideia.md")
        self.assertEqual(sugestoes["destino_sugerido"], "Wiki/Concepts/")
        self.assertEqual(sugestoes["tipo"], "concept")

    def test_sugerir_destino_sem_tipo_retorna_pendente(self):
        self._write("Inbox/sem-tipo.md", "# Nota sem tipo")
        sugestoes = sugerir_destino(self.tmpdir, "Inbox/sem-tipo.md")
        self.assertEqual(sugestoes["destino_sugerido"], "pendente")
        self.assertEqual(sugestoes["tipo"], None)

    def test_escanear_inbox_lista_notas(self):
        self._write("Inbox/nota1.md", "---\ntype: concept\n---\n\n# Nota 1")
        self._write("Inbox/nota2.md", "---\ntype: task\n---\n\n# Nota 2")
        resultado = escanear_inbox(self.tmpdir)
        self.assertEqual(len(resultado), 2)
        tipos = [r["tipo"] for r in resultado]
        self.assertIn("concept", tipos)
        self.assertIn("task", tipos)

    def test_escanear_inbox_ignora_arquivos_nao_md(self):
        self._write("Inbox/nota.txt", "Não é markdown")
        self._write("Inbox/nota.md", "---\ntype: concept\n---\n\n# Nota")
        resultado = escanear_inbox(self.tmpdir)
        self.assertEqual(len(resultado), 1)


if __name__ == "__main__":
    unittest.main()
