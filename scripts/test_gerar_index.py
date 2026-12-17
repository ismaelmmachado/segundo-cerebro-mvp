"""Testes para o gerador automático do index.md."""

import os
import tempfile
import unittest

from gerar_index import (
    coletar_notas_por_pasta,
    gerar_conteudo_index,
    ignorar_pasta,
)


class TestGerarIndex(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write(self, rel_path, content):
        full = os.path.join(self.tmpdir, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return full

    def test_ignorar_pasta_raw(self):
        self.assertTrue(ignorar_pasta("Raw"))
        self.assertTrue(ignorar_pasta("Raw/sub"))
        self.assertFalse(ignorar_pasta("Wiki"))
        self.assertFalse(ignorar_pasta("Personal"))

    def test_coletar_notas_por_pasta_ignora_raw(self):
        self._write("Raw/fonte.md", "# Fonte")
        self._write("Personal/nota.md", "# Pessoal")
        resultado = coletar_notas_por_pasta(self.tmpdir)
        self.assertNotIn("Raw", resultado)
        self.assertIn("Personal", resultado)

    def test_coletar_notas_por_pasta_agrupa_por_pasta(self):
        self._write("Personal/nome.md", "# Nome")
        self._write("Personal/profissao.md", "# Profissão")
        self._write("Projects/proj-a/nota.md", "# Projeto A")
        resultado = coletar_notas_por_pasta(self.tmpdir)
        self.assertEqual(len(resultado["Personal"]), 2)
        self.assertEqual(len(resultado["Projects/proj-a"]), 1)

    def test_gerar_conteudo_index_tem_cabecalho(self):
        notas = {"Personal": ["nome.md"]}
        conteudo = gerar_conteudo_index(notas)
        self.assertIn("# Índice Principal", conteudo)
        self.assertIn("Bem-vindo", conteudo)

    def test_gerar_conteudo_index_tem_links_wikilink(self):
        notas = {"Personal": ["nome.md"]}
        conteudo = gerar_conteudo_index(notas)
        self.assertIn("[[Personal/nome.md|nome]]", conteudo)

    def test_gerar_conteudo_index_ignora_readmes_de_controle(self):
        notas = {"Personal": ["README.md", "nome.md"]}
        conteudo = gerar_conteudo_index(notas)
        # README.md não deve aparecer como entrada de nota
        self.assertNotIn("[[Personal/README.md|README]]", conteudo)
        self.assertIn("[[Personal/nome.md|nome]]", conteudo)


if __name__ == "__main__":
    unittest.main()
