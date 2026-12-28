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
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DADOS = ROOT / "docs" / "data"


def rodar(script, *args, env_extra=None):
    env = dict(os.environ)
    for nome in ("KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_API_TOKEN",
                 "HF_TOKEN"):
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

    def _metadata(self):
        return json.loads(
            (self.pacote / "dataset-metadata.json").read_text(
                encoding="utf-8"))

    def test_subtitulo_do_kaggle_dentro_do_limite(self):
        # A CLI do Kaggle (2.2.6) valida o subtítulo entre 20 e 80
        # caracteres na criação e em cada nova versão; fora disso a
        # publicação falha, como a do título em 28/12/2026.
        subtitulo = self._metadata()["subtitle"]
        self.assertGreaterEqual(len(subtitulo), 20, subtitulo)
        self.assertLessEqual(len(subtitulo), 80, subtitulo)

    def test_descricao_do_kaggle(self):
        # Descrição enxuta do README, sem o front matter do Hugging
        # Face: é o texto da página do dataset no Kaggle.
        descricao = self._metadata()["description"]
        self.assertNotIn("license: other", descricao)
        self.assertNotIn("---", descricao)
        self.assertIn("series.json", descricao)
        self.assertIn("Banco Central do Brasil", descricao)
        self.assertIn("ANP", descricao)
        self.assertIn(f"the {len(self.catalogo)} series", descricao)

    def test_resources_cobrem_o_pacote_inteiro(self):
        # Todo arquivo do pacote (menos o próprio metadata, que a CLI
        # não envia) tem uma entrada em resources, sem duplicar
        # caminho: é a lista que a CLI confere antes de enviar.
        meta = self._metadata()
        caminhos = [r["path"] for r in meta["resources"]]
        self.assertEqual(len(caminhos), len(set(caminhos)))
        no_pacote = sorted(
            p.name for p in self.pacote.iterdir()
            if p.is_file() and p.name != "dataset-metadata.json")
        self.assertEqual(sorted(caminhos), no_pacote)
        for recurso in meta["resources"]:
            self.assertTrue(recurso["description"].strip(),
                            recurso["path"])

    def test_descritores_de_colunas_conferem_com_os_arquivos(self):
        # Os nomes de coluna do metadata precisam ser os cabeçalhos
        # reais dos arquivos, na mesma ordem: descritor errado é pior
        # que descritor nenhum, porque a página mostraria a coluna
        # trocada.
        meta = self._metadata()
        por_caminho = {r["path"]: r for r in meta["resources"]}

        def campos(caminho):
            return [f["name"]
                    for f in por_caminho[caminho]["schema"]["fields"]]

        for nome in ("taxas-juros.csv", "combustiveis.csv"):
            with open(self.pacote / nome, encoding="utf-8-sig") as f:
                cabecalho = f.readline().strip().split(";")
            self.assertEqual(campos(nome), cabecalho, nome)

        codigo = self.catalogo[0]["codigo"]
        for sufixo in ("_history.json", "_history.csv"):
            self.assertEqual(
                campos(f"historicos-{codigo}{sufixo}"), ["data", "valor"],
                sufixo)
        campos_historico = {
            f["name"]: f for f in
            por_caminho[f"historicos-{codigo}_history.csv"]
            ["schema"]["fields"]}
        self.assertEqual(campos_historico["data"]["type"], "string")
        self.assertEqual(campos_historico["valor"]["type"], "numeric")

        chaves = list(json.loads(
            (self.pacote / "series.json").read_text(
                encoding="utf-8"))[0].keys())
        self.assertEqual(campos("series.json"), chaves)

        # Os JSON de estrutura aninhada entram só com a descrição,
        # sem esquema de colunas inventado.
        for nome in ("taxas-juros.json", "combustiveis.json",
                     "LICENSE-DADOS.md", "README.md"):
            self.assertNotIn("schema", por_caminho[nome], nome)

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

    def test_regrava_a_proveniencia_das_fontes(self):
        # A atualização de metadados da CLI relê as configurações do
        # arquivo e manda "userSpecifiedSources" mesmo sem o campo
        # (como texto vazio): sem regravar a proveniência aqui, a
        # etapa apagaria o texto salvo no campo Sources da página.
        publicador = carregar_publicador()
        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp)
            (pacote / "dataset-metadata.json").write_text(
                json.dumps({"title": "Qualquer"}), encoding="utf-8")
            publicador.preparar_metadata_kaggle(pacote, "usuario-teste")
            meta = json.loads(
                (pacote / "dataset-metadata.json").read_text(
                    encoding="utf-8"))
        self.assertEqual(meta["userSpecifiedSources"],
                         publicador.FONTES_KAGGLE)
        self.assertIn("Banco Central do Brasil (Sistema Gerenciador "
                      "de Séries Temporais, SGS)",
                      meta["userSpecifiedSources"])
        self.assertIn("Agência Nacional do Petróleo (ANP)",
                      meta["userSpecifiedSources"])


