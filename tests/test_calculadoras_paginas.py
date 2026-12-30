"""Páginas /calculadoras/, /comparador-renda-fixa/, /darf-em-atraso/,
/emprestimos-e-financiamentos/ e /preco-medio/
(scripts/build_calculadoras.py).

Confere os exemplos assados contra os espelhos em Decimal do gerador, o
regras.json servido contra a fonte em regras/, e o registro da família no
sitemap, no llms.txt e no rodapé.

    python -m unittest tests.test_calculadoras_paginas -v
"""

from __future__ import annotations

import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_calculadoras as bc  # noqa: E402


def ler(rel: str) -> str:
    return (DOCS / rel).read_text(encoding="utf-8")


class TestComparadorRendaFixa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("comparador-renda-fixa/index.html")
        cls.regras = bc.carregar_regras()
        cls.pad = bc.padrao(cls.regras)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>Comparador de renda fixa: CDB, Tesouro, LCI e LCA líquidos de IR", self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-renda-fixa.js", "comparador-renda-fixa.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_confere_com_o_espelho(self):
        rf = self.regras["familias"]["renda-fixa"]
        for produto in ("cdb", "tesouro", "lci", "lca"):
            r = bc.comparar_espelho(rf, produto, self.pad["valor_cent"], self.pad["dias"],
                                    self.pad["taxa"], self.pad["data"], self.pad["data"])
            self.assertIn(bc.reais(r["liquido"]), self.html, produto)
            self.assertIn(bc.reais(r["bruto"]), self.html, produto)

    def test_aviso_de_simulacao_e_regime_2027(self):
        self.assertIn("Não é consultoria fiscal", self.html)
        self.assertIn("Lei 15.588/2026", self.html)
        self.assertIn("31/12/2026", self.html)
        self.assertIn("memória de cálculo", self.html.lower())

    def test_formulario_na_regua_das_calculadoras(self):
        # A mesma régua do redesenho de 30/12/2026: classe .fcalc, o
        # "(R$)" fora do rótulo e o R$ como prefixo dentro do campo,
        # um primário só e o copiar secundário ao lado dele, no rodapé
        # do próprio formulário.
        form = self.html.split('<form id="form-rf"', 1)[1].split("</form>", 1)[0]
        self.assertIn('class="ctrl fcalc"', self.html)
        self.assertIn('<label for="valor">Valor inicial</label>', form)
        self.assertIn('class="prefixo" aria-hidden="true">R$</span><input id="valor"', form)
        self.assertEqual(form.count('type="submit"'), 1)
        self.assertIn('id="copiar-rf" class="copiar"', form)
        self.assertIn('inputmode="numeric"', form)

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("LCI e LCA vão ser tributadas a partir de 2027?", self.html)


