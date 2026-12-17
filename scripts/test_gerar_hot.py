"""Testes para o gerador automático do hot.md."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta

from gerar_hot import (
    arquivos_recentes,
    gerar_conteudo_hot,
    extrair_tickets_pendentes,
)


class TestGerarHot(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write(self, rel_path, content, dias_atras=0):
        full = os.path.join(self.tmpdir, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        if dias_atras > 0:
            tempo = datetime.now() - timedelta(days=dias_atras)
            timestamp = datetime.timestamp(tempo)
            os.utime(full, (timestamp, timestamp))
        return full

    def test_arquivos_recentes_retorna_arquivos_modificados(self):
        self._write("nota-recente.md", "# Recente", dias_atras=1)
        self._write("nota-antiga.md", "# Antiga", dias_atras=30)
        recentes = arquivos_recentes(self.tmpdir, dias=7)
        self.assertIn("nota-recente.md", recentes)
        self.assertNotIn("nota-antiga.md", recentes)

    def test_arquivos_recentes_ignora_raw(self):
        self._write("Raw/fonte.md", "# Fonte", dias_atras=1)
        self._write("nota.md", "# Nota", dias_atras=1)
        recentes = arquivos_recentes(self.tmpdir, dias=7)
        self.assertNotIn("Raw/fonte.md", recentes)
        self.assertIn("nota.md", recentes)

    def test_extrair_tickets_pendentes_extrai_do_backlog(self):
        backlog = """## Ticket 1 — Alguma coisa ⏳ Pendente
**Status:** Pendente
"""
        self._write("Data/backlog-melhorias.md", backlog)
        tickets = extrair_tickets_pendentes(self.tmpdir)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0]["numero"], "1")

    def test_gerar_conteudo_hot_tem_cabecalho(self):
        conteudo = gerar_conteudo_hot(self.tmpdir)
        self.assertIn("# Hot — Foco Ativo", conteudo)

    def test_gerar_conteudo_hot_tem_secoes(self):
        conteudo = gerar_conteudo_hot(self.tmpdir)
        self.assertIn("## Foco ativo", conteudo)
        self.assertIn("## Prioridades imediatas", conteudo)
        self.assertIn("## Itens em aberto", conteudo)
        self.assertIn("## Feedback recente", conteudo)

    def test_gerar_conteudo_hot_nao_sobrescreve_arquivos(self):
        # O gerador apenas retorna string, não escreve arquivos
        conteudo = gerar_conteudo_hot(self.tmpdir)
        self.assertIsInstance(conteudo, str)


if __name__ == "__main__":
    unittest.main()
