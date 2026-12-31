"""Site gerado no deploy (scripts/build_site.py) e regras do repositório.

O repositório guarda a fonte; docs/ é a pasta de build, fora do Git.

    python -m unittest tests.test_build_site -v
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_site as bs  # noqa: E402

DOCS = ROOT / "docs"
WORKFLOWS = ROOT / ".github" / "workflows"


def workflow(nome: str) -> dict:
    return yaml.safe_load((WORKFLOWS / f"{nome}.yml").read_text(encoding="utf-8"))


class Repositorio(unittest.TestCase):

    def test_docs_nao_e_versionado(self):
        r = subprocess.run(["git", "ls-files", "--", "docs"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("fora de um clone Git")
        self.assertEqual(r.stdout, "")
        self.assertIn("/docs/", (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())

    def test_fonte_nao_traz_o_que_o_build_escreve(self):
        for gerado in ("data", "sitemap.xml", "feed.xml", "ads.txt", "og-image.png", "en", "reajuste"):
            self.assertFalse((bs.FONTE / gerado).exists(), gerado)

    def test_toda_a_fonte_chega_ao_site(self):
        faltam = [p.relative_to(bs.FONTE).as_posix() for p in bs.FONTE.rglob("*")
                  if p.is_file() and not (DOCS / p.relative_to(bs.FONTE)).is_file()]
        self.assertEqual(faltam, [])

    def test_nenhum_passo_escreve_por_cima_de_asset_da_fonte(self):
        # HTML da fonte recebe menu, rodapé e hashes; o resto é cópia exata.
        mudou = [p.relative_to(bs.FONTE).as_posix() for p in bs.FONTE.rglob("*")
                 if p.is_file() and p.suffix != ".html"
                 and p.read_bytes() != (DOCS / p.relative_to(bs.FONTE)).read_bytes()]
        self.assertEqual(mudou, [])

    def test_dados_publicados_sao_os_de_data(self):
        for padrao in bs.ESPELHADOS:
            for arq in bs.DADOS.glob(padrao):
                if arq.name != "mudancas.json":     # o build pode preencher o commit na cópia
                    self.assertEqual(arq.read_bytes(), (DOCS / "data" / arq.name).read_bytes(), arq.name)
        for interno in ("sitemap_lastmod.json", "calendario_fontes.json", "backlinks-conhecidos.json"):
            self.assertFalse((DOCS / "data" / interno).exists(), interno)


class Build(unittest.TestCase):

    def test_site_gerado_esta_completo(self):
        self.assertEqual(bs.problemas(DOCS), [])

    def test_site_incompleto_e_recusado(self):
        with tempfile.TemporaryDirectory() as t:
            erros = bs.problemas(Path(t))
        self.assertIn("falta index.html", erros)
        self.assertTrue(any("páginas" in e for e in erros))

    def test_restaura_devolve_data_ao_que_era(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(bs, "DADOS", Path(t)):
            (Path(t) / "a.json").write_text("1")
            (Path(t) / "b.json").write_text("2")
            antes = bs.estado_dos_dados()
            (Path(t) / "a.json").write_text("mudou")
            (Path(t) / "b.json").unlink()
            (Path(t) / "novo.json").write_text("3")
            bs.restaura(antes)
            self.assertEqual({p.name: p.read_text() for p in Path(t).iterdir()}, {"a.json": "1", "b.json": "2"})

    def test_docs_versionado_ou_clone_raso_param_antes_de_apagar(self):
        for respostas in ({"ls-files": "docs/index.html", "rev-parse": "false"},
                          {"ls-files": "", "rev-parse": "true"}):
            with self.subTest(respostas), mock.patch.object(bs, "git", lambda *a: respostas[a[0]]), \
                    mock.patch.object(bs, "prepara") as prepara:
                with self.assertRaises(SystemExit):
                    bs.main([])
                prepara.assert_not_called()

    def test_todo_passo_existe(self):
        for passo in (*bs.VERSAO, bs.REGISTRO, *bs.PASSOS):
            self.assertTrue((ROOT / "scripts" / passo.split()[0]).is_file(), passo)

    def test_registro_de_divulgacao_so_no_monitor_e_antes_das_paginas(self):
        def rodados(*argv):
            passos = []
            falso = mock.Mock(side_effect=lambda cmd, **k: passos.append(" ".join([Path(cmd[1]).name, *cmd[2:]]))
                              or mock.Mock(returncode=0))
            with mock.patch.object(bs, "confere_ambiente"), mock.patch.object(bs, "prepara"), \
                    mock.patch.object(bs, "problemas", return_value=[]), \
                    mock.patch.object(bs.subprocess, "run", falso), mock.patch("builtins.print"):
                self.assertEqual(bs.main(list(argv)), 0)
            return passos
        self.assertNotIn(bs.REGISTRO, rodados())
        monitor = rodados("--gravar-estado")
        self.assertLess(monitor.index("versao_dados.py"), monitor.index(bs.REGISTRO))
        self.assertLess(monitor.index(bs.REGISTRO), monitor.index("build_indicadores.py"))


class Workflows(unittest.TestCase):

    def test_robos_commitam_so_a_fonte(self):
        for arq in WORKFLOWS.glob("*.yml"):
            for linha in re.findall(r"^\s*(?:\[.*\] && )?git add (.+)$", arq.read_text(encoding="utf-8"), re.M):
                self.assertNotIn("docs", linha, arq.name)

    def test_deploy_escuta_todo_workflow_que_commita_na_main(self):
        # `on` vira True no YAML 1.1.
        escuta = set(workflow("deploy")[True]["workflow_run"]["workflows"])
        commitam = {yaml.safe_load(a.read_text(encoding="utf-8"))["name"] for a in WORKFLOWS.glob("*.yml")
                    if re.search(r"git add (?:-- )?data/", a.read_text(encoding="utf-8"))}
        self.assertEqual(escuta, commitam)
        self.assertEqual(workflow("indexnow")[True]["workflow_run"]["workflows"], ["deploy"])

    def test_quem_gera_o_site_baixa_o_historico_completo(self):
        for arq in WORKFLOWS.glob("*.yml"):
            for nome, job in yaml.safe_load(arq.read_text(encoding="utf-8"))["jobs"].items():
                passos = job["steps"]
                if any("build_site.py" in str(p.get("run", "")) for p in passos):
                    checkout = next(p for p in passos if "actions/checkout@" in p.get("uses", ""))
                    self.assertEqual(checkout["with"].get("fetch-depth"), 0, f"{arq.name}: {nome}")

    def test_deploy_leva_arquivos_ocultos_e_so_publica_com_permissao_propria(self):
        d = workflow("deploy")
        pacote = next(p for p in d["jobs"]["gerar"]["steps"] if "upload-pages-artifact@" in p.get("uses", ""))
        self.assertEqual(pacote["with"], {"path": "docs", "include-hidden-files": True})
        self.assertEqual(d["permissions"], {"contents": "read"})
        self.assertEqual(d["jobs"]["publicar"]["permissions"], {"pages": "write", "id-token": "write"})
        for job in d["jobs"].values():
            for p in job["steps"]:
                if "uses" in p:
                    self.assertRegex(p["uses"], r"@[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