class TestDarfEmAtraso(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("darf-em-atraso/index.html")
        cls.regras = bc.carregar_regras()
        cls.selic = bc.serie_selic_mensal()
        cls.pad = bc.padrao_darf(cls.selic)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>DARF em atraso: multa e juros pela Selic (Lei 9.430/1996)", self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-darf.js", "darf-em-atraso.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_confere_com_o_espelho(self):
        r = bc.calcular_darf_espelho(self.regras["familias"]["darf-atraso"],
                                     self.pad["valor_cent"], self.pad["vencimento"],
                                     self.pad["pagamento"], self.selic)
        for chave in ("valor", "multa", "juros", "total"):
            self.assertIn(bc.reais(r[chave]), self.html, chave)
        self.assertIn(f"{r['dias']} dias de atraso", self.html)

    def test_aviso_de_simulacao_e_caminho_oficial(self):
        self.assertIn("Não é consultoria", self.html)
        self.assertIn("Sicalc", self.html)
        self.assertIn("Lei 9.430/1996, art. 61", self.html)
        self.assertIn("série 4390", self.html)

    def test_formulario_na_regua_das_calculadoras(self):
        form = self.html.split('<form id="form-darf"', 1)[1].split("</form>", 1)[0]
        self.assertIn('class="ctrl fcalc"', self.html)
        self.assertIn('<label for="valor">Valor do tributo</label>', form)
        self.assertIn('class="prefixo" aria-hidden="true">R$</span><input id="valor"', form)
        self.assertEqual(form.count('type="submit"'), 1)
        self.assertIn('id="copiar-darf" class="copiar"', form)

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("Esta calculadora substitui o Sicalc?", self.html)


class TestEmprestimosEFinanciamentos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("emprestimos-e-financiamentos/index.html")
        cls.regras = bc.carregar_regras()
        cls.modalidades, cls.coletado_em = bc.medianas_modalidades()
        cls.pad = bc.padrao_credito()
        cls.espelho = bc.simular_credito_espelho(
            cls.regras["familias"]["credito"], cls.pad)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>Simulador de empréstimos e financiamentos: Price, SAC, IOF e CET",
                      self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-credito.js", "emprestimos-e-financiamentos.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_e_o_t13_do_plano(self):
        r = self.espelho
        self.assertEqual(r["iof"]["total"], 20_537)
        self.assertEqual(r["parcela_price"], 96_502)
        self.assertEqual(r["ultima"], 96_496)
        self.assertEqual(r["total_pago"], 1_158_018)
        self.assertEqual(r["total_juros"], 137_481)
        for chave in ("parcela_price", "ultima", "total_pago", "total_juros"):
            self.assertIn(bc.reais(r[chave]), self.html, chave)
        self.assertIn(bc.reais(r["iof"]["diario"]), self.html)
        self.assertIn(bc.reais(r["iof"]["adicional"]), self.html)
        self.assertIn("32,03%", self.html)  # CET do T15
        # As 12 linhas do cronograma assado.
        self.assertEqual(self.html.count("04/01/2028"), 1)
        self.assertIn("R$ 0,00", self.html)  # saldo final zerado

    def test_medianas_assadas_conferem_com_o_retrato(self):
        self.assertGreaterEqual(len(self.modalidades), 5)
        for m in self.modalidades:
            self.assertIn(m["slug"], self.html)
            self.assertIn(bc.pct_br(m["mediana"]), self.html, m["slug"])
        pessoal = next(m for m in self.modalidades
                       if m["slug"] == "credito-pessoal-nao-consignado")
        self.assertGreater(pessoal["mediana"], 0)

    def test_formularios_na_regua_das_calculadoras(self):
        # Os três formulários da página (simulação, antecipação e
        # comparação) seguem a mesma régua: classe .fcalc, prefixo R$
        # nos campos de dinheiro e inputmode numérico nos de número.
        self.assertEqual(self.html.count('class="ctrl fcalc"'), 3)
        self.assertEqual(self.html.count('class="prefixo"'), 5)
        for rotulo in ("Valor do empréstimo", "Tarifa inicial (opcional)",
                       "Seguro mensal (opcional)", "Valor do aporte", "Valor da oferta B"):
            self.assertIn(f">{rotulo}</label>", self.html)
        self.assertNotIn("(R$)</label>", self.html)
        form = self.html.split('<form id="form-credito"', 1)[1].split("</form>", 1)[0]
        self.assertEqual(form.count('type="submit"'), 1)
        self.assertIn('id="copiar-credito" class="copiar"', form)
        self.assertIn('id="parcelas" name="parcelas" type="number" inputmode="numeric"', form)

    def test_apresentacao_sem_cara_de_oferta(self):
        self.assertIn("Não é oferta", self.html)
        self.assertIn("não recomenda instituição", self.html)
        self.assertIn("piso do CET", self.html)
        self.assertIn("Cheque especial e cartão rotativo ficam fora", self.html)
        self.assertIn("Resolução CMN 4.881/2020", self.html)
        self.assertIn("Decreto 6.306/2007", self.html)
        self.assertIn("R$ 338,70", self.html)  # âncora oficial do T11

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("Esta página é uma oferta de crédito?", self.html)

    def test_registro_no_hub_sitemap_llms_e_rodape(self):
        hub = ler("calculadoras/index.html")
        self.assertIn('href="/emprestimos-e-financiamentos/"', hub)
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/emprestimos-e-financiamentos/", sitemap)
        self.assertIn("emprestimos-e-financiamentos", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("emprestimos-e-financiamentos/", rodape)


class TestPrecoMedio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("preco-medio/index.html")
        cls.regras = bc.carregar_regras()
        cls.ex = bc.exemplo_bolsa()
        cls.r = bc.apuracao_bolsa_espelho(cls.regras["familias"]["bolsa"], cls.ex)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>Preço médio e apuração de ações: DARF 6015 estimado", self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-bolsa.js", "preco-medio.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_confere_com_o_espelho(self):
        # O caso de ouro da Receita: venda de R$ 60.000,00, ganho de
        # R$ 9.967,00, imposto de R$ 1.495,05 e DARF de R$ 1.492,05.
        self.assertEqual(self.r["darf"]["valor"], 149_205)
        for chave in ("total_vendas",):
            self.assertIn(bc.reais(self.r[chave]), self.html, chave)
        self.assertIn(bc.reais(self.r["resultado"]["comum"]), self.html)
        self.assertIn(bc.reais(self.r["apuracao"]["comum"]["imposto"]), self.html)
        self.assertIn(bc.reais(self.r["darf"]["valor"]), self.html)
        self.assertIn("31 de dezembro de 2026", self.html)

    def test_preco_medio_do_metodo_confere(self):
        t6 = bc.apuracao_bolsa_espelho(self.regras["familias"]["bolsa"],
                                       bc.exemplo_preco_medio())
        self.assertEqual(t6["resultado"]["comum"], 88_000)
        self.assertIn(bc.reais(t6["resultado"]["comum"]), self.html)
        self.assertIn(bc.reais(2510), self.html)  # preço médio de R$ 25,10

    def test_tabela_de_operacoes_ocupa_a_largura_do_cartao(self):
        # A tabela de operações é a .rolagem filha direta do form.ctrl: a
        # regra que a faz ocupar a linha inteira da grade (a mesma do
        # .enviar) tem de estar no estilo embutido da página, senão ela
        # cai numa coluna estreita da grade e as colunas somem da vista.
        self.assertIn(".ctrl>.rolagem{grid-column:1/-1;min-width:0}", self.html)
        # E o seletor de tipo tem largura mínima para o rótulo ("Compra")
        # não ficar cortado pela seta dentro da própria coluna: 8.5rem
        # cabem o texto (53px), o padding (32px) e a faixa da seta
        # nativa com folga; com 6.5rem a seta do macOS comia o fim do
        # rótulo em produção.
        self.assertIn("#form-bolsa .op-tipo{min-width:8.5rem}", self.html)

    def formulario(self) -> str:
        return self.html.split('<form id="form-bolsa"', 1)[1].split("</form>", 1)[0]

    def test_formulario_no_redesenho_refy_v2(self):
        # Redesenho aprovado em 30/12/2026 (protótipo v2, régua do Refy):
        # competência como campo no topo, operações como editor de
        # linhas, bloco de prejuízos e IRRF com ajuda por campo e um
        # único botão primário.
        form = self.formulario()
        self.assertIn('class="ctrl fcalc"', self.html)
        self.assertIn('<label for="competencia">Competência</label>', form)
        self.assertNotIn("Competência (mês da apuração)", form)
        self.assertIn('>Operações do mês</h3>', form)
        self.assertIn('class="form-desc">Uma linha por operação, na ordem em que aconteceram.', form)
        self.assertIn('>Prejuízos acumulados e IRRF</h3>', form)
        # A estimativa é a ação leve do cabeçalho do bloco, antes dos
        # campos, e não um botão solto no meio do formulário.
        self.assertLess(form.index('id="estimar-irrf"'), form.index('id="prejuizo-comum"'))
        self.assertIn('id="estimar-irrf" class="btn-leve"', form)
        # Colar a lista é ação do editor: o botão leve abre a caixa
        # dentro do editor, com o Importar secundário.
        self.assertIn('id="colar-toggle" class="btn-leve"', form)
        self.assertIn('id="colar-box" hidden', form)
        self.assertIn('id="importar-lista">Importar</button>', form)
        # Um único primário no formulário, com o copiar ao lado.
        self.assertEqual(form.count('type="submit"'), 1)
        self.assertIn('<button type="submit">Apurar o mês</button>', form)
        self.assertIn('id="copiar-bolsa" class="copiar"', form)

    def test_campos_com_prefixo_e_ajuda_do_irrf(self):
        form = self.formulario()
        # O "(R$)" saiu dos rótulos e o R$ virou prefixo dentro do
        # campo: 2 por linha assada (preço e custos) + 4 do bloco.
        self.assertNotIn("(R$)</label>", form)
        self.assertEqual(form.count('class="prefixo"'), 8)
        for rotulo in ("Prejuízo comum", "Prejuízo day trade"):
            self.assertIn(f">{rotulo}</label>", form)
        self.assertEqual(form.count("Saldo acumulado de meses anteriores."), 2)
        # HelpField: marcador no rótulo e a explicação do dedo-duro
        # como ajuda do próprio campo, uma frase por caixa.
        self.assertIn('IRRF comum <span class="ajuda"', form)
        self.assertIn('IRRF day trade <span class="ajuda"', form)
        self.assertIn("dedo-duro de 0,005%", form)
        self.assertIn("dedo-duro de 1%", form)
        self.assertIn('aria-describedby="ajuda-irrf-comum"', form)
        self.assertIn('aria-describedby="ajuda-irrf-dt"', form)

    def test_editor_empilhado_e_remover_discreto(self):
        form = self.formulario()
        # Cada célula assada carrega o rótulo do layout empilhado e o
        # remover é o × discreto com nome acessível.
        for rotulo in ("Tipo", "Ativo", "Quantidade", "Preço", "Custos", "Day trade"):
            self.assertEqual(form.count(f'data-rotulo="{rotulo}"'), 2, rotulo)
        self.assertEqual(form.count('aria-label="Remover operação">×</button>'), 2)
        # Abaixo de 860px o editor empilha (nada de grade espremida) e
        # os rótulos aparecem de data-rotulo.
        self.assertIn("@media(max-width:860px)", self.html)
        self.assertIn("content:attr(data-rotulo)", self.html)
        # O JS cria as linhas novas com a mesma estrutura e cuida do
        # foco ao remover e ao abrir a caixa de colagem.
        script = ler("preco-medio.js")
        self.assertIn('setAttribute("data-rotulo"', script)
        self.assertIn('rem.textContent = "×"', script)
        self.assertIn('rem.setAttribute("aria-label", "Remover operação")', script)
        self.assertIn('(botao || campo("add-op")).focus()', script)
        self.assertIn('campo("colar-toggle")', script)
        self.assertIn('colarBox.hidden = !abrir', script)

    def test_posicao_usa_o_formatador_do_preco_medio(self):
        # A coluna "Preço médio" da posição usa o formatador de preço
        # unitário do núcleo (duas a quatro casas), não o valor em
        # centavos inteiros: R$ 50,033, e não R$ 50,03.
        script = ler("preco-medio.js")
        self.assertIn("B.precoMedioTxt(pos.custoCentavos, pos.quantidade)", script)
        self.assertNotIn("N.moeda(pos.precoMedioCentavos)", script)

    def test_aviso_de_simulacao_e_caminho_oficial(self):
        self.assertIn("Não é consultoria", self.html)
        self.assertIn("ReVar", self.html)
        self.assertIn("Lei 11.033/2004", self.html)
        self.assertIn("6015", self.html)

    def test_fora_de_escopo_dito_na_pagina(self):
        for termo in ("FII", "Fiagro", "ETF", "BDR", "Eventos corporativos"):
            self.assertIn(termo, self.html)

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("Esta calculadora substitui o ReVar?", self.html)


class TestHubERegistro(unittest.TestCase):
    def test_hub_lista_o_comparador_e_as_demais(self):
        hub = ler("calculadoras/index.html")
        for url in ("/comparador-renda-fixa/", "/correcao/", "/reajuste/", "/simulador-cdi/", "/comparador/"):
            self.assertIn(f'href="{url}"', hub)

    def test_darf_registrado(self):
        hub = ler("calculadoras/index.html")
        self.assertIn('href="/darf-em-atraso/"', hub)
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/darf-em-atraso/", sitemap)
        self.assertIn("darf-em-atraso", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("darf-em-atraso/", rodape)

    def test_sitemap_llms_e_rodape(self):
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/calculadoras/", sitemap)
        self.assertIn("https://observatoriodetaxas.tec.br/comparador-renda-fixa/", sitemap)
        self.assertIn("comparador-renda-fixa", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("comparador-renda-fixa/", rodape)
        self.assertIn("calculadoras/", rodape)

    def test_regras_servidas_iguais_a_fonte(self):
        servido = json.loads(ler("data/regras.json"))
        self.assertEqual(servido, bc.carregar_regras())
        for familia, dados in servido["familias"].items():
            for v in dados["versoes"]:
                self.assertTrue(v["fonte"]["url"].startswith("http"), familia)
    def test_preco_medio_registrado(self):
        hub = ler("calculadoras/index.html")
        self.assertIn('href="/preco-medio/"', hub)
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/preco-medio/", sitemap)
        self.assertIn("preco-medio", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("preco-medio/", rodape)

    def test_sitemap_llms_e_rodape(self):
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/calculadoras/", sitemap)
        self.assertIn("https://observatoriodetaxas.tec.br/comparador-renda-fixa/", sitemap)
        self.assertIn("comparador-renda-fixa", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("comparador-renda-fixa/", rodape)
        self.assertIn("calculadoras/", rodape)

    def test_regras_servidas_iguais_a_fonte(self):
        servido = json.loads(ler("data/regras.json"))
        self.assertEqual(servido, bc.carregar_regras())
        for familia, dados in servido["familias"].items():
            for v in dados["versoes"]:
                self.assertTrue(v["fonte"]["url"].startswith("http"), familia)


if __name__ == "__main__":
    unittest.main()
