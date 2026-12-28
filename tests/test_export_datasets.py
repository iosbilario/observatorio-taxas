"""Pacote de dataset para Kaggle e Hugging Face
(scripts/export_datasets.py e scripts/publicar_datasets.py).

Os testes montam o pacote de verdade, numa pasta temporária, a partir do
docs/data/ commitado, e conferem os metadados das duas plataformas.
Nenhum teste acessa a rede nem publica nada: a publicação é exercitada
só no caminho sem secrets, que pula tudo com aviso e termina bem.

    python -m unittest tests.test_export_datasets -v
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DADOS = ROOT / "docs" / "data"


def rodar(script, *args, env_extra=None):
    env = dict(os.environ)
    for nome in ("KAGGLE_USERNAME", "KAGGLE_KEY", "HF_TOKEN"):
        env.pop(nome, None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *args],
        capture_output=True, text=True, env=env, cwd=ROOT)


class TestExportDatasets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pacote = Path(cls.tmp.name) / "dataset"
        cls.resultado = rodar(
            "export_datasets.py",
            "--dados", str(DADOS),
            "--saida", str(cls.pacote),
            "--kaggle-user", "usuario-teste")
        cls.catalogo = json.loads(
            (DADOS / "series.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_exportacao_termina_bem(self):
        self.assertEqual(self.resultado.returncode, 0, self.resultado.stderr)

    def test_historicos_de_todas_as_series(self):
        # Na raiz do pacote, com o prefixo historicos-: a CLI do Kaggle
        # ignora subpastas no envio (--dir-mode skip por padrão) e a
        # primeira publicação real, em 28/12/2026, subiu sem nenhum
        # histórico por eles estarem numa subpasta. Nada de subpasta.
        self.assertFalse((self.pacote / "historicos").exists())
        historicos = sorted(
            p.name for p in self.pacote.iterdir()
            if p.name.startswith("historicos-"))
        esperado = sorted(
            f"historicos-{item['codigo']}{sufixo}"
            for item in self.catalogo
            for sufixo in ("_history.json", "_history.csv"))
        self.assertEqual(historicos, esperado)
        for item in self.catalogo:
            for sufixo in ("_history.json", "_history.csv"):
                nome = f"historicos-{item['codigo']}{sufixo}"
                self.assertEqual(
                    (self.pacote / nome).read_bytes(),
                    (DADOS / f"{item['codigo']}{sufixo}").read_bytes(),
                    nome)
        # O README do pacote descreve o layout que de fato vai nele.
        readme = (self.pacote / "README.md").read_text(encoding="utf-8")
        self.assertIn("historicos-<codigo>_history.json", readme)
        self.assertNotIn("historicos/<codigo>", readme)

    def test_arquivos_principais_copiados_iguais(self):
        for nome in ("series.json", "taxas-juros.json", "taxas-juros.csv",
                     "combustiveis.json", "combustiveis.csv"):
            self.assertEqual((self.pacote / nome).read_bytes(),
                             (DADOS / nome).read_bytes(), nome)
        self.assertTrue((self.pacote / "LICENSE-DADOS.md").is_file())

    def test_readme_e_cartao_do_hugging_face(self):
        readme = (self.pacote / "README.md").read_text(encoding="utf-8")
        self.assertTrue(readme.startswith("---\n"))
        frente = readme.split("---", 2)[1]
        self.assertIn("license: other", frente)
        self.assertIn("LICENSE-DADOS.md", frente)
        # A contagem vem do catálogo, não de um número fixo no modelo.
        self.assertIn(f"das {len(self.catalogo)} séries", readme)
        self.assertIn("Banco Central do Brasil (SGS)", readme)
        self.assertIn("Levantamento de Preços de Combustíveis", readme)
        self.assertIn("https://observatoriodetaxas.tec.br/openapi.json",
                      readme)

    def test_metadata_do_kaggle(self):
        meta = json.loads(
            (self.pacote / "dataset-metadata.json").read_text(
                encoding="utf-8"))
        self.assertEqual(meta["id"], "usuario-teste/observatorio-de-taxas")
        self.assertEqual(meta["licenses"], [{"name": "ODbL-1.0"}])
        self.assertIn("brazil", meta["keywords"])

    def test_metadata_do_kaggle_e_publico(self):
        # O padrão do Kaggle é dataset privado: sem "isPrivate": false
        # a página nasce invisível para quem não é o dono (404 para
        # visitantes), como na primeira publicação, em 28/12/2026.
        meta = json.loads(
            (self.pacote / "dataset-metadata.json").read_text(
                encoding="utf-8"))
        self.assertIs(meta["isPrivate"], False)

    def test_titulo_do_kaggle_dentro_do_limite(self):
        # O Kaggle exige título entre 6 e 50 caracteres na criação do
        # dataset; fora disso a publicação falha (visto na primeira
        # execução do workflow mensal, em 28/12/2026).
        meta = json.loads(
            (self.pacote / "dataset-metadata.json").read_text(
                encoding="utf-8"))
        titulo = meta["title"]
        self.assertGreaterEqual(len(titulo), 6, titulo)
        self.assertLessEqual(len(titulo), 50, titulo)

    def test_sem_usuario_do_kaggle_sai_marcador(self):
        with tempfile.TemporaryDirectory() as tmp:
            resultado = rodar(
                "export_datasets.py",
                "--dados", str(DADOS),
                "--saida", str(Path(tmp) / "dataset"))
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            self.assertIn("AVISO", resultado.stderr)
            meta = json.loads(
                (Path(tmp) / "dataset" / "dataset-metadata.json")
                .read_text(encoding="utf-8"))
            self.assertTrue(
                meta["id"].startswith("SEU-USUARIO-KAGGLE/"), meta["id"])


def carregar_publicador():
    spec = importlib.util.spec_from_file_location(
        "publicar_datasets", ROOT / "scripts" / "publicar_datasets.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class TestPrepararMetadataKaggle(unittest.TestCase):
    def test_regrava_id_e_forca_publico(self):
        # Mesmo que o pacote saia de um exportador antigo (sem o campo
        # ou com ele em True), a publicação manda o metadata público e
        # com o id da conta dona do token.
        publicador = carregar_publicador()
        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp)
            (pacote / "dataset-metadata.json").write_text(
                json.dumps({"title": "Qualquer", "id": "marcador/x",
                            "isPrivate": True}),
                encoding="utf-8")
            publicador.preparar_metadata_kaggle(pacote, "usuario-teste")
            meta = json.loads(
                (pacote / "dataset-metadata.json").read_text(
                    encoding="utf-8"))
        self.assertEqual(meta["id"],
                         "usuario-teste/observatorio-de-taxas")
        self.assertIs(meta["isPrivate"], False)


class TestPublicarSemSecrets(unittest.TestCase):
    def test_sem_secrets_pula_tudo_e_termina_bem(self):
        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp) / "dataset"
            pacote.mkdir()
            resultado = rodar(
                "publicar_datasets.py", "--pacote", str(pacote))
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            self.assertIn("Kaggle pulada", resultado.stdout)
            self.assertIn("Hugging Face pulada", resultado.stdout)

    def test_pacote_inexistente_falha(self):
        resultado = rodar(
            "publicar_datasets.py", "--pacote", "/nao/existe/dataset")
        self.assertEqual(resultado.returncode, 1)
        self.assertIn("não encontrado", resultado.stderr)


if __name__ == "__main__":
    unittest.main()