class TestFiltrarPalavrasChaveParaAtualizacao(unittest.TestCase):
    """O filtro de palavras-chave do arquivo da atualização de
    metadados: o Kaggle rejeita nesse comando as palavras fora do
    catálogo de tags dele (rodada 52377907576, de 28/12/2026), então
    o arquivo que a atualização lê carrega só as aceitas, sem perder
    resources, schema nem proveniência."""

    PALAVRAS_DO_EXPORTADOR = [
        "economics", "brazil", "inflation", "interest rates",
        "open data", "banco central", "central bank", "fuel prices",
        "time series",
    ]

    def _pacote_com_metadata_completo(self, pacote):
        (pacote / "dataset-metadata.json").write_text(
            json.dumps({
                "title": "Qualquer",
                "id": "usuario-teste/observatorio-de-taxas",
                "isPrivate": False,
                "userSpecifiedSources": "fontes de teste",
                "keywords": list(self.PALAVRAS_DO_EXPORTADOR),
                "resources": [{
                    "path": "series.json",
                    "description": "Catálogo das séries",
                    "schema": {"fields": [
                        {"name": "codigo", "description": "Código",
                         "type": "integer"},
                    ]},
                }],
            }), encoding="utf-8")

    def test_so_as_aceitas_ficam_e_o_resto_se_mantem(self):
        publicador = carregar_publicador()
        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp)
            self._pacote_com_metadata_completo(pacote)
            publicador.filtrar_palavras_chave_para_atualizacao(pacote)
            meta = json.loads(
                (pacote / "dataset-metadata.json").read_text(
                    encoding="utf-8"))
        # Das nove atuais, o Kaggle só aceita estas duas na
        # atualização (as outras sete são as do erro da rodada).
        self.assertEqual(meta["keywords"], ["economics", "brazil"])
        self.assertEqual(
            sorted(publicador.PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO),
            sorted(set(self.PALAVRAS_DO_EXPORTADOR)
                   - {"economics", "brazil"}))
        # Nada além das palavras-chave muda.
        self.assertEqual(meta["id"],
                         "usuario-teste/observatorio-de-taxas")
        self.assertIs(meta["isPrivate"], False)
        self.assertEqual(meta["userSpecifiedSources"],
                         "fontes de teste")
        self.assertEqual(meta["resources"][0]["path"], "series.json")
        self.assertEqual(
            meta["resources"][0]["schema"]["fields"][0]["name"],
            "codigo")

    def test_sem_palavras_rejeitadas_nao_mexe_no_arquivo(self):
        publicador = carregar_publicador()
        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp)
            (pacote / "dataset-metadata.json").write_text(
                json.dumps({"title": "Qualquer",
                            "keywords": ["economics", "brazil"]}),
                encoding="utf-8")
            antes = (pacote / "dataset-metadata.json").read_bytes()
            publicador.filtrar_palavras_chave_para_atualizacao(pacote)
            depois = (pacote / "dataset-metadata.json").read_bytes()
        self.assertEqual(antes, depois)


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


