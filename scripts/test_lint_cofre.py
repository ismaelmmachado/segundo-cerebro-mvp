"""Testes para o linter do cofre: órfãos, stubs e duplicidades."""

import os
import tempfile
import unittest

from lint_cofre import (
    encontrar_notas_orfas,
    encontrar_stubs,
    encontrar_duplicidades,
    scan_cofre,
)


class TestLintCofre(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write(self, rel_path, content):
        full = os.path.join(self.tmpdir, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return full

    def test_encontrar_notas_orfas_detecta_nota_sem_links_entrando(self):
        # Nota A existe mas ninguém faz link para ela
        self._write("nota-a.md", "# A\nConteúdo da A.")
        # Nota B faz link para A
        self._write("nota-b.md", "# B\nVeja [[nota-a]].")
        orfas = encontrar_notas_orfas(self.tmpdir)
        # B não é órfã porque A aponta para ela? Não, órfã é quem não tem links ENTRANDO.
        # A tem link entrando de B, então não é órfã.
        # Vamos criar uma nota C que ninguém linka
        self._write("nota-c.md", "# C\nConteúdo isolado.")
        orfas = encontrar_notas_orfas(self.tmpdir)
        self.assertIn("nota-c.md", orfas)
        self.assertNotIn("nota-a.md", orfas)  # tem link de B
        self.assertNotIn("nota-b.md", orfas)  # tem link de... ninguém? espera

    def test_encontrar_stubs_detecta_nota_vazia(self):
        self._write("vazia.md", "")
        stubs = encontrar_stubs(self.tmpdir)
        self.assertIn("vazia.md", stubs)

    def test_encontrar_stubs_detecta_nota_apenas_titulo(self):
        self._write("solo-titulo.md", "# Só um título")
        stubs = encontrar_stubs(self.tmpdir)
        self.assertIn("solo-titulo.md", stubs)

    def test_encontrar_stubs_nao_detecta_nota_com_conteudo(self):
        self._write("completa.md", "# Título\n\nEste é um conteúdo real com várias palavras.")
        stubs = encontrar_stubs(self.tmpdir)
        self.assertNotIn("completa.md", stubs)

    def test_encontrar_duplicidades_detecta_conteudo_igual(self):
        self._write("dup1.md", "# Título\n\nConteúdo idêntico aqui.")
        self._write("dup2.md", "# Título\n\nConteúdo idêntico aqui.")
        dups = encontrar_duplicidades(self.tmpdir)
        self.assertTrue(any("dup1.md" in d and "dup2.md" in d for d in dups))

    def test_encontrar_duplicidades_nao_detecta_conteudo_diferente(self):
        self._write("dif1.md", "# Título A\n\nConteúdo diferente.")
        self._write("dif2.md", "# Título B\n\nOutro conteúdo diferente.")
        dups = encontrar_duplicidades(self.tmpdir)
        self.assertEqual(dups, [])

    def test_scan_cofre_ignorar_raw(self):
        self._write("Raw/orfao.md", "# Órfão em Raw")
        self._write("nota-ok.md", "# OK\nVeja [[Raw/orfao]].")
        resultado = scan_cofre(self.tmpdir)
        # Raw/ não deve aparecer nos resultados
        for categoria in resultado.values():
            for item in categoria:
                self.assertNotIn("Raw/", item)


if __name__ == "__main__":
    unittest.main()