class TestPublicarKaggleCredenciais(unittest.TestCase):
    """Os dois formatos de credencial do Kaggle, com a CLI mockada:
    nenhum subprocesso de verdade, nenhuma rede. O que se confere é o
    ambiente que cada chamada da CLI recebe."""

    def _publicar_com_env(self, env_vars):
        publicador = carregar_publicador()
        ambientes = []

        def falso_run(comando, **kwargs):
            ambientes.append(kwargs.get("env"))
            return mock.Mock(returncode=0, stdout="", stderr="")

        ambiente = {nome: valor for nome, valor in os.environ.items()
                    if nome not in ("KAGGLE_USERNAME", "KAGGLE_KEY",
                                    "KAGGLE_API_TOKEN")}
        ambiente.update(env_vars)
        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp)
            (pacote / "dataset-metadata.json").write_text(
                json.dumps({"title": "Qualquer"}), encoding="utf-8")
            with mock.patch.object(os, "environ", ambiente):
                with mock.patch.object(publicador.subprocess, "run",
                                       side_effect=falso_run):
                    self.assertTrue(publicador.publicar_kaggle(pacote))
        self.assertTrue(ambientes)
        return ambientes

    def test_token_kgat_vai_como_kaggle_api_token(self):
        # Como o workflow entrega depois da correção: o mesmo secret
        # (um token KGAT_) exposto nos dois nomes. No ambiente da CLI
        # só pode restar o KAGGLE_API_TOKEN; KAGGLE_KEY com KGAT_ é o
        # que dispara o erro da CLI 2.2.6.
        ambientes = self._publicar_com_env({
            "KAGGLE_USERNAME": "usuario-teste",
            "KAGGLE_KEY": "KGAT_token-de-teste",
            "KAGGLE_API_TOKEN": "KGAT_token-de-teste",
        })
        for env in ambientes:
            self.assertEqual(env["KAGGLE_API_TOKEN"],
                             "KGAT_token-de-teste")
            self.assertNotIn("KAGGLE_KEY", env)
            self.assertEqual(env["KAGGLE_USERNAME"], "usuario-teste")

    def test_so_kaggle_api_token_tambem_publica(self):
        ambientes = self._publicar_com_env({
            "KAGGLE_USERNAME": "usuario-teste",
            "KAGGLE_API_TOKEN": "KGAT_token-de-teste",
        })
        for env in ambientes:
            self.assertEqual(env["KAGGLE_API_TOKEN"],
                             "KGAT_token-de-teste")
            self.assertNotIn("KAGGLE_KEY", env)

    def test_chave_legada_vai_como_kaggle_key(self):
        ambientes = self._publicar_com_env({
            "KAGGLE_USERNAME": "usuario-teste",
            "KAGGLE_KEY": "chave-legada-de-teste",
        })
        for env in ambientes:
            self.assertEqual(env["KAGGLE_KEY"], "chave-legada-de-teste")
            self.assertNotIn("KAGGLE_API_TOKEN", env)


class TestPublicarKaggleMetadados(unittest.TestCase):
    """A etapa de atualização de metadados depois da subida, com a
    CLI mockada: a criação e a nova versão da CLI não aplicam a
    descrição dos arquivos nem os descritores de colunas do campo
    "resources", então a publicação precisa chamar o comando de
    metadados em seguida, com a mesma pasta e o mesmo ambiente. Uma
    falha nessa etapa derruba a publicação."""

    def _publicar(self, status_ok, metadados_ok=True):
        publicador = carregar_publicador()
        chamadas = []

        def falso_run(comando, **kwargs):
            chamadas.append((list(comando), kwargs.get("env")))
            if comando[1:3] == ["datasets", "status"]:
                return mock.Mock(returncode=0 if status_ok else 1,
                                 stdout="", stderr="")
            if comando[1:3] == ["datasets", "metadata"]:
                return mock.Mock(
                    returncode=0 if metadados_ok else 1,
                    stdout="", stderr="")
            return mock.Mock(returncode=0, stdout="", stderr="")

        ambiente = {nome: valor for nome, valor in os.environ.items()
                    if nome not in ("KAGGLE_USERNAME", "KAGGLE_KEY",
                                    "KAGGLE_API_TOKEN")}
        ambiente.update({
            "KAGGLE_USERNAME": "usuario-teste",
            "KAGGLE_API_TOKEN": "KGAT_token-de-teste",
        })
        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp)
            (pacote / "dataset-metadata.json").write_text(
                json.dumps({"title": "Qualquer"}), encoding="utf-8")
            with mock.patch.object(os, "environ", ambiente):
                with mock.patch.object(publicador.subprocess, "run",
                                       side_effect=falso_run):
                    ok = publicador.publicar_kaggle(pacote)
            return ok, chamadas, str(pacote)

    def _conferir_etapa_de_metadados(self, chamadas, pacote, subida):
        subcomandos = [comando[2] for comando, _ in chamadas]
        self.assertEqual(subcomandos, ["status", subida, "metadata"])
        comando_meta, env_meta = chamadas[-1]
        self.assertEqual(
            comando_meta,
            ["kaggle", "datasets", "metadata",
             "usuario-teste/observatorio-de-taxas",
             "-p", pacote, "--update"])
        self.assertEqual(env_meta["KAGGLE_API_TOKEN"],
                         "KGAT_token-de-teste")
        self.assertNotIn("KAGGLE_KEY", env_meta)
        self.assertEqual(env_meta["KAGGLE_USERNAME"], "usuario-teste")

    def test_metadados_depois_da_nova_versao(self):
        ok, chamadas, pacote = self._publicar(status_ok=True)
        self.assertTrue(ok)
        self._conferir_etapa_de_metadados(chamadas, pacote, "version")

    def test_metadados_depois_da_criacao(self):
        ok, chamadas, pacote = self._publicar(status_ok=False)
        self.assertTrue(ok)
        self._conferir_etapa_de_metadados(chamadas, pacote, "create")

    def test_falha_nos_metadados_falha_a_publicacao(self):
        ok, chamadas, _ = self._publicar(status_ok=True,
                                         metadados_ok=False)
        self.assertFalse(ok)
        self.assertEqual(chamadas[-1][0][2], "metadata")

    def test_atualizacao_le_arquivo_sem_palavras_rejeitadas(self):
        # A subida (aqui, nova versão) lê o metadata com a lista
        # completa de palavras-chave, porque ela só avisa sobre as
        # fora do catálogo; quem lê o arquivo depois do filtro é a
        # atualização de metadados, e ele precisa chegar nela só com
        # as aceitas e com os resources intactos (é deles que a
        # etapa vive). Foi a falta desse filtro que derrubou a
        # rodada 52377907576.
        publicador = carregar_publicador()
        palavras_completas = [
            "economics", "brazil", "inflation", "interest rates",
            "open data", "banco central", "central bank",
            "fuel prices", "time series",
        ]
        lidos = {}

        with tempfile.TemporaryDirectory() as tmp:
            pacote = Path(tmp)
            meta_path = pacote / "dataset-metadata.json"
            meta_path.write_text(
                json.dumps({
                    "title": "Qualquer",
                    "keywords": list(palavras_completas),
                    "resources": [{"path": "series.json",
                                   "description": "Catálogo"}],
                }), encoding="utf-8")

            def falso_run(comando, **kwargs):
                sub = comando[2]
                if sub in ("version", "create", "metadata"):
                    lidos[sub] = json.loads(
                        meta_path.read_text(encoding="utf-8"))
                if comando[1:3] == ["datasets", "status"]:
                    return mock.Mock(returncode=0, stdout="",
                                     stderr="")
                return mock.Mock(returncode=0, stdout="", stderr="")

            ambiente = {nome: valor
                        for nome, valor in os.environ.items()
                        if nome not in ("KAGGLE_USERNAME", "KAGGLE_KEY",
                                        "KAGGLE_API_TOKEN")}
            ambiente.update({
                "KAGGLE_USERNAME": "usuario-teste",
                "KAGGLE_API_TOKEN": "KGAT_token-de-teste",
            })
            with mock.patch.object(os, "environ", ambiente):
                with mock.patch.object(publicador.subprocess, "run",
                                       side_effect=falso_run):
                    self.assertTrue(publicador.publicar_kaggle(pacote))

        self.assertEqual(lidos["version"]["keywords"],
                         palavras_completas)
        self.assertEqual(lidos["metadata"]["keywords"],
                         ["economics", "brazil"])
        self.assertEqual(lidos["metadata"]["resources"],
                         [{"path": "series.json",
                           "description": "Catálogo"}])
        self.assertEqual(lidos["metadata"]["userSpecifiedSources"],
                         publicador.FONTES_KAGGLE)


if __name__ == "__main__":
    unittest.main()
