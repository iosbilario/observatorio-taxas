#!/usr/bin/env python3
"""
build_noticias.py — Notícias explicadas em /noticias/.

Cada texto responde o que mudou, desde quando vale, quem é afetado e qual
conta muda, com fontes abertas e links para indicadores, calculadoras e
guias do próprio site. O texto editorial fica neste script, com data de
publicação e de revisão explícitas, para a regeneração ser determinística e
não fingir atualização quando só a coleta de dados rodou.

O feed da seção é /noticias/feed.xml, separado do /feed.xml das
divulgações, que continua sendo só o arquivo de competências divulgadas.
O sitemap de notícias é /sitemap-noticias.xml, no formato do Google
News (namespace news, nome e idioma da publicação e só matérias das
últimas 48 horas), gerado aqui junto com as páginas e o feed.
O sitemap é escrito por render_index.py, que roda depois deste script; o
menu e o rodapé entram por sync_nav.py.

    python scripts/build_noticias.py
"""

from __future__ import annotations

import re
import sys
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_ferramentas import e, head, marca_citacao  # noqa: E402
from build_pages import jsonld_script, migalhas  # noqa: E402

DOCS = ROOT / "docs"
BASE_URL = "https://observatoriodetaxas.tec.br"
URL_HUB = f"{BASE_URL}/noticias/"
URL_FEED = f"{URL_HUB}feed.xml"

NOTICIA_CSS = """
.noticia p{color:var(--papel-70);line-height:1.65;margin:0 0 .9rem}
.noticia p strong,.noticia li strong{color:var(--papel)}
.noticia h2{margin-top:1.6rem}
.noticia ol,.noticia ul{color:var(--papel-70);line-height:1.6;padding-left:1.3rem;margin:0 0 1rem}
.noticia li{margin:.3rem 0}
.noticia .situacao{border:1px solid var(--linha);border-radius:10px;padding:.9rem 1rem;margin:1rem 0}
.noticia .situacao p{margin:0}
.noticia .fontes li{overflow-wrap:anywhere}
.noticia .continuar-lista{display:flex;flex-wrap:wrap;gap:.35rem;list-style:none;padding:0;margin:0 0 1rem}
.noticia .continuar-lista li{margin:0}
.noticia .continuar-lista .pill{margin:0}
.noticia figure.embed{margin:1rem 0}
.noticia figure.embed iframe{display:block;width:100%;max-width:100%;height:400px;border:1px solid var(--linha);border-radius:10px;background:#fff}
.noticia figure.embed figcaption{color:var(--papel-45);font-size:.85rem;line-height:1.5;margin-top:.45rem}
.noticia figure.foto{margin:1rem 0}
.noticia figure.foto img{display:block;width:100%;max-width:100%;height:auto;border:1px solid var(--linha);border-radius:10px}
.noticia figure.foto figcaption{color:var(--papel-45);font-size:.85rem;line-height:1.5;margin-top:.45rem}

.noticia .compartilhar{display:flex;flex-wrap:wrap;align-items:center;gap:.25rem;margin:.75rem 0}
.noticia .compartilhar a,.noticia .compartilhar button{display:inline-flex;flex:0 0 auto;align-items:center;justify-content:center;gap:.3rem;width:auto;min-width:44px;min-height:44px;margin:0;padding:.35rem .55rem;border-radius:9999px;border:1px solid var(--linha);background:linear-gradient(180deg,color-mix(in srgb,var(--surface,#fff) 82%,transparent),color-mix(in srgb,var(--surface-2,#f4f4f4) 88%,transparent));color:var(--papel-70);font:inherit;font-size:.78rem;line-height:1;white-space:nowrap;text-decoration:none;cursor:pointer;box-shadow:inset 0 1px 0 color-mix(in srgb,#ffffff 45%,transparent)}
.noticia .compartilhar svg{width:14px;height:14px;flex:0 0 auto}
.noticia .compartilhar a:hover,.noticia .compartilhar button:hover{border-color:color-mix(in srgb,var(--carimbo) 55%,var(--linha));color:var(--papel)}
.noticia .compartilhar a:focus-visible,.noticia .compartilhar button:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.noticia .compartilhar .confirmacao{flex:1 0 100%;color:var(--papel-70);font-size:.82rem}
.noticia .compartilhar .confirmacao:empty{display:none}
@media (max-width:420px){.noticia .compartilhar{gap:.2rem}.noticia .compartilhar a,.noticia .compartilhar button{gap:.22rem;padding:.35rem .45rem;font-size:.72rem}.noticia .compartilhar svg{width:12px;height:12px}}
@media (prefers-reduced-transparency:reduce){.noticia .compartilhar a,.noticia .compartilhar button{background:var(--surface,#fff);box-shadow:none}}
.noticia .ouvir{position:relative;border:1px solid var(--linha);border-radius:10px;padding:.7rem .9rem;margin:.9rem 0;background:linear-gradient(180deg,color-mix(in srgb,var(--surface,#fff) 82%,transparent),color-mix(in srgb,var(--surface-2,#f4f4f4) 88%,transparent));box-shadow:inset 0 1px 0 color-mix(in srgb,#ffffff 45%,transparent)}
.noticia .ouvir .ouvir-topo{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .8rem}
.noticia .ouvir .ouvir-capa{width:56px;height:56px;max-height:56px;flex:0 0 auto;border-radius:10px;object-fit:cover;border:1px solid var(--linha)}
.noticia .ouvir .ouvir-textos{display:flex;flex-direction:column;gap:.08rem;min-width:0}
.noticia .ouvir .ouvir-rotulo{color:var(--papel);font-weight:600;font-size:.95rem}
.noticia .ouvir .ouvir-descricao{color:var(--papel-70);font-size:.85rem}
.noticia .ouvir audio{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%);border:0}
.noticia .ouvir .ouvir-controles{display:flex;align-items:center;gap:.5rem;margin-top:.6rem}
.noticia .ouvir .ouvir-botao{width:40px;height:40px;max-width:40px;flex:0 0 auto;margin:0;padding:0;display:inline-flex;align-items:center;justify-content:center;border-radius:50%;border:1px solid var(--linha);background:linear-gradient(180deg,color-mix(in srgb,var(--surface,#fff) 82%,transparent),color-mix(in srgb,var(--surface-2,#f4f4f4) 88%,transparent));box-shadow:inset 0 1px 0 color-mix(in srgb,#ffffff 45%,transparent);color:var(--papel);cursor:pointer}
.noticia .ouvir .ouvir-botao svg{width:20px;height:20px;flex:0 0 auto;fill:currentColor}
.noticia .ouvir .ouvir-botao svg[hidden]{display:none}
.noticia .ouvir .ouvir-botao:hover{border-color:color-mix(in srgb,var(--ouvir-ouro) 55%,var(--linha))}
.noticia .ouvir .ouvir-botao:focus-visible{outline:2px solid var(--ouvir-ouro);outline-offset:2px}
.noticia .ouvir .ouvir-play{width:44px;height:44px;max-width:44px}
.noticia .ouvir .ouvir-play svg{width:22px;height:22px}
.noticia .ouvir .ouvir-tempo{color:var(--papel-70);font-size:.82rem;font-variant-numeric:tabular-nums;white-space:nowrap}
.noticia .ouvir .ouvir-linha{flex:1 1 auto;min-width:56px;width:auto;margin:0;padding:0;border:0;-webkit-appearance:none;appearance:none;height:6px;border-radius:9999px;background:linear-gradient(90deg,var(--ouvir-ouro) var(--progresso,0%),color-mix(in srgb,var(--papel) 18%,transparent) var(--progresso,0%));cursor:pointer}
.noticia .ouvir .ouvir-linha::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:16px;height:16px;border-radius:50%;background:var(--surface,#fff);border:2px solid var(--ouvir-ouro);box-shadow:0 1px 3px rgb(0 0 0/.3);cursor:pointer}
.noticia .ouvir .ouvir-linha::-moz-range-thumb{width:14px;height:14px;border-radius:50%;background:var(--surface,#fff);border:2px solid var(--ouvir-ouro);box-shadow:0 1px 3px rgb(0 0 0/.3);cursor:pointer}
.noticia .ouvir .ouvir-linha::-moz-range-track{height:6px;border-radius:9999px;background:color-mix(in srgb,var(--papel) 18%,transparent)}
.noticia .ouvir .ouvir-linha::-moz-range-progress{height:6px;border-radius:9999px;background:var(--ouvir-ouro)}
.noticia .ouvir .ouvir-linha:focus-visible{outline:2px solid var(--ouvir-ouro);outline-offset:4px}
.noticia .ouvir{--ouvir-ouro:#D9B54A;--ouvir-azul:#0058B8}
html[data-theme="light"] .noticia .ouvir{--ouvir-ouro:#8a5a00;--ouvir-azul:#0058B8}
html[data-theme="dark"] .noticia .ouvir{--ouvir-ouro:#e3c063;--ouvir-azul:#7db8ff}
.noticia .ouvir .ouvir-icone{width:19px;height:19px;flex:0 0 auto;fill:var(--ouvir-azul)}
.noticia .ouvir .ouvir-oculto{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%);border:0;white-space:nowrap}
.noticia .ouvir .ouvir-velocidade{position:relative;margin-left:auto}
.noticia .ouvir .velocidade-botao{width:auto;margin:0;font:inherit;font-size:.8rem;line-height:1;color:var(--papel-70);min-height:36px;padding:.42rem .65rem;border-radius:9999px;border:1px solid var(--linha);background:linear-gradient(180deg,color-mix(in srgb,var(--surface,#fff) 82%,transparent),color-mix(in srgb,var(--surface-2,#f4f4f4) 88%,transparent));box-shadow:inset 0 1px 0 color-mix(in srgb,#ffffff 45%,transparent);cursor:pointer;white-space:nowrap}
.noticia .ouvir .velocidade-botao::after{content:"▾";margin-left:.35rem;font-size:.62rem;color:var(--papel-45)}
.noticia .ouvir .velocidade-botao:hover{border-color:color-mix(in srgb,var(--ouvir-ouro) 55%,var(--linha));color:var(--papel)}
.noticia .ouvir .velocidade-botao.diferente{border-color:color-mix(in srgb,var(--ouvir-ouro) 60%,var(--linha));color:var(--papel);font-weight:600}
.noticia .ouvir .velocidade-botao:focus-visible{outline:2px solid var(--ouvir-ouro);outline-offset:2px}
.noticia .ouvir .velocidade-menu{position:absolute;right:0;top:calc(100% + 6px);z-index:40;min-width:8.25rem;padding:.3rem;border:1px solid var(--linha);border-radius:12px;background:linear-gradient(180deg,color-mix(in srgb,var(--surface,#fff) 96%,transparent),color-mix(in srgb,var(--surface-2,#f4f4f4) 97%,transparent));box-shadow:0 14px 34px -12px rgb(0 0 0/.38),inset 0 1px 0 color-mix(in srgb,#ffffff 45%,transparent)}
.noticia .ouvir .velocidade-menu[hidden]{display:none}
.noticia .ouvir .velocidade-menu button{display:flex;align-items:center;width:100%;margin:0;min-height:34px;padding:.38rem .55rem;border:0;border-radius:8px;background:transparent;color:var(--papel-70);font:inherit;font-size:.85rem;line-height:1.15;cursor:pointer;text-align:left}
.noticia .ouvir .velocidade-menu button:hover{background:color-mix(in srgb,var(--papel) 7%,transparent);color:var(--papel)}
.noticia .ouvir .velocidade-menu button[aria-selected="true"]{background:color-mix(in srgb,var(--ouvir-ouro) 22%,transparent);color:var(--papel);font-weight:600}
.noticia .ouvir .velocidade-menu button[aria-selected="true"]::after{content:"✓";margin-left:auto;padding-left:.6rem;color:var(--ouvir-ouro);font-weight:700}
.noticia .ouvir .velocidade-menu button:focus-visible{outline:2px solid var(--ouvir-ouro);outline-offset:-2px}
@media (prefers-reduced-transparency:reduce){.noticia .ouvir .velocidade-botao,.noticia .ouvir .velocidade-menu,.noticia .ouvir .ouvir-botao{background:var(--surface,#fff);box-shadow:none}}
@media (prefers-reduced-transparency:reduce){.noticia .ouvir{background:var(--surface,#fff);box-shadow:none}}
@media (max-width:420px){.noticia .ouvir .ouvir-capa{width:48px;height:48px;max-height:48px}.noticia .ouvir .ouvir-controles{gap:.35rem}.noticia .ouvir .ouvir-tempo{font-size:.76rem}}
@media (max-width:360px){.noticia .ouvir .ouvir-controles{gap:.25rem}.noticia .ouvir .ouvir-botao{width:36px;height:36px;max-width:36px}.noticia .ouvir .ouvir-play{width:40px;height:40px;max-width:40px}}
.noticia .reacoes{margin:1.2rem 0 .4rem}
.noticia .reacoes p{margin:0 0 .5rem;color:var(--papel);font-weight:600}
.noticia .reacoes .pilulas{display:flex;flex-wrap:wrap;gap:.4rem}
.noticia .reacoes button{display:inline-flex;align-items:center;justify-content:center;gap:.35rem;width:auto;min-width:48px;min-height:48px;margin:0;padding:.45rem .7rem;border-radius:9999px;border:1px solid var(--linha);background:linear-gradient(180deg,color-mix(in srgb,var(--surface,#fff) 82%,transparent),color-mix(in srgb,var(--surface-2,#f4f4f4) 88%,transparent));color:var(--papel);font:inherit;font-size:1.05rem;line-height:1;cursor:pointer;box-shadow:inset 0 1px 0 color-mix(in srgb,#ffffff 45%,transparent)}
.noticia .reacoes button .contagem{font-size:.82rem;color:var(--papel-70)}
.noticia .reacoes button .contagem:empty{display:none}
.noticia .reacoes button:hover{border-color:color-mix(in srgb,var(--carimbo) 55%,var(--linha))}
.noticia .reacoes button.ativa{border-color:var(--carimbo);box-shadow:inset 0 0 0 1px var(--carimbo)}
.noticia .reacoes button:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.noticia .reacoes .reacoes-aviso{display:block;margin-top:.45rem;color:var(--papel-70);font-size:.82rem}
.noticia .reacoes .reacoes-aviso:empty{display:none}
@media (prefers-reduced-transparency:reduce){.noticia .reacoes button{background:var(--surface,#fff);box-shadow:none}}
.lista-noticias a{display:block;border:1px solid var(--linha);border-radius:10px;padding:.9rem 1rem;margin:.6rem 0;border-bottom:1px solid var(--linha)}
.lista-noticias a:hover{border-color:color-mix(in srgb,var(--carimbo) 50%,transparent)}
.lista-noticias strong{display:block;color:var(--papel);font-family:"Fraunces",Georgia,serif;font-size:1.05rem}
.lista-noticias span{display:block;color:var(--papel-70);font-size:.9rem;margin-top:.2rem}
.lista-noticias time{display:block;color:var(--papel-45);font-size:.82rem;margin-top:.45rem}
/* Miniatura discreta ao lado do texto, só quando a notícia tem foto.
   Sem foto o cartão fica como sempre foi, sem buraco reservado. */
.lista-noticias a.com-foto{display:grid;grid-template-columns:112px minmax(0,1fr);gap:1rem;align-items:start}
.lista-noticias img.miniatura{display:block;width:112px;height:63px;max-height:63px;align-self:start;aspect-ratio:16/9;object-fit:cover;border:1px solid var(--linha);border-radius:10px}
.lista-noticias .texto{display:block;margin:0;color:inherit;font-size:inherit;min-width:0}
@media (max-width:560px){.lista-noticias a.com-foto{grid-template-columns:96px minmax(0,1fr);gap:.8rem}.lista-noticias img.miniatura{width:96px;height:54px;max-height:54px}}
/* Paginação do arquivo de notícias (30/12/2026): a página-mãe deixou
   de esticar com todas as matérias; cada página do arquivo traz 10 e
   a navegação entre elas mora sob a lista, com alvos de 44px. */
.noticia .paginacao{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;margin:1.1rem 0 .3rem}
.noticia .paginacao a{display:inline-flex;align-items:center;min-height:44px;padding:.4rem .85rem;border:1px solid var(--linha);border-radius:9999px;color:var(--papel-70);text-decoration:none}
.noticia .paginacao a:hover{border-color:color-mix(in srgb,var(--carimbo) 50%,transparent);color:var(--papel)}
.noticia .paginacao a:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.noticia .paginacao .numeros{display:inline-flex;flex-wrap:wrap;gap:.35rem}
.noticia .paginacao .numeros a{min-width:44px;justify-content:center;padding:.4rem .5rem}
.noticia .paginacao .atual{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px;padding:.4rem .5rem;border:1px solid var(--carimbo);border-radius:9999px;color:var(--papel);font-weight:700}
.noticia .paginacao .contagem{margin-left:auto;color:var(--papel-45);font-size:.85rem}
"""

RODAPE = """
</main>
<footer>Notícias explicadas do Observatório de Taxas, com fontes abertas e data de revisão.
Conteúdo informativo, sem caráter de recomendação financeira ou orientação jurídica.
</footer>
</div></body></html>
"""

ARTIGOS = [
    {
        "slug": "gasolina-janeiro-2027-desconto-cai-079-por-litro",
        "titulo": "Desconto federal da gasolina cai para R$ 0,79 por litro em janeiro",
        "h1": "Desoneração da gasolina é prorrogada até 31 de janeiro de 2027 com desconto menor, de 0,79 real por litro, e parte do PIS e da Cofins volta a ser cobrada",
        "desc": ("O Decreto 13.226, de 30 de dezembro de 2026, publicado no Diário Oficial da "
                 "União de 31 de dezembro, prorroga a desoneração federal da gasolina até 31 de "
                 "janeiro de 2027 com valor novo. O coeficiente de redução do PIS/Pasep e da "
                 "Cofins cai de 1 para 0,8738, e voltam 100,02 reais por mil litros de gasolina "
                 "A, o que dá um desconto de 0,79 real por litro segundo o Ministério da "
                 "Fazenda, contra 0,89 real até dezembro. Veja a conta do efeito potencial na "
                 "bomba, de cerca de 0,068 real por litro de gasolina C com a mistura E32, o "
                 "que fica zerado no etanol e na Cide e o que muda em fevereiro com o ICMS."),
        "resumo": ("O desconto federal cai de 0,89 para 0,79 real por litro de gasolina A e o "
                   "impacto fiscal estimado é de 1,78 bilhão de reais, contra 2 bilhões na "
                   "configuração anterior. Com repasse integral, o efeito potencial é de cerca "
                   "de 0,068 real por litro de gasolina C, uns 3,40 reais no tanque de 50 "
                   "litros. Etanol hidratado e Cide da gasolina seguem zerados até 31 de "
                   "janeiro de 2027."),
        "publicado": date(2026, 12, 31),
        "revisado": date(2026, 12, 31),
        "audio": "audio.mp3",
        "audio_segundos": 453,
        "imagem": "foto-posto.jpg",
        "imagem_credito": "Mariordo (Mario Roberto Duran Ortiz), via Wikimedia Commons",
        "imagem_alt": ("Bomba de posto em São Paulo com os bicos de gasolina comum, gasolina "
                       "aditivada e etanol lado a lado"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "imposto-de-renda-2027-isencao-ate-60-mil-no-ano",
        "titulo": "Declaração de 2027 estreia a isenção de IR até R$ 60 mil no ano",
        "h1": "Declaração do Imposto de Renda de 2027 estreia o acerto anual da isenção: imposto zero para quem teve até 60 mil reais de rendimentos tributáveis em 2026, redução parcial até 88.200 reais e tributação mínima para quem passou de 600 mil reais no ano",
        "desc": ("A declaração do Imposto de Renda de 2027, sobre a renda de 2026, é a primeira "
                 "com o acerto anual da Lei 15.270, de 2025. A redução nova zera o imposto de quem "
                 "teve até 60.000 reais de rendimentos tributáveis no ano e cai em linha reta até "
                 "88.200 reais, pela fórmula de 8.429,73 menos 0,095575 vez os rendimentos, escrita "
                 "no artigo 11-A da Lei 9.250. Veja a conta aberta em três exemplos, o que muda para "
                 "quem somou mais de 600.000 reais no ano com a tributação mínima e o que a Receita "
                 "Federal ainda não publicou sobre a declaração."),
        "resumo": ("No acerto anual, quem teve até 60.000 reais de rendimentos tributáveis em 2026 "
                   "fica com imposto zero, e quem teve até 88.200 reais tem uma redução que encolhe "
                   "até quase nada no teto. No outro extremo, a tributação mínima alcança quem somou "
                   "mais de 600.000 reais de rendimentos no ano. A tabela anual do exercício já foi "
                   "publicada pela Receita; as regras da declaração, ainda não."),
        "publicado": date(2026, 12, 31),
        "revisado": date(2026, 12, 31),
        "audio": "audio.mp3",
        "audio_segundos": 810,
        "imagem": "foto-fazenda.jpg",
        "imagem_credito": "Pillar Pedreira/Agência Senado, via Wikimedia Commons",
        "imagem_alt": ("Fachada de mármore do prédio do Ministério da Fazenda na Esplanada dos "
                       "Ministérios, em Brasília, com o nome do ministério em letras de metal na "
                       "parede e o totem da Receita Federal ao lado"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "divida-federal-novembro-2026-juros-95-por-cento-da-alta",
        "titulo": "Dívida federal a R$ 9,674 trilhões: juros são 95% da alta do ano",
        "h1": "Dívida pública federal chega a 9,674 trilhões de reais em novembro, e os juros apropriados explicam 95 por cento da alta acumulada no ano",
        "desc": ("A dívida pública federal fechou novembro de 2026 em 9.673,78 bilhões de reais, "
                 "alta de 1,82 por cento no mês e de 12,03 por cento no ano, segundo o Relatório "
                 "Mensal da Dívida do Tesouro Nacional. Dos 1.038,68 bilhões de reais que o estoque "
                 "ganhou no ano, 985,44 bilhões são juros apropriados, 94,9 por cento da alta, e a "
                 "emissão líquida responde por só 53,25 bilhões. Veja a conta do mês e do ano, o peso "
                 "da Selic sobre a metade flutuante do estoque e a diferença entre esta dívida, a do "
                 "Tesouro, e a dívida bruta do governo geral que o Banco Central mede."),
        "resumo": ("No mês, juros de 87,88 bilhões de reais e emissão líquida de 85,33 bilhões "
                   "dividem a alta de 173,20 bilhões. No ano, a conta muda de figura, porque os "
                   "juros apropriados de 985,44 bilhões são 94,9 por cento da alta de 1.038,68 "
                   "bilhões. Mais da metade do estoque, 51,69 por cento, é taxa flutuante e segue "
                   "a Selic de 13,75 por cento ao ano."),
        "publicado": date(2026, 12, 31),
        "revisado": date(2026, 12, 31),
        "audio": "audio.mp3",
        "audio_segundos": 386,
        "imagem": "foto-esplanada.jpg",
        "imagem_credito": "Joehawkins, via Wikimedia Commons",
        "imagem_alt": ("Prédios dos ministérios na Esplanada dos Ministérios, em Brasília, ao "
                       "entardecer, com a Catedral ao fundo, o gramado à frente e a via do Eixo "
                       "Monumental em primeiro plano"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "caged-novembro-2026-fecha-12751-vagas-formais",
        "titulo": "Caged de novembro fecha 12.751 vagas formais, pior novembro da série",
        "h1": "Caged fecha 12.751 vagas formais em novembro, o primeiro saldo negativo para o mês desde 2020, enquanto a desocupação da PNAD segue na mínima de 5,0 por cento",
        "desc": ("O Novo Caged fechou 12.751 vagas com carteira assinada em novembro de 2026, "
                 "o primeiro saldo negativo para o mês desde o início da série, em 2020, segundo "
                 "o Ministério do Trabalho e Emprego. Foram 1.909.758 admissões contra "
                 "1.922.509 desligamentos, e outubro, que já tinha vindo fraco, foi revisado "
                 "de 3.271 para 711 vagas. O Observatório não coleta o Caged: o gráfico desta "
                 "matéria é o da PNAD Contínua, que mede outra coisa e mostra a desocupação na "
                 "mínima de 5,0 por cento. Veja por que os dois números podem estar certos ao "
                 "mesmo tempo e o que o fluxo fraco sinaliza."),
        "resumo": ("Construção, indústria e agropecuária fecharam 97.947 vagas no mês. Comércio "
                   "e serviços criaram 85.201, que são 63.477 a menos que em novembro de 2025. "
                   "No ano, o saldo acumulado de 1.248.384 vagas está 34,3 por cento abaixo do "
                   "mesmo período de 2025."),
        "publicado": date(2026, 12, 30),
        "revisado": date(2026, 12, 30),
        "audio": "audio.mp3",
        "audio_segundos": 393,
        "imagem": "foto-obra.jpg",
        "imagem_credito": "Pedro Mendonça, via Wikimedia Commons",
        "imagem_alt": ("Trabalhadores de capacete e colete refletivo caminhando em canteiro "
                       "de obra em São Paulo, entre tapumes e redes de proteção laranja"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "divida-bruta-novembro-2026-83-6-por-cento",
        "titulo": "Dívida bruta sobe a 83,6% do PIB em novembro, maior nível desde 2021",
        "h1": "Dívida bruta do governo geral sobe para 83,6 por cento do PIB em novembro, o maior nível desde março de 2021, puxada pelos juros",
        "desc": ("A dívida bruta do governo geral chegou a 83,6 por cento do PIB em novembro "
                 "de 2026, 11,378 trilhões de reais, o maior nível desde março de 2021, segundo "
                 "as estatísticas fiscais do Banco Central. O déficit primário do mês foi menor "
                 "que o de um ano antes, mas os juros de um único mês somaram 101 bilhões de "
                 "reais, mais de oito vezes o déficit. Veja a conta da alta, a revisão de "
                 "outubro e o encontro do dado realizado com a projeção do Tesouro de pico de "
                 "92,1 por cento em 2031."),
        "resumo": ("Os juros apropriados no mês adicionaram 0,7 ponto do PIB à dívida e o "
                   "câmbio, 0,1, enquanto o crescimento do PIB nominal tirou 0,5. Em 12 meses, "
                   "os juros nominais somam 1.229,8 bilhões de reais, 9,04 por cento do PIB, "
                   "contra um déficit primário de 51,4 bilhões."),
        "publicado": date(2026, 12, 30),
        "revisado": date(2026, 12, 30),
        "audio": "audio.mp3",
        "audio_segundos": 374,
        "imagem": "foto-planalto.jpg",
        "imagem_credito": "Leandro Neumann Ciuffo, via Wikimedia Commons",
        "imagem_alt": ("Palácio do Planalto iluminado à noite, em Brasília, com as colunas "
                       "brancas e o espelho de água à frente"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "focus-fim-de-ano-2026-acima-do-teto",
        "titulo": "Último Focus do ano fecha 2026 com inflação acima do teto da meta",
        "h1": "Último Focus do ano fecha 2026 com a inflação esperada em 5,21 por cento, acima do teto da meta, e o crescimento em 1,67 por cento",
        "desc": ("O último Boletim Focus de 2026, divulgado pelo Banco Central em 28 de dezembro, "
                 "subiu a mediana do IPCA de 2026 de 5,20 para 5,21 por cento e cortou a do PIB de "
                 "1,69 para 1,67 por cento. Para 2027, nada mudou, e é aí que mora a notícia, porque "
                 "o mercado fecha o ano esperando inflação acima do teto da meta nos dois anos, com "
                 "a Selic do fim de 2027 em 12,75 por cento. Veja a tabela completa do fechamento, "
                 "o que o Focus acertou e errou em 2026 e a conta para contratos e para o bolso."),
        "resumo": ("O mercado fecha 2026 esperando o IPCA em 5,21 por cento neste ano e em 5,38 por "
                   "cento em 2027, os dois acima do teto de 4,50 por cento da meta. A Selic do fim "
                   "de 2027 segue esperada em 12,75 por cento e o dólar do fim de 2026, em 5,68 reais, "
                   "praticamente o nível da PTAX de hoje."),
        "publicado": date(2026, 12, 29),
        "revisado": date(2026, 12, 29),
        "imagem": "foto-bcb.jpg",
        "imagem_credito": "Banco Central do Brasil, via Wikimedia Commons",
        "imagem_alt": "Topo do edifício-sede do Banco Central do Brasil em Brasília, com as torres de concreto e vidro contra o céu",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 716,
    },
    {
        "slug": "icms-gasolina-diesel-glp-sobe-fevereiro-2027",
        "titulo": "ICMS de gasolina, diesel e GLP sobe em fevereiro de 2027",
        "h1": "ICMS da gasolina, do diesel e do gás de cozinha sobe em 1º de fevereiro de 2027, e a maior alta é a do diesel",
        "desc": ("Os Convênios ICMS 127 e 128 de 2026, do Confaz, elevam o imposto estadual dos "
                 "combustíveis a partir de 1º de fevereiro de 2027. A gasolina passa de 1,57 para "
                 "1,64 real por litro, o diesel de 1,17 para 1,30 real por litro e o GLP de 1,47 "
                 "para 1,54 real por quilo. Veja quanto isso representa sobre o preço médio da bomba "
                 "que a ANP mede e que o Observatório publica toda semana."),
        "resumo": ("Sobre o preço médio atual da bomba, o reajuste equivale a 1,09 por cento na "
                   "gasolina, a 1,93 por cento no diesel e a 0,78 por cento no botijão de 13 quilos, "
                   "se o repasse for integral. No tanque de 50 litros, são 3,50 reais a mais na "
                   "gasolina e 6,50 reais no diesel."),
        "publicado": date(2026, 12, 29),
        "revisado": date(2026, 12, 29),
        "audio": "audio.mp3",
        "audio_segundos": 340,
        "imagem": "foto-bomba.jpg",
        "imagem_credito": "Harry Wood, via Wikimedia Commons",
        "imagem_alt": ("Bomba de combustível em posto no Brasil, com os bicos de etanol comum, "
                       "gasolina aditivada e gasolina comum lado a lado"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "deficit-governo-central-novembro-2026-cai-55-por-cento",
        "titulo": "Déficit do governo central cai 55% em novembro, a R$ 9,061 bilhões",
        "h1": "Déficit primário do governo central cai para 9,061 bilhões de reais em novembro, queda de 55 por cento sobre novembro de 2025",
        "desc": ("O governo central teve déficit primário de 9,061 bilhões de reais em novembro "
                 "de 2026, queda de 55 por cento sobre os 20,148 bilhões de novembro de 2025, "
                 "segundo o Tesouro Nacional. No acumulado do ano são dois números, o déficit de "
                 "47 bilhões pelo resultado do período e o superávit de 13,8 bilhões pelo critério "
                 "da meta fiscal, e esta matéria separa os dois e mostra a série fiscal que o "
                 "próprio site coleta."),
        "resumo": ("A receita líquida cresceu 10,5 por cento em termos reais e a despesa, 3,2 por "
                   "cento. Pelo critério da meta, com 60,9 bilhões de reais de despesas fora da "
                   "meta excluídos, o acumulado de janeiro a novembro é superávit de 13,8 bilhões "
                   "de reais, acima do limite inferior da meta, que é resultado zero."),
        "publicado": date(2026, 12, 29),
        "revisado": date(2026, 12, 29),
        "audio": "audio.mp3",
        "audio_segundos": 317,
        "imagem": "foto-congresso.jpg",
        "imagem_credito": "Pedro França/Agência Senado, via Wikimedia Commons",
        "imagem_alt": ("Congresso Nacional ao amanhecer, em Brasília, com as torres e as "
                       "cúpulas refletidas no espelho de água"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "desocupacao-5-por-cento-novembro-2026-menor-serie",
        "titulo": "Desocupação cai para 5,0%, a menor da série, e renda bate recorde",
        "h1": "Desocupação cai para 5,0 por cento no trimestre até novembro, a menor da série histórica, com ocupação e renda em recorde",
        "desc": ("A taxa de desocupação caiu para 5,0 por cento no trimestre de setembro a novembro "
                 "de 2026, a menor da série histórica da PNAD Contínua, iniciada em 2012, segundo o "
                 "IBGE. A população ocupada chegou ao recorde de 103,8 milhões de pessoas e o "
                 "rendimento médio real, ao recorde de 3.843 reais. Veja o que a taxa mede, a "
                 "sequência na série que o próprio site coleta e o que um mercado de trabalho "
                 "apertado faz com juros, contratos e contas."),
        "resumo": ("São 5,5 milhões de pessoas desocupadas e 103,8 milhões ocupadas. O rendimento "
                   "médio real de 3.843 reais equivale a 2,2 vezes o salário mínimo de 2027, de "
                   "1.743 reais, e a massa de rendimentos bateu recorde em 394 bilhões de reais."),
        "publicado": date(2026, 12, 29),
        "revisado": date(2026, 12, 29),
        "audio": "audio.mp3",
        "audio_segundos": 419,
        "imagem": "foto-trabalhador.jpg",
        "imagem_credito": "Wilfredo Rodríguez, via Wikimedia Commons",
        "imagem_alt": ("Trabalhador eletricista trabalhando em um motor na porta da oficina, "
                       "em São Paulo"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "dataset-aberto-nove-analises",
        "titulo": "Nove análises com o dataset aberto do Observatório",
        "h1": "Nove análises com o dataset aberto do Observatório: inflação, juros, gasolina, aluguel e dívida nos números que o site coleta",
        "desc": ("O Observatório publicou o próprio acervo como dataset aberto, no Kaggle e no "
                 "Hugging Face, e rodou nove análises públicas sobre ele. Cem reais de 2015 "
                 "compram hoje 52 reais e 49 centavos, a mediana do rotativo do cartão passa de "
                 "500 por cento ao ano e o dólar e a gasolina andam juntos no longo prazo, mas "
                 "não mês a mês. Cada conta pode ser reproduzida do pacote público."),
        "resumo": ("Cem reais de janeiro de 2015 compram hoje 52 reais e 49 centavos. A mediana "
                   "do rotativo do cartão passa de 500 por cento ao ano entre 63 instituições, e "
                   "10 mil reais de 2015 renderam quase o dobro na Selic do que na poupança."),
        "publicado": date(2026, 12, 29),
        "revisado": date(2026, 12, 29),
        "audio": "audio.mp3",
        "audio_segundos": 631,
        "imagem": "foto-servidores.jpg",
        "imagem_credito": "Victor Grigas, via Wikimedia Commons",
        "imagem_alt": ("Cabos de rede numerados ligados a servidores em um centro de dados, "
                       "com luzes azuis e verdes ao fundo"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "igp-m-dezembro-2026-fecha-ano-6-73-por-cento",
        "titulo": "IGP-M sobe 0,43% em dezembro e fecha 2026 em 6,73%",
        "h1": "IGP-M sobe 0,43 por cento em dezembro, desacelera no mês e fecha 2026 em 6,73 por cento",
        "desc": ("O IGP-M subiu 0,43 por cento em dezembro de 2026, bem menos que os 1,24 por cento de "
                 "novembro, e fechou o ano em 6,73 por cento, segundo a FGV IBRE. O alívio do mês veio "
                 "do atacado, enquanto o preço ao consumidor acelerou. Veja a conta dos três pedaços "
                 "do índice, o gráfico da série na coleta do próprio site e o que o acumulado faz com "
                 "o aluguel e com os contratos reajustados por ele."),
        "resumo": ("Um aluguel de 2.000 reais reajustado pelo acumulado de 2026 vai a 2.134,60 reais. "
                   "Pelo IPCA acumulado até novembro, em 4,82 por cento, o mesmo aluguel iria a "
                   "2.096,40 reais, e a diferença entre os dois índices é de 38,20 reais por mês."),
        "publicado": date(2026, 12, 29),
        "revisado": date(2026, 12, 29),
        "audio": "audio.mp3",
        "audio_segundos": 438,
        "imagem": "foto-temperos.jpg",
        "imagem_credito": "Wilfredo Rodríguez, via Wikimedia Commons",
        "imagem_alt": ("Temperos e especiarias em banca de feira livre no bairro da Saúde, "
                       "em São Paulo"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "divida-bruta-pico-92-1-por-cento-2031-tesouro",
        "titulo": "Tesouro empurra pico da dívida bruta para 92,1% do PIB em 2031",
        "h1": "Tesouro empurra o pico da dívida bruta para 92,1 por cento do PIB em 2031, dois anos depois do previsto em junho",
        "desc": ("A 9ª edição do Relatório de Projeções Fiscais do Tesouro Nacional projeta a dívida "
                 "bruta do governo geral fechando 2026 em 83,8 por cento do PIB e subindo até 92,1 "
                 "por cento em 2031. Em junho, o pico era de 87,9 por cento em 2029. Veja o que "
                 "mudou, por que mudou e o que a série do próprio site já mostra."),
        "resumo": ("O pico ficou 4,2 pontos mais alto e chegou dois anos mais tarde. A revisão para "
                   "cima, de 4,0 pontos em média na trajetória, veio do cenário novo de juros mais "
                   "altos por mais tempo."),
        "publicado": date(2026, 12, 28),
        "revisado": date(2026, 12, 28),
        "audio": "audio.mp3",
        "audio_segundos": 467,
        "imagem": "foto-brasilia-aerea.jpg",
        "imagem_credito": "Agência Brasil, via Wikimedia Commons",
        "imagem_alt": ("Vista aérea da Esplanada dos Ministérios, em Brasília, com o Congresso "
                       "Nacional em primeiro plano à direita"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "confianca-da-industria-dezembro-2026-estoques",
        "titulo": "Confiança da indústria cai em dezembro e fecha 2026 em pessimismo",
        "h1": "Confiança da indústria cai para 91,1 pontos em dezembro, fecha 2026 em pessimismo e os estoques sobem para 110 pontos",
        "desc": ("O Índice de Confiança da Indústria, do FGV IBRE, caiu 0,3 ponto em dezembro de 2026, "
                 "para 91,1 pontos, e fechou o ano em patamar de pessimismo. O indicador de estoques "
                 "subiu para 110 pontos, acima do nível que a indústria considera adequado. Veja o que "
                 "a sondagem diz e o que o estoque alto muda para crédito, contratos e prateleira."),
        "resumo": ("A avaliação do presente piorou, com a situação atual em 92,6 pontos, e as "
                   "expectativas melhoraram um pouco, para 89,7, sem sair do pessimismo. A demanda "
                   "total caiu para 95,2 pontos, o menor nível desde novembro de 2025, e o uso da "
                   "capacidade instalada subiu para 83,3 por cento."),
        "publicado": date(2026, 12, 28),
        "revisado": date(2026, 12, 28),
        "audio": "audio.mp3",
        "audio_segundos": 334,
        "imagem": "foto-fabrica.jpg",
        "imagem_credito": "Paulo RS Menezes, via Wikimedia Commons",
        "imagem_alt": ("Fábrica de celulose em Guaíba, no Rio Grande do Sul, vista do rio, com "
                       "duas chaminés e fumaça"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "inadimplencia-recorde-novembro-2026-juros-50-por-cento",
        "titulo": "Inadimplência bate recorde de 5,2% e juro livre passa de 50%",
        "h1": "Inadimplência sobe para 5,2 por cento em novembro, recorde da série, e o juro do crédito livre passa de 50 por cento",
        "desc": ("A inadimplência do crédito chegou a 5,2 por cento em novembro de 2026, o maior nível da "
                 "série iniciada em 2011, e o juro médio do crédito livre passou de 50 por cento ao ano. "
                 "Veja o que muda para quem deve, renegocia ou vai tomar crédito."),
        "resumo": ("Nas famílias, a inadimplência chegou a 6,3 por cento e, no crédito livre, a 8,4 por cento. "
                   "O endividamento das famílias voltou a 50,1 por cento da renda em outubro."),
        "publicado": date(2026, 12, 28),
        "revisado": date(2026, 12, 28),
        "audio": "audio.mp3",
        "audio_segundos": 454,
        "imagem": "foto-cartao.jpg",
        "imagem_credito": "Nenad Stojković, via Wikimedia Commons",
        "imagem_alt": ("Mão segurando o verso de um cartão de crédito diante de um notebook, "
                       "em uma compra pela internet"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "ataque-dos-eua-a-cuba-dolar-e-combustiveis",
        "titulo": "Ataque dos EUA a Cuba: o que pode mudar no dólar e nos combustíveis",
        "h1": "Ataque dos Estados Unidos a Cuba: o que pode mudar no dólar e nos combustíveis do Brasil",
        "desc": ("Os Estados Unidos bombardearam uma instalação militar e um estaleiro naval no porto "
                 "de Havana na madrugada de 28 de dezembro. Veja os dois canais que ligam o ataque ao "
                 "Brasil, o petróleo e o câmbio, e o que as séries do Observatório já mostram e o que "
                 "ainda não mostram."),
        "resumo": ("O petróleo oscilou de manhã e o dólar à vista fechou em alta de 0,57 por cento, mas "
                   "a PTAX oficial de 28 de dezembro caiu 0,15 por cento, para 5,6691 reais. Nenhuma "
                   "série coletada pelo site mostra efeito do ataque até aqui."),
        "publicado": date(2026, 12, 28),
        "revisado": date(2026, 12, 28),
        "audio": "audio.mp3",
        "audio_segundos": 463,
        "imagem": "ilustracao-cuba.jpg",
        "imagem_tipo": "ilustracao",
        "imagem_credito": ("Observatório de Taxas, gerada por inteligência artificial "
                           "(Muse Image, modelo de geração de imagens da Meta)"),
        "imagem_alt": ("Ilustração de uma bandeira dividida ao meio, com a metade dos Estados "
                       "Unidos à esquerda e a de Cuba à direita, o tecido desgastado, rasgado e "
                       "sujo de petróleo, com a silhueta de um porto ao fundo"),
        "imagem_largura": 1200,
        "imagem_altura": 675,
    },
    {
        "slug": "ipca-15-dezembro-2026-fecha-2026-em-5-08",
        "titulo": "IPCA-15 sobe 0,67% em dezembro e fecha 2026 em 5,08%",
        "h1": "IPCA-15 sobe 0,67 por cento em dezembro e fecha 2026 em 5,08 por cento",
        "desc": ("A prévia da inflação subiu 0,67 por cento em dezembro e fechou o ano de 2026 com "
                 "5,08 por cento, acima do teto da meta de 4,50 por cento. Veja quem puxou a alta, "
                 "o gráfico da série na coleta do próprio site e a conta que falta para o IPCA cheio."),
        "resumo": ("Alimentação, Transportes e Habitação responderam por cerca de 82 por cento da alta "
                   "do mês. O tomate subiu 16,52 por cento e a passagem aérea, 12,47 por cento."),
        "publicado": date(2026, 12, 23),
        "revisado": date(2026, 12, 23),
        "imagem": "foto-feira.jpg",
        "imagem_credito": "Wilfredor, via Wikimedia Commons",
        "imagem_alt": "Banca de frutas no Mercado Municipal de São Paulo, com pirâmides de laranja, maçã, pera, caqui, mamão e abacaxi",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 600,
    },
    {
        "slug": "focus-ipca-2027-5-38-pib-0-60",
        "titulo": "Focus sobe IPCA de 2027 a 5,38% e corta PIB a 0,60%",
        "h1": "Focus sobe o IPCA de 2027 para 5,38 por cento e corta o PIB para 0,60 por cento",
        "desc": ("A mediana do Focus para o IPCA de 2027 subiu de 5,32 para 5,38 por cento e a do PIB "
                 "caiu de 0,70 para 0,60 por cento, com a Selic do fim de 2027 em 12,75 por cento. "
                 "Veja a conta do juro real, do câmbio e dos contratos."),
        "resumo": ("Inflação esperada mais alta e crescimento menor no mesmo boletim. A mediana do PIB "
                   "de 2027 saiu de 1,41 por cento no fim de setembro para 0,60 por cento agora."),
        "publicado": date(2026, 12, 21),
        "revisado": date(2026, 12, 21),
        "imagem": "foto-bcb.jpg",
        "imagem_credito": "Banco Central do Brasil, via Wikimedia Commons",
        "imagem_alt": "Topo do edifício-sede do Banco Central do Brasil em Brasília, com as torres de concreto e vidro contra o céu",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 542,
    },
    {
        "slug": "el-nino-19-bilhoes-prejuizo-prevencao",
        "titulo": "El Niño custou mais de R$ 19 bilhões em cinco meses",
        "h1": "El Niño custou mais de 19 bilhões de reais em cinco meses, e a prevenção federal opera em centenas de milhões por ano",
        "desc": ("A CNM contabilizou prejuízos que ultrapassam 19 bilhões de reais entre julho e novembro "
                 "de 2026. No orçamento federal, as obras de prevenção foram autorizadas em média a "
                 "409 milhões por ano entre 2016 e 2023. Veja a conta corrigida pelo IPCA."),
        "resumo": ("Corrigida pelo IPCA, a média de prevenção sobe para 584 milhões por ano em reais de "
                   "novembro de 2026. Mesmo assim, o prejuízo de cinco meses equivale a cerca de 32 anos "
                   "de obras de prevenção nesse ritmo."),
        "publicado": date(2026, 12, 20),
        "revisado": date(2026, 12, 20),
        "imagem": "foto-seca.jpg",
        "imagem_credito": "Marcello Casal Jr, Agência Brasil",
        "imagem_alt": "Barco encalhado no leito seco e rachado do reservatório de Sobradinho, na Bahia",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 865,
    },
    {
        "slug": "onibus-sao-paulo-escala-5x2-1-bilhao-sptrans",
        "titulo": "Ônibus de SP: a conta de R$ 1 bilhão da escala 5x2",
        "h1": "Ônibus de São Paulo: a conta de 1 bilhão da escala 5x2 e o que a SPTrans ainda não abriu",
        "desc": ("A SPTrans estima 8,5 mil contratações com o fim da escala 6x1 e uma tarifa de 6,34 reais "
                 "no repasse integral ao passageiro. A aritmética da escala confere. A composição do custo "
                 "não foi apresentada, e nós pedimos os dados."),
        "resumo": ("A ampliação de 20 por cento do quadro confere na conta da escala 5x2, e o bilhão "
                   "dividido por quem paga passagem explica a tarifa de 6,34 reais. O que falta é a "
                   "abertura do custo por item, que pedimos à SPTrans."),
        "publicado": date(2026, 12, 19),
        "revisado": date(2026, 12, 19),
        "imagem": "foto-onibus.jpg",
        "imagem_credito": "Rafael-CDHT, via Wikimedia Commons",
        "imagem_alt": "Trólebus municipal vermelho e branco da Cidade de São Paulo em rua do centro, com a Catedral da Sé ao fundo",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 773,
    },
    {
        "slug": "paf-2027-divida-federal-11-5-trilhoes",
        "titulo": "PAF 2027: dívida federal pode chegar a R$ 11,5 trilhões",
        "h1": "Dívida federal pode chegar a 11,5 trilhões de reais em 2027, projeta o Tesouro no PAF",
        "desc": ("O Plano Anual de Financiamento de 2027 projeta a dívida pública federal entre 10,9 e "
                 "11,5 trilhões de reais e quer reduzir o peso dos papéis ligados à Selic. Veja a conta "
                 "do que a Selic custa na dívida e o gráfico da própria coleta."),
        "resumo": ("Mais da metade da dívida rende pela Selic. O plano quer baixar essa fatia de "
                   "51,3 por cento para algo entre 47 e 51 por cento no fim de 2027."),
        "publicado": date(2026, 12, 18),
        "revisado": date(2026, 12, 18),
        "imagem": "foto-esplanada.jpg",
        "imagem_credito": "Geraldo Magela, Agência Senado",
        "imagem_alt": "Vista aérea da Esplanada dos Ministérios em Brasília, com os blocos dos ministérios e o Congresso Nacional",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 697,
    },
    {
        "slug": "rpm-dezembro-2026-ipca-acima-do-teto-em-2027",
        "titulo": "RPM vê IPCA de 5,1% no fim de 2027, acima do teto da meta",
        "h1": "Banco Central projeta IPCA de 5,1 por cento no fim de 2027, acima do teto da meta",
        "desc": ("O Relatório de Política Monetária de dezembro elevou a projeção do IPCA do fim de 2027 "
                 "de 3,9 para 5,1 por cento e cortou o PIB de 2027 de 1,4 para 0,7 por cento. Veja a conta "
                 "para contratos e o gráfico do IPCA de 12 meses."),
        "resumo": ("A Selic do cenário fica em 13,75 por cento até agosto de 2027. Mesmo assim, a inflação "
                   "projetada só volta ao intervalo da meta no primeiro trimestre de 2028."),
        "publicado": date(2026, 12, 17),
        "revisado": date(2026, 12, 17),
        "imagem": "foto-brasilia.jpg",
        "imagem_credito": "João Pavese, via Pexels",
        "imagem_alt": "Congresso Nacional em Brasília sob céu azul com nuvens",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 913,
    },
    {
        "slug": "ipc-s-dezembro-2026-conta-de-luz",
        "titulo": "IPC-S sobe 0,82% e conta de luz acelera de novo",
        "h1": "Conta de luz acelera de novo e o IPC-S sobe 0,82 por cento na terceira quadrissemana de dezembro",
        "desc": ("O IPC-S acelerou de 0,76 para 0,82 por cento na janela encerrada em 22 de dezembro, "
                 "com a tarifa de eletricidade residencial a 6,68 por cento. Veja a conta na fatura e "
                 "a comparação com o IPCA."),
        "resumo": ("Habitação foi de 1,12 para 1,46 por cento e a tarifa de eletricidade residencial, "
                   "de 5,54 para 6,68 por cento. Em 12 meses, o IPC-S acumula 4,91 por cento."),
        "publicado": date(2026, 12, 16),
        "revisado": date(2026, 12, 23),
        "imagem": "foto-energia.jpg",
        "imagem_credito": "Pok Rie, via Pexels",
        "imagem_alt": "Torres de transmissão de energia elétrica ao pôr do sol",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 755,
    },
    {
        "slug": "escala-5x2-42-horas-valor-da-hora",
        "titulo": "Escala 5x2 vale e a hora do salário mínimo sobe para R$ 7,72",
        "h1": "Escala 5x2 começa com 42 horas e a hora do salário mínimo sobe para 7,72 reais",
        "desc": ("A jornada máxima caiu de 44 para 42 horas semanais sem redução de salário. "
                 "Veja a conta do valor da hora no salário mínimo, na hora extra e no adicional noturno."),
        "resumo": ("Mesmo salário em menos horas muda o preço da hora. No piso de 1.621 reais, ela sai de "
                   "7,37 para 7,72 reais, e vai a 8,11 reais quando a jornada cair para 40 horas."),
        "publicado": date(2026, 12, 16),
        "revisado": date(2026, 12, 24),
        "imagem": "foto-relogio.jpg",
        "imagem_credito": "Meshack Emmanuel Kazanshyi, via Pexels",
        "imagem_alt": "Pessoa segurando um relógio de parede grande na frente do rosto",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 715,
    },
    {
        "slug": "ptax-dezembro-2026-dolar-do-contrato",
        "titulo": "Dólar cai 1,72% no comercial e PTAX fecha a R$ 5,7256",
        "h1": "Dólar comercial cai 1,72 por cento e PTAX fecha a 5,7256 reais",
        "desc": ("O dólar comercial fechou a 5,6771 reais em 17 de dezembro, queda de 1,72 por cento. "
                 "A PTAX, média da manhã, fechou a 5,7256 reais. Veja por que as duas réguas diferem."),
        "resumo": ("A queda da tarde não entrou inteira na PTAX, que é média das consultas da manhã. "
                   "No mês, a taxa do contrato ainda acumula alta de 3,16 por cento."),
        "publicado": date(2026, 12, 16),
        "revisado": date(2026, 12, 17),
        "imagem": "foto-dolar.jpg",
        "imagem_credito": "Pratikxox, via Pexels",
        "imagem_alt": "Nota de um dólar sobre cédulas de várias moedas",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 426,
    },
    {
        "slug": "nova-cesta-ipca-2027-plano-de-saude-maior-peso",
        "titulo": "Nova cesta do IPCA põe plano de saúde como maior peso",
        "h1": "Nova cesta do IPCA põe plano de saúde como maior peso a partir de 2027",
        "desc": ("O plano de saúde passa de 3,63 para 5,95 por cento do IPCA e vira o maior item da cesta. "
                 "Veja a conta do que isso faz com o índice que reajusta contrato."),
        "resumo": ("A gasolina cai para o segundo lugar e o aluguel ganha peso. O mesmo reajuste de plano de "
                   "saúde passa a empurrar o IPCA bem mais que hoje."),
        "publicado": date(2026, 12, 16),
        "revisado": date(2026, 12, 16),
        "imagem": "foto-hospital.jpg",
        "imagem_credito": "Maycon Corazza, via Wikimedia Commons",
        "imagem_alt": "Fachada de vidro e tijolo da recepção de atendimento particular e convênio de um hospital em Cascavel, no Paraná",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 477,
    },
    {
        "slug": "igp-10-dezembro-2026-atacado-alivia-consumo-nao",
        "titulo": "IGP-10 sobe 0,65% em dezembro, atacado alivia e consumo não",
        "h1": "IGP-10 sobe 0,65 por cento em dezembro, atacado alivia e consumo não",
        "desc": ("O IGP-10 desacelerou em dezembro porque o atacado aliviou, mas o preço ao consumidor dentro "
                 "do índice dobrou e a alimentação subiu 2,01 por cento. Veja a conta e o gráfico do IGP-M."),
        "resumo": ("Fecha 2026 com alta de 6,27 por cento. A desaceleração veio do IPA-10, enquanto o IPC-10 "
                   "acelerou de 0,33 para 0,66 por cento no mês."),
        "publicado": date(2026, 12, 15),
        "revisado": date(2026, 12, 15),
        "imagem": "foto-ceasa.jpg",
        "imagem_credito": "Gisele Porcaro, via Wikimedia Commons",
        "imagem_alt": "Sacos de rede com laranjas no atacado da Ceasa, com uma laranja cortada ao meio por cima",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 363,
    },
    {
        "slug": "salario-minimo-2027-1743-reais",
        "titulo": "Salário mínimo de 2027 é R$ 1.743, decreto publicado",
        "h1": "Salário mínimo de 2027 é de 1.743 reais, decreto publicado",
        "desc": ("O Decreto 13.219, de 23 de dezembro de 2026, fixou o salário mínimo de 2027 em 1.743 reais, "
                 "com INPC de 4,89 por cento e ganho real de 2,5 por cento. Veja a conta aberta, o valor por "
                 "dia e por hora e o que muda junto."),
        "resumo": ("São 122 reais a mais que os 1.621 de 2026, alta de 7,53 por cento. O Decreto 13.219, "
                   "publicado em edição extra do Diário Oficial da União em 23 de dezembro, fixou o piso em "
                   "1.743 reais a partir de 1º de janeiro de 2027, com 58,10 reais por dia e 8,30 reais por hora."),
        "publicado": date(2026, 12, 14),
        "revisado": date(2026, 12, 24),
        "imagem": "foto-carteira.jpg",
        "imagem_credito": "Marcello Casal Jr, Agência Brasil",
        "imagem_alt": "Carteira de Trabalho e Previdência Social azul em primeiro plano, com uma mão escrevendo ao lado",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 539,
    },
    {
        "slug": "focus-ipca-2026-5-20-por-cento",
        "titulo": "Focus projeta IPCA de 5,20% em 2026, acima do teto da meta",
        "h1": "Focus projeta IPCA de 5,20 por cento em 2026, acima do teto da meta",
        "desc": ("A mediana das projeções do Boletim Focus para o IPCA de 2026 subiu para 5,20 por cento. "
                 "Veja a série histórica da inflação no gráfico do próprio site e o que a conta de dezembro precisa entregar."),
        "resumo": ("Quarta alta seguida da projeção para 2026. O IPCA de 12 meses já está em 4,82 por cento "
                   "e o teto da meta é 4,50 por cento."),
        "publicado": date(2026, 12, 14),
        "revisado": date(2026, 12, 14),
        "imagem": "foto-banco-central.jpg",
        "imagem_credito": "Leonardo Sá, Agência Senado",
        "imagem_alt": "Prédio-sede do Banco Central do Brasil em Brasília, visto de baixo contra o céu azul",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 282,
    },
    {
        "slug": "lci-lca-imposto-de-renda-5-por-cento",
        "titulo": "LCI e LCA novas vão pagar Imposto de Renda de 5%",
        "h1": "LCI e LCA novas vão pagar Imposto de Renda de 5 por cento",
        "desc": ("O Congresso aprovou Imposto de Renda de 5% sobre o rendimento de LCI e LCA novas. "
                 "Veja o que continua isento e a conta do rendimento líquido."),
        "resumo": ("Quem já tem o título continua isento pelo texto aprovado. A cobrança nova alcança títulos "
                   "emitidos a partir de 2027. A Lei 15.588 foi sancionada sem vetos."),
        "publicado": date(2026, 12, 14),
        "revisado": date(2026, 12, 17),
        "imagem": "foto-colheita.jpg",
        "imagem_credito": "Roosevelt Pinheiro, Agência Brasil",
        "imagem_alt": "Colheitadeira descarregando soja num caminhão durante a colheita em Rondonópolis, no Mato Grosso",
        "imagem_largura": 1200,
        "imagem_altura": 675,
        "audio": "audio.mp3",
        "audio_segundos": 253,
    },
]


def dia(d: date) -> str:
    return d.strftime("%d/%m/%Y")


FUSO_BRASILIA = timezone(timedelta(hours=-3))
NOME_PUBLICACAO = "Observatório de Taxas"


def instante(d: date) -> datetime:
    """Meio-dia em Brasília na data dada, a mesma régua do feed RSS."""
    return datetime(d.year, d.month, d.day, 12, 0, tzinfo=FUSO_BRASILIA)


def instante_iso(d: date) -> str:
    return instante(d).isoformat()


def miniatura(artigo: dict, prefixo: str) -> str:
    """Miniatura da foto da notícia para cartões de lista, ou vazio sem foto.

    O crédito continua na página da notícia, junto da foto em tamanho cheio.
    """
    if not artigo.get("imagem"):
        return ""
    return (f'<img class="miniatura" src="{prefixo}{artigo["imagem"]}" '
            f'width="{artigo["imagem_largura"]}" height="{artigo["imagem_altura"]}" '
            f'alt="{e(artigo["imagem_alt"])}" loading="lazy" decoding="async"/>')


def cabecalho(titulo: str, desc: str, url: str, jsonld: str, crumb_html: str,
              artigo: dict | None = None) -> str:
    html = head(titulo, desc, url, jsonld, crumb_html, [], css_extra=NOTICIA_CSS)
    rss = (f'<link rel="alternate" type="application/rss+xml" title="Notícias do Observatório de Taxas" '
           f'href="{URL_FEED}"/>\n')
    html = html.replace("</head>", rss + "</head>", 1)
    if artigo is not None:
        html = html.replace(
            "connect-src 'self' https://observatoriotaxas.goatcounter.com",
            "connect-src 'self' https://observatoriotaxas.goatcounter.com "
            "https://reacoes.observatoriodetaxas.tec.br", 1)
        html = html.replace('<meta property="og:type" content="website"/>',
                            '<meta property="og:type" content="article"/>', 1)
        if artigo.get("imagem"):
            imagem_url = f"{url}{artigo['imagem']}"
            html = html.replace(
                f'<meta property="og:image" content="{BASE_URL}/og-image.png"/>',
                f'<meta property="og:image" content="{imagem_url}"/>\n'
                f'<meta property="og:image:width" content="{artigo["imagem_largura"]}"/>'
                f'\n<meta property="og:image:height" content="{artigo["imagem_altura"]}"/>'
                f'\n<meta property="og:image:alt" content="{e(artigo["imagem_alt"])}"/>',
                1)
        datas = (f'<meta property="article:published_time" content="{artigo["publicado"].isoformat()}"/>\n'
                 f'<meta property="article:modified_time" content="{artigo["revisado"].isoformat()}"/>\n')
        html = html.replace("</head>", datas + "</head>", 1)
    return html


def corpo_lci_lca() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 17 de dezembro de 2026.</strong> A Lei nº 15.588 foi sancionada sem vetos em 15 de dezembro
e publicada no Diário Oficial da União em 16 de dezembro. A cobrança vale para títulos emitidos e
integralizados a partir de 1º de janeiro de 2027.</p>
</div>

<figure class="foto">
<img src="foto-colheita.jpg" width="1200" height="675" fetchpriority="high"
alt="Colheitadeira descarregando soja num caminhão durante a colheita em Rondonópolis, no Mato Grosso"/>
<figcaption>Colheita de soja em Rondonópolis, no Mato Grosso. É esse tipo de produção que a LCA financia,
e o título novo passa a pagar Imposto de Renda de 5 por cento sobre o rendimento. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Ronodon%C3%B3polis_colheita_soja_2_(Roosevelt_Pinheiro)_28mar09.JPG">Roosevelt Pinheiro, da Agência Brasil, via Wikimedia Commons</a>,
sob a licença <a href="https://creativecommons.org/licenses/by/3.0/br/deed.pt">CC BY 3.0 Brasil</a>. A
imagem foi recortada para o formato da página.</figcaption>
</figure>

<p class="resposta">Quem já tem LCI ou LCA não passa a pagar imposto sobre o título que já possui, pela lei sancionada. A cobrança nova alcança títulos emitidos a partir de 2027. Os títulos emitidos e
integralizados até 31 de dezembro de 2026 continuam isentos, mesmo se forem vendidos depois para outro
investidor.</p>

<p>A alíquota é de 5 por cento sobre o rendimento da pessoa física, com retenção na fonte. Isso quer
dizer que o imposto sai antes de o rendimento cair na conta. Não é 5 por cento sobre o valor aplicado. Se o
rendimento for de 100 reais, o imposto é de 5 reais e sobram 95 reais, sem contar taxas ou outras condições do
título.</p>

<h2>O que foi aprovado</h2>
<p>O Projeto de Lei 6.155 de 2026 foi aprovado pela Câmara em 9 de dezembro. O Senado aprovou o texto com
mudanças em 10 de dezembro, por 47 votos a 25. Na madrugada de 11 de dezembro, a Câmara concluiu a votação e o
projeto seguiu para sanção presidencial. O presidente em exercício, Geraldo Alckmin, sancionou o texto sem vetos em 15 de dezembro, e a Lei nº 15.588 foi publicada no Diário Oficial da União em 16 de dezembro.</p>
<p>O ponto que mais importa para quem investe é a data de emissão. Título antigo continua na regra antiga.
Título novo entra na regra nova. Renovar uma aplicação vencida em 2027 não é manter o título antigo. É comprar
um título novo, e esse título novo pode nascer já com a cobrança de 5 por cento.</p>

<h2>A conta que muda</h2>
<p>Hoje muita LCI e LCA paga um percentual menor do <a href="../../indicadores/cdi/">CDI</a> porque o rendimento
é isento. Com imposto, a comparação precisa ser feita pelo rendimento líquido.</p>
<p>Um exemplo simples ajuda. Uma LCI que paga 90 por cento do CDI entrega 90 por cento do CDI quando é isenta.
Com imposto de 5 por cento sobre o rendimento, ela entrega 85,5 por cento do CDI em termos líquidos, numa conta
simplificada e sem considerar prazo, liquidez, risco do emissor e regras de resgate.</p>
<p>Para entregar os mesmos 90 por cento do CDI depois do imposto, a taxa bruta precisaria subir para cerca de
94,7 por cento do CDI. A conta é 90 dividido por 0,95.</p>
<p>Isso não diz sozinho se vale a pena investir. Diz só que a taxa anunciada deixou de ser a taxa final. A
comparação com CDB, <a href="../../tesouro-direto/">Tesouro Direto</a>, fundos e
<a href="../../quanto-rende-a-poupanca/">poupança</a> precisa usar o valor que sobra depois do imposto e
considerar prazo e liquidez.</p>

<h2>Quais títulos entram</h2>
<p>A lei alcança os rendimentos de pessoa física em LCI, LCA, CRI, CRA e LIG emitidos e integralizados a
partir de 1º de janeiro de 2027, com Imposto de Renda de 5 por cento retido na fonte. Como a publicação saiu
ainda em 2026, a cobrança começa em 2027.</p>
<p>Os títulos emitidos e integralizados até 31 de dezembro de 2026 continuam isentos, inclusive se forem
vendidos depois no mercado secundário.</p>

<h2>O que conferir antes de decidir</h2>
<p>Confira a data de emissão e a data de integralização do título. Confira se a aplicação é nova ou se é um
título antigo comprado de outro investidor. Confira a taxa bruta, o prazo de carência, a liquidez e o emissor.
Depois faça a conta pelo rendimento líquido.</p>
<p>Este texto é informativo e não é recomendação de investimento. Eventual regulamentação pode detalhar a aplicação.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/cdi/">Indicador do CDI</a>
<a class="pill" href="../../simulador-cdi/">Simulador de CDI</a>
<a class="pill" href="../../comparador/">Comparador Selic, CDI e IPCA</a>
<a class="pill" href="../../guias/selic/">Guia da Selic</a>
<a class="pill" href="../../quanto-rende-a-poupanca/">Quanto rende a poupança</a>
<a class="pill" href="../../tesouro-direto/">Tesouro Direto</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Palácio do Planalto. <a href="https://www.gov.br/planalto/pt-br/acompanhe-o-planalto/noticias/2026/12/governo-sanciona-pl-que-avanca-no-equilibrio-fiscal-e-corrige-distorcoes-tributarias">Governo sanciona PL que avança no equilíbrio fiscal</a>. Publicado em 16 de dezembro de 2026.</li>
<li>Lucas Canuto Advocacia. <a href="https://www.lucascanuto.adv.br/publicacoes/lci-lca-imposto-de-renda-5-pacote-fiscal-2027/">LCI e LCA vão pagar 5 por cento de IR. O que foi aprovado</a>. Publicado em 10 de dezembro de 2026 e atualizado em 11 de dezembro de 2026.</li>
<li>Bittar Antunes. <a href="https://www.bittarantunes.com/post/congresso-aprova-ir-5-lci-cri-lig-2027-sancao">IR de 5 por cento sobre novas LCI e CRI. Congresso aprova e vai à sanção</a>. Consultado em 14 de dezembro de 2026.</li>
<li>Modus Consultoria. <a href="https://www.modusconsultoria.com.br/blog/ajuste-fiscal-vai-a-sancao-lci-lca-fii-fiagro/">Ajuste fiscal vai à sanção. LCI e LCA novas pagam IR em 2027, e fundos imobiliários também entraram na conta</a>. Consultado em 14 de dezembro de 2026.</li>
<li><a href="https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm">Constituição Federal</a>, artigo 150, inciso III, alíneas b e c, sobre anterioridade tributária.</li>
</ul>
<p class="mut">Texto atualizado em 17 de dezembro de 2026 com a sanção sem vetos e a publicação oficial.</p>
"""


def corpo_focus_ipca() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 14 de dezembro de 2026.</strong> O Boletim Focus divulgado nesta segunda-feira traz a mediana das
projeções para o IPCA de 2026 em 5,20 por cento, com estatística de 11 de dezembro. É a quarta alta seguida da
projeção e o número fica acima do teto da meta de inflação, que é de 4,50 por cento.</p>
</div>

<figure class="foto">
<img src="foto-banco-central.jpg" width="1200" height="675" fetchpriority="high"
alt="Prédio-sede do Banco Central do Brasil em Brasília, visto de baixo contra o céu azul"/>
<figcaption>Prédio-sede do Banco Central em Brasília, de onde sai o Boletim Focus com as projeções do
mercado. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Imagens_de_Bras%C3%ADlia_Banco_Central_do_Brasil_(52781989814).jpg">Leonardo Sá, da Agência Senado, via Wikimedia Commons</a>,
sob a licença <a href="https://creativecommons.org/licenses/by/2.0">CC BY 2.0</a>. A imagem foi recortada
para o formato da página.</figcaption>
</figure>

<p class="resposta">O mercado espera que a inflação feche 2026 em 5,20 por cento. Um mês atrás, na estatística de
13 de novembro, a mediana estava em 5,11 por cento. Depois ela passou por 5,15 por cento em 19 de novembro,
5,17 por cento em 27 de novembro e 5,18 por cento em 4 de dezembro, até chegar aos 5,20 por cento de agora. São
145 instituições respondentes na leitura mais recente, e quem calcula as estatísticas é o Banco Central.</p>

<p>Projeção não é inflação medida. O Focus é a mediana do que as instituições esperam, e ele muda toda semana.
O que já foi medido é o IPCA de novembro, que subiu 0,36 por cento no mês e levou o acumulado de 12 meses a
4,82 por cento. No ano, de janeiro a novembro, o acumulado é de 4,47 por cento.</p>

<h2>A série histórica, no gráfico do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 13522 do Banco Central, que é o IPCA acumulado em 12 meses. Ele se
atualiza sozinho a cada coleta, então este texto continua mostrando o número mais recente sem ninguém precisar
trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=13522&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA acumulado em 12 meses, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA acumulado em 12 meses, série 13522 do SGS do Banco Central, com o IPCA calculado pelo IBGE.
Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>.</figcaption>
</figure>
<p>O que a série mostra é uma inflação que voltou a subir no fim do ano. O acumulado de 12 meses estava em
4,22 por cento em agosto, dentro do intervalo da meta. Depois foi a 4,58 por cento em setembro, 4,63 por cento
em outubro e 4,82 por cento em novembro. São três meses seguidos acima do teto de 4,50 por cento.</p>

<h2>O que significa ficar acima do teto</h2>
<p>A meta de inflação é de 3 por cento, com tolerância de 1,5 ponto para cima ou para baixo. O intervalo vai de
1,50 a 4,50 por cento. Desde janeiro de 2025 a meta é contínua, ou seja, a comparação é feita todo mês com o
IPCA acumulado em 12 meses, e não só no fechamento de dezembro.</p>
<p>A meta é considerada descumprida quando a inflação fica fora do intervalo por seis meses consecutivos. Com
três meses seguidos acima do teto, a contagem está na metade do caminho. Se o IPCA de 12 meses voltar para
dentro do intervalo, a contagem zera.</p>
<p>Para 2026 fechar dentro do teto, a conta de dezembro teria que ser bem comportada. O acumulado do ano até
novembro é de 4,47 por cento, então um IPCA de dezembro perto de zero manteria o ano abaixo de 4,50 por cento.
A projeção de 5,20 por cento do Focus embute um dezembro bem mais forte, na casa de 0,7 por cento no mês.</p>

<h2>E a Selic nessa história</h2>
<p>No mesmo boletim, a mediana para a Selic no fim de 2027 ficou em 13 por cento ao ano. A meta Selic de hoje é
de 13,75 por cento ao ano, mantida pelo Copom na reunião de dezembro. Ou seja, o mercado espera algum corte ao
longo de 2027, mas espera também que o juro continue alto por bastante tempo, o que combina com uma inflação
projetada acima da meta nos dois anos. Para 2027, a mediana do IPCA no Focus está em 5,32 por cento.</p>
<p>Isso não diz o que o Copom vai fazer. Diz o que as instituições que respondem à pesquisa esperam hoje, e
expectativa muda com cada divulgação nova de inflação, câmbio e atividade.</p>

<h2>O que observar nas próximas semanas</h2>
<p>O próximo Focus, na segunda-feira que vem, mostra se a sequência de altas continua ou se a projeção
estabiliza. O IPCA de dezembro, divulgado em janeiro, fecha a conta de 2026 e diz se o ano terminou acima do
teto. E a contagem da meta contínua segue mês a mês, com o acumulado de 12 meses precisando voltar para baixo
de 4,50 por cento para zerar.</p>
<p>Este texto é informativo e não é recomendação de investimento. Projeção de mercado não é promessa de
resultado, e os números aqui têm data porque eles mudam.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>
<a class="pill" href="../../focus/">Boletim Focus no site</a>
<a class="pill" href="../../copom/">Página do Copom</a>
<a class="pill" href="../../guias/ipca-igpm-inpc-igpdi/">Guia IPCA, IGP-M, INPC e IGP-DI</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Banco Central do Brasil, API Olinda, serviço Expectativas, recurso ExpectativasMercadoAnuais com baseCalculo 0.
Estatísticas de 13 de novembro, 19 de novembro, 27 de novembro, 4 de dezembro e 11 de dezembro de 2026, consultadas
em 14 de dezembro de 2026. A página do <a href="../../focus/">Boletim Focus no site</a> usa a mesma fonte.</li>
<li>Banco Central do Brasil, SGS série 433, IPCA variação mensal, e série 13522, IPCA acumulado em 12 meses, com
o IPCA calculado pelo IBGE. Valores de novembro de 2026 consultados na coleta do Observatório em 14 de dezembro
de 2026.</li>
<li>Banco Central do Brasil, <a href="https://www.bcb.gov.br/content/ri/relatorioinflacao/202609/rpm202609p.pdf">Relatório
de Política Monetária de setembro de 2026</a>, sobre a meta contínua de 3 por cento com intervalo de 1,50 a 4,50 por
cento, o Decreto 12.079 de 2024 e a Resolução CMN 5.141 de 2024.</li>
<li>Times Brasil. <a href="https://timesbrasil.com.br/brasil/indicadores/focus-mercado-eleva-previsao-de-inflacao-para-520-em-2026-e-reduz-projecao-do-pib-de-2027/">Focus, mercado eleva previsão de inflação para 5,20 por cento em 2026</a>. Consultado em 14 de dezembro de 2026.</li>
</ul>
<p class="mut">Quando sair o próximo boletim ou o IPCA de dezembro, este mesmo texto será atualizado com a nova
situação e a data de revisão.</p>
"""


def corpo_focus_21_12() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 21 de dezembro de 2026.</strong> O Boletim Focus divulgado nesta segunda-feira pelo Banco
Central traz a estatística de 18 de dezembro. A mediana do IPCA de 2027 subiu de 5,32 para 5,38 por cento e a
do PIB de 2027 caiu de 0,70 para 0,60 por cento. A projeção para 2026 ficou onde estava, com o IPCA em
5,20 por cento. Quando sair o próximo boletim, na segunda-feira que vem, este mesmo texto será atualizado no
mesmo endereço.</p>
</div>

<figure class="foto">
<img src="foto-bcb.jpg" width="1200" height="675" fetchpriority="high"
alt="Topo do edifício-sede do Banco Central do Brasil em Brasília, com as torres de concreto e vidro contra o céu"/>
<figcaption>Edifício-sede do Banco Central do Brasil em Brasília, em recorte da parte superior da torre. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Edif%C3%ADcio_%22Sede%22_do_Banco_Central_do_Brasil_em_Bras%C3%ADlia.jpg">Banco Central do Brasil, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>,
que permite uso com crédito. O recorte é nosso, a foto original é vertical.</figcaption>
</figure>

<p class="resposta">O retrato de 2027 piorou nos dois sentidos no mesmo boletim. O mercado espera inflação
mais alta e crescimento menor para o ano que vem, e mesmo assim passou a esperar um corte maior da Selic ao
longo do ano. São 149 instituições respondentes na projeção do IPCA e 124 na do PIB, na estatística de
18 de dezembro consultada na API do Banco Central e conferida na coleta do próprio Observatório, que
republica a mesma fonte na página do <a href="../../focus/">Boletim Focus</a>.</p>

<h2>O que mudou nesta semana</h2>
<ul>
<li><strong>IPCA de 2027.</strong> De 5,32 para 5,38 por cento. O número fica 0,88 ponto percentual acima do teto
da meta, que é de 4,50 por cento, e 2,38 pontos acima do centro, de 3 por cento. Para 2028, a mediana subiu
de 4,02 para 4,07 por cento. Para 2029, ficou em 4,00 por cento.</li>
<li><strong>IPCA de 2026.</strong> Mantido em 5,20 por cento, o mesmo valor da semana passada e o tema da nossa
<a href="../focus-ipca-2026-5-20-por-cento/">notícia do boletim anterior</a>. Para o ano fechar nesses
5,20 por cento, o IPCA de dezembro precisa vir perto de 0,70 por cento no mês, porque o acumulado de janeiro
a novembro está em 4,47 por cento.</li>
<li><strong>PIB de 2027.</strong> De 0,70 para 0,60 por cento. A queda não é só desta semana. Na estatística de
25 de setembro, a mediana estava em 1,41 por cento. Depois ela passou por 1,40 por cento no começo de
outubro, 1,20 por cento no fim de outubro e 0,90 por cento no fim de novembro, até os 0,60 por cento de
agora. Em menos de três meses, a expectativa de crescimento de 2027 caiu para menos da metade.</li>
<li><strong>Selic no fim de 2027.</strong> De 13,00 para 12,75 por cento ao ano. A meta de hoje é de 13,75 por cento
ao ano, mantida pelo Copom na reunião de 8 e 9 de dezembro. A mediana nova embute um corte de 1 ponto
percentual ao longo de 2027. Para 2028 e 2029, as medianas ficaram em 11,00 e 10,50 por cento.</li>
<li><strong>Câmbio.</strong> A mediana do dólar no fim de 2026 subiu de 5,60 para 5,68 reais, e a do fim de 2027 foi
de 5,50 para 5,55 reais. Para 2028, ficou em 5,60 reais.</li>
<li><strong>IGP-M de 2027.</strong> De 4,70 para 4,73 por cento, uma alta bem menor que a do IPCA. Para 2026, a
mediana do IGP-M ficou em 6,77 por cento.</li>
</ul>
<p>Projeção não é resultado. O Focus é a mediana do que as instituições esperam, e ele muda toda semana. O
que já foi medido é o IPCA de novembro, que subiu 0,36 por cento no mês e acumula 4,82 por cento em
12 meses.</p>

<h2>A série histórica, no gráfico do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 13522 do Banco Central, que é o IPCA acumulado em 12 meses. Ele se
atualiza sozinho a cada coleta, então este texto continua mostrando o número mais recente sem ninguém precisar
trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=13522&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA acumulado em 12 meses, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA acumulado em 12 meses, série 13522 do SGS do Banco Central, com o IPCA calculado pelo IBGE.
Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>.</figcaption>
</figure>
<p>O que a série mostra é a régua medida contra a régua projetada. O acumulado de 12 meses está em
4,82 por cento em novembro, acima do teto de 4,50 por cento pelo terceiro mês seguido. O Focus projeta o
fechamento de 2026 acima disso, em 5,20 por cento, e o de 2027 ainda em 5,38 por cento. Na leitura do
mercado, a inflação não volta para dentro do intervalo da meta nem no ano que vem.</p>

<h2>Onde este boletim discorda do Banco Central</h2>
<p>Na quinta-feira passada, o <a href="../rpm-dezembro-2026-ipca-acima-do-teto-em-2027/">Relatório de Política
Monetária de dezembro</a> projetou o IPCA do fim de 2027 em 5,1 por cento e o PIB de 2027 crescendo
0,7 por cento no cenário do próprio Banco Central. Quatro dias depois, o mercado está acima do Banco Central
na inflação, com 5,38 por cento, e abaixo no crescimento, com 0,60 por cento. São duas leituras oficiais do
mesmo ano, feitas na mesma semana, e elas não fecham entre si.</p>
<p>A diferença na Selic ajuda a entender o desenho. O cenário do relatório trabalha com a Selic em
13,75 por cento até agosto de 2027. O mercado, no Focus de hoje, já espera o ano terminando em
12,75 por cento. Quem projeta crescimento de só 0,60 por cento tende a esperar que a fraqueza da atividade
abra espaço para cortar o juro, mesmo com a inflação projetada subindo. Isso não diz o que o Copom vai
fazer. Diz o que as instituições que respondem à pesquisa esperam hoje.</p>

<h2>A conta que muda para contratos e para o bolso</h2>
<p><strong>Juro real esperado de 2027.</strong> Com a Selic esperada em 12,75 por cento e o IPCA esperado em
5,38 por cento, o juro real embutido nas duas medianas é de 6,99 por cento. A conta é 1,1275 dividido por
1,0538, menos 1. É esse número que separa o rendimento nominal do ganho de poder de compra em aplicações
atreladas à Selic e ao CDI, e a nossa página de <a href="../../juro-real-hoje/">juro real hoje</a> faz essa
conta com os valores medidos.</p>
<p><strong>Câmbio de contrato.</strong> A mediana do dólar no fim de 2026, de 5,68 reais, ficou praticamente no
nível da PTAX de fechamento de sexta-feira, que foi de 5,6807 reais na venda em 18 de dezembro, na série 1
da nossa coleta. É uma coincidência de nível, não uma promessa. Mas ela mostra que, a dez dias do fim do
ano, o mercado não espera nem alívio nem susto grande no câmbio até o fechamento, e contrato que liquida
pela PTAX segue olhando para uma taxa perto da atual.</p>
<p><strong>Reajuste pelo IGP-M ou pelo IPCA.</strong> Para 2027, o Focus espera o IGP-M em 4,73 por cento e o IPCA
em 5,38 por cento. Quem tem contrato pelo IPCA carrega uma expectativa de reajuste maior que a de quem está
no IGP-M, na leitura de hoje. Vale o índice do contrato e o acumulado de 12 meses no aniversário dele, e a
nossa <a href="../../reajuste/">calculadora de reajuste</a> faz essa conta com as séries coletadas.</p>
<p>Este texto é informativo e não é recomendação de investimento. Projeção de mercado não é promessa de
resultado, e os números aqui têm data porque eles mudam.</p>

<h2>O que observar nas próximas semanas</h2>
<p>Na quarta-feira, 23 de dezembro, o IBGE divulga o IPCA-15 de dezembro, a prévia da inflação do mês, que
testa a conta do dezembro forte embutida no fechamento de 5,20 por cento para 2026. Na segunda-feira que
vem sai o último Focus do ano. E o IPCA de dezembro, divulgado em janeiro, fecha a conta de 2026 e diz se o
ano terminou onde o mercado projetou.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../focus/">Boletim Focus no site</a>
<a class="pill" href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../copom/">Página do Copom</a>
<a class="pill" href="../../juro-real-hoje/">Juro real hoje</a>
<a class="pill" href="../../quanto-vale-o-dolar-hoje/">Quanto vale o dólar hoje</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Banco Central do Brasil, API Olinda, serviço Expectativas, recurso ExpectativasMercadoAnuais com baseCalculo 0.
Estatísticas de 18 de dezembro e de 11 de dezembro de 2026 para IPCA, PIB Total, Selic, Câmbio e IGP-M, e a
trajetória semanal do PIB de 2027 desde 25 de setembro de 2026, consultadas em 21 de dezembro de 2026. A
página do <a href="../../focus/">Boletim Focus no site</a> usa a mesma fonte e já traz a estatística de
18 de dezembro na coleta do Observatório.</li>
<li>Banco Central do Brasil, SGS série 13522, IPCA acumulado em 12 meses, série 433, IPCA variação mensal,
série 432, meta da taxa Selic, e série 1, PTAX de venda. Valores de novembro de 2026, de 21 de dezembro de
2026 e de 18 de dezembro de 2026, respectivamente, consultados na coleta do Observatório em 21 de dezembro
de 2026.</li>
<li>Banco Central do Brasil, Relatório de Política Monetária de dezembro de 2026, com o IPCA do fim de 2027
em 5,1 por cento e o PIB de 2027 em 0,7 por cento no cenário de referência. Divulgado em 17 de dezembro de
2026 e tratado na <a href="../rpm-dezembro-2026-ipca-acima-do-teto-em-2027/">notícia do Observatório sobre o
relatório</a>.</li>
<li>Reuters. <a href="https://www.reuters.com/pt/economia/T452TKIBYVI7NAUPCDB7E4R7AQ-2026-12-21/">Analistas reduzem projeção para Selic em 2027 a 12,75 por cento</a>. Publicado em 21 de dezembro de 2026.</li>
</ul>
<p class="mut">Quando sair o próximo boletim ou o IPCA-15 de dezembro, este mesmo texto será atualizado com a
nova situação e a data de revisão.</p>
"""


def corpo_salario_minimo_2027() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 24 de dezembro de 2026.</strong> O salário mínimo de 2027 agora é oficial. A conta da regra
de valorização fechou em 1.743 reais, o Ministério do Planejamento e Orçamento confirmou esse valor em 11 de dezembro
e o Congresso aprovou o Orçamento de 2027 com esse valor em 17 de dezembro. O Decreto 13.219, de 23
de dezembro de 2026, publicado em edição extra do Diário Oficial da União no mesmo dia, fixou o piso em 1.743
reais a partir de 1º de janeiro de 2027. O decreto também fixa o valor diário em 58,10 reais e o valor horário
em 8,30 reais a partir de janeiro, com divisor de 210 horas, e em 8,72 reais a partir de 16 de dezembro de
2027, com divisor de 200 horas.</p>
</div>

<figure class="foto">
<img src="foto-carteira.jpg" width="1200" height="675" fetchpriority="high"
alt="Carteira de Trabalho e Previdência Social azul em primeiro plano, com uma mão escrevendo ao lado"/>
<figcaption>Carteira de Trabalho e Previdência Social, em foto de arquivo. É nela que o novo piso de
1.743 reais aparece para quem ganha o salário mínimo. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Carteiradetrabalho.jpg">Marcello Casal Jr, da Agência Brasil, via Wikimedia Commons</a>,
sob a licença <a href="https://creativecommons.org/licenses/by/3.0/br/deed.pt">CC BY 3.0 Brasil</a>. A
imagem foi recortada para o formato da página.</figcaption>
</figure>

<p class="resposta">O salário mínimo passa de 1.621 para 1.743 reais em 1º de janeiro de 2027. São 122 reais a mais
por mês, uma alta de 7,53 por cento. O reajuste junta a reposição da inflação medida pelo INPC com um
ganho real de 2,5 por cento, que é o teto da regra atual. Por dia, o piso vale 58,10 reais. Por hora, vale
8,30 reais a partir de janeiro e 8,72 reais a partir de 16 de dezembro de 2027, quando o divisor da jornada
cai de 210 para 200 horas.</p>

<h2>A conta aberta</h2>
<p>A política de valorização da Lei 14.663 de 2023 manda corrigir o piso pelo INPC acumulado nos 12 meses até
novembro e somar, de forma cumulativa, o crescimento real do PIB de dois anos antes. Desde 2025, a Lei 15.077
de 2024 prende esse ganho real ao limite do arcabouço fiscal, que vai de 0,6 a 2,5 por cento ao ano.</p>
<p>Neste ano as duas pontas bateram no teto. O IBGE divulgou em 11 de dezembro o INPC de novembro, com alta de
0,41 por cento no mês e 4,89 por cento em 12 meses. E o crescimento do PIB de 2025, revisado pelo IBGE no
começo de dezembro, ficou em 2,5 por cento, exatamente o teto do ganho real.</p>
<ol>
<li>Correção pela inflação. 1.621 reais vezes 1,0489 dá 1.700,27 reais.</li>
<li>Ganho real de 2,5 por cento sobre o valor corrigido. 1.700,27 vezes 1,025 dá 1.742,77 reais.</li>
<li>Arredondamento. A lei manda elevar para o real inteiro seguinte, e a conta fecha em 1.743 reais.</li>
</ol>
<p>O valor ficou 2 reais acima dos 1.741 reais previstos no Projeto de Lei Orçamentária Anual enviado ao
Congresso em agosto. Na época, a projeção usava crescimento menor para o PIB de 2025. A revisão do IBGE para
2,5 por cento empurrou a conta para cima, mesmo com o INPC vindo um pouco abaixo do previsto.</p>
<p>O Orçamento de 2027 foi aprovado pelo Congresso na noite de 17 de dezembro e seguiu para sanção
presidencial. As contas do relatório aprovado na Comissão Mista de Orçamento usaram 1.741 reais, e a Agência
Brasil registrou o texto aprovado com o salário mínimo atualizado de 1.743 reais. O Orçamento trabalhou com
o valor, e quem fixou o piso foi o decreto. O Decreto 13.219 saiu em edição extra do Diário Oficial da União
em 23 de dezembro e confirmou os 1.743 reais, sem mudar a conta.</p>
<p>Na coleta do Observatório, o INPC de 12 meses até novembro também fecha em 4,89 por cento, calculado mês a
mês a partir da série 188 do Banco Central. É o mesmo número divulgado pelo IBGE, o que permite conferir a
conta aqui dentro, sem depender só da manchete.</p>

<h2>A série histórica, no gráfico do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 1619 do Banco Central, que é o salário mínimo nacional em reais.
Ele se atualiza sozinho a cada coleta. Quando a série registrar o valor do decreto, o degrau de 2027 aparece
aqui sem ninguém precisar trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=1619&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Salário mínimo nacional, série histórica do Observatório de Taxas"></iframe>
<figcaption>Salário mínimo nacional em reais, série 1619 do SGS do Banco Central. Gráfico vivo do Observatório
de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/salario-minimo/">Salário mínimo</a>.</figcaption>
</figure>
<p>O que a série mostra é um piso que sobe todo janeiro e fica parado o resto do ano. Foi assim de 1.518 reais
em 2025 para 1.621 reais em 2026, alta de 6,79 por cento. A alta de 2027, de 7,53 por cento, é maior porque
a inflação do INPC veio mais alta e o ganho real encostou no teto de novo.</p>

<h2>O que muda junto com o piso</h2>
<p>O salário mínimo é a régua de vários pagamentos. Quando ele sobe 122 reais, tudo que foi fixado como
múltiplo ou fração dele sobe na mesma proporção, sem precisar de nova decisão.</p>
<ul>
<li><strong>Piso do INSS.</strong> Aposentadoria, pensão e auxílio que substituem o salário não podem ficar abaixo do
mínimo. Quem recebe o piso passa de 1.621 para 1.743 reais. Quem recebe acima do piso tem reajuste só pela
inflação, sem o ganho real.</li>
<li><strong>BPC.</strong> O Benefício de Prestação Continuada paga exatamente um salário mínimo, então vai a 1.743 reais.
O limite de renda por pessoa da família, que é um quarto do mínimo, sobe de 405,25 para 435,75 reais.</li>
<li><strong>Seguro-desemprego e abono salarial.</strong> A parcela mínima do seguro-desemprego não pode ficar abaixo do
mínimo, e o abono do PIS e do Pasep paga até um salário mínimo, conforme os meses trabalhados no ano-base.</li>
<li><strong>Contrato em múltiplos do mínimo.</strong> Um aluguel, uma pensão ou um serviço fixado em dois salários
mínimos passa de 3.242 para 3.486 reais. Uma pensão de 30 por cento do mínimo passa de 486,30 para 522,90
reais. A conta é só multiplicar pelo piso novo.</li>
<li><strong>Contribuição do MEI.</strong> O INSS do microempreendedor individual é 5 por cento do mínimo. Sai de 81,05
para 87,15 reais por mês, sem contar os valores fixos de ICMS e ISS de cada atividade.</li>
</ul>
<p>Para quem corrige contrato por índice, vale separar as duas coisas. Reajuste por INPC ou IPCA segue a
inflação do período, e a nossa <a href="../../reajuste/">calculadora de reajuste</a> faz essa conta com as
séries coletadas. Contrato atrelado ao salário mínimo segue o piso, e aí o reajuste de janeiro é o de
7,53 por cento, maior que a inflação de 4,89 por cento porque carrega o ganho real junto.</p>

<h2>O decreto e a vigência</h2>
<p>O Decreto 13.219, de 23 de dezembro de 2026, foi publicado em edição extra do Diário Oficial da União no
mesmo dia e entra em vigor em 1º de janeiro de 2027. É esse texto que fixa o valor oficial, de 1.743 reais
por mês, 58,10 reais por dia e 8,30 reais por hora a partir de janeiro, com o divisor de 210 horas ligado à
jornada de 42 horas. A partir de 16 de dezembro de 2027, o divisor cai para 200 horas e a hora passa a 8,72
reais, sem mudar o valor mensal. No ano passado, o decreto do piso de 2026 também saiu em 23 de dezembro.</p>
<p>O salário de dezembro de 2026 continua calculado pelo piso antigo, de 1.621 reais, mesmo quando o
pagamento cai nos primeiros dias de janeiro. O valor novo vale para o trabalho de janeiro de 2027 em diante.</p>
<p>Este texto é informativo e não é orientação jurídica ou trabalhista. Para folha de pagamento, benefício ou
contrato, confira o decreto e a regra do seu caso.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/salario-minimo/">Indicador do salário mínimo</a>
<a class="pill" href="../../indicadores/inpc/">Indicador do INPC</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../guias/ipca-igpm-inpc-igpdi/">Guia IPCA, IGP-M, INPC e IGP-DI</a>
<a class="pill" href="../../qual-o-salario-minimo-hoje/">Qual o salário mínimo hoje</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Presidência da República. <a href="http://planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13219.htm">Decreto 13.219, de 23 de dezembro de 2026</a>, que dispõe sobre o valor do salário mínimo a vigorar a partir de 1º de janeiro de 2027, publicado em edição extra do Diário Oficial da União em 23 de dezembro de 2026. Fixa 1.743 reais por mês, 58,10 reais por dia, 8,30 reais por hora com divisor 210 e 8,72 reais por hora com divisor 200 a partir de 16 de dezembro de 2027.</li>
<li>IBGE, Agência de Notícias. <a href="https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/49019-ipca-fica-em-0-36-em-novembro">IPCA fica em 0,36 por cento em novembro</a>, com o INPC de 0,41 por cento no mês e 4,89 por cento em 12 meses. Divulgado em 11 de dezembro de 2026.</li>
<li>Contábeis. <a href="https://www.contabeis.com.br/noticias/81757/salario-minimo-2027-sera-de-r-1-743/">Salário mínimo 2027 será de 1.743 reais</a>, com a confirmação do Ministério do Planejamento e Orçamento e as etapas da conta. Publicado em 14 de dezembro de 2026.</li>
<li>Agência Brasil. <a href="https://www.ipe.jor.br/noticia/20046/poderes/congresso-aprova-orcamento-para-2027-com-despesas-de-r-7-5-trilhoes.html">Congresso aprova orçamento para 2027 com despesas de R$ 7,5 trilhões</a>, com a aprovação do Orçamento de 2027 em sessão conjunta na noite de 17 de dezembro e o salário mínimo atualizado de 1.743 reais no texto que seguiu para sanção. Publicado em 17 de dezembro de 2026, republicado pelo portal do Jornal Ipê.</li>
<li>SBT News. <a href="http://sbt.news/noticia/economia/salario-minimo-como-ficam-bpc-seguro-desemprego-e-pensao-do-inss">Salário mínimo, como ficam BPC, seguro-desemprego e pensão do INSS</a>. Consultado em 14 de dezembro de 2026.</li>
<li>Banco Central do Brasil, SGS série 1619, salário mínimo nacional, e série 188, INPC variação mensal, com o INPC calculado pelo IBGE. Valores consultados na coleta do Observatório em 14 de dezembro de 2026. A regra de valorização é a da Lei 14.663 de 2023, com o limite de ganho real da Lei 15.077 de 2024.</li>
</ul>
<p class="mut">Texto atualizado em 24 de dezembro de 2026 com o valor oficial do Decreto 13.219, publicado em
edição extra do Diário Oficial da União em 23 de dezembro de 2026.</p>
"""


def corpo_igp10_dezembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 15 de dezembro de 2026.</strong> A FGV divulgou hoje o IGP-10 de dezembro, com alta de 0,65 por
cento no mês e 6,27 por cento no acumulado de 2026. O índice geral desacelerou em relação aos 0,76 por cento
de novembro, mas a composição pede cuidado na leitura, porque o alívio veio do atacado e o consumo acelerou.</p>
</div>

<figure class="foto">
<img src="foto-ceasa.jpg" width="1200" height="675" fetchpriority="high"
alt="Sacos de rede com laranjas no atacado da Ceasa, com uma laranja cortada ao meio por cima"/>
<figcaption>Laranjas em sacos de rede no atacado da Ceasa de Brasília, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Ceasa_Bras%C3%ADlia_(8544166167).jpg">Gisele Porcaro, via Wikimedia Commons</a>,
sob a licença <a href="https://creativecommons.org/licenses/by/2.0">CC BY 2.0</a>. A imagem foi recortada
para o formato da página.</figcaption>
</figure>

<p class="resposta">Quem olhar só o número geral vai ler desaceleração. Quem abrir o índice encontra outra
história. O IPA-10, que mede o atacado e pesa 60 por cento do IGP-10, caiu de 0,94 para 0,71 por cento. O
IPC-10, que mede o consumo e pesa 30 por cento, dobrou de 0,33 para 0,66 por cento, com a alimentação
subindo 2,01 por cento no mês. Atacado alivia, mesa não.</p>

<h2>A conta aberta</h2>
<p>O IGP-10 junta três índices da FGV IBRE com pesos fixos. O IPA-10 entra com 60 por cento, o IPC-10 com
30 por cento e o INCC-10, da construção, com 10 por cento. A coleta vai do dia 11 do mês anterior ao dia 10
do mês de referência, e é dessa janela que vem o 10 do nome.</p>
<ol>
<li>Atacado. 0,71 por cento vezes o peso de 60 por cento contribui com 0,426 ponto percentual.</li>
<li>Consumo. 0,66 por cento vezes o peso de 30 por cento contribui com 0,198 ponto percentual.</li>
<li>Construção. O INCC-10 subiu 0,24 por cento, abaixo dos 0,33 por cento de novembro, e contribui com
0,024 ponto percentual.</li>
<li>Soma. 0,426 mais 0,198 mais 0,024 dá 0,648, que arredonda para os 0,65 por cento divulgados.</li>
</ol>
<p>Segundo a FGV, o alívio do atacado veio principalmente do recuo de matérias-primas brutas minerais e do
petróleo, com a acomodação das cotações internacionais, e de quedas em suínos, leite in natura e laranja no
agropecuário. Do outro lado, a alimentação dentro do IPC-10 acelerou de 1,00 para 2,01 por cento. É esse
contraste que separa o resultado de uma leitura só de desaceleração. A pressão que recuou foi a de insumo e
commodity. A que chegou na compra do mês aumentou.</p>

<h2>O gráfico do próprio site, e por que ele é do IGP-M</h2>
<p>O Observatório não coleta o IGP-10 entre as suas 27 séries, então não vamos fingir uma série que não
temos. O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a> com o IGP-M,
série 189 do Banco Central, que é o irmão do IGP-10 na mesma família da FGV. A composição é a mesma, 60 por
cento de atacado, 30 por cento de consumo e 10 por cento de construção. O que muda é a janela de coleta. O
IGP-10 vai do dia 11 ao dia 10, o IGP-M vai do dia 21 ao dia 20 e o IGP-DI cobre o mês cheio.</p>
<figure class="embed">
<iframe src="../../embed.html?s=189&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IGP-M mensal, série histórica do Observatório de Taxas"></iframe>
<figcaption>IGP-M, variação mensal em por cento, série 189 do SGS do Banco Central, com dados da FGV IBRE.
Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/igp-m/">IGP-M</a>.</figcaption>
</figure>
<p>Na nossa coleta, o IGP-M de novembro subiu 1,24 por cento e acumula 6,26 por cento em 12 meses. O número
fica colado nos 6,27 por cento do IGP-10 no ano, mas é coincidência de vizinhança, não o mesmo índice nem o
mesmo período. O que o gráfico mostra de útil é o comportamento da família. Os IGPs oscilam mais que a
inflação ao consumidor porque o atacado pesa 60 por cento e reage a câmbio e commodity. Foi esse pedaço que
aliviou em dezembro no IGP-10, e é ele que costuma virar o sinal primeiro, para cima e para baixo.</p>

<h2>O que muda para quem tem contrato</h2>
<p>IGP-10 quase não aparece em contrato de aluguel ou de serviço. Quem reajusta de verdade é o IGP-M, e em
menor escala o IGP-DI. O IGP-10 serve como leitura antecipada da família, porque fecha a coleta no dia 10 e
costuma antecipar o clima do IGP-M do mês, sem garantir o número dele.</p>
<ul>
<li><strong>Aluguel pelo IGP-M.</strong> Vale o acumulado de 12 meses do índice do contrato no aniversário, não o
IGP-10 de dezembro. Com o IGP-M acumulado até novembro em 6,26 por cento na nossa coleta, um aluguel de
2.000 reais iria a 2.125,20 reais.</li>
<li><strong>Aluguel pelo IPCA.</strong> Com o IPCA de 12 meses em 4,82 por cento até novembro, o mesmo aluguel de
2.000 reais iria a 2.096,40 reais. São 28,80 reais por mês de diferença entre os dois índices neste momento,
e a diferença muda todo mês.</li>
<li><strong>Contrato de empresa ligado a insumo.</strong> Para quem compra matéria-prima, o alívio do IPA-10 é a parte
relevante da notícia, porque o atacado é justamente o pedaço que os IGPs captam e o IPCA não vê.</li>
<li><strong>Orçamento da casa.</strong> Para a compra do mês, o número que importa aqui é o outro, alimentação a
2,01 por cento dentro do IPC-10. Desaceleração do índice geral não significa alívio na mesa em dezembro.</li>
</ul>
<p>A conta do seu caso sai na nossa <a href="../../reajuste/">calculadora de reajuste</a>, com as séries
coletadas do Banco Central, e o guia de índices explica por que IPCA, IGP-M, INPC e IGP-DI contam histórias
diferentes no mesmo mês.</p>
<p>Este texto é informativo e não é recomendação financeira nem orientação jurídica. Para reajustar um
contrato, confira o índice e o período escritos na cláusula.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/igp-m/">Indicador do IGP-M</a>
<a class="pill" href="../../indicadores/igp-di/">Indicador do IGP-DI</a>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../guias/ipca-igpm-inpc-igpdi/">Guia IPCA, IGP-M, INPC e IGP-DI</a>
<a class="pill" href="../../guias/reajuste-de-aluguel/">Guia do reajuste de aluguel</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Reuters. <a href="https://www.reuters.com/pt/economia/4GWHLQGWA5KBRBAU5HU6QQIK5M-2026-12-15/">IGP-10 sobe 0,65 por cento em dezembro e fecha ano com alta acumulada de 6,27 por cento, mostra FGV</a>, com IPA-10, IPC-10 e INCC-10 da divulgação da FGV IBRE. Publicado em 15 de dezembro de 2026.</li>
<li>Bolsa e Mercado. <a href="https://bolsaemercado.com.br/igp-10-registra-alta-de-065-em-dezembro-totalizando-627-de-aumento-em-2026/amp/">IGP-10 registra alta de 0,65 por cento em dezembro, totalizando 6,27 por cento de aumento em 2026</a>, com o detalhamento da alimentação dentro do IPC-10. Consultado em 15 de dezembro de 2026.</li>
<li>Banco Central do Brasil, SGS série 189, IGP-M variação mensal, e série 433, IPCA variação mensal, com dados da FGV IBRE e do IBGE. Valores e acumulados de 12 meses consultados na coleta do Observatório em 15 de dezembro de 2026.</li>
</ul>
<p class="mut">Quando o IGP-M de dezembro sair, este mesmo texto pode ser atualizado com o número do índice
que reajusta contrato e a data de revisão.</p>
"""


def corpo_cesta_ipca() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 16 de dezembro de 2026.</strong> O IBGE apresentou em 30 de novembro a nova estrutura de
ponderação do IPCA, feita com a Pesquisa de Orçamentos Familiares 2024-2025. Ela vale a partir do IPCA de
janeiro de 2027, divulgado em fevereiro. O índice de dezembro de 2026, divulgado em janeiro, ainda usa a
cesta atual.</p>
</div>

<figure class="foto">
<img src="foto-hospital.jpg" width="1200" height="675" fetchpriority="high"
alt="Fachada de vidro e tijolo da recepção de atendimento particular e convênio de um hospital em Cascavel, no Paraná"/>
<figcaption>Recepção de atendimento particular e convênio do CEONC, em Cascavel, no Paraná, em foto
ilustrativa. É a mensalidade desse tipo de plano que vira o maior peso da nova cesta do IPCA. Foto de
<a href="https://commons.wikimedia.org/wiki/File:CEONC_Hospital_do_C%C3%A2ncer_Cascavel.jpg">Maycon Corazza, via Wikimedia Commons</a>,
sob a licença <a href="https://creativecommons.org/licenses/by-sa/4.0">CC BY-SA 4.0</a>. A imagem foi
recortada para o formato da página.</figcaption>
</figure>

<p class="resposta">A partir de 2027, o item que mais pesa na inflação oficial deixa de ser a gasolina e passa
a ser o plano de saúde. O peso dele sobe de 3,63 para 5,95 por cento do IPCA, saindo do quinto para o
primeiro lugar. A gasolina cai de 5,08 para 4,97 por cento e fica em segundo. O aluguel residencial sobe de
3,85 para 4,64 por cento e segue em terceiro.</p>

<p>Isso não é só uma troca de ranking. Peso é o tamanho do empurrão que cada preço dá no índice. Quando o
peso do plano de saúde quase dobra, o mesmo reajuste de mensalidade passa a mover o IPCA bem mais do que move
hoje. E o IPCA é o índice que reajusta contrato de aluguel, mensalidade, serviço e título atrelado à
inflação. A régua continua com o mesmo nome, mas a sensibilidade dela muda.</p>

<h2>De onde vêm os pesos novos</h2>
<p>Os pesos saem da Pesquisa de Orçamentos Familiares, a POF, em que o IBGE pergunta às famílias como o
dinheiro é gasto. A edição 2024-2025 entrevistou 77.231 domicílios entre novembro de 2024 e dezembro de
2025. A cesta em uso hoje vem da POF 2017-2018 e vale desde janeiro de 2020. São sete anos de mudança de
hábito entrando de uma vez na conta.</p>
<p>A cesta também encolheu e mudou de conteúdo. O IPCA passa de 377 para 353 subitens, com entradas como
vacinas, acessórios para celular, tablets, energéticos e motocicletas usadas, e saídas como correios, plano
de telefonia fixa e artigos de armarinho. Cuiabá entra na cobertura, que passa de 16 para 17 áreas. Nos
grupos, a ordem do topo não muda. Transportes fica com 22,20 por cento, Alimentação e bebidas com 21,55 por
cento e Habitação com 15,03 por cento.</p>
<p>Um cuidado na leitura dos números. Os pesos divulgados são os da data de referência da pesquisa, maio de
2025, e o IBGE atualiza esses valores para dezembro de 2026 antes de eles entrarem no cálculo. Depois disso,
o peso de cada item ainda anda mês a mês, conforme os preços relativos se movem. Os 5,95 por cento são o
ponto de partida da estrutura nova, não um número congelado.</p>

<h2>A conta aberta, o mesmo reajuste empurrando mais</h2>
<p>A contribuição de um item para o IPCA do mês é o peso dele multiplicado pela variação de preço. Com os
pesos de referência das duas estruturas, a conta de um reajuste hipotético de 10 por cento fica assim.</p>
<ol>
<li>Plano de saúde subindo 10 por cento. Com o peso atual de 3,63 por cento, contribui com 0,363 ponto
percentual para o IPCA. Com o peso novo de 5,95 por cento, contribui com 0,595 ponto. São 0,232 ponto a mais
pelo mesmo reajuste.</li>
<li>Aluguel residencial subindo 10 por cento. A contribuição sai de 0,385 para 0,464 ponto percentual, um
empurrão 0,079 ponto maior.</li>
<li>Gasolina subindo 10 por cento. A contribuição cai de 0,508 para 0,497 ponto percentual. É o único dos
três que perde força, e perde pouco.</li>
</ol>
<p>Refeição fora de casa e energia elétrica residencial completam os cinco maiores pesos da cesta nova, com
4,30 e 3,99 por cento, contra 3,77 e 3,95 por cento na estrutura atual. Somados, os cinco itens respondem
por quase um quarto do índice inteiro.</p>
<p>Na prática, a inflação oficial fica mais sensível a reajuste de plano de saúde e a aluguel, que são preços
de serviço, mais persistentes, e um pouco menos sensível à gasolina, que oscila com câmbio e petróleo. Não
dá para dizer que o IPCA vai ficar maior ou menor por causa da troca, porque isso depende de quais preços
sobem em cada mês. Dá para dizer que a composição do número muda, e quem lê só o índice cheio vai enxergar
cada vez mais saúde e moradia dentro dele.</p>

<h2>A série mensal, no gráfico do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 433 do Banco Central, que é a variação mensal do IPCA. Ele se
atualiza sozinho a cada coleta. Quando o índice de janeiro de 2027 sair, já calculado com a cesta nova, o
ponto entra aqui sem ninguém precisar trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=433&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA mensal, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA, variação mensal em por cento, série 433 do SGS do Banco Central, com o IPCA calculado pelo
IBGE. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/ipca/">Indicador do IPCA</a>.</figcaption>
</figure>
<p>Na nossa coleta, o IPCA de novembro de 2026 subiu 0,36 por cento no mês e acumula 4,82 por cento em
12 meses, ainda com a cesta antiga. A troca de pesos não reescreve esse histórico. Ela muda a régua daqui
para a frente, e o acumulado de 12 meses de 2027 vai misturar meses das duas cestas até a virada completa.</p>

<h2>O que muda para quem tem contrato</h2>
<ul>
<li><strong>Contrato reajustado pelo IPCA.</strong> A cláusula não muda e ninguém precisa assinar nada. O que muda é o
conteúdo do índice aplicado no aniversário. Reajuste de 2027 em diante carrega a cesta nova dentro do
acumulado.</li>
<li><strong>Aluguel.</strong> Quem reajusta pelo IPCA passa a ter um índice em que o próprio aluguel pesa mais. Não é
circular a ponto de o seu aluguel corrigir a si mesmo, porque o peso é do aluguel médio das famílias
pesquisadas, mas a ligação entre moradia e inflação medida fica mais forte. Quem reajusta pelo IGP-M não é
afetado por esta troca, porque o IGP-M é outro índice, da FGV, com outra cesta.</li>
<li><strong>Plano de saúde.</strong> O reajuste da mensalidade continua seguindo a regra do contrato e da ANS, não o
IPCA. O efeito aqui é o contrário. É o plano que passa a empurrar mais a inflação oficial, e essa inflação
maior volta em outros reajustes atrelados ao IPCA.</li>
<li><strong>INPC.</strong> A cesta nova também vale para o INPC a partir de janeiro de 2027, e lá o aluguel segue como
maior peso, subindo de 5,27 para 6,60 por cento. Quem tem salário ou benefício corrigido pelo INPC sente a
troca pelo mesmo caminho.</li>
</ul>
<p>A conta do seu caso sai na nossa <a href="../../reajuste/">calculadora de reajuste</a>, com as séries
coletadas do Banco Central. E a notícia do Focus desta semana mostra o outro lado da mesma moeda, a projeção
de inflação para 2026 acima do teto da meta, ainda medida com a cesta que está saindo.</p>
<p>Este texto é informativo e não é recomendação financeira nem orientação jurídica. Para reajustar um
contrato, confira o índice e o período escritos na cláusula.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../guias/ipca-igpm-inpc-igpdi/">Guia IPCA, IGP-M, INPC e IGP-DI</a>
<a class="pill" href="../../guias/reajuste-de-aluguel/">Guia do reajuste de aluguel</a>
<a class="pill" href="../focus-ipca-2026-5-20-por-cento/">Notícia do Focus e do IPCA de 2026</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>IBGE, Agência de Notícias. <a href="https://agenciadenoticias.ibge.gov.br/agencia-noticias/2012-agencia-de-noticias/noticias/48806-com-inclusao-de-nova-area-ipca-e-inpc-atualizam-suas-cestas">Com inclusão de nova área, IPCA e INPC atualizam suas cestas</a>, com a apresentação das novas estruturas em 30 de novembro de 2026, a POF 2024-2025 e o calendário de implementação.</li>
<li>IBGE. <a href="https://biblioteca.ibge.gov.br/index.php/biblioteca-catalogo?view=detalhes&amp;id=2102370">Nota técnica 02/2026, atualização das estruturas de ponderação a partir da POF 2024-2025</a>, com os pesos de referência e a atualização para dezembro de 2026 antes da entrada em vigor.</li>
<li>UOL Economia. <a href="https://economia.uol.com.br/noticias/redacao/2026/11/30/pesos-ipca-2027.ghtm">Plano de saúde supera gasolina e vira item de maior peso no IPCA</a>, com os cinco maiores pesos nas duas estruturas. Publicado em 30 de novembro de 2026.</li>
<li>Banco Central do Brasil, SGS série 433, IPCA variação mensal, e série 13522, IPCA acumulado em 12 meses, com o IPCA calculado pelo IBGE. Valores de novembro de 2026 consultados na coleta do Observatório em 16 de dezembro de 2026.</li>
</ul>
<p class="mut">Quando o IPCA de janeiro de 2027 sair, já com a cesta nova, este mesmo texto pode ser
atualizado com o primeiro número da régua nova e a data de revisão.</p>
"""


def corpo_ptax_dezembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 17 de dezembro de 2026, depois do fechamento.</strong> O dólar comercial fechou a 5,6771
reais, queda de 1,72 por cento no dia. A PTAX de venda fechou a 5,7256 reais, queda de 0,75 por cento
sobre os 5,7691 reais de quarta. As duas caíram, mas não são a mesma régua, e é aí que muita manchete
confunde o leitor.</p>
</div>

<figure class="foto">
<img src="foto-dolar.jpg" width="1200" height="675" fetchpriority="high"
alt="Nota de um dólar sobre cédulas de várias moedas"/>
<figcaption>Nota de um dólar sobre cédulas de outras moedas. Foto de
<a href="https://www.pexels.com/photo/4025825/">Pratikxox, via Pexels</a>, sob a
<a href="https://www.pexels.com/license/">licença do Pexels</a>, que permite uso gratuito com crédito.</figcaption>
</figure>

<p class="resposta">O dólar caiu forte na quinta, mas o contrato não viu a queda inteira. O comercial,
que é o preço negociado no mercado até o fim da tarde, fechou a 5,6771 reais. A PTAX, que é a média das
consultas do Banco Central ao longo da manhã e sai no começo da tarde, fechou a 5,7256 reais. São 4,85
centavos de diferença por dólar entre a manchete e a taxa escrita em contrato.</p>

<p>A PTAX não é a cotação que pisca na tela da corretora. É a taxa de referência que o Banco Central
calcula todo dia útil a partir das consultas às instituições do mercado de câmbio, em quatro janelas entre
o fim da manhã e o começo da tarde. Quando o mercado cai depois disso, como caiu nesta quinta, o
fechamento comercial registra a queda cheia e a PTAX registra só a parte que já tinha acontecido de
manhã. É ela que aparece escrita em contrato de importação, fatura de serviço de fora, dívida em dólar e
cláusula de reajuste cambial.</p>

<h2>Comercial e PTAX, sem misturar as réguas</h2>
<ul>
<li><strong>Dólar comercial, 5,6771 reais, queda de 1,72 por cento.</strong> É o fechamento do mercado à vista no
fim da tarde de 17 de dezembro. Serve para ler o humor do dia e o preço de quem opera na hora, com a
margem de cada instituição por cima.</li>
<li><strong>PTAX de venda, 5,7256 reais, queda de 0,75 por cento.</strong> É a média oficial da manhã, publicada
pelo Banco Central no começo da tarde. Serve para contrato, fatura e reajuste que citam a PTAX pela data.</li>
<li><strong>A diferença, 4,85 centavos.</strong> Num compromisso de mil dólares, são 48,50 reais entre converter
pelo fechamento comercial e converter pela PTAX do mesmo dia. Quem lê só a manchete da queda de 1,72 por
cento e espera esse desconto no contrato vai encontrar uma conta menor.</li>
</ul>

<h2>A conta de dezembro continua positiva</h2>
<p>Os números abaixo são os da nossa coleta da série 1 do SGS do Banco Central, a PTAX de venda. A queda
de quinta aliviou o mês, mas não apagou a alta. De 5,5501 reais em 30 de novembro para 5,7256 reais em
17 de dezembro, dezembro ainda acumula alta de 3,16 por cento.</p>
<ol>
<li>30 de novembro, 5,5501 reais. É a base da conta do mês, depois de uma queda forte no fim de novembro.</li>
<li>15 de dezembro, 5,7868 reais. Foi a máxima de dezembro até aqui.</li>
<li>16 de dezembro, 5,7691 reais. Primeira queda depois da máxima, de 0,31 por cento.</li>
<li>17 de dezembro, 5,7256 reais. Queda de 0,75 por cento no dia na PTAX, contra 1,72 por cento no
comercial, porque a tarde ficou fora da média oficial.</li>
</ol>
<p>Um compromisso de mil dólares convertido pela PTAX de quarta custava 5.769,10 reais. Pela PTAX de
quinta, custa 5.725,60 reais. A economia é de 43,50 reais. Contra o fim de novembro, porém, o mesmo
compromisso ainda está 175,50 reais mais caro, porque saiu de 5.550,10 reais. É esse o tamanho prático
dos 3,16 por cento do mês.</p>
<p>Vale separar o dia do contexto. Novembro tinha batido 5,9708 reais em 23 de novembro, a máxima de 2026
na nossa série. O dólar de 17 de dezembro está abaixo desse pico e, no ano, a PTAX acumula alta de 4,06
por cento sobre os 5,5024 reais de 31 de dezembro de 2025.</p>

<h2>O gráfico, com dados do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 1 do Banco Central, a PTAX de venda, desde novembro de 2026.
Ele se atualiza sozinho a cada coleta, então os próximos fechamentos de dezembro entram aqui sem ninguém
precisar trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=1&amp;de=2026-11&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Dólar PTAX de venda, série histórica do Observatório de Taxas"></iframe>
<figcaption>Dólar PTAX de venda, em reais, série 1 do SGS do Banco Central. Gráfico vivo do Observatório
de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/dolar/">Indicador do dólar</a>.</figcaption>
</figure>
<p>No gráfico dá para ver o desenho do mês. A queda do fim de novembro, a subida de dezembro até o dia
15 e o alívio dos dois dias seguintes. Quem só olha a queda do dia perde esse contexto, e é o contexto
que diz se o fechamento do mês vai ser caro em relação ao mês anterior, que é a comparação que importa
para contrato.</p>

<h2>O que muda para quem tem compromisso em dólar</h2>
<ul>
<li><strong>Contrato com PTAX de fechamento mensal.</strong> O valor de dezembro só fecha no último dia útil do mês.
Se a taxa ficar perto do nível de 17 de dezembro, o reajuste sobre novembro fica na casa dos 3 por cento.
Confira a cláusula, porque há contrato que usa a PTAX do dia do vencimento, a média do mês ou a taxa de
compra, que é a série 10813 e fecha um pouco abaixo da de venda.</li>
<li><strong>Fatura e serviço de fora.</strong> Assinatura, nuvem, software e fornecedor estrangeiro cobrados em dólar
entram no cartão ou no boleto pela taxa do dia da conversão, que costuma acompanhar a PTAX com margem do
banco. Dezembro mais caro aparece direto na fatura de janeiro.</li>
<li><strong>Quem recebe em dólar.</strong> O outro lado também existe. Freelancer, exportador e quem tem receita em
dólar converte pelo nível novo e recebe mais reais pelo mesmo valor. A PTAX de fechamento é a referência
mais comum nesses contratos.</li>
<li><strong>Viagem e compra planejada.</strong> A PTAX não é a taxa da casa de câmbio, que tem margem e IOF por cima,
mas ela é o piso de referência. Com a referência ainda subindo 3,16 por cento no mês, o dólar turismo
segue mais caro que no fim de novembro, mesmo depois da queda de quinta.</li>
</ul>
<p>Este texto é informativo e não é recomendação de investimento nem previsão de câmbio. Ninguém sabe
onde a PTAX fecha dezembro, e a conta aqui é só a do que já aconteceu até 17 de dezembro, com fonte e
data. Para o seu caso, confira qual taxa e qual data estão escritas no contrato.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/dolar/">Indicador do dólar PTAX</a>
<a class="pill" href="../../indicadores/dolar-compra/">Dólar PTAX de compra</a>
<a class="pill" href="../../guias/dolar-ptax/">Guia do dólar PTAX</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Banco Central do Brasil, SGS série 1, dólar PTAX de venda, fechamentos diários de novembro e dezembro
de 2026 consultados na coleta do Observatório em 17 de dezembro de 2026. Queda do dia e alta do mês
calculadas sobre esses fechamentos.</li>
<li>Fechamento do dólar comercial de 17 de dezembro de 2026, 5,6771 reais e queda de 1,72 por cento,
conferido em mais de uma cobertura do fechamento do mercado no mesmo dia. O comercial não é série
coletada pelo Observatório, e por isso o gráfico abaixo mostra a PTAX, que é a série da casa.</li>
<li>Banco Central do Brasil. <a href="https://www.bcb.gov.br/estabilidadefinanceira/historicocotacoes">Histórico de cotações e taxas de câmbio</a>, com a definição da PTAX e das consultas diárias às instituições do mercado.</li>
<li>Foto de <a href="https://www.pexels.com/photo/4025825/">Pratikxox, via Pexels</a>, sob a
<a href="https://www.pexels.com/license/">licença do Pexels</a>.</li>
</ul>
<p class="mut">Quando dezembro fechar, este mesmo texto pode ser atualizado com a PTAX do último dia útil
do mês, a variação mensal definitiva e a data de revisão.</p>
"""


def corpo_escala_5x2() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 16 de dezembro de 2026.</strong> A primeira etapa da escala 5x2 começou a valer hoje. A jornada
normal máxima caiu de 44 para 42 horas semanais, com dois dias de repouso semanal remunerado e sem redução de
salário. A regra vem da Emenda Constitucional 141 de 2026. O STF manteve o cronograma no julgamento encerrado
em 15 de dezembro, sem acolher o adiamento pedido por confederações patronais. A segunda etapa, de 40 horas
semanais, está marcada para 16 de dezembro de 2027.</p>
</div>

<figure class="foto">
<img src="foto-relogio.jpg" width="1200" height="675" fetchpriority="high"
alt="Pessoa segurando um relógio de parede grande na frente do rosto"/>
<figcaption>Pessoa segurando um relógio de parede. Foto de
<a href="https://www.pexels.com/photo/the-hand-of-time-27726018/">Meshack Emmanuel Kazanshyi, via Pexels</a>,
sob a <a href="https://www.pexels.com/license/">licença do Pexels</a>, que permite uso gratuito com crédito.</figcaption>
</figure>

<p class="resposta">O salário do mês não muda, mas o preço da hora muda. Quem ganha o salário mínimo de
1.621 reais e trabalhava na jornada de 44 horas tinha a hora calculada pelo divisor 220, a 7,37 reais.
Na jornada de 42 horas, o divisor passa a 210 e a mesma hora vale 7,72 reais. É uma alta de 4,76 por cento
no valor da hora, sem nenhum real a mais no salário do mês. Quando a jornada cair para 40 horas, em dezembro
de 2027, o divisor vai a 200 e a hora do mesmo piso vale 8,11 reais.</p>

<p>Essa é a conta que interessa aqui no Observatório. A discussão sobre a escala costuma parar no número de
dias de folga. Só que a jornada menor com salário preservado mexe numa régua que aparece em todo contracheque,
que é o salário-hora. É dele que saem a hora extra, o adicional noturno, o desconto de falta e o preço de
contrato cobrado por hora. Se a régua muda, todas essas contas mudam junto.</p>

<h2>O que mudou, e o que é lei, decreto e decisão</h2>
<p>Vale separar as peças, porque elas têm donos diferentes.</p>
<ul>
<li><strong>A emenda.</strong> A Emenda Constitucional 141, de 16 de outubro de 2026, alterou o artigo 7º da
Constituição. A jornada normal passa a ser de até 40 horas semanais, com dois dias de repouso semanal
remunerado, sem redução salarial. A transição é em duas etapas: 42 horas a partir de 16 de dezembro de 2026
e 40 horas a partir de 16 de dezembro de 2027.</li>
<li><strong>O decreto e a portaria.</strong> O Decreto 13.173, de 19 de novembro de 2026, regulamentou a emenda e fixou
o divisor do salário-hora: 210 na jornada de 42 horas e 200 na de 40 horas, prevalecendo sempre o divisor
menor, mais favorável ao empregado, quando houver lei, norma coletiva ou contrato com jornada menor. A
Portaria MTE 2.041 detalhou a aplicação.</li>
<li><strong>A decisão do STF.</strong> Quatro ações diretas, as ADIs 8.041, 8.042, 8.051 e 8.052, questionavam a
transição e a regulamentação. O relator, ministro Flávio Dino, já tinha mantido o cronograma em liminar de
12 de novembro. No julgamento de mérito em plenário virtual, encerrado em 15 de dezembro, o tribunal manteve
o início em 16 de dezembro. Na data de início, o placar divulgado foi de 8 votos a 2 contra o adiamento.</li>
<li><strong>A distribuição em cinco dias.</strong> Cinco dias de 8 horas somam 40 horas, não 42. Para fechar a conta
na transição, a decisão admite, onde não havia acordo ou convenção coletiva firmados até 15 de dezembro de
2026, distribuir as 42 horas em cinco dias de até 8 horas e 24 minutos, sem adicional de hora extra só pelos
24 minutos que passam da oitava hora. Essa possibilidade vale até 15 de dezembro de 2027, a véspera da etapa
de 40 horas.</li>
</ul>
<p>Também ficaram prazos de adaptação. Sindicatos e empregadores têm 90 dias, contados de 16 de dezembro,
para renegociar contrapartidas previstas em acordos e convenções que foram fechados pensando na jornada
antiga. E o STF deu 180 dias para o Congresso regulamentar os regimes diferenciados de trabalho. O acórdão
completo ainda será publicado, e é ele que fecha os detalhes de cada ponto.</p>

<h2>A conta do valor da hora, com o salário mínimo da nossa coleta</h2>
<p>A premissa é simples e está declarada. Salário mensal dividido pelo divisor da jornada. Até ontem, jornada
de 44 horas e divisor 220. De hoje até 15 de dezembro de 2027, jornada de 42 horas e divisor 210. A partir de
16 de dezembro de 2027, jornada de 40 horas e divisor 200. O salário mínimo usado é o da série 1619 do Banco
Central, coletada pelo Observatório: 1.621 reais em 2026.</p>
<ol>
<li><strong>Jornada de 44 horas.</strong> 1.621 dividido por 220 dá 7,3682 reais por hora, que arredondamos para
7,37 reais.</li>
<li><strong>Jornada de 42 horas, a de agora.</strong> 1.621 dividido por 210 dá 7,7190 reais por hora, ou 7,72 reais.
A alta sobre a hora antiga é de 4,76 por cento, que é exatamente a razão entre os divisores, 220 sobre 210.</li>
<li><strong>Jornada de 40 horas, a de dezembro de 2027.</strong> 1.621 dividido por 200 dá 8,1050 reais por hora, ou
8,11 reais. Sobre a hora de agora, a alta é de 5 por cento. Sobre a hora da jornada de 44, é de 10 por cento.</li>
</ol>
<p>Repare que a conta não depende do salário mínimo. Qualquer salário mensal preservado tem a hora reajustada
pelos mesmos 4,76 por cento agora e 10 por cento no fim da transição, desde que a jornada da pessoa seja a
jornada máxima de cada etapa. Quem já trabalhava 40 horas ou menos, com divisor menor já aplicado, não tem
essa mudança de régua. E quem tem divisor menor garantido em norma coletiva continua com o divisor menor,
porque a regra manda prevalecer o mais favorável.</p>

<h2>Onde a hora mais cara aparece</h2>
<ul>
<li><strong>Hora extra de 50 por cento.</strong> No salário mínimo, a hora extra sai de 11,05 reais na jornada de 44
horas para 11,58 reais na de 42, e vai a 12,16 reais na de 40. Dez horas extras no mês passam de 110,52 para
115,79 reais, e depois para 121,58 reais, com o mesmo salário base. Quem faz hora extra com frequência sente
a mudança já no contracheque de dezembro, que é mês partido: até 15 de dezembro valem as regras antigas, de
16 em diante as novas.</li>
<li><strong>Adicional noturno.</strong> O adicional urbano é de 20 por cento sobre a hora normal. No piso, ele sai de
1,47 real por hora noturna para 1,54 real agora, e 1,62 real na jornada de 40 horas. A hora noturna completa,
com o adicional, vai de 8,84 para 9,26 reais, e depois para 9,73 reais. As regras próprias da hora noturna
reduzida continuam valendo por cima dessa base.</li>
<li><strong>Falta e desconto.</strong> A mesma régua vale para o outro lado. Um dia de falta descontado pelo valor do
dia fica mais caro na jornada menor, porque o dia passa a concentrar mais valor. A conta exata depende de
como a empresa apura o desconto, mas a direção é essa.</li>
<li><strong>Contrato por hora.</strong> Serviço cobrado por hora com referência no salário mínimo ou em piso da
categoria precisa ser recalculado. Um pacote de 20 horas mensais precificado pela hora do mínimo sai de
147,36 para 154,38 reais, e vai a 162,10 reais na etapa de 40 horas. Contrato fechado com valor de hora
antigo e sem cláusula de reajuste fica defasado em relação ao custo de quem executa.</li>
</ul>

<h2>Jornada e salário são ganhos diferentes</h2>
<p>Em janeiro entra outra mudança, que não tem nada a ver com a escala. A conta de valorização do salário
mínimo fechou em 1.743 reais para 2027, alta de 7,53 por cento sobre os 1.621 reais, e o Decreto 13.219, de
23 de dezembro de 2026, oficializou o piso nesse valor. Nós abrimos essa conta em outro texto, com o INPC
de 4,89 por cento e o ganho real de 2,5 por cento.</p>
<p>Com o piso oficializado em 1.743 reais, os dois efeitos se somam na hora. O piso novo na jornada de 42 horas
dá 1.743 dividido por 210, que é 8,30 reais por hora. Comparado com os 7,37 reais de hoje na jornada antiga,
é uma alta de 12,65 por cento no valor da hora em menos de um mês. Desses, 7,53 por cento vêm do salário
maior e 4,76 por cento vêm da jornada menor. Separar as duas origens importa para não atribuir à escala o
que é reajuste de piso, nem ao piso o que é mudança de jornada.</p>
<p>Também vale separar ganho nominal de ganho acima da inflação. O INPC de 12 meses até novembro foi de
4,89 por cento, na nossa coleta da série 188. A alta de 4,76 por cento no valor da hora pela jornada, sozinha,
fica um pouco abaixo dessa inflação. É ganho de tempo e de preço da hora, não é reposição de poder de compra
do salário do mês, que continua o mesmo até o piso novo entrar.</p>

<h2>A série histórica, no gráfico do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 1619 do Banco Central, o salário mínimo nacional em reais, desde
2020. Ele se atualiza sozinho a cada coleta. Quando a série registrar o valor novo, o degrau aparece aqui
sem ninguém precisar trocar a imagem, e a conta da hora de 8,30 reais é a conta vigente a partir de janeiro.</p>
<figure class="embed">
<iframe src="../../embed.html?s=1619&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Salário mínimo nacional, série histórica do Observatório de Taxas"></iframe>
<figcaption>Salário mínimo nacional em reais, série 1619 do SGS do Banco Central. Gráfico vivo do Observatório
de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/salario-minimo/">Salário mínimo</a>.</figcaption>
</figure>

<h2>O que ainda depende de negociação e regulamentação</h2>
<p>A regra geral está valendo, mas a aplicação tem bordas que ainda serão fechadas. Os regimes diferenciados,
como turnos ininterruptos de revezamento e a escala 12 por 36, dependem de negociação coletiva e da
regulamentação que o Congresso tem 180 dias para fazer. As contrapartidas dos acordos vigentes entram na
janela de renegociação de 90 dias. E o acórdão do STF, quando publicado, é o texto que confirma cada detalhe
da transição, inclusive a distribuição de 8 horas e 24 minutos.</p>
<p>Este texto é informativo e não é orientação jurídica ou trabalhista, nem opinião sobre a decisão. Para
escala, folha de pagamento ou contrato, confira a norma coletiva da sua categoria e a regra do seu caso.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/salario-minimo/">Indicador do salário mínimo</a>
<a class="pill" href="../../noticias/salario-minimo-2027-1743-reais/">Salário mínimo de 2027, a conta dos 1.743 reais</a>
<a class="pill" href="../../indicadores/inpc/">Indicador do INPC</a>
<a class="pill" href="../../qual-o-salario-minimo-hoje/">Qual o salário mínimo hoje</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Supremo Tribunal Federal. <a href="https://noticias.stf.jus.br/postsnoticias/stf-mantem-regra-de-transicao-para-implementacao-da-jornada-5x2/">STF mantém regra de transição para implementação da jornada 5x2</a>, liminar do ministro Flávio Dino nas ADIs 8.041 e 8.042, com a distribuição em cinco dias de até 8 horas e 24 minutos até 15 de dezembro de 2027. Publicado em 12 de novembro de 2026.</li>
<li>Supremo Tribunal Federal. <a href="https://noticias.stf.jus.br/postsnoticias/stf-requisita-informacoes-do-governo-federal-sobre-regulamentacao-da-escala-5x2/">STF requisita informações do governo federal sobre regulamentação da escala 5x2</a>, com o Decreto 13.173 de 2026, a Portaria MTE 2.041 de 2026 e o julgamento conjunto das quatro ações. Publicado em 26 de novembro de 2026.</li>
<li>Presidência da República. <a href="https://portaldalegislacao.presidencia.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13173.htm">Decreto 13.173, de 19 de novembro de 2026</a>, artigo 5º, com o divisor 210 na jornada de 42 horas e o divisor 200 na de 40 horas, prevalecendo o mais favorável ao empregado.</li>
<li>Banco Central do Brasil, SGS série 1619, salário mínimo nacional de 1.621 reais, e série 188, INPC variação mensal calculado pelo IBGE, com 4,89 por cento em 12 meses até novembro. Valores consultados na coleta do Observatório em 16 de dezembro de 2026. A conta do piso de 2027, de 1.743 reais oficializado pelo Decreto 13.219, de 23 de dezembro de 2026, está no texto do salário mínimo linkado acima.</li>
<li>Foto de <a href="https://www.pexels.com/photo/the-hand-of-time-27726018/">Meshack Emmanuel Kazanshyi, via Pexels</a>, sob a <a href="https://www.pexels.com/license/">licença do Pexels</a>.</li>
</ul>
<p class="mut">Texto atualizado em 24 de dezembro de 2026 com a oficialização do piso de 2027 pelo Decreto
13.219. Quando o acórdão do STF for publicado, este mesmo texto será atualizado com o que mudar na conta e
a data de revisão.</p>
"""


def corpo_ipc_s_dezembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 23 de dezembro de 2026.</strong> A FGV IBRE divulgou hoje a terceira quadrissemana de
dezembro do IPC-S, o Índice de Preços ao Consumidor Semanal, com alta de 0,82 por cento. A leitura anterior,
de 16 de dezembro, era de 0,76 por cento, e este texto foi atualizado com o número novo no mesmo endereço.
Ainda não é o fechamento de dezembro. A próxima leitura é o fechamento do mês, e este mesmo texto será
atualizado de novo nessa data.</p>
</div>

<figure class="foto">
<img src="foto-energia.jpg" width="1200" height="675" fetchpriority="high"
alt="Torres de transmissão de energia elétrica ao pôr do sol"/>
<figcaption>Torres de transmissão de energia elétrica ao pôr do sol. Foto de
<a href="https://www.pexels.com/photo/silhouette-of-electric-towers-during-sunset-3829454/">Pok Rie, via Pexels</a>,
sob a <a href="https://www.pexels.com/license/">licença do Pexels</a>, que permite uso gratuito com crédito.</figcaption>
</figure>

<p class="resposta">A inflação semanal acelerou de novo pelo lado da conta de luz. O IPC-S subiu
0,82 por cento na terceira quadrissemana de dezembro, depois de 0,76 por cento na segunda e 0,66 por cento
na primeira, e passou a acumular 4,91 por cento em 12 meses, contra 4,85 por cento na leitura anterior.
Quem puxou foi o grupo Habitação, que saiu de 1,12 para 1,46 por cento. Dentro dele, a tarifa de
eletricidade residencial acelerou de 5,54 para 6,68 por cento e seguiu como a maior influência de alta do
índice inteiro.</p>

<p>Vale ler o número com o calendário na mão, porque o nome engana. Apesar de se chamar semanal, o IPC-S não
mede a inflação de sete dias. Cada leitura compara os preços coletados numa janela móvel de cerca de 30 dias
com os da janela anterior. Nesta divulgação, a FGV comparou os preços coletados até 22 de dezembro com os da
janela encerrada em 22 de novembro. Os 0,82 por cento são a variação dessa janela de um mês, atualizada toda
semana. Também não são o fechamento de dezembro, que só aparece quando a coleta atravessar o mês inteiro.</p>

<h2>Cinco grupos aceleraram, e a mesa continuou cara</h2>
<p>A aceleração não ficou só na Habitação. Cinco dos oito grupos pesquisados subiram mais rápido que na
leitura anterior, o que mostra pressão espalhada, e não um item isolado fazendo o índice inteiro.</p>
<ul>
<li><strong>Habitação.</strong> De 1,12 para 1,46 por cento, a maior aceleração entre os grupos e de novo a
maior contribuição para o resultado geral.</li>
<li><strong>Educação, Leitura e Recreação.</strong> De 0,73 para 0,83 por cento.</li>
<li><strong>Vestuário.</strong> De 0,15 para 0,36 por cento.</li>
<li><strong>Transportes.</strong> De 0,06 para 0,20 por cento.</li>
<li><strong>Saúde e Cuidados Pessoais.</strong> De 0,01 para 0,13 por cento.</li>
</ul>
<p>Do outro lado, dois grupos perderam força e um ficou no mesmo lugar. Despesas Diversas saiu de 0,08 para
0,06 por cento e Comunicação repetiu 0,01 por cento. O caso que pede atenção é a Alimentação. Ela
desacelerou de 1,94 para 1,59 por cento, mas continua sendo a maior taxa entre os oito grupos. Desacelerar
de um nível muito alto não é ficar barato. É continuar subindo forte, um pouco menos forte que na janela
anterior.</p>
<p>Também vale separar taxa de contribuição, porque as duas coisas aparecem misturadas na leitura rápida. A
Alimentação tem a maior taxa, 1,59 por cento. A Habitação deu a maior contribuição, porque contribuição é a
taxa multiplicada pelo peso do grupo no orçamento das famílias pesquisadas. Um grupo com taxa menor e peso
grande pode empurrar o índice mais que um grupo com taxa alta e peso pequeno. Foi o que aconteceu aqui.</p>

<h2>Os itens que mais puxaram para cima</h2>
<p>Segundo a FGV, as maiores influências de alta seguem sendo a tarifa de eletricidade residencial, o
tomate, a passagem aérea, a cebola e a batata-inglesa. A lista mistura dois comportamentos diferentes.</p>
<ul>
<li><strong>Tarifa de eletricidade residencial.</strong> De 5,54 para 6,68 por cento. Acelerou pela segunda
leitura seguida e continua como a maior influência do índice.</li>
<li><strong>Tomate.</strong> De 30,65 para 18,07 por cento. Desacelerou bastante e mesmo assim segue entre as
maiores influências, porque uma alta de 18,07 por cento continua sendo uma alta enorme.</li>
<li><strong>Passagem aérea.</strong> De 6,30 para 8,77 por cento, em plena temporada de fim de ano.</li>
<li><strong>Cebola.</strong> De 19,29 para 14,69 por cento, ainda em ritmo alto.</li>
<li><strong>Batata-inglesa.</strong> De 9,72 para 10,62 por cento, acelerando.</li>
</ul>
<p>O tomate e a cebola mostram por que influência não é sinônimo de aceleração. Um item pode estar subindo
menos que antes e continuar puxando o índice para cima, se a taxa dele seguir alta. E o contrário também
vale. Item que acelera de uma taxa pequena pode aparecer pouco no resultado. Quem lê só a lista de maiores
altas perde essa diferença.</p>

<h2>A conta na fatura de luz, com as premissas abertas</h2>
<p>O que uma alta de 6,68 por cento na tarifa faz com a conta de uma casa? A conta ilustrativa abaixo aplica
esse percentual sobre o valor inteiro da fatura, só para dar a ordem de grandeza.</p>
<ol>
<li>Conta de 200 reais. Alta de 13,36 reais, para 213,36 reais.</li>
<li>Conta de 300 reais. Alta de 20,04 reais, para 320,04 reais.</li>
<li>Conta de 500 reais. Alta de 33,40 reais, para 533,40 reais.</li>
</ol>
<p>As premissas importam mais que os centavos. Essa conta supõe que a fatura inteira acompanha a tarifa, com
o mesmo consumo em quilowatt-hora, e ignora tudo o que na fatura real não segue a tarifa, como a taxa de
iluminação pública e outros encargos municipais. Na prática, o efeito sobre o valor final tende a ser um
pouco menor que o da simulação, porque nem toda a fatura é tarifa de energia.</p>
<p>E há um cuidado ainda maior. Os 6,68 por cento são a variação do item na janela de coleta da FGV, que
mistura capitais e distribuidoras com datas próprias de reajuste. Isso não significa que a sua próxima
fatura vá subir 6,68 por cento, nem que toda conta do país tenha subido isso. Significa que, no retrato das
sete capitais pesquisadas, o preço da eletricidade residencial ficou 6,68 por cento acima do retrato do mês
anterior. Para saber o que muda na sua casa, o que vale é o reajuste da sua distribuidora, a bandeira
tarifária do mês e o seu consumo.</p>

<h2>O gráfico do próprio site, e por que ele é do IPCA</h2>
<p>O Observatório não coleta o IPC-S entre as suas séries, então não vamos fingir uma série que não temos. O
gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, com a série 433 do Banco Central, que é a variação mensal do IPCA, desde 2023. Ele
se atualiza sozinho a cada coleta.</p>
<figure class="embed">
<iframe src="../../embed.html?s=433&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA mensal, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA, variação mensal em por cento, série 433 do SGS do Banco Central, com o IPCA calculado pelo
IBGE. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/ipca/">Indicador do IPCA</a>.</figcaption>
</figure>
<p>A comparação entre os índices pede separar período e metodologia, porque os números de 12 meses estão
perto e isso convida à confusão. O IPC-S acumula 4,91 por cento em 12 meses na janela encerrada em
22 de dezembro. Na nossa coleta, o IPCA de novembro subiu 0,36 por cento no mês e acumula 4,82 por cento em
12 meses. E hoje o IBGE divulgou o IPCA-15 de dezembro, a prévia oficial, com 0,67 por cento no mês e
5,08 por cento no ano, como mostramos na <a href="../ipca-15-dezembro-2026-fecha-2026-em-5-08/">notícia da
prévia</a>. São três retratos diferentes do mesmo fim de ano. O IPC-S é da FGV, acompanha famílias com renda
de 1 a 33 salários mínimos em sete capitais, Belo Horizonte, Brasília, Porto Alegre, Recife, Rio de Janeiro,
Salvador e São Paulo, e anda em janela móvel semanal. O IPCA é do IBGE, é a inflação oficial do país, fecha o
mês cheio e tem outra cesta e outra cobertura. Os 0,82 por cento da janela do IPC-S e os 0,36 por cento do
IPCA de novembro não são duas medidas do mesmo mês. Um é o retrato mais recente, o outro é o mês fechado mais
recente.</p>
<p>Usados do jeito certo, os índices se completam. O IPC-S funciona como termômetro rápido, porque sai toda
semana e mostra para onde os preços estão indo antes do fechamento do mês. O IPCA é o número que vale para a
meta de inflação e para a maioria dos contratos. Quem troca um pelo outro na hora de reajustar um valor está
usando a régua errada, por mais parecidos que os acumulados pareçam nesta semana.</p>

<h2>A ligação com a nova cesta do IPCA de 2027</h2>
<p>Tem um ponto de contato direto entre esta notícia e a troca de cesta do IPCA que explicamos nesta semana.
Na estrutura nova, que vale a partir do IPCA de janeiro de 2027, o peso da energia elétrica residencial quase
não muda. Sai de 3,95 para 3,99 por cento do índice. Quem vira o maior peso é o plano de saúde, que salta de
3,63 para 5,95 por cento.</p>
<p>A conta mostra o tamanho disso. Se a energia elétrica subisse 6,68 por cento dentro do IPCA, a
contribuição dela seria de 0,264 ponto percentual com o peso atual e de 0,267 ponto com o peso novo. A
diferença é de 0,003 ponto, praticamente nada. Ou seja, a conta de luz continua pesando no bolso e na
inflação do mesmo jeito que hoje. O que muda em 2027 é a força do plano de saúde sobre o índice, não a da
energia. Quem quiser a conta completa da cesta nova pode ler o texto linkado abaixo.</p>

<h2>O que observar nas próximas leituras</h2>
<p>A próxima divulgação do IPC-S é o fechamento de dezembro. Ela mostra se a tarifa de eletricidade continua
acelerando ou se o salto destas janelas foi a entrada de reajustes pontuais no retrato. Também vale olhar a
Alimentação. Se ela seguir acima de 1,5 por cento na janela, a pressão sobre a compra do mês continua,
mesmo com a desaceleração registrada agora. E o IPCA de dezembro, divulgado em janeiro, fecha a conta
oficial do ano e diz quanto dessa pressão semanal apareceu no mês cheio.</p>
<p>Para o orçamento da casa, a leitura prática é simples. Energia e comida estão subindo bem acima da
inflação média neste fim de ano, e são justamente os gastos que ninguém corta de um mês para o outro. Para
contrato, nada muda por causa do IPC-S. Vale o índice escrito na cláusula, que na maioria dos casos é o IPCA
ou o IGP-M, e a nossa <a href="../../reajuste/">calculadora de reajuste</a> faz essa conta com as séries
coletadas.</p>
<p>Este texto é informativo e não é recomendação financeira nem previsão de inflação. Os números têm data
porque a próxima leitura pode mudar o retrato.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>
<a class="pill" href="../ipca-15-dezembro-2026-fecha-2026-em-5-08/">IPCA-15 de dezembro</a>
<a class="pill" href="../nova-cesta-ipca-2027-plano-de-saude-maior-peso/">Nova cesta do IPCA de 2027</a>
<a class="pill" href="../igp-10-dezembro-2026-atacado-alivia-consumo-nao/">IGP-10 de dezembro</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../guias/ipca-igpm-inpc-igpdi/">Guia IPCA, IGP-M, INPC e IGP-DI</a>
<a class="pill" href="../../guias/reajuste-de-aluguel/">Guia do reajuste de aluguel</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>FGV IBRE, Índice de Preços ao Consumidor Semanal, terceira quadrissemana de dezembro de 2026, divulgado
em 23 de dezembro de 2026, com coleta até 22 de dezembro, os oito grupos, as maiores influências e o
acumulado de 4,91 por cento em 12 meses. A leitura anterior, da segunda quadrissemana, foi tratada na
primeira versão deste texto, de 16 de dezembro de 2026.</li>
<li>UOL Economia. <a href="https://economia.uol.com.br/noticias/redacao/2026/12/23/inflacao-sobe-082-em-dezembro-com-habitacao-a-frente.ghtm">Inflação medida pela FGV sobe 0,82 por cento em dezembro, puxada por Habitação</a>, com os oito grupos da divulgação da FGV IBRE de 23 de dezembro de 2026.</li>
<li>IBGE, Agência de Notícias. <a href="https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/49166-o-ipca-15-e-de-0-67-em-dezembro">O IPCA-15 é de 0,67 por cento em dezembro</a>, com a prévia da inflação oficial divulgada em 23 de dezembro de 2026 e tratada na notícia linkada acima.</li>
<li>IBGE, Agência de Notícias. <a href="https://agenciadenoticias.ibge.gov.br/agencia-noticias/2012-agencia-de-noticias/noticias/48806-com-inclusao-de-nova-area-ipca-e-inpc-atualizam-suas-cestas">Com inclusão de nova área, IPCA e INPC atualizam suas cestas</a>, com os pesos da estrutura que vale a partir de janeiro de 2027. A conta completa está na notícia da cesta nova linkada acima.</li>
<li>Banco Central do Brasil, SGS série 433, IPCA variação mensal, e série 13522, IPCA acumulado em 12 meses,
com o IPCA calculado pelo IBGE. Valores de novembro de 2026 consultados na coleta do Observatório em
23 de dezembro de 2026.</li>
<li>Foto de <a href="https://www.pexels.com/photo/silhouette-of-electric-towers-during-sunset-3829454/">Pok Rie, via Pexels</a>, sob a <a href="https://www.pexels.com/license/">licença do Pexels</a>.</li>
</ul>
<p class="mut">Quando o fechamento de dezembro sair, este mesmo texto será atualizado com o número novo, a
situação datada e a data de revisão, no mesmo endereço.</p>
"""


def corpo_rpm_dezembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 17 de dezembro de 2026.</strong> O Banco Central divulgou o Relatório de Política Monetária
de dezembro de 2026, com corte de informações da reunião do Copom de 8 e 9 de dezembro. O IPCA cheio de
novembro ficou fora desse corte, e o relatório trabalhou com o IPCA-15 de novembro, de 4,64 por cento em
12 meses. Projeção não é resultado. Quando o próximo relatório sair, este mesmo texto será atualizado no
mesmo endereço, com a situação datada e a data de revisão novas.</p>
</div>

<figure class="foto">
<img src="foto-brasilia.jpg" width="1200" height="675" fetchpriority="high"
alt="Congresso Nacional em Brasília sob céu azul com nuvens"/>
<figcaption>Congresso Nacional em Brasília, em foto ilustrativa. Não é a sede do Banco Central. Foto de
<a href="https://www.pexels.com/photo/30179016/">João Pavese, via Pexels</a>,
sob a <a href="https://www.pexels.com/license/">licença do Pexels</a>, que permite uso gratuito com crédito.</figcaption>
</figure>

<p class="resposta">O Banco Central piorou bastante o retrato de 2027. No cenário de referência do
Relatório de Política Monetária de dezembro, o IPCA de 12 meses termina 2027 em 5,1 por cento, bem acima
dos 3,9 por cento projetados em setembro e acima do teto de 4,5 por cento da meta. A revisão foi de
1,2 ponto percentual em um trimestre. Ao mesmo tempo, a projeção de crescimento do PIB de 2027 caiu pela
metade, de 1,4 para 0,7 por cento. É inflação mais alta com economia crescendo menos, e com juro alto por
mais tempo no caminho.</p>

<p>Vale separar três coisas que costumam virar uma só na leitura rápida. O número medido é o IPCA que já
saiu. Na nossa coleta, o IPCA de novembro subiu 0,36 por cento no mês e acumula 4,82 por cento em
12 meses, depois de 4,22 por cento em agosto, 4,58 por cento em setembro e 4,63 por cento em outubro. São
três meses seguidos acima do teto de 4,5 por cento. O número projetado pelo Banco Central é o 5,1 por
cento do fim de 2027. E o número do mercado, na mediana do Focus incorporada ao relatório, é IPCA de
5,18 por cento em 2026 e de 5,32 por cento em 2027. Medido, projeção do Banco Central e projeção do
mercado são réguas diferentes, com datas diferentes.</p>

<h2>A trajetória da inflação no cenário do Banco Central</h2>
<p>A meta de inflação é de 3 por cento, com intervalo de tolerância de 1,5 a 4,5 por cento. No cenário de
referência, o IPCA de 12 meses fecha o quarto trimestre de 2026 em 5,5 por cento, acima dos 5,2 por cento
projetados em setembro. Em 2027, a trajetória trimestral fica em 5,8 por cento no primeiro trimestre,
5,6 por cento no segundo, 5,7 por cento no terceiro e 5,1 por cento no quarto. Ou seja, o ano inteiro de
2027 passa acima do teto nesse cenário.</p>
<p>A volta ao intervalo só aparece no primeiro trimestre de 2028, com 4,1 por cento. No segundo trimestre
de 2028, que é o horizonte relevante da política monetária neste relatório, a projeção é de 3,6 por
cento, contra 3,1 por cento no relatório de setembro. Depois vêm 3,4 por cento no quarto trimestre de
2028 e 3,2 por cento no segundo trimestre de 2029. Esse último número continua acima do centro da meta,
que é 3 por cento. Então o relatório não mostra retorno ao centro dentro do horizonte publicado. Mostra
uma descida lenta, ainda acima do centro no fim do caminho.</p>
<p>Por dentro do índice, a piora também é espalhada. Os preços livres de 2027 foram de 4,1 para 5,2 por
cento, e os preços administrados de 3,5 para 4,9 por cento. Para 2026, o cenário traz preços livres de
5,7 por cento e administrados de 4,8 por cento. Não é um item sozinho empurrando a projeção. É o conjunto
subindo.</p>

<h2>A chance de ficar acima do teto, com a ressalva do próprio Banco Central</h2>
<p>O relatório também publica a probabilidade de a inflação de 12 meses ficar acima do teto. Para dezembro
de 2026, ela é de 100 por cento. Para dezembro de 2027, subiu para 67 por cento, contra 33 por cento em
setembro. Para junho de 2028, é de 26 por cento, e para dezembro de 2028, de 21 por cento.</p>
<p>Tem uma ressalva importante, feita pelo próprio Banco Central. Essa probabilidade não é a probabilidade
de descumprimento da meta contínua. O descumprimento exige a inflação fora do intervalo por seis meses
seguidos. Um mês acima do teto, sozinho, não fecha essa conta. Quem lê os 67 por cento como chance de
descumprimento está lendo um número que o relatório não publicou.</p>

<h2>Selic parada até agosto de 2027 no cenário, sem virar promessa</h2>
<p>A Selic usada nas projeções não é uma promessa do Banco Central. Ela é a mediana das expectativas do
Focus incorporada ao cenário. Nesse caminho, a Selic fica em 13,75 por cento até agosto de 2027 e termina
2027 em 13,00 por cento. Em setembro, o cenário terminava 2027 em 12,00 por cento e já trazia quedas a
partir de janeiro de 2027. Agora o começo da queda empurrou para bem mais tarde. O cenário ainda traz
11,00 por cento no fim de 2028 e 10,50 por cento no fim de 2029.</p>
<p>Na nossa coleta, a meta Selic está em 13,75 por cento ao ano e a Selic efetiva anualizada em 13,65 por
cento ao ano. São duas séries vizinhas e diferentes. A primeira é a meta decidida pelo Copom. A segunda é
a taxa efetiva das operações. O relatório usa a trajetória esperada pelo mercado como premissa, e premissa
muda quando o mercado muda de ideia ou quando o Copom decide diferente.</p>
<p>Com esse caminho, o juro real ex-ante no fim do horizonte fica em 6,3 por cento, acima da taxa neutra
real estimada em 5,00 por cento. Traduzindo sem economês, o juro continua apertando a economia no cenário
inteiro, porque fica acima do nível que o Banco Central considera neutro. É parte do motivo de o
crescimento projetado cair tanto.</p>

<h2>O PIB de 2027 caiu pela metade</h2>
<p>A projeção do PIB de 2026 foi de 1,8 para 1,7 por cento. A de 2027 foi de 1,4 para 0,7 por cento. Por
setor, em 2027, a agropecuária saiu de 0,5 para 0,0 por cento, a indústria de 1,3 para 0,9 por cento e os
serviços de 1,5 para 0,8 por cento. Pelo lado da demanda, o consumo das famílias foi de 1,4 para 0,7 por
cento e a formação bruta de capital fixo, que é o investimento, de 1,5 para 0,5 por cento.</p>
<p>Segundo o relatório, o corte reflete menor carregamento estatístico, condições financeiras restritivas,
desempenho pior de agropecuária e extrativa, efeitos do El Niño e a adaptação à redução da jornada com o
fim da escala 6x1. Esse último ponto conversa direto com a notícia da escala 5x2 que publicamos nesta
semana. A mudança de jornada entra no relatório como custo de adaptação das empresas, com efeito incerto
sobre preços. Não é um número fechado. É uma incerteza que o Banco Central colocou na conta.</p>
<p>O hiato do produto, que mede a folga da economia, estava positivo em 0,4 por cento no terceiro
trimestre de 2026 e em 0,1 por cento no quarto. Depois fica negativo e chega a menos 0,6 por cento no
segundo trimestre de 2028. Economia com folga e inflação acima do teto ao mesmo tempo é o retrato que
explica o juro alto por mais tempo.</p>

<h2>Por que a projeção subiu tanto</h2>
<p>O relatório atribui a revisão a alguns fatores que empurraram a inflação para cima. Entram a depreciação
real do câmbio, as expectativas mais altas, o efeito incerto da redução da jornada e uma devolução menor
dos efeitos do El Niño. Do outro lado, petróleo e commodities mais baratos e a Selic mais alta no cenário
ajudaram a segurar parte da alta. Sem esses freios, a revisão teria sido maior.</p>
<p>As premissas mostram o tamanho da mudança de cenário. O câmbio inicial usado nas projeções é de
5,70 reais por dólar, contra 5,15 reais em setembro. O petróleo Brent fica perto de 99 dólares no quarto
trimestre de 2026 e cai para perto de 82 dólares no terceiro trimestre de 2027. E o crédito acompanha o
aperto. O crescimento nominal do saldo de crédito em 2027 foi revisado de 8,8 para 7,1 por cento.</p>
<p>Os riscos, na avaliação do Banco Central, estão mais elevados que o usual, com assimetria para cima.
Do lado da alta, entram desancoragem das expectativas, resiliência dos serviços, políticas externa e
interna com efeito no câmbio e estímulos à demanda. Do lado da baixa, entram desaceleração doméstica
maior, piora global e do comércio e queda de commodities. Assimetria altista quer dizer que, se a
projeção errar, o Banco Central vê mais chance de errar para cima do que para baixo.</p>

<h2>A conta aberta para contrato reajustado por IPCA</h2>
<p>O que um IPCA de 5,1 por cento no fim de 2027 significaria para um contrato reajustado pelo índice? A
conta abaixo é ilustrativa e usa os 5,1 por cento como premissa explícita. Ela não diz que o reajuste vai
ser esse, porque contrato reajusta pelo IPCA acumulado no período escrito na cláusula, e esse acumulado
ainda vai acontecer.</p>
<ol>
<li>Aluguel de 2.000 reais. Com 5,1 por cento, sobe 102 reais e vai a 2.102 reais.</li>
<li>Se o acumulado fosse o teto da meta, 4,5 por cento, o mesmo aluguel iria a 2.090 reais. A diferença
entre os dois cenários é de 12 reais por mês.</li>
<li>Se o acumulado fosse o centro da meta, 3 por cento, iria a 2.060 reais. A diferença para o cenário do
relatório é de 42 reais por mês, ou 504 reais em um ano de aluguel reajustado.</li>
</ol>
<p>As premissas importam mais que os centavos. Essa conta supõe reajuste integral pelo índice, sem teto
contratual, sem negociação e sem desconto. Na prática, muita gente renegocia, e o valor final depende do
contrato e da conversa. O ponto da conta é outro. A diferença entre inflação no centro da meta e inflação
acima do teto parece pequena em ponto percentual, mas vira dinheiro todo mês em aluguel, mensalidade e
contrato de serviço. A nossa <a href="../../reajuste/">calculadora de reajuste</a> faz essa conta com o
IPCA já medido, que é o que vale para reajuste de verdade.</p>
<p>Para o crédito, a leitura é parecida. Saldo de crédito crescendo 7,1 por cento em termos nominais, com
inflação projetada de 5,1 por cento, é crescimento real de cerca de 1,9 por cento. É crédito andando
devagar em termos reais, com juro real alto no caminho. Para quem guarda dinheiro, o cenário de Selic alta
por mais tempo mantém o rendimento nominal de aplicações ligadas ao CDI elevado por mais tempo, e a
poupança continua na regra de 0,5 por cento ao mês mais TR enquanto a Selic estiver acima de 8,5 por
cento. Isso é descrição do cenário, não recomendação de investimento. Rendimento passado e projeção de
cenário não garantem rendimento futuro, e a escolha depende de prazo, risco e imposto de cada pessoa.</p>

<h2>O gráfico do próprio site, com o IPCA de 12 meses</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, com a série 13522 do Banco Central, que é o IPCA acumulado em 12 meses calculado
pelo IBGE, desde 2023. Ele se atualiza sozinho a cada coleta e mostra o número medido, não a projeção. A
linha do teto de 4,5 por cento é a referência para ler os últimos meses, com agosto em 4,22 por cento,
setembro em 4,58 por cento, outubro em 4,63 por cento e novembro em 4,82 por cento.</p>
<figure class="embed">
<iframe src="../../embed.html?s=13522&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA acumulado em 12 meses, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA acumulado em 12 meses, em por cento, série 13522 do SGS do Banco Central, com o IPCA
calculado pelo IBGE. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa
da série fica em <a href="../../indicadores/ipca-12-meses/">Indicador do IPCA de 12 meses</a>.</figcaption>
</figure>
<p>Esse gráfico também ajuda a não confundir esta notícia com a do Focus que publicamos nesta semana. A
notícia do Focus responde o que o mercado espera. Esta responde o que o Banco Central projeta no cenário
dele, usando a expectativa do mercado como premissa para a Selic. As duas conversam, mas não são a mesma
pergunta. E a nova cesta do IPCA, que vale a partir de 2027 com o plano de saúde como maior peso, muda a
composição do índice que vai ser medido nesse caminho. A projeção é sobre um índice cuja cesta também
está mudando.</p>

<h2>O que observar daqui para a frente</h2>
<p>Três coisas decidem se esse cenário se confirma. A primeira é o IPCA medido dos próximos meses, porque
ele entra no acumulado de 12 meses e mexe com a probabilidade de ficar acima do teto. A segunda é o Focus,
porque a Selic do cenário é a mediana dele, e mediana nova muda a premissa. A terceira é o Copom, porque
decisão de juro diferente do caminho do mercado muda a projeção inteira no relatório seguinte.</p>
<p>Para o bolso, a leitura prática é simples. Contrato reajustado por IPCA tende a reajustar acima do teto
da meta se o cenário se confirmar, crédito continua caro em termos reais e o crescimento projetado de
2027 é fraco. Nada disso é certeza. É o cenário de referência de dezembro, com riscos mais altos que o
usual e assimetria para cima, nas palavras do próprio Banco Central.</p>
<p>Este texto é informativo e não é recomendação de investimento nem previsão nossa de inflação. Os
números têm data porque projeção muda, e o próximo Relatório de Política Monetária atualiza este mesmo
texto, no mesmo endereço.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../indicadores/meta-selic/">Meta Selic</a>
<a class="pill" href="../../copom/">Copom</a>
<a class="pill" href="../../focus/">Focus</a>
<a class="pill" href="../focus-ipca-2026-5-20-por-cento/">Focus projeta IPCA de 5,20 por cento</a>
<a class="pill" href="../escala-5x2-42-horas-valor-da-hora/">Escala 5x2 e o valor da hora</a>
<a class="pill" href="../nova-cesta-ipca-2027-plano-de-saude-maior-peso/">Nova cesta do IPCA de 2027</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../guias/reajuste-de-aluguel/">Guia do reajuste de aluguel</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Banco Central do Brasil, Relatório de Política Monetária, volume 2, número 4, dezembro de 2026, com
corte da reunião do Copom de 8 e 9 de dezembro de 2026. <a href="https://www.bcb.gov.br/content/ri/relatorioinflacao/202612/rpm202612p.pdf">Texto completo em PDF no site do Banco Central</a>.</li>
<li>Banco Central do Brasil, Relatório de Política Monetária de setembro de 2026, usado para comparar as
projeções revisadas. <a href="https://bcb.gov.br/content/ri/relatorioinflacao/202609/rpm202609p.pdf">Texto completo em PDF no site do Banco Central</a>.</li>
<li>Banco Central do Brasil, SGS série 433, IPCA variação mensal, série 13522, IPCA acumulado em 12 meses,
série 432, meta Selic, e série 1178, Selic anualizada, com o IPCA calculado pelo IBGE. Valores consultados
na coleta do Observatório em 17 de dezembro de 2026.</li>
<li>Banco Central do Brasil, Boletim Focus, estatística de 11 de dezembro de 2026, na coleta do
Observatório, com mediana de IPCA de 5,20 por cento para 2026 e de 5,32 por cento para 2027, Selic de
13,00 por cento no fim de 2027 e PIB de 0,70 por cento em 2027.</li>
<li>Foto de <a href="https://www.pexels.com/photo/30179016/">João Pavese, via Pexels</a>, sob a <a href="https://www.pexels.com/license/">licença do Pexels</a>.</li>
</ul>
<p class="mut">Quando o próximo Relatório de Política Monetária sair, este mesmo texto será atualizado com
as projeções novas, a situação datada e a data de revisão, no mesmo endereço.</p>
"""


def corpo_paf_2027() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 18 de dezembro de 2026.</strong> O Tesouro Nacional divulgou hoje o Plano Anual de
Financiamento (PAF) da dívida pública para 2027, com os documentos publicados às 14h30 e entrevista
coletiva às 15 horas, com o secretário do Tesouro Nacional, Daniel Cardoso Leal. O PAF é um plano, com
metas e projeções para o ano que vem. Ele não é o resultado de 2026, que só sai no fim de janeiro de
2027, no Relatório Mensal da Dívida. Quando o fechamento de 2026 e os relatórios mensais de 2027
saírem, este mesmo texto será atualizado no mesmo endereço, com a situação datada e a data de revisão
novas.</p>
</div>

<figure class="foto">
<img src="foto-esplanada.jpg" width="1200" height="675" fetchpriority="high"
alt="Vista aérea da Esplanada dos Ministérios em Brasília, com os blocos dos ministérios e o Congresso Nacional"/>
<figcaption>Esplanada dos Ministérios em Brasília, onde fica o Ministério da Fazenda, em foto
ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Fotos_produzidas_pelo_Senado_(36876058955).jpg">Geraldo Magela, da Agência Senado, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>,
que permite uso com crédito. A imagem foi recortada para o formato da página.</figcaption>
</figure>

<p class="resposta">A dívida pública federal deve fechar 2027 entre 10,9 e 11,5 trilhões de reais,
segundo o PAF divulgado hoje pelo Tesouro Nacional. A projeção para o fim de 2026 é de 9,896 trilhões
de reais. A conta da alta é direta: 10,9 trilhões sobre 9,896 trilhões dá 10,1 por cento a mais, e
11,5 trilhões sobre o mesmo ponto de partida dá 16,2 por cento a mais. O dado medido mais recente é
menor que os dois, porque é de outubro: 9,5 trilhões de reais, em nível recorde. Plano, projeção e
número medido são três coisas diferentes, e este texto separa as três o tempo todo.</p>

<h2>Os números do plano para 2027</h2>
<p>A necessidade líquida de financiamento do governo federal em 2027 é de 2,171 trilhões de reais. A
maior parte vem de vencimentos de títulos emitidos em anos anteriores. Os vencimentos da dívida
interna em mercado somam 2,047 trilhões de reais. Os da dívida externa somam 27,6 bilhões de reais, e
os encargos da carteira do Banco Central, que não podem ser refinanciados, somam 131,3 bilhões de reais.
Necessidade de financiamento não é sinônimo de emissão nova no mesmo valor, porque o Tesouro
também usa a reserva de liquidez para pagar compromisso.</p>
<p>Essa reserva, o colchão da dívida, é de 1,217 trilhão de reais e cobre 6,6 meses de vencimentos,
na conta do próprio Tesouro. As estimativas do plano usam como referência a posição da dívida em
16 de dezembro de 2026. Então a projeção de 9,896 trilhões para o fim de 2026 ainda não é o ano
fechado. É uma estimativa feita a duas semanas do fim do ano, e o número oficial sai no fim de
janeiro.</p>
<p>Outra mudança é o calendário do próprio plano. O PAF costumava sair no fim de janeiro do ano de
referência. Desta vez saiu em dezembro do ano anterior, e o Tesouro disse que a antecipação veio
para ficar. Para quem acompanha a dívida, isso adianta em um mês a leitura oficial do ano seguinte.</p>

<h2>A meta central é dever menos à Selic</h2>
<p>A composição que o Tesouro quer para o fim de 2027 mostra a intenção do plano. Os papéis ligados à
Selic, os juros flutuantes, devem ficar entre 47 e 51 por cento do estoque. A projeção para o fim de
2026 é de 51,3 por cento, e o dado medido de outubro é de 51,9 por cento. Ou seja, a meta é reduzir
essa fatia, mesmo que aos poucos. Os prefixados devem ficar entre 22 e 26 por cento, os corrigidos
pela inflação também entre 22 e 26 por cento, e os ligados ao câmbio entre 3 e 7 por cento, contra
3,8 por cento projetados para o fim de 2026.</p>
<p>No longo prazo, a carteira de referência do Tesouro é de 35 por cento em prefixados, 35 por cento
em papéis de inflação, 23 por cento em Selic e 7 por cento em câmbio, com prazo médio de cinco anos.
Comparando com a projeção de 2026, a distância maior está justamente na Selic: de 51,3 por cento para
uma referência de 23 por cento. O próprio plano reconhece que chegar lá depende das contas públicas
e das condições de mercado. Meta de composição não é promessa de composição, e o histórico do PAF é
de faixas largas justamente porque o Tesouro emite o que o mercado aceita comprar em cada leilão.</p>

<h2>Por que o peso da Selic importa, na conta aberta</h2>
<p>Quando mais da metade da dívida rende pela Selic, cada decisão do Copom mexe direto no custo da
dívida. A conta abaixo usa só números do plano e da nossa coleta, com as premissas escritas.</p>
<ol>
<li>Dos 2,047 trilhões de reais que vencem em 2027 na dívida interna em mercado, 56,7 por cento são
papéis atrelados à Selic. A multiplicação é 2,047 vezes 0,567, que dá cerca de 1,161 trilhão de reais
vencendo em papéis que rendem pela taxa básica.</li>
<li>No estoque projetado para o fim de 2026, a fatia da Selic é de 51,3 por cento de 9,896 trilhões,
que dá cerca de 5,077 trilhões de reais atrelados à taxa. Cada ponto percentual de Selic mantido por
um ano inteiro sobre esse bloco custa, ou economiza, algo perto de 50,8 bilhões de reais em juros. A
premissa é o estoque parado por um ano, sem emissão nova e sem vencimento, então é uma régua de
grandeza, não uma previsão de gasto.</li>
<li>Para o leitor, a mesma taxa aparece do outro lado. A Selic de 13,75 por cento ao ano é a que
remunera o Tesouro Selic. Dez mil reais aplicados nela rendem cerca de 1.375 reais brutos em um ano,
antes de Imposto de Renda e da taxa de custódia, e supondo a taxa parada no ano inteiro, o que é uma
premissa e não uma promessa. O juro que é rendimento de um lado da mesa é custo do outro, e é por
isso que o Tesouro quer reduzir o peso dela na dívida enquanto ela está alta.</li>
</ol>
<p>Na nossa coleta, a meta Selic está em 13,75 por cento ao ano, decidida pelo Copom, e a Selic
efetiva anualizada está em 13,65 por cento ao ano. São duas séries vizinhas e diferentes. A primeira
é a meta. A segunda é a taxa efetiva das operações. O plano do Tesouro fala da primeira quando fala
de custo, porque é ela que indexa os papéis.</p>

<h2>Prazos: menos dívida vencendo logo</h2>
<p>A parcela da dívida que vence em 12 meses deve fechar 2027 entre 15 e 19 por cento do estoque. A
projeção para o fim de 2026 é de 20,1 por cento, e o dado de outubro é de 20,3 por cento. Menos
dívida vencendo logo quer dizer menos refinanciamento concentrado em ano de juro alto. O prazo médio
da dívida deve ficar entre 3,7 e 4,1 anos, contra 3,9 anos projetados para o fim de 2026. A
referência de longo prazo é de cinco anos, então o plano mantém o prazo perto do atual e empurra o
alongamento para depois.</p>
<p>Na oferta de títulos, o Tesouro deixa de ofertar a LTN de 72 meses e concentra os prefixados em 6,
12, 24, 36 e 48 meses. As NTN-B, os papéis de inflação, serão ofertadas em nove prazos, de 3 a
35 anos. Para quem compra Tesouro Direto, a mudança aparece na prateleira ao longo de 2027, nos
prazos disponíveis de cada título. As taxas de cada leilão continuam sendo definidas pelo mercado em
cada oferta. O PAF fixa a estratégia e os prazos, não a taxa que o investidor recebe.</p>

<h2>O gráfico do próprio site, com a meta Selic</h2>
<p>O Observatório não coleta o estoque da dívida pública federal, que é um número mensal do Tesouro
Nacional, publicado no Relatório Mensal da Dívida. O que a gente coleta é a variável que o plano
inteiro tenta administrar: a Selic. O gráfico abaixo é um embed da
<a href="../../retransmissora.html">Retransmissora</a>, com a série 432 do Banco Central, que é a
meta Selic definida pelo Copom, desde 2023. Ele se atualiza sozinho a cada coleta.</p>
<figure class="embed">
<iframe src="../../embed.html?s=432&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Meta Selic definida pelo Copom, série histórica do Observatório de Taxas"></iframe>
<figcaption>Meta Selic definida pelo Copom, em por cento ao ano, série 432 do SGS do Banco Central.
Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/meta-selic/">Indicador da meta Selic</a>.</figcaption>
</figure>
<p>Uma régua vizinha ajuda a dimensionar a dívida sem misturar conceitos. Na nossa coleta, a dívida
bruta do governo geral estava em 83,28 por cento do PIB em outubro de 2026, na série 13762 do Banco
Central. É outro número, de outro conceito: governo geral, que inclui estados e municípios, medido
contra o PIB. O estoque do PAF é só da dívida federal, em reais. Quem comparar os dois como se
fossem o mesmo indicador vai errar a leitura. A página da
<a href="../../indicadores/divida-bruta/">dívida bruta</a> explica a diferença com a série aberta.</p>

<h2>O que observar daqui para a frente</h2>
<p>Três marcos dizem se o plano está andando. O primeiro é o fechamento de 2026, no fim de janeiro,
que confirma ou corrige os 9,896 trilhões projetados. O segundo é a rolagem do primeiro trimestre de
2027, com vencimentos grandes de papéis da Selic concentrados em março e setembro, que testa quanto
desses papéis o Tesouro consegue trocar por prefixados e papéis de inflação. O terceiro é o caminho
da Selic decidido pelo Copom, porque é ele que define o custo do bloco que o plano quer encolher.</p>
<p>Para o bolso, a leitura prática é a seguinte. Enquanto a Selic ficar alta, o Tesouro Selic segue
rendendo bem para quem empresta ao governo, e o mesmo juro encarece a dívida que todos pagam via
orçamento. Se a Selic cair ao longo de 2027, o custo do bloco atrelado a ela cai junto, na proporção
da conta aberta acima. Nada disso é certeza. É o plano de dezembro para o ano seguinte, e plano de
financiamento se revisa, como o PAF de 2026 foi revisado em agosto.</p>
<p>Este texto é informativo e não é recomendação de investimento. Os números têm data porque
projeção muda, e os relatórios mensais da dívida atualizam este mesmo texto, no mesmo endereço.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/meta-selic/">Meta Selic</a>
<a class="pill" href="../../indicadores/divida-bruta/">Dívida bruta do governo geral</a>
<a class="pill" href="../../tesouro-direto/">Tesouro Direto</a>
<a class="pill" href="../rpm-dezembro-2026-ipca-acima-do-teto-em-2027/">RPM projeta IPCA acima do teto em 2027</a>
<a class="pill" href="../../focus/">Focus</a>
<a class="pill" href="../../copom/">Copom</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Tesouro Nacional, Plano Anual de Financiamento (PAF) da Dívida Pública Federal de 2027, documentos
e apresentação divulgados em 18 de dezembro de 2026. Aviso oficial da divulgação, com a coletiva do
secretário Daniel Cardoso Leal, no
<a href="https://www.gov.br/fazenda/pt-br/canais_atendimento/imprensa/avisos-de-pauta/2026/dezembro/tesouro-nacional-divulga-plano-anual-de-financiamento-paf-da-divida-publica">site do Ministério da Fazenda no gov.br</a>.</li>
<li>Agência Brasil, reportagem de Wellton Máximo sobre o PAF 2027, com o estoque entre 10,9 e
11,5 trilhões de reais, a necessidade líquida de financiamento de 2,171 trilhões e a composição por
indexador, publicada em 18 de dezembro de 2026 e republicada por veículos regionais.</li>
<li>Reuters, "Tesouro prevê que dívida pública federal crescerá a até R$ 11,5 tri em 2027", com o
estoque de 9,5 trilhões em outubro e os 56,7 por cento de papéis da Selic nos vencimentos de 2027.
<a href="https://www.reuters.com/pt/economia/WQFVB7A265KL5CGF7RR2FPSTHY-2026-12-18/">Texto no site da Reuters</a>.</li>
<li>UOL Economia, "Tesouro prevê dívida em até R$ 11,5 tri e quer reduzir peso da Selic", com a
reserva de liquidez de 1,217 trilhão, os vencimentos por tipo e as mudanças na oferta de títulos.
<a href="https://economia.uol.com.br/noticias/redacao/2026/12/18/tesouro-preve-divida-em-ate-r-115-tri-e-quer-reduzir-peso-da-selic.ghtm">Texto no site do UOL</a>.</li>
<li>Banco Central do Brasil, SGS série 432, meta Selic, série 1178, Selic anualizada, e série 13762,
dívida bruta do governo geral em por cento do PIB. Valores consultados na coleta do Observatório em
18 de dezembro de 2026.</li>
<li>Foto de <a href="https://commons.wikimedia.org/wiki/File:Fotos_produzidas_pelo_Senado_(36876058955).jpg">Geraldo Magela, da Agência Senado, via Wikimedia Commons</a>, sob a
<a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>.</li>
</ul>
<p class="mut">Quando o Relatório Mensal da Dívida trouxer o fechamento de 2026 e os primeiros meses
de 2027, este mesmo texto será atualizado com os números medidos, a situação datada e a data de
revisão, no mesmo endereço.</p>
"""


def corpo_tarifa_onibus_sp() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 19 de dezembro de 2026.</strong> A SPTrans levou os estudos de custo dos ônibus
paulistanos à reunião do Conselho Municipal de Trânsito e Transporte de sexta, 18 de dezembro, mas não levou
proposta de valor para a tarifa de 2027. Apreciar a proposta tarifária é atribuição formal do conselho, e os
conselheiros cobraram a proposta na reunião. A passagem segue em 5,30 reais, e a decisão ficou para depois,
com o prefeito Ricardo Nunes dizendo que a definição sai ainda em dezembro.</p>
</div>

<figure class="foto">
<img src="foto-onibus.jpg" width="1200" height="675" fetchpriority="high"
alt="Trólebus municipal vermelho e branco da Cidade de São Paulo em rua do centro, com a Catedral da Sé ao fundo"/>
<figcaption>Trólebus municipal de São Paulo, na Avenida Rangel Pestana. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Trolleybus_Low_Floor_4_1500_-_Sao_Paulo,_Brazil.JPG">Rafael-CDHT, via Wikimedia Commons</a>,
dedicada ao domínio público pelo autor.</figcaption>
</figure>

<p class="resposta">O que os estudos trouxeram de concreto é uma estimativa. Com o fim da escala 6x1, a
gerenciadora calcula que o sistema vai precisar de cerca de 8,5 mil profissionais a mais, uma ampliação de
20% do quadro operacional, com impacto de aproximadamente 1 bilhão de reais por ano nos custos. Para mostrar
o tamanho do problema, a SPTrans desenhou dois cenários extremos. Se a Prefeitura absorver tudo, os subsídios
sobem de 7,8 bilhões para 8,8 bilhões de reais por ano e a tarifa fica onde está. Se o custo for repassado
integralmente a quem paga passagem, a tarifa vai a 6,34 reais. A própria gerenciadora avisa que os dois
cenários são ilustrativos, que nenhum deles é proposta e que nenhum conta os efeitos da reforma tributária,
que ela declarou não ter calculado.</p>

<h2>O sistema que recebe esse custo</h2>
<p>A tarifa que o passageiro paga já cobre uma parte pequena do custo real. A tarifa técnica do sistema,
calculada pela planilha da SPTrans, é de 16,20 reais por passageiro equivalente. Quem paga a passagem cobre
32,7% desse valor. O restante sai do orçamento municipal, e essa fatia não para de crescer. Em 2019, os
subsídios eram 3,1 bilhões de reais e representavam 36% das receitas do sistema. Em 2026, a previsão é de
7,8 bilhões, ou 59,5% das receitas, sobre um custo total de 13,6 bilhões de reais.</p>
<p>A demanda anda na direção contrária. Os ônibus paulistanos faziam 8,88 milhões de embarques por dia útil
em 2019 e fazem 6,80 milhões em 2026. E quem paga virou minoria dentro do ônibus: em 2026, 49% dos embarques
são pagantes, 30% são gratuidades e 21% são integrações sem nova cobrança. É sobre essa base encolhida que
qualquer custo novo precisa ser dividido.</p>

<h2>A conta da escala, com a régua da casa</h2>
<p>Dá para conferir a mecânica da estimativa com as séries que o Observatório coleta, e a conta tem duas
pernas.</p>
<p>A primeira é o valor da hora. A Emenda Constitucional 141 de 2026 cortou a jornada normal de 44 para 42
horas semanais em 16 de dezembro, sem redução de salário, e o Decreto 13.173 fixou os divisores do
salário-hora. Com o salário mínimo de 1.621 reais, o da série 1619 do Banco Central na nossa coleta, a hora
passou de 7,37 para 7,72 reais, uma alta de 4,76%. Em dezembro de 2027, na etapa das 40 horas, ela vai a
8,11 reais. O salário do mês de quem já trabalha não muda. O que muda é o preço de cada hora, e é esse preço
que entra em hora extra, adicional noturno e contrato por hora.</p>
<p>A segunda perna é o tamanho do quadro, e ela é aritmética pura. Na escala 6x1, cada trabalhador cobre 6
dias da semana. Na 5x2, cobre 5. Para manter os ônibus rodando 7 dias com a mesma oferta, que foi o
compromisso assumido pela SPTrans na reunião, o quadro precisa crescer na razão de 6 para 5, ou seja, 20%.
É o percentual da gerenciadora, e a premissa que ela declarou, de 52 dias a mais de descanso por trabalhador
ao ano, é esse mesmo dia semanal somado no ano. Com 8,5 mil contratações representando 20%, o quadro
operacional de hoje, que a SPTrans não declarou, fica implícito em cerca de 42,5 mil profissionais.</p>
<p>Onde a aritmética para de decidir é no detalhe. Ela vale para quem hoje está na escala 6x1 e para uma
oferta idêntica à atual. Na reunião, o especialista Rafael Calábria questionou justamente as premissas: as
empresas ainda não apresentaram dados consolidados, as negociações coletivas não terminaram e parte das
funções já trabalha em escalas compatíveis com a nova jornada. Se uma fatia relevante do quadro já folga
dois dias, o número de contratações cai. Sem a abertura do quadro por função, que está com a SPTrans e com
as empresas, não há como fechar esse número por fora.</p>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 1619 do Banco Central, o salário mínimo nacional em reais, desde
2020. Ele se atualiza sozinho a cada coleta, e é essa trajetória do piso que ancora a conta do valor da hora
e parte das remunerações do setor.</p>
<figure class="embed">
<iframe src="../../embed.html?s=1619&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Salário mínimo nacional, série histórica do Observatório de Taxas"></iframe>
<figcaption>Salário mínimo nacional em reais, série 1619 do SGS do Banco Central. Gráfico vivo do Observatório
de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/salario-minimo/">Salário mínimo</a>.</figcaption>
</figure>

<h2>Por que 7,6% de custo viram 19,6% de tarifa</h2>
<p>O cenário de repasse integral assusta pelo salto da passagem, de 5,30 para 6,34 reais, uma alta de 19,6%.
Só que o custo adicional estimado é de 7,6% sobre a base do estudo. A diferença entre os dois percentuais é
a explicação mais importante desta história, e ela está na base de quem paga.</p>
<p>O bilhão a mais dividido pela base de custo dá 7,6%. Dividido só por quem paga passagem, dá 1,04 real por
viagem. A conta fecha com os passageiros equivalentes, que são a arrecadação convertida em tarifas integrais:
a SPTrans prevê 960 milhões deles em 2026, e 1 bilhão de reais divididos por 960 milhões dão exatamente o
1,04 real do cenário. No repasse integral, a minoria que paga a passagem carrega sozinha um custo que nasce
de uma regra trabalhista que vale para o país inteiro. É por isso que a decisão real de dezembro não é sobre
o tamanho do custo, e sim sobre como ele se divide entre a tarifa e o subsídio.</p>
<p>Tem um terceiro número nessa divisão que quase não apareceu na discussão. A proposta orçamentária de 2027
prevê cerca de 7,2 bilhões de reais para as compensações tarifárias. É menos do que os 7,8 bilhões de
referência de 2026 e 1,6 bilhão a menos do que o cenário em que a Prefeitura absorve sozinha o custo da
escala. Mesmo antes de qualquer cenário novo, o orçamento aprovado parte de um valor menor que o subsídio
deste ano.</p>

<h2>O que a nossa coleta mostra, e o que ela não mostra</h2>
<p>O salário mínimo subiu de 998 reais em janeiro de 2019 para 1.621 reais em janeiro de 2026, uma alta
nominal de 62,4%, acima do IPCA acumulado no período de referência usado pela SPTrans, de 47,05%, e acima do
crescimento nominal do custo total do sistema, de 56,3% entre 2019 e 2026. O piso nacional não é o salário de
motoristas e cobradores, que sai de negociação coletiva da categoria. Mas ele é a âncora de remunerações e
benefícios do setor, e a trajetória dele mostra que a pressão salarial sobre a planilha tem medida e não é
chute. Quanto dessa pressão já está dentro dos 13,6 bilhões e quanto ainda vem com os acordos de 2027 é outra
coisa que só a planilha aberta responde.</p>
<p>Sobre o emprego, a nossa coleta pede honestidade. A série de empregos formais que acompanhamos é o estoque
total do Novo CAGED no país, com 48,4 milhões de vínculos em outubro de 2026 e alta de 1,48% em 12 meses. Ela
não abre por setor nem por cidade, então não mede o ritmo de contratação do transporte paulistano nem a
disponibilidade de motoristas no mercado local. O que ela permite dizer é só o contraste: uma ampliação de
20% de quadro é muito maior que o ritmo do emprego formal como um todo, o que reforça a leitura de que as
contratações seriam recomposição de escala, para cobrir as folgas novas, e não crescimento da operação.</p>
<p>O diesel fica fora da conta pelo mesmo motivo. Ele não é uma série do nosso catálogo, e esta reportagem
não usa nenhum número de combustível que não tenhamos conferido. A referência pública para preço de diesel é
a pesquisa da ANP, a Agência Nacional do Petróleo. Na planilha mensal que a SPTrans apresentou, o combustível
está dentro do bloco de operação da frota, que concentra 92,4% do custo mensal, sem abertura por item. Saber
quanto desse bloco é diesel, quanto é mão de obra e quanto é frota é parte do que falta.</p>

<h2>O que falta abrir</h2>
<p>Sobram perguntas que nenhum dado público disponível responde hoje:</p>
<ul>
<li>A composição do bilhão por item. Dividindo a estimativa pelas 8,5 mil contratações, o custo médio
implícito é de 117,6 mil reais por profissional ao ano, perto de 9,8 mil reais por mês com encargos e
benefícios. É uma média derivada dos números oficiais, não um dado apresentado. Quanto dela é salário, quanto
é encargo e quanto é treinamento e estrutura, ninguém mostrou.</li>
<li>A base certa do percentual. O estudo divulgado em 15 de dezembro trabalha com custo de referência de
13,1 bilhões de reais, e é sobre ele que os 7,6% fecham. A apresentação da reunião fala em 13,6 bilhões, que
é a previsão de custo total de 2026. As duas bases podem ter escopos diferentes, mas nenhum material público
reconcilia os dois números.</li>
<li>Os índices do contrato. Os contratos de concessão são de 2019, e a remuneração das empresas segue uma
planilha com índices e pesos. Quais índices corrigem cada item, com que data-base e com que peso, define
quanto do custo de 2027 já está contratado antes de qualquer decisão sobre a tarifa. Isso também não foi
apresentado.</li>
</ul>

<h2>Pedimos os dados à SPTrans</h2>
<p>O Observatório de Taxas enviou à Assessoria de Imprensa da SPTrans, em 19 de dezembro de 2026, um pedido
de esclarecimento com a composição do custo adicional por item, a reconciliação das duas bases de custo, os
índices e pesos do reajuste contratual, a base da estimativa de contratações por função e a íntegra do estudo
de custos e da apresentação feita ao conselho. Até a publicação desta reportagem, o pedido ainda não teve
retorno. Publicamos esta reportagem com a conta que dá para fazer hoje e com as perguntas registradas.
Quando a resposta chegar, ela entra aqui como atualização, com a data e o conteúdo. Se não chegar, o silêncio
também fica registrado.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../noticias/escala-5x2-42-horas-valor-da-hora/">Escala 5x2 e o valor da hora</a>
<a class="pill" href="../../indicadores/salario-minimo/">Indicador do salário mínimo</a>
<a class="pill" href="../../noticias/salario-minimo-2027-1743-reais/">Salário mínimo de 2027, a conta dos 1.743 reais</a>
<a class="pill" href="../../indicadores/empregos-formais/">Indicador de empregos formais</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Diário do Transporte. <a href="https://diariodotransporte.com.br/2026/12/18/tarifa-de-onibus-em-sao-paulo-integrantes-do-cmtt-cobram-proposta-de-valor-sptrans-estima-alta-de-custos-com-fim-da-escala-6x1-e-necessidade-de-85-mil-profissionais-a-mais/">Cobertura da reunião do CMTT de 18 de dezembro de 2026</a>, com os estudos de custo, os cenários de tarifa e subsídio e os questionamentos dos conselheiros.</li>
<li>Diário do Transporte. <a href="https://diariodotransporte.com.br/2026/12/17/prestes-a-um-aumento-na-tarifa-de-onibus-sao-paulo-transfere-mais-r-120-milhoes-em-subsidos-a-onibus-preve-r-72-bilhoes-para-2027-mas-valor-pode-ser-insuficiente-diante-do-fim-da-escala-6x1/">Orçamento de 2027 e crédito suplementar</a>, com os 7,2 bilhões de reais previstos para as compensações tarifárias de 2027. Publicado em 17 de dezembro de 2026.</li>
<li>The Insider. <a href="https://www.theinsider.com.br/brasil/tarifa-de-onibus-em-sp-iria-a-r-634-com-repasse-integral-do-custo-da-escala-5x2">Tarifa de ônibus em SP iria a 6,34 reais com repasse integral do custo da escala 5x2</a>. Publicado em 18 de dezembro de 2026.</li>
<li>Observatório de Taxas. <a href="../../noticias/escala-5x2-42-horas-valor-da-hora/">Escala 5x2 e o valor da hora do salário mínimo</a>, com a conta do divisor do salário-hora na Emenda Constitucional 141 de 2026 e no Decreto 13.173 de 2026. Publicado em 16 de dezembro de 2026.</li>
<li>Banco Central do Brasil, SGS série 1619, salário mínimo nacional, e série 28763, estoque de empregos formais do Novo CAGED, com dados do Ministério do Trabalho e Emprego no caso do CAGED. Valores consultados na coleta do Observatório em 19 de dezembro de 2026.</li>
<li>Foto de <a href="https://commons.wikimedia.org/wiki/File:Trolleybus_Low_Floor_4_1500_-_Sao_Paulo,_Brazil.JPG">Rafael-CDHT, via Wikimedia Commons</a>, dedicada ao domínio público pelo autor.</li>
</ul>
<p class="mut">Quando a SPTrans responder ao pedido, ou quando a proposta de tarifa de 2027 for apresentada
ao conselho, este mesmo texto será atualizado com o que mudar na conta e a data de revisão.</p>
"""



def corpo_el_nino_prevencao() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 20 de dezembro de 2026.</strong> A Confederação Nacional de Municípios, a CNM, publicou em
14 de dezembro o boletim do El Niño 2026/2027 com os registros de 1º de julho a 30 de novembro de 2026. Os
prejuízos econômicos ultrapassam 19 bilhões de reais em cinco meses. A própria CNM projeta o pico do fenômeno
para dezembro de 2026, então a conta do boletim ainda não é a conta final do episódio.</p>
</div>

<figure class="foto">
<img src="foto-seca.jpg" width="1200" height="675" fetchpriority="high"
alt="Barco encalhado no leito seco e rachado do reservatório de Sobradinho, na Bahia"/>
<figcaption>Barco encalhado no leito seco do reservatório de Sobradinho, em Remanso, na Bahia, durante a
seca do rio São Francisco. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Seca_em_Sobradinho_05.jpg">Marcello Casal Jr, da Agência Brasil, via Wikimedia Commons</a>,
sob a licença <a href="https://creativecommons.org/licenses/by/3.0/br/deed.pt">CC BY 3.0 Brasil</a>.</figcaption>
</figure>

<p class="resposta">O El Niño custou mais de 19 bilhões de reais em cinco meses aos municípios brasileiros,
enquanto as obras federais de prevenção a desastres foram autorizadas, em média, a 409 milhões de reais por
ano entre 2016 e 2023, em valores nominais. Corrigida pelo IPCA, essa média sobe para 584 milhões de reais por
ano em valores de novembro de 2026, e mesmo assim o prejuízo de cinco meses equivale a cerca de 32 anos de
prevenção nesse ritmo.</p>

<h2>Os números da CNM</h2>
<p>O boletim contou 46 mortes no período, e 18 delas aconteceram em novembro, o que dá 39,1 por cento do total
em um único mês. Foram 15,9 milhões de pessoas afetadas e 1.734 municípios com decreto de emergência ou de
calamidade. Um total de 164,6 mil pessoas precisou deixar a própria casa. As residências danificadas ou
destruídas somaram 142.762, com prejuízos estimados de 495,4 milhões de reais.</p>
<p>Do prejuízo total, 13,4 bilhões de reais são perdas privadas e mais de 5 bilhões de reais são perdas
públicas. A palavra da CNM é "ultrapassam", então os 19 bilhões são um piso, e não um valor fechado.</p>
<p>Nos setores privados, a conta se divide assim.</p>
<ul>
<li><strong>Agricultura.</strong> 8,3 bilhões de reais.</li>
<li><strong>Pecuária.</strong> 3,5 bilhões de reais.</li>
<li><strong>Comércio.</strong> 987,3 milhões de reais.</li>
<li><strong>Demais serviços.</strong> 402 milhões de reais.</li>
<li><strong>Indústria.</strong> 171,1 milhões de reais.</li>
</ul>
<p>Somados, os cinco setores fecham os 13,4 bilhões de reais do bloco privado. Por região, o boletim distribui
18,88 bilhões de reais.</p>
<ul>
<li><strong>Nordeste.</strong> 7,9 bilhões de reais.</li>
<li><strong>Sudeste.</strong> 4,7 bilhões de reais.</li>
<li><strong>Sul.</strong> 3,55 bilhões de reais.</li>
<li><strong>Norte.</strong> 2,1 bilhões de reais.</li>
<li><strong>Centro-Oeste.</strong> 632,6 milhões de reais.</li>
</ul>
<p>Os blocos não fecham numa única soma porque o prejuízo público é apresentado como "acima de 5 bilhões" e o
boletim não traz uma tabela de reconciliação fechada entre setores, regiões e o total. O que está escrito aqui
é o que o boletim apresenta, bloco por bloco.</p>
<p>No clima, a CNM descreve um El Niño muito forte. A anomalia de temperatura na região Niño 3.4 chegou a
mais 3,3 graus Celsius na semana centrada em 1º de novembro, e o pico projetado do fenômeno é dezembro
de 2026.</p>

<h2>De onde vêm esses números</h2>
<p>A metodologia precisa ficar visível porque ela define o que o número é. Os registros são lançados pelos
próprios municípios, a partir dos decretos de emergência e de calamidade, no S2ID, o Sistema Integrado de
Informações sobre Desastres do Ministério da Integração e do Desenvolvimento Regional e da Defesa Civil. A CNM
consolida esses registros no boletim. Não é uma medição independente feita pela confederação, e o boletim não
faz uma ressalva expressa de subnotificação. Município que não registra não entra na conta, e registro de
município não passa por auditoria antes de virar boletim.</p>

<h2>O orçamento federal de desastres, com o recorte declarado</h2>
<p>Do outro lado da comparação está o orçamento federal. Os dados são do SIOP, o Sistema Integrado de
Planejamento e Orçamento, e o recorte é o programa Gestão de Riscos e Desastres, em todos os órgãos. O programa
mudou de código a cada Plano Plurianual. Foi 2040 nos planos de 2012 a 2019, 2218 de 2020 a 2023 e 2318 de 2024
a 2027. Nesta notícia, "autorizado" é a dotação atualizada do SIOP, a lei mais os créditos do ano, e "pago" é
o pago dentro do próprio exercício, sem restos a pagar. Essa segunda escolha importa e volta na seção do que
os dados não provam.</p>
<p>A série do programa inteiro, em bilhões de reais nominais, com o autorizado e o pago de cada ano.</p>
<ul>
<li><strong>2012.</strong> 5,27 autorizados e 1,25 pago.</li>
<li><strong>2013.</strong> 6,54 autorizados e 2,29 pagos.</li>
<li><strong>2014.</strong> 4,40 autorizados e 1,75 pago.</li>
<li><strong>2015.</strong> 2,93 autorizados e 1,14 pago.</li>
<li><strong>2016.</strong> 1,80 autorizado e 1,02 pago.</li>
<li><strong>2017.</strong> 2,07 autorizados e 1,33 pago.</li>
<li><strong>2018.</strong> 1,78 autorizado e 0,89 pago.</li>
<li><strong>2019.</strong> 1,16 autorizado e 0,75 pago.</li>
<li><strong>2020.</strong> 1,89 autorizado e 1,01 pago.</li>
<li><strong>2021.</strong> 1,23 autorizado e 0,75 pago.</li>
<li><strong>2022.</strong> 1,94 autorizado e 0,98 pago.</li>
<li><strong>2023.</strong> 2,27 autorizados e 1,11 pago.</li>
<li><strong>2024.</strong> 6,99 autorizados e 4,38 pagos.</li>
<li><strong>2025.</strong> 2,48 autorizados e 1,22 pago.</li>
<li><strong>2026, parcial até 20 de dezembro.</strong> 3,54 autorizados e 1,97 pago.</li>
</ul>
<p>Três leituras saem dessa série. A primeira é o pico. O maior autorizado do programa é o de 2013, com
6,54 bilhões de reais. A segunda é a queda de 2015. Naquele ano o autorizado caiu para 2,93 bilhões, uma queda
de 33 por cento sobre 2014 e de 55 por cento sobre 2013, no contexto do ajuste fiscal do período. A terceira é
o platô que veio depois. De 2016 a 2023, a média autorizada do programa inteiro ficou em 1,77 bilhão de reais
por ano, com média paga de 0,98 bilhão por ano.</p>
<p>O ano de 2024 destoa, mas destoa por resposta, e não por prevenção. Dos 6,99 bilhões autorizados, 3,71
bilhões são da ação 22BO, de Defesa Civil, e 2,29 bilhões são da ação 00WD, de apoio a famílias desabrigadas
nas enchentes do Rio Grande do Sul. É dinheiro de socorro e de reconstrução entrando no mesmo programa, e é por
isso que ele não entra na média de prevenção desta notícia.</p>

<h2>Só as obras de prevenção</h2>
<p>Dentro do programa, esta notícia separa um sub-recorte mais estreito, o das obras de prevenção. Entram as
ações de drenagem urbana, contenção de encostas, macrodrenagem e controle de cheias rastreadas no SIOP. Ficam
de fora monitoramento, alerta e gestão, então o sub-recorte é um piso conservador do que se pode chamar de
obra de prevenção. A série, também em bilhões de reais nominais.</p>
<ul>
<li><strong>2012.</strong> 2,83 autorizados e 0,29 pago.</li>
<li><strong>2013.</strong> 2,18 autorizados e 0,34 pago.</li>
<li><strong>2014.</strong> 2,00 autorizados e 0,33 pago.</li>
<li><strong>2015.</strong> 1,18 autorizado e 0,14 pago.</li>
<li><strong>2016.</strong> 0,33 autorizado e 0,12 pago.</li>
<li><strong>2017.</strong> 0,55 autorizado e 0,25 pago.</li>
<li><strong>2018.</strong> 0,81 autorizado e 0,21 pago.</li>
<li><strong>2019.</strong> 0,31 autorizado e 0,10 pago.</li>
<li><strong>2020.</strong> 0,41 autorizado e 0,28 pago.</li>
<li><strong>2021.</strong> 0,17 autorizado e 0,13 pago.</li>
<li><strong>2022.</strong> 0,34 autorizado e 0,10 pago.</li>
<li><strong>2023.</strong> 0,36 autorizado e 0,04 pago.</li>
<li><strong>2024.</strong> 0,76 autorizado e 0,10 pago.</li>
<li><strong>2025.</strong> 0,67 autorizado e 0,16 pago.</li>
<li><strong>2026, parcial até 20 de dezembro.</strong> 0,69 autorizado e 0,38 pago.</li>
</ul>
<p>De 2016 a 2023, a média autorizada das obras de prevenção ficou em 0,41 bilhão de reais por ano, os
409 milhões citados na abertura. Em 2025, o autorizado foi de 0,67 bilhão. O Tribunal de Contas da União, no
Acórdão 2744 de 2025, contou 8,87 bilhões de reais aplicados em prevenção entre 2012 e 2024 somando todas as
formas de execução. Esse número é maior que a soma do sub-recorte acima porque a forma de contar é outra, com
restos a pagar e um conjunto mais amplo de ações. Os dois números convivem porque os recortes são diferentes,
e é o recorte que manda na leitura.</p>

<h2>A conta central, corrigida pelo IPCA</h2>
<p>Comparar prejuízo de 2026 com orçamento de 2016 em valores nominais mistura duas moedas de poder de compra
diferente. Por isso a conta principal desta notícia é corrigida. Cada ano da série do SIOP foi trazido para
reais de novembro de 2026 pelo IPCA acumulado, usando a série 433 do Banco Central, que é o IPCA mensal
calculado pelo IBGE e coletado por este site. A correção de cada ano usa o IPCA acumulado de janeiro do ano
seguinte até novembro de 2026, a mesma convenção da nossa calculadora de correção.</p>
<p>Com a correção, a média autorizada das obras de prevenção de 2016 a 2023 sobe de 409 milhões nominais para
584 milhões de reais por ano em valores de novembro de 2026. O autorizado de 2025 sobe de 668 milhões para
698 milhões. E a média do programa inteiro de 2016 a 2023 sobe de 1,77 bilhão para 2,46 bilhões de reais
por ano.</p>
<ol>
<li><strong>Prejuízo contra a média de prevenção.</strong> Mais de 19 bilhões de reais divididos por 584 milhões
por ano dão cerca de 32 anos de obras de prevenção no ritmo médio de 2016 a 2023. Em valores nominais, sem
correção, a mesma divisão dá cerca de 46 anos.</li>
<li><strong>Prejuízo contra 2025.</strong> Mais de 19 bilhões divididos pelos 698 milhões corrigidos de 2025 dão
cerca de 27 vezes o autorizado de obras de prevenção daquele ano. Em valores nominais, cerca de 28 vezes.</li>
<li><strong>Prejuízo contra o programa inteiro.</strong> Mais de 19 bilhões divididos pela média corrigida de
2,46 bilhões por ano dão cerca de 7,7 anos do programa inteiro, que inclui resposta e reconstrução além da
prevenção. Em valores nominais, cerca de 11 anos.</li>
<li><strong>Só o prejuízo público.</strong> Os mais de 5 bilhões de reais de perdas públicas, sozinhos, divididos
pela média corrigida das obras de prevenção dão cerca de 8,6 anos desse ritmo de obra. Em valores nominais,
cerca de 12 anos.</li>
</ol>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 433 do Banco Central, o IPCA mensal. Ele entra nesta notícia como
deflator, porque é dele que sai a correção que transforma a série nominal do orçamento em reais de novembro
de 2026. Os dados de prejuízo da CNM e os dados de orçamento do SIOP não são séries que o Observatório coleta,
e esta notícia não finge que são. O que o site coleta, e o leitor pode conferir, é o índice usado na
correção.</p>
<figure class="embed">
<iframe src="../../embed.html?s=433&amp;de=2015-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA mensal, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA, variação mensal em por cento, série 433 do SGS do Banco Central, com o IPCA calculado pelo
IBGE. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/ipca/">IPCA</a>.</figcaption>
</figure>

<h2>O que os dados não provam</h2>
<ul>
<li><strong>Correlação não é causalidade.</strong> O boletim organiza registros municipais sob o episódio do
El Niño, mas cada decreto é um registro local, e nem todo prejuízo do período nasce do fenômeno na mesma
medida. A comparação desta notícia é de ordem de grandeza entre prejuízo registrado e orçamento de prevenção,
e não uma prova de que um real a mais de obra teria evitado um real de prejuízo.</li>
<li><strong>Prevenção não elimina desastre.</strong> Um fenômeno da intensidade descrita pela CNM, com anomalia
de mais 3,3 graus, causaria dano mesmo com orçamento maior. Obra de drenagem e de contenção reduz dano em área
mapeada e com obra entregue, e não zera o risco do país inteiro.</li>
<li><strong>A responsabilidade é dividida.</strong> A Lei 12.608 de 2012, que institui a Política Nacional de
Proteção e Defesa Civil, reparte o dever de reduzir riscos entre União, estados, Distrito Federal e
municípios. A série do SIOP mede só a ponta federal. Orçamento estadual e municipal de prevenção não está
nesta conta.</li>
<li><strong>Autorizado não é obra entregue.</strong> Na série do SIOP, o pago de cada ano fica bem abaixo do
autorizado, e no sub-recorte de obras a distância é ainda maior. Dinheiro autorizado pode não virar obra, e
obra pode levar anos entre a autorização e a entrega.</li>
<li><strong>O pago aqui não inclui restos a pagar.</strong> A série de pago desta notícia é o pago dentro do
próprio exercício. Levantamentos que somam restos a pagar de anos anteriores, como o do Tribunal de Contas da
União, mostram valores pagos maiores. Quem comparar esta série com outra precisa conferir essa regra antes
de comparar o número.</li>
</ul>
<p>Este texto é informativo e não é recomendação de política pública nem orientação jurídica. Os números têm
fonte e recorte declarados, e a série fala por si.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../correcao/">Correção monetária pelo IPCA</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../guias/ipca-igpm-inpc-igpdi/">Guia IPCA, IGP-M, INPC e IGP-DI</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Confederação Nacional de Municípios. <a href="https://cnm.org.br/comunicacao/noticias/el-nino-cnm-contabiliza-prejuizos-r-19-bilhoes-para-os-municipios-com-em-novo-boletim">El Niño. CNM contabiliza prejuízos acima de 19 bilhões de reais para os municípios em novo boletim</a>. Publicado em 14 de dezembro de 2026, com os registros de 1º de julho a 30 de novembro de 2026.</li>
<li>Confederação Nacional de Municípios. <a href="https://cnm.org.br/storage/noticias/2026/Links/BOLETIM%20JULHO-NOVEMBRO%20%281%29.pdf">Boletim El Niño 2026/2027, julho a novembro de 2026</a>, em PDF, com os prejuízos por setor e por região, as mortes, as pessoas afetadas e os municípios com decreto.</li>
<li>Ministério do Planejamento e Orçamento, SIOP, Sistema Integrado de Planejamento e Orçamento. <a href="https://www1.siop.planejamento.gov.br/sparql/">Consulta SPARQL do SIOP</a>, com a dotação atualizada e o pago do exercício do programa Gestão de Riscos e Desastres, códigos 2040, 2218 e 2318, e das ações de obras de prevenção rastreadas nesta notícia. Extração consultada em 20 de dezembro de 2026, com 2026 parcial até essa data.</li>
<li>Tribunal de Contas da União. <a href="https://portal.tcu.gov.br/imprensa/noticias/tribunal-determina-medidas-para-fortalecer-prevencao-de-desastres-naturais-no-brasil">Tribunal determina medidas para fortalecer prevenção de desastres naturais no Brasil</a>, sobre o Acórdão 2744 de 2025 do Plenário, com os 8,87 bilhões de reais aplicados em prevenção entre 2012 e 2024 somando todas as formas de execução. A íntegra fica na <a href="https://pesquisa.apps.tcu.gov.br//resultado/acordao-completo/897920243.PROC">pesquisa integrada do TCU</a>.</li>
<li>Presidência da República. <a href="https://portaldalegislacao.presidencia.gov.br/ccivil_03/_ato2011-2014/2012/lei/l12608.htm">Lei nº 12.608, de 10 de abril de 2012</a>, que institui a Política Nacional de Proteção e Defesa Civil e reparte o dever de reduzir riscos entre União, estados, Distrito Federal e municípios.</li>
<li>Banco Central do Brasil, SGS série 433, IPCA variação mensal, com o IPCA calculado pelo IBGE. Valores consultados na coleta do Observatório em 20 de dezembro de 2026 e usados como deflator para reais de novembro de 2026.</li>
</ul>
<p class="mut">Quando a CNM publicar o boletim com dezembro, o mês projetado do pico do fenômeno, este mesmo
texto será atualizado com a nova conta e a data de revisão.</p>
"""

def corpo_ipca15_dezembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 23 de dezembro de 2026.</strong> O IBGE divulgou hoje o IPCA-15 de dezembro, a prévia
da inflação do mês. O índice subiu 0,67 por cento, depois de 0,22 por cento em novembro, e fechou o ano de
2026 com alta de 5,08 por cento. É o último IPCA-15 do ano. Quem fecha a conta oficial de 2026 é o IPCA
cheio de dezembro, que o IBGE divulga em janeiro, e é ele que vale para a meta de inflação. Quando ele
sair, este mesmo texto será atualizado no mesmo endereço.</p>
</div>

<figure class="foto">
<img src="foto-feira.jpg" width="1200" height="675" fetchpriority="high"
alt="Banca de frutas no Mercado Municipal de São Paulo, com pirâmides de laranja, maçã, pera, caqui, mamão e abacaxi"/>
<figcaption>Banca de frutas no Mercado Municipal de São Paulo, em junho de 2016. A alimentação no domicílio
subiu 1,43 por cento na prévia de dezembro, com o tomate a 16,52 por cento. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Municipal_Market_of_S%C3%A3o_Paulo_city.jpg">Wilfredor, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/4.0/">licença Creative Commons Atribuição-CompartilhaIgual 4.0</a>,
que permite uso com crédito. O recorte é nosso.</figcaption>
</figure>

<p class="resposta">A prévia acelerou e o ano fechou acima do teto da meta. O IPCA-15 de dezembro, de
0,67 por cento, veio em linha com a mediana da pesquisa da Reuters, que esperava 0,66 por cento no mês e
5,07 por cento no ano. O acumulado de 5,08 por cento fica 0,58 ponto percentual acima do teto de
4,50 por cento do intervalo da meta, que tem centro de 3 por cento. A conferência fecha na nossa própria
coleta. Compondo os doze meses da série 7478 do Banco Central, que republica o índice do IBGE, o resultado
é exatamente 5,08 por cento.</p>

<p>Vale separar a prévia do índice cheio antes de qualquer conta. O IPCA-15 usa a mesma metodologia do
IPCA, mas coleta os preços de 17 de novembro a 15 de dezembro e cobre onze áreas urbanas, com famílias de
1 a 40 salários mínimos. O IPCA de dezembro coleta o mês cheio e tem cobertura maior. Os dois costumam
andar juntos, mas não são o mesmo número, e contrato nenhum é reajustado pelo IPCA-15. Ele serve como
antecipação do que o índice oficial tende a mostrar.</p>

<h2>Quem puxou a alta de dezembro</h2>
<p>Dos nove grupos pesquisados, só Artigos de residência caiu, com menos 0,35 por cento. Três grupos
responderam por cerca de 82 por cento do resultado do mês, porque somam 57,18 por cento do peso do índice
e tiveram as maiores taxas.</p>
<ul>
<li><strong>Alimentação e bebidas.</strong> Alta de 1,34 por cento e impacto de 0,30 ponto percentual, o maior
do mês. Desacelerou frente a novembro, quando tinha subido 1,51 por cento, e mesmo assim continuou puxando.</li>
<li><strong>Transportes.</strong> Alta de 0,78 por cento e impacto de 0,15 ponto, depois de uma queda de
0,71 por cento em novembro.</li>
<li><strong>Habitação.</strong> Alta de 0,65 por cento e impacto de 0,10 ponto, depois de dois meses seguidos
de queda.</li>
<li><strong>Os demais.</strong> Vestuário subiu 0,69 por cento, Despesas pessoais 0,47, Saúde e cuidados
pessoais 0,30, Comunicação 0,15 e Educação 0,01 por cento.</li>
</ul>

<h2>Dentro da alimentação, o tomate de novo</h2>
<p>A alimentação no domicílio subiu 1,43 por cento. Os destaques foram o tomate, com 16,52 por cento, a
cebola, com 15,76 por cento, a batata-inglesa, com 11,81 por cento, e as carnes, com 2,47 por cento. Do
lado das quedas, o leite longa vida recuou 2,11 por cento e o café moído, 0,99 por cento. A alimentação
fora do domicílio acelerou de 0,28 para 1,10 por cento, com o lanche a 1,34 por cento e a refeição a
1,07 por cento. É o retrato clássico de dezembro, com a compra do mês e a comida fora de casa subindo
juntas, só que desta vez com hortaliças e tubérculos bem acima do resto.</p>

<h2>Passagem aérea e conta de luz nos outros dois grupos</h2>
<p>Em Transportes, a maior influência foi a passagem aérea, que subiu 12,47 por cento e respondeu sozinha
por 0,09 ponto do índice do mês, em plena temporada de fim de ano. Os combustíveis saíram de queda de
0,95 por cento em novembro para alta de 0,38 por cento. A gasolina recuou 0,09 por cento, enquanto o
etanol subiu 4,03 por cento e o gás veicular, 3,44 por cento. Em Habitação, a principal contribuição foi a
energia elétrica residencial, com alta de 1,39 por cento, que apropriou reajustes tarifários de
distribuidoras de Porto Alegre, Goiânia, São Paulo e Brasília. O gás encanado subiu 2,19 por cento e a taxa
de água e esgoto, 0,43 por cento.</p>

<h2>O mapa do mês</h2>
<p>A maior variação regional foi a de Porto Alegre, com 1,28 por cento, puxada pelo tomate, pela energia
elétrica residencial e pela refeição. A menor foi a de Recife, com 0,42 por cento. No acumulado de
12 meses, Goiânia tem a maior taxa, com 6,29 por cento, e Curitiba a menor, com 2,54 por cento. São Paulo,
que pesa 33,45 por cento do índice nacional, subiu 0,52 por cento no mês e acumula 5,05 por cento em
12 meses, praticamente o mesmo ritmo do país.</p>

<h2>A série do IPCA-15 no gráfico do próprio site</h2>
<p>Desta vez o índice da manchete é uma série que o Observatório coleta. O gráfico abaixo é um embed da
<a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de gráficos do Observatório, com a
série 7478 do Banco Central, que é a variação mensal do IPCA-15 calculada pelo IBGE. Ele se atualiza
sozinho a cada coleta, então este texto continua mostrando o número mais recente sem ninguém precisar
trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=7478&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA-15 mensal, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA-15, variação mensal em por cento, série 7478 do SGS do Banco Central, com o índice
calculado pelo IBGE. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da
série fica em <a href="../../indicadores/ipca-15/">Indicador do IPCA-15</a>.</figcaption>
</figure>
<p>O gráfico mostra o desenho do ano. Depois do vale de agosto, com queda de 0,40 por cento, a prévia
voltou a acelerar no último trimestre, com 0,70 por cento em setembro, 0,32 em outubro, 0,22 em novembro e
0,67 agora. O IPCA-E, que é o IPCA-15 acumulado no trimestre, fechou dezembro em 1,21 por cento.</p>

<h2>A conta que falta para o ano oficial</h2>
<p>A meta de inflação é medida pelo IPCA, e não pela prévia. O boletim Focus de segunda-feira manteve a
projeção do IPCA de 2026 em 5,20 por cento, como mostramos na
<a href="../focus-ipca-2027-5-38-pib-0-60/">notícia do Focus desta semana</a>. Para o ano fechar nesses
5,20 por cento, o IPCA de dezembro precisa vir perto de 0,70 por cento, porque o acumulado de janeiro a
novembro está em 4,47 por cento. A prévia de 0,67 por cento, coletada até 15 de dezembro, aponta um
dezembro nessa vizinhança. Se o índice cheio confirmar algo perto disso, 2026 termina acima do teto da
meta também na régua oficial, e o Banco Central terá de explicar o desvio na carta que a regra da meta
contínua prevê para esse caso.</p>

<h2>O que este número muda, e o que ele não muda</h2>
<p><strong>Contrato pelo IPCA.</strong> Nada muda hoje. Reajuste de aluguel e de outros contratos usa o IPCA
cheio acumulado em 12 meses até o mês do aniversário do contrato, e o valor de dezembro só sai em janeiro.
A prévia diz a direção, e a nossa <a href="../../reajuste/">calculadora de reajuste</a> faz a conta com a
série oficial quando ela fechar.</p>
<p><strong>Benefício e piso.</strong> O salário mínimo de 2027 já é oficial, de 1.743 reais, fixado pelo
Decreto 13.219, de 23 de dezembro de 2026, como mostramos na <a href="../salario-minimo-2027-1743-reais/">notícia do piso</a>. Quem
recebe benefício acima do piso depende do INPC de 2026, que o IBGE divulga junto com o IPCA de dezembro,
em janeiro.</p>
<p><strong>Compra do mês.</strong> A leitura prática é a da feira e do mercado. Alimentação em casa subiu
1,43 por cento na janela da prévia, com tomate, cebola e batata-inglesa em dois dígitos. São itens de
compra semanal, então o efeito aparece no caixa antes de aparecer em qualquer contrato.</p>
<p>Este texto é informativo e não é recomendação de investimento. A prévia não substitui o índice oficial,
e os números aqui têm data porque o IPCA cheio de dezembro pode fechar diferente.</p>

<h2>O que observar em janeiro</h2>
<p>O IBGE divulga o IPCA e o INPC de dezembro em janeiro, fechando a conta oficial de 2026. É esse número
que diz se o ano ficou acima do teto da meta na régua que vale, alimenta os reajustes de contrato do começo
do ano e entra na primeira reunião do Copom de 2027, nos dias 26 e 27 de janeiro. Na segunda-feira que vem
sai o último boletim Focus do ano, já com a prévia de hoje dentro das projeções.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/ipca-15/">Indicador do IPCA-15</a>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>
<a class="pill" href="../ipc-s-dezembro-2026-conta-de-luz/">IPC-S de dezembro e a conta de luz</a>
<a class="pill" href="../focus-ipca-2027-5-38-pib-0-60/">Focus de 21 de dezembro</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>IBGE, Agência de Notícias. <a href="https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/49166-o-ipca-15-e-de-0-67-em-dezembro">O IPCA-15 é de 0,67 por cento em dezembro</a>, com a variação mensal, o acumulado do ano, os nove grupos, os itens de maior influência e os índices regionais. Divulgado em 23 de dezembro de 2026, com preços coletados de 17 de novembro a 15 de dezembro de 2026.</li>
<li>Banco Central do Brasil, SGS série 7478, IPCA-15 variação mensal, com o índice calculado pelo IBGE.
Valor de dezembro de 2026, de 0,67 por cento, e os onze meses anteriores de 2026 consultados na coleta do
Observatório em 23 de dezembro de 2026. O acumulado do ano recomposto a partir dos doze meses é de
5,08 por cento, igual ao divulgado pelo IBGE.</li>
<li>Reuters. <a href="https://www.reuters.com/pt/economia/WESWHQURJNIXZJPGGHI6SZPV2M-2026-12-23/">Alimentos pressionam em dezembro e IPCA-15 em 12 meses fecha 2026 em 5,08 por cento</a>, com a mediana das expectativas da pesquisa da Reuters, de 0,66 por cento no mês e 5,07 por cento em 12 meses. Publicado em 23 de dezembro de 2026.</li>
<li>Banco Central do Brasil, Boletim Focus de 21 de dezembro de 2026, estatística de 18 de dezembro, com a
mediana do IPCA de 2026 em 5,20 por cento. Tratado na
<a href="../focus-ipca-2027-5-38-pib-0-60/">notícia do Observatório sobre o boletim</a>.</li>
<li>Foto de <a href="https://commons.wikimedia.org/wiki/File:Municipal_Market_of_S%C3%A3o_Paulo_city.jpg">Wilfredor, via Wikimedia Commons</a>, sob a <a href="https://creativecommons.org/licenses/by-sa/4.0/">licença Creative Commons Atribuição-CompartilhaIgual 4.0</a>.</li>
</ul>
<p class="mut">Quando o IPCA de dezembro sair, em janeiro, este mesmo texto será atualizado com o
fechamento oficial do ano e a data de revisão.</p>
"""


def corpo_ataque_cuba() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 28 de dezembro de 2026, no fechamento.</strong> Os Estados Unidos atacaram
alvos militares no porto de Havana nesta madrugada. O dia fechou com o primeiro número oficial desta
história: a PTAX de 28 de dezembro ficou em 5,6691 reais na venda, queda de 0,15 por cento sobre os
5,6779 reais de 24 de dezembro. No pregão, o dólar à vista fechou em alta de 0,57 por cento, a
5,6796 reais. Leitura mista e movimento pequeno nos dois lados, sem efeito visível nas demais séries
coletadas pelo Observatório.</p>
</div>

<figure class="foto">
<img src="ilustracao-cuba.jpg" width="1200" height="675" fetchpriority="high"
alt="Ilustração de uma bandeira dividida ao meio, com a metade dos Estados Unidos à esquerda e a de Cuba à direita, o tecido desgastado, rasgado e sujo de petróleo, com a silhueta de um porto ao fundo"/>
<figcaption>Uma bandeira só, metade Estados Unidos e metade Cuba, desgastada e suja de petróleo.
Ilustração: Observatório de Taxas, gerada por inteligência artificial (Muse Image, modelo de
geração de imagens da Meta). É a ilustração desta matéria, não uma foto do ataque.</figcaption>
</figure>

<p class="resposta">Os Estados Unidos bombardearam uma instalação militar e um estaleiro naval no
porto de Havana na madrugada desta segunda, 28 de dezembro. O presidente Donald Trump disse que as
forças americanas lançaram um ataque de precisão para eliminar o que chamou de programa ofensivo
cubano de drones e mísseis, e afirmou que os dois alvos foram destruídos. O secretário de Defesa,
Pete Hegseth, disse que caças F-35 executaram os ataques, sob o Comando Sul dos Estados Unidos.
Segundo autoridades americanas ouvidas pela CBS News, a operação começou às 2h da madrugada, atingiu
quatro galpões, foi disparada de fora do espaço aéreo cubano e não há novos ataques previstos. Trump
disse à Fox News que foram lançadas 32 bombas guiadas de precisão, e um jornalista da AFP em Havana
ouviu seis explosões na capital.</p>

<p>O governo de Cuba confirmou o ataque e informou que uma pessoa ficou ferida. O Ministério das
Relações Exteriores de Cuba chamou a ação de ato de agressão injustificado e de violação flagrante do
direito internacional e da Carta da ONU, e Cuba nega que represente uma ameaça aos Estados Unidos.
Rússia, China e Irã condenaram o ataque. Moscou falou em ato de agressão não provocada, Pequim disse
condenar fortemente o uso da força contra um Estado soberano e o porta-voz da chancelaria do Irã
chamou a ação de crime e agressão militar. O Itamaraty também condenou o ataque e afirmou que a
operação violou o direito internacional e a Carta da ONU.</p>

<h2>Primeiro canal: o petróleo e o preço do combustível</h2>
<p>Ataque no Caribe costuma mexer primeiro com o petróleo, porque o mercado lê risco em cima da
oferta. Desta vez, a leitura foi contida. O Brent, a referência internacional, teve um repique rápido
nas primeiras horas e estabilizou. Por volta das 9h de Brasília, subia 0,19 por cento, a 90,97
dólares o barril, segundo a Reuters. É oscilação de uma manhã, não uma disparada.</p>
<p>Mesmo quando o petróleo sobe de verdade, o preço da bomba no Brasil não responde no mesmo dia,
por três motivos. O primeiro é que reajuste de refinaria não é diário nem automático, e entre o
barril e a bomba ainda entram distribuição, revenda, impostos e a mistura com etanol e biodiesel. O
segundo é que a régua pública do preço é semanal. A ANP pesquisa os postos numa semana e publica a
média dias depois. O terceiro é o que a nossa coleta mostra agora: a semana mais recente pesquisada
é a de 13 a 19 de dezembro, anterior ao ataque, e ela fechou com a gasolina comum a 6,45 reais o
litro na média nacional, levantada em 4.289 postos.</p>
<ul>
<li><strong>Gasolina comum, 6,45 reais o litro.</strong> Média nacional da semana de 13 a 19 de dezembro de 2026.</li>
<li><strong>Etanol hidratado, 4,38 reais o litro.</strong> Mesma semana, em 3.661 postos.</li>
<li><strong>Óleo diesel, 6,80 reais o litro e botijão de 13 kg a 116,06 reais.</strong> Mesma semana da ANP.</li>
</ul>
<p>A primeira semana pesquisada que inclui o dia do ataque é a de 27 de dezembro a 2 de janeiro, que
a ANP publica no começo de janeiro. Se algum repasse existir, é nela e nas seguintes que ele pode
aparecer, e é isso que a seção de combustíveis do site vai mostrar quando os dados saírem. A página
completa, com a média de cada estado para gasolina e botijão, fica em
<a href="../../combustiveis/">Combustíveis</a>.</p>

<h2>Segundo canal: o câmbio e os contratos em dólar</h2>
<p>O dólar comercial abriu a segunda em alta de 0,6 por cento, a 5,6829 reais às 9h02, devolveu
parte da alta ao longo da manhã e fechou o pregão a 5,6796 reais, alta de 0,57 por cento no dia,
segundo a Reuters. Cotação de tela é o humor do mercado na hora, e ela não vale para nenhum
contrato.</p>
<p>A PTAX oficial de 28 de dezembro, a primeira desta história para o Brasil, fechou a 5,6691 reais
na venda, queda de 0,15 por cento sobre os 5,6779 reais de 24 de dezembro. É a série 1 do SGS do
Banco Central, a que este site coleta, e é ela que está escrita em contrato de importação, fatura
de serviço de fora, dívida em dólar e cláusula de reajuste cambial. Um compromisso de mil dólares
convertido pela PTAX de hoje custa 5.669,10 reais, contra 5.677,90 reais pela taxa de 24 de
dezembro: 8,80 reais a menos. No número que vale para contrato, o primeiro dia do ataque terminou
com o dólar oficial um pouco mais barato, e não mais caro. Os pregões de 29 e 30 de dezembro
completam a conta, porque a PTAX de 30 de dezembro é a referência de fim de ano para contratos e
balanços.</p>

<h2>O gráfico, com dados do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta
de gráficos do Observatório, mostrando a série 1 do Banco Central, a PTAX de venda, desde novembro de
2026. Ele se atualiza sozinho a cada coleta, então o fechamento de hoje entra aqui sem ninguém
precisar trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=1&amp;de=2026-11&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Dólar PTAX de venda, série histórica do Observatório de Taxas"></iframe>
<figcaption>Dólar PTAX de venda, em reais, série 1 do SGS do Banco Central. Gráfico vivo do
Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/dolar/">Indicador do dólar</a>.</figcaption>
</figure>

<h2>O que os dados mostram até agora</h2>
<p><strong>Com o fechamento de 28 de dezembro, nenhuma série coletada pelo Observatório mostra
efeito do ataque.</strong> O primeiro número oficial do dia, a PTAX, caiu 0,15 por cento, para
5,6691 reais, movimento pequeno e no sentido contrário ao de um choque de câmbio. O dólar à vista
fechou em alta de 0,57 por cento no pregão, e a semana mais recente da ANP terminou em 19 de
dezembro, antes do ataque. Efeito, se houver, vai ter data e fonte: a sustentação ou não do Brent
nos próximos dias, os pregões de 29 e 30 de dezembro e as próximas semanas da pesquisa da ANP.</p>

<h2>O que observar</h2>
<ul>
<li><strong>Pregões de 29 e 30 de dezembro.</strong> São os últimos do ano. A PTAX de 30 de dezembro fecha a
referência de 2026 para contratos e balanços.</li>
<li><strong>Semanas da ANP de 27 de dezembro em diante.</strong> São as primeiras que podem trazer repasse de
petróleo para a bomba, se o Brent se sustentar em outro patamar.</li>
<li><strong>Boletim Focus de 4 de janeiro.</strong> É o primeiro que pode incorporar o choque nas projeções de
câmbio e de inflação de 2027.</li>
</ul>
<p>Este texto é informativo e não é recomendação de investimento nem previsão de câmbio ou de preço
de combustível. A conta aqui é a do que já aconteceu até o fechamento de 28 de dezembro, com fonte e data.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/dolar/">Indicador do dólar PTAX</a>
<a class="pill" href="../../combustiveis/">Combustíveis</a>
<a class="pill" href="../../guias/dolar-ptax/">Guia do dólar PTAX</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Reuters. <a href="https://www.reuters.com/world/americas/us-strikes-cuba-what-we-know-so-far-2026-12-28/">US strikes on Cuba: What we know so far</a>, com as declarações de Trump e de Hegseth, a posição do Ministério das Relações Exteriores de Cuba e a reação da Rússia. Publicado em 28 de dezembro de 2026.</li>
<li>Reuters. Preços do petróleo se estabilizam após alta repentina causada por ataque dos EUA a Cuba, com o Brent a 90,97 dólares por volta das 9h de Brasília, alta de 0,19 por cento. Publicado em 28 de dezembro de 2026.</li>
<li>Reuters. Fechamento do dólar à vista de 28 de dezembro de 2026 a 5,6796 reais, alta de 0,57 por cento no dia. Publicado em 28 de dezembro de 2026.</li>
<li>Associated Press. Cobertura dos ataques a Havana e das reações internacionais, distribuída em 28 de dezembro de 2026, incluindo a informação do governo cubano de que uma pessoa ficou ferida.</li>
<li>CNN. What we know about the US strikes on Cuba, 28 de dezembro de 2026, com a foto geolocalizada da fumaça sobre o porto de Havana e as informações de autoridades americanas à CBS News sobre o horário, os quatro galpões atingidos e a ausência de novos ataques previstos.</li>
<li>Le Monde. World reacts to US strike on Cuba, 28 de dezembro de 2026, com as condenações da China, da Rússia, do Irã e do Brasil.</li>
<li>Banco Central do Brasil, SGS série 1, dólar PTAX de venda: fechamento de 24 de dezembro de 2026 a 5,6779 reais e fechamento de 28 de dezembro de 2026 a 5,6691 reais, queda de 0,15 por cento, consultados na coleta do Observatório em 28 de dezembro de 2026.</li>
<li>Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), Levantamento de Preços de Combustíveis, semana de 13 a 19 de dezembro de 2026, consultado na coleta do Observatório em 27 de dezembro de 2026.</li>
<li>Abertura do dólar comercial de 28 de dezembro de 2026, 5,6829 reais às 9h02, alta de 0,6 por cento, conferida na cobertura do mercado da mesma manhã. O dólar comercial não é série coletada pelo Observatório, e por isso o gráfico desta página mostra a PTAX, que é a série da casa.</li>
<li>Imagem: esta notícia não tem foto do evento. Até a publicação, nenhuma imagem do ataque com licença livre e origem verificada estava disponível. As imagens de fumaça sobre o porto que circularam de manhã são de agências de notícias, sem licença de republicação, e um vídeo viral sobre o tema foi desmentido por checadores por ser de outro conflito, de 2024. A matéria é ilustrada pela imagem gerada por inteligência artificial que abre este texto, com o crédito junto a ela.</li>
</ul>
<p class="mut">Texto atualizado em 28 de dezembro de 2026, no fechamento, com a PTAX oficial do
dia, a variação sobre 24 de dezembro e o fechamento do dólar à vista.</p>
"""

def corpo_credito_novembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 28 de dezembro de 2026.</strong> O Banco Central divulgou nesta segunda as
Estatísticas Monetárias e de Crédito de novembro. A inadimplência total do Sistema Financeiro
Nacional chegou a 5,2 por cento, o maior nível da série histórica revisada, que começa em março de
2011. O dado considera o saldo com atrasos acima de 90 dias. Nas famílias, a taxa também bateu
recorde, e o juro médio do crédito livre passou de 50 por cento ao ano pela primeira vez desde
março de 2017.</p>
</div>

<figure class="foto">
<img src="foto-cartao.jpg" width="1200" height="675" fetchpriority="high"
alt="Mão segurando o verso de um cartão de crédito diante de um notebook, em uma compra pela internet"/>
<figcaption>Verso de um cartão de crédito em uma compra pela internet, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Woman_holding_credit_card_closeup.jpg">Nenad Stojković, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso.</figcaption>
</figure>

<p class="resposta">A inadimplência do crédito brasileiro bateu recorde em novembro de 2026. A
parcela do saldo com atrasos acima de 90 dias chegou a <strong>5,2 por cento</strong> do total, contra 5,1 por
cento em outubro e 1,0 ponto percentual acima do nível de um ano antes. A alta veio das famílias. A
inadimplência das pessoas físicas subiu de 6,1 para <strong>6,3 por cento</strong>, também o maior nível da
série, com alta de 1,2 ponto em 12 meses. Nas empresas, a taxa ficou estável em 3,3 por cento, com
alta de 0,6 ponto em 12 meses.</p>

<h2>Onde o atraso pesa mais</h2>
<p>No crédito com recursos livres, aquele em que o banco define a taxa na hora da contratação, a
inadimplência total chegou a 6,8 por cento. Nas famílias, o índice dos recursos livres bateu
<strong>8,4 por cento</strong>, com alta de 0,2 ponto no mês e de 1,5 ponto em 12 meses. Nas empresas, ficou em
4,2 por cento. No crédito direcionado, que segue regras de programa, como habitação e crédito
rural, a inadimplência agregada ficou em 3,1 por cento.</p>
<ul>
<li><strong>Inadimplência total, 5,2 por cento.</strong> Recorde da série iniciada em março de 2011.</li>
<li><strong>Famílias, 6,3 por cento no total e 8,4 por cento nos recursos livres.</strong> Os dois no maior nível da série.</li>
<li><strong>Empresas, 3,3 por cento.</strong> Estável no mês e 0,6 ponto acima de um ano antes.</li>
<li><strong>Crédito direcionado, 3,1 por cento.</strong> Bem abaixo dos 6,8 por cento dos recursos livres.</li>
</ul>

<h2>O gráfico, com dados do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta
de gráficos do Observatório, mostrando a inadimplência total da carteira de crédito, a série 21082
do SGS do Banco Central, que é a série que este site coleta. A coleta local já traz novembro, com
5,19 por cento, o valor que a nota do Banco Central arredonda para 5,2 por cento. A série das
famílias nos recursos livres, a 21112, também já está atualizada na fonte, com 8,36 por cento em
novembro, os 8,4 por cento da nota.</p>
<figure class="embed">
<iframe src="../../embed.html?s=21082&amp;de=2024-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Inadimplência da carteira de crédito, série histórica do Observatório de Taxas"></iframe>
<figcaption>Inadimplência da carteira de crédito, total, em por cento do saldo, série 21082 do SGS
do Banco Central. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página
completa da série fica em <a href="../../indicadores/inadimplencia/">Indicador de inadimplência</a>.</figcaption>
</figure>

<h2>O juro subiu junto</h2>
<p>A taxa média das novas operações de crédito livre chegou a <strong>50,4 por cento ao ano</strong> em novembro,
contra 49,3 por cento em outubro. É a primeira vez acima de 50 por cento desde março de 2017. O
spread desse segmento, a diferença entre o custo de captação do banco e a taxa cobrada de quem
toma o empréstimo, ficou em 36,4 pontos percentuais, o maior desde agosto de 2017. Para as
famílias no crédito livre, a taxa média chegou a 63,9 por cento ao ano. Nas empresas, ficou em
25,0 por cento. Contando todas as operações, livres e direcionadas, o juro médio das famílias
subiu de 38,4 para 39,2 por cento ao ano.</p>
<p>O caso extremo continua sendo o rotativo do cartão de crédito. O juro dessa modalidade chegou a
<strong>452,4 por cento ao ano</strong> em novembro, contra 446 por cento em outubro. E o uso cresceu. As
contratações no rotativo somaram 425 bilhões de reais de janeiro a novembro, acima dos 404 bilhões
de reais de todo o ano de 2025. Esse cenário se monta com a Selic em 13,75 por cento ao ano, o
patamar que o Banco Central mantém para conter a inflação.</p>

<h2>Crédito cresce, e a renda segue comprometida</h2>
<p>Mesmo com juro recorde e atraso recorde, o crédito continuou crescendo. O saldo total das
operações do sistema financeiro chegou a <strong>7,517 trilhões de reais</strong> em novembro, com alta de 0,8
por cento no mês e de 7,3 por cento em 12 meses. O ritmo ficou abaixo do que a própria Febraban,
a federação dos bancos, projetava. Na prévia da Pesquisa Especial de Crédito, divulgada em 21 de
dezembro, a expectativa era de alta de 1,0 por cento no mês e de 7,7 por cento em 12 meses. O
Banco Central confirmou 0,8 e 7,3 por cento. A prévia é projeção da federação, a partir de
pesquisa com os bancos, e não um dado oficial. As concessões, o crédito novo contratado, somaram
717,6 bilhões de reais no mês, alta de 2,3 por cento sobre outubro.</p>
<p>Os dados de orçamento das famílias têm um mês de defasagem na divulgação, e os desta nota são
de outubro. O endividamento das famílias chegou a <strong>50,1 por cento</strong> da renda acumulada em 12
meses, empatando com o recorde de agosto. O comprometimento de renda, a fatia do que a família
recebe que vai para pagar dívida, ficou em 28,9 por cento. Na prática, de cada 100 reais de renda
anual das famílias, o equivalente a pouco mais de 50 reais está comprometido com saldo de dívida, e
quase 29 reais de cada 100 de renda do mês vão para o pagamento dessas dívidas.</p>

<h2>O que isso faz com quem deve, renegocia ou vai tomar crédito</h2>
<p>Inadimplência recorde e juro livre acima de 50 por cento ao ano se alimentam. Quando o atraso
sobe, o banco embute o risco na taxa do crédito novo, e a taxa maior aperta o orçamento de quem
contrata e de quem renegocia. Quem está com parcela atrasada precisa olhar a conta da renegociação
com calma, porque trocar uma dívida por outra a 63,9 por cento ao ano, a média das famílias no
crédito livre, pode só empurrar o problema. E quem atrasa precisa saber que o atraso também
encarece a própria dívida, com multa e juros de mora sobre o valor vencido.</p>
<p>Antes de assinar uma renegociação ou um crédito novo, vale comparar a taxa oferecida com o que
cada banco cobra de fato em cada modalidade. A seção de juros do site reúne as taxas médias por
instituição publicadas pelo Banco Central, em <a href="../../taxas-de-juros/">Juros por banco</a>. Para
conferir quanto uma dívida corrigida por um índice vale hoje, a
<a href="../../correcao/">Calculadora de correção monetária</a> mostra a conta aberta, e a
<a href="../../reajuste/">Calculadora de reajuste</a> faz a mesma conta para contratos.</p>
<p>Este texto é informativo e não é recomendação de crédito nem de renegociação. Os números são os
da nota do Banco Central de 28 de dezembro, com referência a novembro de 2026, e os de endividamento
são de outubro, pela defasagem da divulgação.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/inadimplencia/">Indicador de inadimplência</a> <a class="pill" href="../../taxas-de-juros/">Juros por banco</a> <a class="pill" href="../../correcao/">Correção monetária</a> <a class="pill" href="../../reajuste/">Calculadora de reajuste</a> <a class="pill" href="../../indicadores/meta-selic/">Meta Selic</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Banco Central do Brasil. <a href="https://www.bcb.gov.br/estatisticas/estatisticasmonetariascredito">Estatísticas Monetárias e de Crédito</a>, nota para a imprensa de 28 de dezembro de 2026, com os dados de novembro de 2026 e os de endividamento de outubro de 2026.</li>
<li>Banco Central do Brasil, SGS série 21082, inadimplência da carteira de crédito, total, novembro de 2026 em 5,19 por cento, consultada na API pública do Banco Central e na coleta do Observatório em 28 de dezembro de 2026. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.21082/dados/ultimos/4?formato=json">Valores recentes da série 21082</a>.</li>
<li>Banco Central do Brasil, SGS série 21112, inadimplência das pessoas físicas nos recursos livres, novembro de 2026 em 8,36 por cento, consultada na API pública do Banco Central em 28 de dezembro de 2026. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.21112/dados/ultimos/5?formato=json">Valores recentes da série 21112</a>.</li>
<li>Reuters. Inadimplência segue em alta no Brasil e atinge recorde em novembro, 28 de dezembro de 2026, com a taxa do crédito livre em 50,4 por cento ao ano, o spread de 36,4 pontos e o saldo total de 7,517 trilhões de reais.</li>
<li>Febraban, Federação Brasileira de Bancos. <a href="https://portal.febraban.org.br/noticia/4543/pt-br/">Pesquisa Especial de Crédito</a>, prévia divulgada em 21 de dezembro de 2026, com a projeção de alta de 1,0 por cento no mês e de 7,7 por cento em 12 meses para o saldo total de crédito de novembro. É projeção da federação, a partir de pesquisa com os bancos, e não um dado oficial.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa do verso de um cartão de crédito em compra pela internet, de Nenad Stojković, via Wikimedia Commons, sob a licença Creative Commons Atribuição 2.0, com o crédito junto a ela.</li>
</ul>
<p class="mut">Texto atualizado em 28 de dezembro de 2026 com a comparação com a prévia da
Febraban para o crescimento do crédito em novembro.</p>
"""

def corpo_divida_bruta_proj() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 28 de dezembro de 2026.</strong> O Tesouro Nacional divulgou nesta segunda a
9ª edição do Relatório de Projeções Fiscais, com os cenários do governo para o período de 2026 a
2036. No cenário de referência, a Dívida Bruta do Governo Geral fecha 2026 em 83,8 por cento do
PIB e segue subindo até 2031, quando chega a 92,1 por cento do PIB. A queda só começa em 2032, e
2036 termina em 88,0 por cento do PIB. Na edição anterior, de junho de 2026, o pico era menor e
chegava antes: 87,9 por cento em 2029.</p>
</div>

<figure class="foto">
<img src="foto-brasilia-aerea.jpg" width="1200" height="675" fetchpriority="high"
alt="Vista aérea da Esplanada dos Ministérios, em Brasília, com o Congresso Nacional em primeiro plano à direita"/>
<figcaption>Vista aérea da Esplanada dos Ministérios, em Brasília, em foto ilustrativa. Foto da
<a href="https://commons.wikimedia.org/wiki/File:Arquivo_da_Ag%C3%AAncia_Brasil_-_Bras%C3%ADlia_15.jpg">Agência Brasil, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/3.0/br/deed.pt">licença Creative Commons Atribuição 3.0 Brasil</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso.</figcaption>
</figure>

<p class="resposta">A dívida bruta do Brasil vai subir por mais tempo e até um nível mais alto do
que o próprio Tesouro previa seis meses atrás. O pico projetado passou de <strong>87,9 por cento do
PIB em 2029</strong>, na edição de junho do Relatório de Projeções Fiscais, para <strong>92,1 por cento do
PIB em 2031</strong>, na edição divulgada nesta segunda, 28 de dezembro. São 4,2 pontos percentuais a
mais no ponto mais alto, e o alívio empurrado dois anos para a frente. No fim do horizonte, em
2036, a dívida projetada é de 88,0 por cento do PIB, contra 83,1 por cento na conta de junho.</p>

<h2>O que mudou desde junho</h2>
<p>O Tesouro resume a revisão em um número: a trajetória inteira da dívida foi revista para cima
em <strong>aproximadamente 4,0 pontos percentuais do PIB, em média</strong>. Nos marcos principais, a
mudança é esta:</p>
<ul>
<li><strong>Fechamento de 2026, de 83,5 para 83,8 por cento do PIB.</strong> Quase nada mudou no ano que
termina, e o próprio relatório aponta o nível das despesas com juros como o principal motivo da
alta de 2026.</li>
<li><strong>Pico, de 87,9 por cento em 2029 para 92,1 por cento em 2031.</strong> A dívida agora cresce por
cinco anos seguidos a partir de 2026, e não por três.</li>
<li><strong>Fechamento de 2036, de 83,1 para 88,0 por cento do PIB.</strong> Mesmo depois de cinco anos de
queda projetada, a dívida termina o horizonte 4,9 pontos acima do que a edição de junho
mostrava.</li>
<li><strong>Esforço fiscal pedido, de 1,2 para 1,0 ponto do PIB ao ano, em média.</strong> O esforço
adicional médio projetado para o período de 2027 a 2036 caiu um pouco em relação a junho, porque
a trajetória de receitas e despesas também foi refeita.</li>
</ul>
<p>O motivo da revisão, nas palavras do relatório, é a atualização do cenário macroeconômico,
<strong>especialmente as projeções mais elevadas para as taxas de juros</strong>. O cenário novo é o da
Secretaria de Política Econômica de novembro de 2026, combinado com as contas de 2026 do relatório
de avaliação do 5º bimestre. Juro mais alto por mais tempo encarece o serviço da dívida, e é esse
custo que empurra a trajetória para cima, ano após ano.</p>

<h2>O gráfico, com dados do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta
de gráficos do Observatório, mostrando a dívida bruta do governo geral em por cento do PIB, a
série 13762 do SGS do Banco Central, que é a série que este site coleta. Ela é mensal e traz o
realizado, não a projeção. O último ponto coletado é o de <strong>outubro de 2026, com 83,28 por
cento</strong> do PIB. No fechamento de 2025, a série marcava 78,16 por cento. A projeção do Tesouro
para o fechamento de 2026, 83,8 por cento, fica um pouco acima do último mês realizado, e a
distância entre o nível atual da série e o pico projetado é de 8,8 pontos percentuais de alta
ainda pela frente, se o cenário se confirmar.</p>
<figure class="embed">
<iframe src="../../embed.html?s=13762&amp;de=2016-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Dívida bruta do governo geral, série histórica do Observatório de Taxas"></iframe>
<figcaption>Dívida bruta do governo geral, em por cento do PIB, série 13762 do SGS do Banco
Central. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da
série fica em <a href="../../indicadores/divida-bruta/">Indicador de dívida bruta</a>.</figcaption>
</figure>

<h2>O que a projeção supõe</h2>
<p>Projeção não é destino, e a desta edição carrega as hipóteses no texto. A principal é que o
governo cumpre os centros das metas de resultado primário do projeto da lei de diretrizes
orçamentárias de 2027. Com isso, o resultado primário do Governo Central sai de um déficit de
<strong>0,6 por cento do PIB em 2026</strong> para um superávit de <strong>1,5 por cento do PIB em 2036</strong>,
com um esforço fiscal adicional médio de 1,0 ponto do PIB por ano entre 2027 e 2036, representado,
por hipótese, por medidas novas de receita. A receita primária líquida sobe de 19,1 por cento do
PIB em 2026 para 20,1 por cento entre 2030 e 2032, e depois recua até 18,5 por cento em 2036. A
despesa primária total cai de 19,7 para 17,0 por cento do PIB no mesmo período.</p>
<p>O próprio Tesouro lista as condições para a dívida cair no médio prazo: melhora dos resultados
primários, redução das taxas de juros e crescimento econômico. As três precisam andar juntas. Se
o juro ficar onde está por mais tempo, a mesma conta que piorou 4,0 pontos em seis meses pode
piorar de novo na próxima edição, que sai em junho de 2027.</p>

<h2>O que isso faz com juros, contratos e o bolso</h2>
<p>Dívida subindo por mais tempo é um dos motivos que mantêm os juros longos do Brasil altos.
Quem empresta ao governo por dez ou vinte anos cobra, na taxa, o risco de essa trajetória não se
confirmar. É esse prêmio que aparece nos títulos longos do
<a href="../../tesouro-direto/">Tesouro Direto</a> e, por tabela, no custo do crédito de prazo maior,
como o financiamento imobiliário e o de veículos. Enquanto a curva de juros não cai, contratos
atrelados à <a href="../../indicadores/meta-selic/">meta da Selic</a> e ao CDI seguem corrigindo pelo
patamar atual, que o Banco Central mantém em 13,75 por cento ao ano.</p>
<p>Traduzindo o pico para a escala do leitor: 92,1 por cento do PIB quer dizer que, no ponto mais
alto da projeção, a dívida bruta do governo geral equivale a pouco mais de 92 reais para cada 100
reais que o país produz em um ano. Isso não é a conta de nenhuma família, porque o governo rola a
dívida e paga juros sobre ela, mas é o tamanho do estoque que o juro brasileiro precisa remunerar.
O plano anual de financiamento da dívida federal de 2027, que este site acompanhou na matéria do
<a href="../paf-2027-divida-federal-11-5-trilhoes/">PAF 2027</a>, trata da parte federal desse estoque,
entre 10,9 e 11,5 trilhões de reais no fechamento de 2027.</p>
<p>Este texto é informativo e não é recomendação de investimento. Os números de projeção são os
do cenário de referência da 9ª edição do Relatório de Projeções Fiscais, divulgada em 28 de
dezembro de 2026, e os números realizados são os da série do Banco Central que o site coleta.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/divida-bruta/">Dívida bruta do governo geral</a> <a class="pill" href="../../indicadores/meta-selic/">Meta Selic</a> <a class="pill" href="../../tesouro-direto/">Tesouro Direto</a> <a class="pill" href="../paf-2027-divida-federal-11-5-trilhoes/">PAF 2027: dívida federal entre R$ 10,9 e R$ 11,5 trilhões</a> <a class="pill" href="../../focus/">Focus</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Tesouro Nacional, Ministério da Fazenda. <a href="https://www.gov.br/fazenda/pt-br/assuntos/noticias/2026/dezembro/tesouro-nacional-divulga-9a-edicao-do-relatorio-de-projecoes-fiscais">Tesouro Nacional divulga 9ª edição do Relatório de Projeções Fiscais</a>, 28 de dezembro de 2026: fechamento de 2026 em 83,8 por cento do PIB, pico de 92,1 por cento em 2031, 88,0 por cento em 2036, revisão média de 4,0 pontos sobre a edição de junho e o motivo da revisão, o cenário de juros mais altos.</li>
<li>Tesouro Nacional. <a href="https://www.tesourotransparente.gov.br/publicacoes/relatorio-de-projecoes-fiscais/2026/21">Relatório de Projeções Fiscais, 2026, 2º semestre, 9ª edição</a>, publicado em 28 de dezembro de 2026: trajetória 2026 a 2036, resultado primário de déficit de 0,6 por cento do PIB em 2026 a superávit de 1,5 por cento em 2036, esforço adicional médio de 1,0 ponto do PIB e as trajetórias de receita e despesa.</li>
<li>Tesouro Nacional. <a href="https://cdn.tesouro.gov.br/sistemas-internos/apex/producao/sistemas/thot/arquivos/publicacoes/54970_2485091/RPF-jun26%2002_07_2026.pdf">Relatório de Projeções Fiscais, 8ª edição, junho de 2026</a>: fechamento de 2026 em 83,5 por cento do PIB, pico de 87,9 por cento em 2029, 83,1 por cento em 2036 e esforço adicional médio de 1,2 ponto do PIB.</li>
<li>Banco Central do Brasil, SGS série 13762, dívida bruta do governo geral em por cento do PIB, outubro de 2026 em 83,28 por cento e dezembro de 2025 em 78,16 por cento, consultada na coleta do Observatório em 28 de dezembro de 2026. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.13762/dados/ultimos/4?formato=json">Valores recentes da série 13762</a>.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa aérea da Esplanada dos Ministérios, em Brasília, da Agência Brasil, via Wikimedia Commons, sob a licença Creative Commons Atribuição 3.0 Brasil, com o crédito junto a ela.</li>
</ul>
"""

def corpo_confianca_industria() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 28 de dezembro de 2026.</strong> O FGV IBRE divulgou nesta segunda a
Sondagem da Indústria de dezembro. O Índice de Confiança da Indústria caiu 0,3 ponto, para 91,1
pontos, e encerrou 2026 em patamar de pessimismo, abaixo dos 100 pontos que marcam a fronteira
com o otimismo. O indicador de estoques subiu 1,6 ponto, para 110,0 pontos, acima do nível que os
empresários consideram adequado. A coleta ouviu empresas entre 1º e 22 de dezembro, e a próxima
divulgação está marcada para 27 de janeiro de 2027.</p>
</div>

<figure class="foto">
<img src="foto-fabrica.jpg" width="1200" height="675" fetchpriority="high"
alt="Fábrica de celulose em Guaíba, no Rio Grande do Sul, vista do rio, com duas chaminés e fumaça"/>
<figcaption>Fábrica de celulose em Guaíba, no Rio Grande do Sul, vista do rio, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:F%C3%A1brica_de_celulose_em_Gua%C3%ADba.JPG">Paulo RS Menezes, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/3.0/br/deed.pt">licença Creative Commons Atribuição-CompartilhaIgual 3.0 Brasil</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso, a foto original é em 4 por 3.</figcaption>
</figure>

<p class="resposta">A confiança da indústria brasileira fechou 2026 em queda. O índice do FGV IBRE
recuou de 91,4 para <strong>91,1 pontos</strong> em dezembro, interrompendo a melhora de 0,4 ponto de
novembro. Na média móvel trimestral, o índice ficou estável em 91,2 pontos. A queda não foi
geral. A confiança avançou em 10 dos 19 segmentos pesquisados, e o que puxou o resultado para
baixo foi a avaliação do momento presente.</p>

<h2>O presente piorou e o futuro aliviou um pouco</h2>
<p>O Índice de Situação Atual caiu 1,4 ponto, para <strong>92,6 pontos</strong>. O Índice de Expectativas
avançou 0,7 ponto, para <strong>89,7 pontos</strong>. O índice de confiança é a média dos dois, e a
distância entre eles caiu para 2,9 pontos. Os dois seguem abaixo dos 100 pontos que separam o
pessimismo do otimismo.</p>
<p>Nas palavras de Stéfano Pacini, economista do FGV IBRE, "a confiança da indústria encerrou o
ano com queda e em patamar de pessimismo. Na ótica sobre o presente, nota-se um ambiente de
estoques indesejados disseminado entre os segmentos, sobretudo naqueles relacionados a bens de
consumo". Sobre o futuro, ele lê a melhora das expectativas como um alívio momentâneo, mais uma
atenuação do quadro do que um avanço do otimismo para o início do próximo ano. E aponta, na
conjuntura, a perda de força dos estímulos setoriais, a piora das expectativas de inflação e juros
e a intensificação dos debates sobre a trajetória das contas públicas.</p>

<h2>Estoque parado</h2>
<p>O indicador de estoques subiu 1,6 ponto, para <strong>110,0 pontos</strong>. Nesse indicador, 100 é o
nível que os empresários consideram adequado. Acima disso, há mais mercadoria guardada do que a
indústria gostaria. A demanda total caiu 1,6 ponto, para <strong>95,2 pontos</strong>, o menor nível desde
novembro de 2025. Ao mesmo tempo, o uso da capacidade instalada subiu 1,1 ponto percentual, para
<strong>83,3 por cento</strong>. A indústria usou mais a fábrica, vendeu menos do que esperava e a diferença
ficou na prateleira.</p>
<p>Nem tudo piorou. A produção prevista subiu 3,9 pontos, para 91,7 pontos, a terceira melhora
mensal seguida. Já a tendência dos negócios caiu 2,6 pontos, para 84,4 pontos, o menor nível
desde agosto de 2025.</p>
<ul>
<li><strong>Confiança, 91,1 pontos.</strong> Queda de 0,3 ponto no mês e média móvel trimestral estável em 91,2.</li>
<li><strong>Situação atual, 92,6 pontos.</strong> Queda de 1,4 ponto, puxada pelos estoques indesejados.</li>
<li><strong>Expectativas, 89,7 pontos.</strong> Alta de 0,7 ponto, ainda em pessimismo.</li>
<li><strong>Estoques, 110,0 pontos.</strong> Alta de 1,6 ponto, acima do nível desejado.</li>
<li><strong>Demanda total, 95,2 pontos.</strong> Queda de 1,6 ponto, o menor nível desde novembro de 2025.</li>
<li><strong>Uso da capacidade instalada, 83,3 por cento.</strong> Alta de 1,1 ponto percentual no mês.</li>
</ul>

<h2>O gráfico, com dados do próprio site</h2>
<p>O Observatório não coleta o Índice de Confiança da Indústria, e também não coleta a produção
industrial física medida pelo IBGE. O gráfico abaixo é um embed da
<a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de gráficos do Observatório,
mostrando o IBC-Br com ajuste sazonal, a prévia mensal do PIB calculada pelo Banco Central, a
série 24364 do SGS, que é uma série que este site coleta. O IBC-Br incorpora a produção da
indústria, junto com agropecuária, serviços e impostos, então ele conversa com o tema sem medir
a mesma coisa: é atividade realizada, e não percepção de empresário.</p>
<p>Na coleta do site, o IBC-Br de outubro de 2026 ficou em 109,95, alta de 0,12 por cento sobre
setembro. Desde maio, quando marcou 111,03, o índice recuou 0,97 por cento. A atividade andando
de lado conversa com o quadro da sondagem: sem tração na demanda, o que a indústria produz a mais
vira estoque.</p>
<figure class="embed">
<iframe src="../../embed.html?s=24364&amp;de=2024-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IBC-Br com ajuste sazonal, série histórica do Observatório de Taxas"></iframe>
<figcaption>IBC-Br com ajuste sazonal, índice de atividade do Banco Central, série 24364 do SGS.
Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica
em <a href="../../indicadores/ibc-br-ajustado/">Indicador IBC-Br com ajuste sazonal</a>.</figcaption>
</figure>

<h2>O que o estoque alto faz com crédito, contrato e prateleira</h2>
<p>Estoque é dinheiro parado na prateleira. Com a Selic em 13,75 por cento ao ano e o juro médio
do crédito livre acima de 50 por cento ao ano, carregar estoque financiado custa caro. A indústria
com a prateleira cheia tende a segurar pedido novo, a alongar o prazo com o fornecedor e a pensar
duas vezes antes de tomar crédito para produzir mais do mesmo. Quem quer comparar o custo do
dinheiro para a indústria encontra as taxas médias por instituição e por modalidade na seção
<a href="../../taxas-de-juros/">Juros por banco</a>, e a conta de uma operação de capital de giro pode
ser simulada na calculadora de <a href="../../emprestimos-e-financiamentos/">Empréstimos e
financiamentos</a>, com Price, SAC e o custo efetivo total aberto.</p>
<p>Para quem compra da indústria, como o varejo e os distribuidores, estoque alto costuma abrir
espaço para desconto e prazo melhor na negociação do começo do ano. A sondagem não mede preços,
então esse efeito é uma leitura do quadro, e não um dado da pesquisa. Para o consumidor, se o
desconto vier, ele aparece nas promoções de bens de consumo dos próximos meses, que é onde o
excesso de estoque se concentra, segundo a FGV.</p>
<p>Este texto é informativo e não é recomendação de crédito nem de compra. Os números da sondagem
são os do FGV IBRE, divulgados em 28 de dezembro de 2026 e referentes a dezembro, com coleta entre
1º e 22 de dezembro. Os do IBC-Br são do Banco Central, com referência a outubro de 2026, pela
defasagem da divulgação.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/ibc-br-ajustado/">IBC-Br com ajuste sazonal</a> <a class="pill" href="../../indicadores/meta-selic/">Meta Selic</a> <a class="pill" href="../../taxas-de-juros/">Juros por banco</a> <a class="pill" href="../../emprestimos-e-financiamentos/">Empréstimos e financiamentos</a> <a class="pill" href="../../correcao/">Correção monetária</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>FGV IBRE. Sondagem da Indústria, dezembro de 2026, divulgação de 28 de dezembro de 2026: índice de confiança em 91,1 pontos, situação atual em 92,6, expectativas em 89,7, estoques em 110,0, demanda total em 95,2, produção prevista em 91,7, tendência dos negócios em 84,4 e uso da capacidade instalada em 83,3 por cento, com coleta de 1º a 22 de dezembro de 2026 e declaração do economista Stéfano Pacini.</li>
<li>Banco Central do Brasil, SGS série 24364, IBC-Br com ajuste sazonal, outubro de 2026 em 109,95 e maio de 2026 em 111,03, consultada na API pública do Banco Central e na coleta do Observatório em 28 de dezembro de 2026. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.24364/dados/ultimos/4?formato=json">Valores recentes da série 24364</a>.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa da fábrica de celulose de Guaíba, no Rio Grande do Sul, de Paulo RS Menezes, via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 3.0 Brasil, com o crédito junto a ela.</li>
</ul>
"""

def corpo_dataset_notebooks() -> str:
    return """
<figure class="foto">
<img src="foto-servidores.jpg" width="1200" height="675" fetchpriority="high"
alt="Cabos de rede numerados ligados a servidores em um centro de dados, com luzes azuis e verdes ao fundo"/>
<figcaption>Cabos de rede em servidores de um centro de dados, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Wikimedia_Foundation_Servers_2015-88.jpg">Victor Grigas, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/3.0/deed.pt">licença Creative Commons Atribuição-CompartilhaIgual 3.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso, a foto original é em 3 por 2.</figcaption>
</figure>

<p class="resposta">O Observatório coleta 49 séries de indicadores do Banco Central, as taxas de
juros que cada instituição informa para o crédito e os preços de combustíveis da ANP. Esse
acervo virou um pacote público, o dataset do site, publicado no Kaggle e no Hugging Face e
republicado a cada mês. Sobre esse pacote, rodamos <strong>nove análises em notebooks
públicos</strong>, com código aberto e as saídas à vista. Este artigo reúne o que elas mostram:
a inflação comeu quase metade do poder de compra de 2015 para cá, o crédito mais caro do país
passa de 500 por cento ao ano na mediana e o salário mínimo ganhou poder de compra por dentro,
mas perdeu um pouco em dólares.</p>

<p>Cada análise lê só os arquivos do pacote público, sem nenhuma planilha por fora. Quem quiser
refazer qualquer conta deste texto baixa o mesmo pacote, abre o notebook correspondente e roda
de novo. Os gráficos ao longo do artigo são as saídas dos próprios notebooks, reproduzidas como
foram geradas, com o crédito e o link de cada um. A página de
<a href="../../dados/">dados abertos</a> do site reúne o pacote, as licenças de cada fonte e os
endereços de download.</p>

<h2>Inflação e poder de compra</h2>
<p>A primeira pergunta foi sobre a meta de inflação. Comparando o IPCA de dezembro de cada ano
com o teto da meta vigente, o índice <strong>estourou o teto em 5 dos 11 anos completos</strong> entre
2015 e 2025 (2015, 2016, 2021, 2022 e 2024). Em novembro de 2026, o IPCA acumulado em 12 meses
está em <strong>4,82 por cento</strong>, acima do teto de 4,50 por cento da meta atual. O cálculo usa a
série 13521, da meta de inflação, e a 13522, do IPCA em 12 meses, as duas do SGS do Banco
Central.</p>
<figure class="foto">
<img src="graf-ipca-teto.jpg" width="993" height="516" loading="lazy"
alt="Gráfico de barras do IPCA de dezembro de cada ano, de 2015 a 2025, com a linha do teto da meta de inflação de cada ano e os anos de estouro destacados"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/em-quantos-anos-o-ipca-estourou-o-teto-da-meta-de">Em quantos anos o IPCA estourou o teto da meta de inflação?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>
<figure class="foto">
<img src="graf-ipca-12-meses.jpg" width="993" height="516" loading="lazy"
alt="Gráfico de linha do IPCA acumulado em 12 meses, de janeiro de 2015 a novembro de 2026, com os picos de 2015 e de 2021 e 2022 acima de 10 por cento e o fim do período em 4,82 por cento"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/em-quantos-anos-o-ipca-estourou-o-teto-da-meta-de">Em quantos anos o IPCA estourou o teto da meta de inflação?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>
<p>A segunda pergunta traduz o índice para o bolso. Cem reais de janeiro de 2015, corrigidos
pelo IPCA mês a mês, <strong>compram hoje 52 reais e 49 centavos</strong>. A inflação acumulada no
período é de 90,51 por cento, e manter o poder de compra daqueles cem reais exigiria 190 reais
e 51 centavos em novembro de 2026. A conta usa a série 433, o IPCA mensal do IBGE republicado
pelo Banco Central.</p>
<figure class="foto">
<img src="graf-poder-de-compra.jpg" width="993" height="516" loading="lazy"
alt="Gráfico de linha do poder de compra de 100 reais de janeiro de 2015, caindo mês a mês até 52 reais e 49 centavos em novembro de 2026"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/quanto-r-100-de-2015-compram-hoje">Quanto R$ 100 de 2015 compram hoje?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>
<p>O salário mínimo conta a história pelo outro lado. O piso nacional saiu de 788 reais em 2015
para 1.621 reais em 2026. Descontado o IPCA, o <strong>ganho real foi de 9,3 por cento</strong> no
período, o que mostra que os reajustes repuseram a inflação e um pouco mais. Em dólares, pela
PTAX média de cada mês, o caminho foi o inverso: o mínimo valia <strong>299 dólares em 2015 e
vale 285 dólares em 2026</strong>. As séries são a 1619, do salário mínimo, a 1, da PTAX, e a 433,
do IPCA, e a página do <a href="../../indicadores/salario-minimo/">indicador do salário
mínimo</a> guarda o histórico completo.</p>
<figure class="foto">
<img src="graf-salario-real.jpg" width="993" height="516" loading="lazy"
alt="Gráfico com duas linhas, o salário mínimo nominal subindo de 788 para 1.621 reais e o salário mínimo real, em preços de janeiro de 2015, subindo com degraus menores no mesmo período"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/sal-rio-m-nimo-em-d-lares-e-em-poder-de-compra">Salário mínimo em dólares e em poder de compra: o que mudou desde 2015?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>
<figure class="foto">
<img src="graf-salario-dolar.jpg" width="993" height="516" loading="lazy"
alt="Gráfico de linha do salário mínimo convertido em dólares pela PTAX média mensal, oscilando entre 2015 e 2026 e terminando em 285 dólares, abaixo dos 299 dólares do começo"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/sal-rio-m-nimo-em-d-lares-e-em-poder-de-compra">Salário mínimo em dólares e em poder de compra: o que mudou desde 2015?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>

<h2>Juros na ponta e o rendimento de quem guardou</h2>
<p>O mapa dos juros usa as taxas que as próprias instituições informam ao Banco Central, na
janela de 4 a 10 de dezembro de 2026. No cheque especial para pessoa física, a <strong>mediana é
de 155,2 por cento ao ano</strong> entre 27 instituições, com taxas de 29,5 a 223,0 por cento ao
ano. No rotativo do cartão de crédito, a <strong>mediana é de 500,8 por cento ao ano</strong> entre
63 instituições. Mediana é o valor do meio da lista ordenada: metade das instituições cobra
acima dela e metade, abaixo. A seção de <a href="../../taxas-de-juros/">juros por banco</a> do
site mostra a taxa de cada instituição, atualizada a cada coleta.</p>
<figure class="foto">
<img src="graf-cheque-especial.jpg" width="993" height="806" loading="lazy"
alt="Gráfico de barras horizontais com a taxa anual do cheque especial para pessoa física de 27 instituições, da menor, de 29,5 por cento, à maior, de 223,0 por cento, com a linha da mediana em 155,2 por cento ao ano"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/o-mapa-dos-juros-cheque-especial-e-rotativo-por-b">O mapa dos juros: quanto cada banco cobra no cheque especial e no rotativo?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>
<figure class="foto">
<img src="graf-rotativo.jpg" width="993" height="516" loading="lazy"
alt="Gráfico com a distribuição das taxas anuais do rotativo do cartão de crédito para pessoa física entre 63 instituições, com a mediana marcada em 500,8 por cento ao ano"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/o-mapa-dos-juros-cheque-especial-e-rotativo-por-b">O mapa dos juros: quanto cada banco cobra no cheque especial e no rotativo?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>
<p>Do outro lado do balcão, o notebook do rendimento aplicou 10 mil reais de janeiro de 2015,
sem aportes, em três indexadores. Em dezembro de 2026, o saldo é de <strong>31.511 reais e 42
centavos na Selic</strong> e de <strong>31.470 reais e 87 centavos no CDI</strong>, um empate técnico.
Na poupança, o mesmo dinheiro virou <strong>20.929 reais e 29 centavos</strong>, mais de 10 mil reais
atrás. As séries são a 4390, da Selic acumulada, a 4391, do CDI acumulado, e a 195, do
rendimento da poupança. Para comparar produtos de verdade, com imposto e prazo, o site tem o
<a href="../../comparador-renda-fixa/">comparador de renda fixa</a>.</p>
<figure class="foto">
<img src="graf-dez-mil.jpg" width="993" height="536" loading="lazy"
alt="Gráfico de linhas do saldo de 10 mil reais aplicados em janeiro de 2015, sem aportes, com Selic e CDI subindo juntas até perto de 31,5 mil reais e a poupança terminando em 20.929 reais em dezembro de 2026"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/r-10-mil-desde-2015-selic-cdi-ou-poupan-a">R$ 10 mil desde 2015: Selic, CDI ou poupança?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>

<h2>Combustíveis e câmbio</h2>
<p>A ANP mede o preço dos combustíveis desde 2001, e o pacote guarda essa história. A média
mensal nacional da gasolina comum saiu de <strong>1 real e 68 centavos por litro em julho de
2001</strong> para <strong>6 reais e 47 centavos em novembro de 2026</strong>. No retrato por estado de
novembro de 2026, o litro mais barato está no Rio Grande do Sul, a 6 reais e 11 centavos, e o
mais caro em Roraima, a 7 reais e 57 centavos, uma diferença de 1 real e 46 centavos por litro
dentro do mesmo mês. Na semana de 13 a 19 de dezembro de 2026, a média nacional ficou em 6
reais e 45 centavos por litro, em 4.289 postos pesquisados. A seção de
<a href="../../combustiveis/">combustíveis</a> do site traz a semana mais recente e o retrato de
cada estado.</p>
<figure class="foto">
<img src="graf-gasolina-historia.jpg" width="993" height="516" loading="lazy"
alt="Gráfico de linha da média mensal nacional do preço da gasolina comum, de 1 real e 68 centavos em julho de 2001 a 6 reais e 47 centavos em novembro de 2026"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/gasolina-por-estado-a-hist-ria-desde-2001">Gasolina por estado: a história dos preços desde 2001</a>, publicado no Kaggle pelo Observatório de Taxas, com dados da ANP.</figcaption>
</figure>
<figure class="foto">
<img src="graf-gasolina-estados.jpg" width="993" height="756" loading="lazy"
alt="Gráfico de barras horizontais com o preço médio da gasolina comum por estado em novembro de 2026, do Rio Grande do Sul, a 6 reais e 11 centavos, a Roraima, a 7 reais e 57 centavos por litro"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/gasolina-por-estado-a-hist-ria-desde-2001">Gasolina por estado: a história dos preços desde 2001</a>, publicado no Kaggle pelo Observatório de Taxas, com dados da ANP.</figcaption>
</figure>
<p>A pergunta seguinte é a que aparece em toda alta do dólar: a gasolina acompanha? Cruzando a
PTAX média mensal com o preço médio da gasolina de janeiro de 2015 a novembro de 2026, a
<strong>correlação entre os níveis das duas séries é de 0,81</strong>, bem alta. Mas a correlação
entre as <strong>variações de um mês para o outro é de menos 0,09</strong>, ou seja, perto de zero.
As duas sobem juntas ao longo dos anos, e no mês a mês a alta do dólar não vem acompanhada da
gasolina no mesmo mês, porque entre o câmbio e a bomba moram reajustes escalonados, tributos e
estoques. É a mesma leitura que a página do <a href="../../indicadores/dolar/">indicador do
dólar</a> permite fazer com a série viva.</p>
<figure class="foto">
<img src="graf-dolar-gasolina-niveis.jpg" width="993" height="536" loading="lazy"
alt="Gráfico com o dólar PTAX e o preço da gasolina desde 2015, os dois rebaseados para a mesma base, subindo juntos ao longo dos anos"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/d-lar-e-gasolina-andam-juntos">Dólar e gasolina andam juntos?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>
<figure class="foto">
<img src="graf-dolar-gasolina-variacoes.jpg" width="845" height="562" loading="lazy"
alt="Gráfico de dispersão das variações mensais do dólar contra as variações mensais da gasolina, de 2015 a 2026, com os pontos espalhados sem uma linha clara, mostrando correlação perto de zero"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/d-lar-e-gasolina-andam-juntos">Dólar e gasolina andam juntos?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>

<h2>O aluguel entre dois índices</h2>
<p>Um aluguel de 2 mil reais de janeiro de 2020, reajustado mês a mês até novembro de 2026,
chega a <strong>3.318 reais e 77 centavos pelo IGP-M</strong> e a <strong>2.907 reais e 50 centavos pelo
IPCA</strong>. A diferença é de <strong>411 reais e 27 centavos por mês</strong>, ou 4.935 reais e 24
centavos em um ano de contrato. O IGP-M, que carrega preços do atacado e do câmbio, disparou
em 2020 e 2021 e puxou a diferença; o IPCA, que mede o consumo das famílias, subiu de forma
mais espalhada. As séries são a 189, do IGP-M, e a 433, do IPCA. A conta do seu contrato está
na página de <a href="../../reajuste/">reajuste</a> e no
<a href="../../guias/reajuste-de-aluguel/">guia de reajuste de aluguel</a>.</p>
<figure class="foto">
<img src="graf-aluguel.jpg" width="991" height="536" loading="lazy"
alt="Gráfico de linhas de um aluguel de 2 mil reais de janeiro de 2020 corrigido mês a mês, com a linha do IGP-M terminando em 3.318 reais e 77 centavos e a do IPCA em 2.907 reais e 50 centavos, em novembro de 2026"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/aluguel-de-r-2-000-em-2020-pelo-igp-m-e-pelo-ipca">Aluguel de R$ 2.000 em 2020: quanto seria hoje pelo IGP-M e pelo IPCA?</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>

<h2>A dívida e o preço do dinheiro</h2>
<p>A última análise junta as duas pontas da política econômica. A dívida bruta do governo
geral, na série 13762 do Banco Central, saiu de <strong>57,16 por cento do PIB em janeiro de
2015</strong> para <strong>83,28 por cento em outubro de 2026</strong>, com pico de <strong>87,66 por cento
em outubro de 2020</strong>, no auge do gasto da pandemia. No mesmo período, a meta da Selic, a
série 432, saiu de 11,75 por cento ao ano, desceu a 2 por cento em 2020 e 2021 e voltou a 13,75
por cento, onde está desde setembro de 2026. Dívida maior com juro de volta ao topo é a
combinação que encarece o serviço da dívida, e é o pano de fundo da projeção do Tesouro que
este site acompanhou na matéria sobre o
<a href="../divida-bruta-pico-92-1-por-cento-2031-tesouro/">pico de 92,1 por cento do PIB em
2031</a>. A série viva fica no <a href="../../indicadores/divida-bruta/">indicador da dívida
bruta</a>.</p>
<figure class="foto">
<img src="graf-divida-selic.jpg" width="993" height="536" loading="lazy"
alt="Gráfico com duas linhas, a dívida bruta do governo geral em por cento do PIB subindo de 57 para 83 por cento entre 2015 e 2026, com pico em 2020, e a meta da Selic descendo a 2 por cento em 2020 e voltando a 13,75 por cento no fim do período"/>
<figcaption>Gráfico do notebook <a href="https://www.kaggle.com/code/iosbilario/o-custo-da-d-vida-d-vida-bruta-contra-selic">O custo da dívida: a dívida bruta contra a Selic</a>, publicado no Kaggle pelo Observatório de Taxas.</figcaption>
</figure>

<h2>Como reproduzir cada conta</h2>
<p>O pacote tem 105 arquivos em JSON e CSV, com os históricos das 49 séries, o catálogo de
séries, as taxas de juros por instituição e os combustíveis por estado e por semana, perto de
3,7 megabytes no total. Ele é republicado de forma automática no dia 5 de cada mês, a partir da
coleta que o site já faz das fontes oficiais. Está em dois endereços públicos, o
<a href="https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas">dataset no
Kaggle</a> e o <a href="https://huggingface.co/datasets/iosbilario/observatorio-de-taxas">dataset
no Hugging Face</a>, e cada um dos nove notebooks traz o dataset anexado como entrada, com o
código que gerou cada gráfico e cada número deste artigo. Quem prefere consultar sem baixar
nada tem a <a href="../../api/">API pública</a> do site e o servidor MCP, e quem quer conferir
um número específico encontra a série, com fonte e data, nas páginas de indicadores.</p>
<p>Este texto é informativo e não é recomendação de investimento nem de crédito. Os números
são os da rodada de dezembro de 2026 do dataset, gerados da coleta do site sobre as fontes
oficiais citadas nas fontes, e as taxas de juros são as informadas pelas instituições ao Banco
Central na janela indicada.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../dados/">Dados abertos</a> <a class="pill" href="../../comparador-renda-fixa/">Comparador de renda fixa</a> <a class="pill" href="../../taxas-de-juros/">Juros por banco</a> <a class="pill" href="../../combustiveis/">Combustíveis</a> <a class="pill" href="../../reajuste/">Reajuste de aluguel</a> <a class="pill" href="../../indicadores/salario-minimo/">Salário mínimo</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/em-quantos-anos-o-ipca-estourou-o-teto-da-meta-de">Em quantos anos o IPCA estourou o teto da meta de inflação?</a>, notebook público no Kaggle, dezembro de 2026: IPCA de dezembro contra o teto da meta de cada ano, com as séries 13521 e 13522 do SGS.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/quanto-r-100-de-2015-compram-hoje">Quanto R$ 100 de 2015 compram hoje?</a>, notebook público no Kaggle, dezembro de 2026: poder de compra de 100 reais de janeiro de 2015 em 52 reais e 49 centavos em novembro de 2026 e inflação acumulada de 90,51 por cento, com a série 433 do SGS.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/o-mapa-dos-juros-cheque-especial-e-rotativo-por-b">O mapa dos juros: quanto cada banco cobra no cheque especial e no rotativo?</a>, notebook público no Kaggle, dezembro de 2026: medianas de 155,2 por cento ao ano no cheque especial, entre 27 instituições, e de 500,8 por cento ao ano no rotativo, entre 63, na janela de 4 a 10 de dezembro de 2026.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/r-10-mil-desde-2015-selic-cdi-ou-poupan-a">R$ 10 mil desde 2015: Selic, CDI ou poupança?</a>, notebook público no Kaggle, dezembro de 2026: saldos de 31.511 reais e 42 centavos na Selic, 31.470 reais e 87 centavos no CDI e 20.929 reais e 29 centavos na poupança, com as séries 4390, 4391 e 195 do SGS.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/gasolina-por-estado-a-hist-ria-desde-2001">Gasolina por estado: a história dos preços desde 2001</a>, notebook público no Kaggle, dezembro de 2026: gasolina comum de 1 real e 68 centavos em julho de 2001 a 6 reais e 47 centavos em novembro de 2026, estados entre 6 reais e 11 centavos e 7 reais e 57 centavos, e média nacional de 6 reais e 45 centavos na semana de 13 a 19 de dezembro de 2026, com dados da ANP.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/aluguel-de-r-2-000-em-2020-pelo-igp-m-e-pelo-ipca">Aluguel de R$ 2.000 em 2020: quanto seria hoje pelo IGP-M e pelo IPCA?</a>, notebook público no Kaggle, dezembro de 2026: aluguel de 2 mil reais a 3.318 reais e 77 centavos pelo IGP-M e a 2.907 reais e 50 centavos pelo IPCA, com as séries 189 e 433 do SGS.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/sal-rio-m-nimo-em-d-lares-e-em-poder-de-compra">Salário mínimo em dólares e em poder de compra: o que mudou desde 2015?</a>, notebook público no Kaggle, dezembro de 2026: ganho real de 9,3 por cento e queda de 299 para 285 dólares, com as séries 1619, 1 e 433 do SGS.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/d-lar-e-gasolina-andam-juntos">Dólar e gasolina andam juntos?</a>, notebook público no Kaggle, dezembro de 2026: correlação de 0,81 entre os níveis mensais da PTAX e do preço da gasolina e de menos 0,09 entre as variações mensais, de janeiro de 2015 a novembro de 2026.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/code/iosbilario/o-custo-da-d-vida-d-vida-bruta-contra-selic">O custo da dívida: a dívida bruta contra a Selic</a>, notebook público no Kaggle, dezembro de 2026: dívida bruta de 57,16 por cento do PIB em janeiro de 2015 a 83,28 por cento em outubro de 2026, pico de 87,66 por cento em outubro de 2020, com as séries 13762 e 432 do SGS.</li>
<li>Observatório de Taxas. <a href="https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas">Brazilian Indicators, dataset público no Kaggle</a> e <a href="https://huggingface.co/datasets/iosbilario/observatorio-de-taxas">dataset público no Hugging Face</a>: o pacote com os históricos das 49 séries, as taxas de juros por instituição e os combustíveis, republicado mensalmente a partir da coleta do site.</li>
<li>Banco Central do Brasil. Sistema Gerenciador de Séries Temporais, séries 1, 189, 195, 432, 433, 1619, 4390, 4391, 13521, 13522 e 13762, e o serviço de taxas de juros de crédito por instituição, tudo republicado no dataset citado acima. Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), levantamento semanal de preços de combustíveis, idem.</li>
<li>Imagens: a foto que abre este artigo é de Victor Grigas, via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 3.0, com o crédito junto a ela. Os gráficos ao longo do artigo são as saídas dos notebooks citados nas fontes, geradas do dataset público e reproduzidas como foram publicadas no Kaggle, com o crédito junto a cada uma.</li>
</ul>
"""

def corpo_icms_combustiveis() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 29 de dezembro de 2026.</strong> Os valores novos do ICMS dos combustíveis
já estão publicados e têm data para começar. Eles saíram nos Convênios ICMS nº 127 e nº 128, de 27
de outubro de 2026, do Confaz, publicados no Diário Oficial da União de 28 de outubro pelo Despacho
nº 50, com ratificação nacional no Ato Declaratório nº 27, de 29 de outubro. Os efeitos começam em
1º de fevereiro de 2027. Até 31 de janeiro de 2027, valem os valores de hoje, e nada muda na bomba
em janeiro por causa deste reajuste. Uma segunda frente, a federal, pode mexer no preço já em
janeiro, mas ela ainda depende de decreto e entra nesta matéria como apuração de imprensa, na seção
própria dela, separada do fato do Confaz. Quando os valores novos entrarem em vigor, esta mesma
matéria será atualizada.</p>
</div>

<figure class="foto">
<img src="foto-bomba.jpg" width="1200" height="675" fetchpriority="high"
alt="Bomba de combustível em posto no Brasil, com os bicos de etanol comum, gasolina aditivada e gasolina comum lado a lado"/>
<figcaption>Bomba de combustível em posto no Brasil, com os bicos de etanol, gasolina aditivada e
gasolina comum lado a lado, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Ethanol_fuel_pump_Brazil.jpg">Harry Wood, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/2.0/">licença Creative Commons Atribuição-CompartilhaIgual 2.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso, a foto original é em 4 por 3.</figcaption>
</figure>

<p class="resposta">O imposto estadual sobre combustíveis é um valor fixo por litro ou por quilo,
igual no país inteiro, e ele sobe em 1º de fevereiro de 2027. A gasolina ganha <strong>7 centavos
por litro</strong> de ICMS, o diesel ganha <strong>13 centavos por litro</strong> e o gás de cozinha
ganha <strong>7 centavos por quilo</strong>, o que dá 91 centavos a mais no botijão de 13 quilos. O reajuste
foi decidido em outubro, então ele não é surpresa de véspera, e dá para medir hoje o tamanho dele
sobre o preço que a ANP encontrou nas bombas na semana do Natal.</p>

<h2>Os valores novos, combustível por combustível</h2>
<ul>
<li><strong>Gasolina e etanol anidro.</strong> O ICMS passa de 1,57 para 1,64 real por litro, alta de 7
centavos, ou 4,5 por cento. É o Convênio ICMS nº 127, que altera o Convênio ICMS nº 15, de 2023. O
etanol anidro é o que entra na mistura da gasolina vendida nos postos.</li>
<li><strong>Diesel e biodiesel.</strong> O ICMS passa de 1,17 para 1,30 real por litro, alta de 13 centavos,
ou 11,1 por cento, a maior dos três. É o Convênio ICMS nº 128, que altera o Convênio ICMS nº 199, de
2022.</li>
<li><strong>Gás de cozinha, o GLP.</strong> O ICMS passa de 1,47 para 1,54 real por quilo, alta de 7 centavos,
ou 4,8 por cento, também pelo Convênio ICMS nº 128, que cobre ainda o gás liquefeito derivado de gás
natural. No botijão de 13 quilos, o imposto embutido vai de 19,11 para 20,02 reais.</li>
</ul>
<p>Esse imposto é monofásico, quer dizer que ele é cobrado uma única vez, no começo da cadeia, na
refinaria, no produtor ou no importador, e depois embutido no preço que circula até a bomba. Como o
valor é fixo por litro, ele não sobe nem desce com o preço do posto, e é por isso que existe uma
atualização anual marcada. A Lei Complementar nº 192, de 2022, manda o Confaz revisar os valores, e
a conta deste ano comparou os preços médios mensais que a ANP divulgou de fevereiro a setembro de
2026 com os do mesmo período de 2025, segundo a nota do Comsefaz, o comitê dos secretários estaduais
de Fazenda. Combustível mais caro na média do ano, imposto fixo recalibrado para cima.</p>

<h2>O tamanho do reajuste na bomba de hoje</h2>
<p>O Observatório coleta toda semana o Levantamento de Preços de Combustíveis da ANP, a mesma
pesquisa que alimenta a conta do Confaz. Na semana mais recente publicada, a de 20 a 26 de dezembro
de 2026, coletada pelo site em 29 de dezembro, a média do Brasil ficou em 6,44 reais por litro de
gasolina comum, 6,73 reais por litro de diesel e 116,00 reais no botijão de 13 quilos. O gráfico
abaixo é dessa coleta, com o histórico mensal da gasolina e do diesel desde 2021.</p>
<figure class="embed">
<svg viewBox="0 0 800 300" width="100%" role="img" aria-label="Histórico mensal do preço médio da gasolina comum e do diesel no Brasil, de janeiro de 2021 a novembro de 2026, na coleta da ANP republicada pelo Observatório de Taxas" style="display:block;width:100%;max-width:100%;height:auto;border:1px solid var(--linha);border-radius:10px;background:#fff">
<line x1="46" y1="276" x2="790" y2="276" stroke="#9aa39d" stroke-width="1"/>
<line x1="46" y1="26" x2="790" y2="26" stroke="#e3e3e3" stroke-width="1"/>
<text x="46" y="18" font-size="12" fill="#555">máx 7,46 reais</text>
<text x="46" y="292" font-size="12" fill="#555">mín 3,70 reais</text>
<path d="M46.0 214.5 L56.6 192.6 L67.3 157.2 L77.9 159.6 L88.5 149.3 L99.1 143.8 L109.8 135.8 L120.4 127.4 L131.0 117.8 L141.7 100.3 L152.3 73.6 L162.9 78.5 L173.5 80.8 L184.2 83.1 L194.8 55.8 L205.4 40.3 L216.1 38.0 L226.7 39.9 L237.3 119.7 L247.9 163.5 L258.6 189.4 L269.2 196.7 L279.8 186.7 L290.5 191.4 L301.1 186.1 L311.7 183.4 L322.3 154.9 L333.0 155.5 L343.6 163.5 L354.2 164.2 L364.9 148.9 L375.5 142.2 L386.1 134.3 L396.7 140.9 L407.4 147.5 L418.0 149.5 L428.6 151.5 L439.3 139.6 L449.9 140.2 L460.5 136.3 L471.1 132.3 L481.8 132.9 L492.4 120.3 L503.0 115.7 L513.7 117.7 L524.3 117.0 L534.9 116.3 L545.5 113.7 L556.2 111.0 L566.8 99.1 L577.4 100.4 L588.1 101.7 L598.7 104.4 L609.3 107.7 L619.9 109.0 L630.6 110.4 L641.2 110.4 L651.8 109.7 L662.5 111.7 L673.1 110.4 L683.7 101.7 L694.3 103.0 L705.0 83.8 L715.6 73.8 L726.2 80.5 L736.9 81.8 L747.5 85.1 L758.1 87.8 L768.7 87.1 L779.4 89.1 L790.0 91.8" fill="none" stroke="#B8912A" stroke-width="2"/>
<path d="M46.0 276.0 L56.6 259.1 L67.3 239.1 L77.9 242.4 L88.5 224.6 L99.1 222.3 L109.8 216.7 L120.4 215.2 L131.0 207.5 L141.7 187.2 L152.3 165.5 L162.9 166.3 L173.5 156.4 L184.2 150.1 L194.8 103.8 L205.4 83.0 L216.1 67.2 L226.7 43.3 L237.3 26.0 L247.9 49.9 L258.6 66.5 L269.2 85.8 L279.8 84.4 L290.5 99.1 L301.1 101.1 L311.7 119.0 L322.3 130.9 L333.0 138.9 L343.6 164.8 L354.2 188.1 L364.9 193.4 L375.5 155.5 L386.1 117.7 L396.7 117.7 L407.4 117.7 L418.0 128.3 L428.6 132.3 L439.3 129.6 L449.9 132.3 L460.5 130.9 L471.1 130.9 L481.8 131.6 L492.4 127.0 L503.0 126.3 L513.7 127.0 L524.3 126.3 L534.9 124.3 L545.5 121.0 L556.2 117.7 L566.8 97.7 L577.4 99.7 L588.1 108.4 L598.7 119.0 L609.3 125.0 L619.9 125.0 L630.6 123.0 L641.2 123.6 L651.8 124.3 L662.5 123.0 L673.1 122.3 L683.7 119.7 L694.3 120.3 L705.0 58.5 L715.6 38.0 L726.2 58.5 L736.9 71.2 L747.5 82.5 L758.1 89.8 L768.7 76.5 L779.4 57.2 L790.0 57.2" fill="none" stroke="#2E7D52" stroke-width="2"/>
<circle cx="790" cy="91.8" r="3.5" fill="#B8912A"/>
<circle cx="790" cy="57.2" r="3.5" fill="#2E7D52"/>
<g font-size="12" fill="#555"><text x="46" y="298">2021</text><text x="174" y="298">2022</text><text x="301" y="298">2023</text><text x="429" y="298">2024</text><text x="556" y="298">2025</text><text x="684" y="298">2026</text></g>
<g font-size="13"><text x="560" y="48" fill="#2E7D52">Diesel, 6,99 reais em novembro</text><text x="560" y="112" fill="#B8912A">Gasolina, 6,47 reais em novembro</text></g>
</svg>
<figcaption>Preço médio mensal de revenda da gasolina comum (linha dourada) e do diesel (linha
verde) no Brasil, em reais por litro, de janeiro de 2021 a novembro de 2026. Fonte: Levantamento de
Preços de Combustíveis da ANP, na coleta do Observatório de Taxas, retrato de 29 de dezembro de
2026. A média semanal mais recente, a da semana de 20 a 26 de dezembro de 2026, e a média de cada
estado ficam na página completa, em <a href="../../combustiveis/">Combustíveis</a>.</figcaption>
</figure>
<p>Medido contra essa bomba de hoje, e supondo repasse integral do imposto ao preço final, o
reajuste representa o seguinte.</p>
<ul>
<li><strong>Gasolina.</strong> Os 7 centavos são 1,09 por cento dos 6,44 reais do litro. A fatia do ICMS no
preço médio subiria de 24,4 para 25,5 por cento. Num tanque de 50 litros, a conta aumenta 3,50
reais.</li>
<li><strong>Diesel.</strong> Os 13 centavos são 1,93 por cento dos 6,73 reais do litro, e a fatia do ICMS
subiria de 17,4 para 19,3 por cento. Num tanque de 50 litros, são 6,50 reais a mais. O diesel pesa
além do tanque de quem dirige, porque ele entra no frete e chega ao preço de quase tudo que viaja de
caminhão.</li>
<li><strong>Botijão de gás.</strong> Os 91 centavos do botijão de 13 quilos são 0,78 por cento dos 116,00
reais da média nacional.</li>
</ul>
<p>Repasse integral é hipótese de conta, não promessa de preço. O imposto é cobrado no começo da
cadeia e o preço da bomba também responde ao petróleo, ao câmbio e à concorrência entre postos, então
o preço de fevereiro pode subir mais ou menos que o imposto. O que está decidido e publicado é o
valor do imposto, e é ele que esta matéria registra. Quem quer acompanhar a bomba até lá encontra a
média da semana e a de cada estado em <a href="../../combustiveis/">Combustíveis</a>, com páginas
como a de <a href="../../combustiveis/sp/">São Paulo</a> e a do
<a href="../../combustiveis/rj/">Rio de Janeiro</a>.</p>

<h2>A parte federal de janeiro é outra história, e ainda é apuração</h2>
<p>Separado do fato do Confaz, existe um movimento federal que pode mexer na gasolina já em janeiro.
Segundo apuração do UOL publicada em 29 de dezembro, o governo deve reduzir a desoneração federal da
gasolina de 0,89 para 0,79 real por litro de gasolina pura, a que sai da refinaria, retomando parte
da cobrança que hoje está zerada. Como a gasolina do posto leva etanol anidro na mistura, o UOL
calcula um efeito potencial de cerca de 7 centavos por litro na bomba, ou 3,40 reais num tanque de
50 litros, se houver repasse integral. A Reuters ouviu uma fonte da área econômica no mesmo sentido.
Até o fechamento desta matéria, em 29 de dezembro, nenhum decreto com essa redução tinha sido
publicado, então o número é apuração de imprensa, não fato oficial. Se o decreto sair, esta matéria
será atualizada com o ato e a conta refeita, e os dois movimentos, o federal de janeiro e o estadual
de fevereiro, não devem ser somados como se fossem um só, porque têm donos, datas e instrumentos
diferentes.</p>
<p>Este texto é informativo e não é recomendação financeira. Preço de combustível muda por vários
motivos além do imposto, e a média nacional não é o preço do posto da sua rua.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../combustiveis/">Combustíveis, preços da ANP</a> <a class="pill" href="../../combustiveis/sp/">Combustíveis em São Paulo</a> <a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a> <a class="pill" href="../../noticias/ataque-dos-eua-a-cuba-dolar-e-combustiveis/">Ataque a Cuba, dólar e combustíveis</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Confaz, Conselho Nacional de Política Fazendária. Convênio ICMS nº 127, de 27 de outubro de 2026, que fixa o ICMS da gasolina e do etanol anidro em 1,64 real por litro, e Convênio ICMS nº 128, de 27 de outubro de 2026, que fixa o ICMS do diesel e do biodiesel em 1,30 real por litro e o do GLP e do GLGN em 1,54 real por quilo, os dois com efeitos a partir de 1º de fevereiro de 2027. Publicados pelo Despacho Confaz nº 50, de 27 de outubro de 2026, no Diário Oficial da União de 28 de outubro de 2026, edição 204, seção 1, página 36, com ratificação nacional pelo Ato Declaratório nº 27, de 29 de outubro de 2026. <a href="https://okai.com.br/confaz/documentos/2026-10-28/despacho-no-50-de-27-de-outubro-de-2026">Texto do Despacho nº 50 com os dois convênios</a>.</li>
<li>Comsefaz. <a href="https://comsefaz.org.br/novo/wp-content/uploads/2026/10/Nota-ad-rem-2027-2.pdf">Nota sobre a atualização das alíquotas ad rem de 2027</a>, de 28 de outubro de 2026, com a metodologia da atualização anual da Lei Complementar nº 192, de 2022, a comparação dos preços médios mensais da ANP de fevereiro a setembro de 2026 com o mesmo período de 2025 e os valores novos.</li>
<li>Agência SP, Governo de São Paulo. <a href="https://www.agenciasp.sp.gov.br/governo/entenda-como-e-tomada-a-decisao-da-atualizacao-do-icms-dos-combustiveis/">Entenda como é tomada a decisão da atualização do ICMS dos combustíveis</a>, com a deliberação unânime do Confaz e a aplicação igual em todos os estados a partir de 1º de fevereiro de 2027.</li>
<li>Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), Levantamento de Preços de Combustíveis, semana de 20 a 26 de dezembro de 2026 e histórico mensal até novembro de 2026, na coleta do Observatório de Taxas de 29 de dezembro de 2026, publicada em <a href="../../combustiveis/">Combustíveis</a>. Médias do Brasil de 6,44 reais por litro de gasolina comum, 6,73 reais por litro de diesel e 116,00 reais no botijão de 13 quilos.</li>
<li>UOL, coluna de Paula Gama, com apuração de Jéssica Sant'Ana. <a href="https://www.uol.com.br/carros/colunas/paula-gama/2026/12/29/gasolina-e-diesel-por-que-abastecer-pode-ficar-mais-caro-em-2027.htm">Gasolina e diesel, por que abastecer pode ficar mais caro em 2027</a>, publicada em 29 de dezembro de 2026, com a redução esperada da desoneração federal de 0,89 para 0,79 real por litro de gasolina pura e o efeito potencial de cerca de 7 centavos por litro na bomba. Apuração de imprensa, sem decreto publicado até 29 de dezembro de 2026.</li>
<li>Imagem: esta notícia não tem foto do fato. Os convênios são de outubro de 2026 e o fato novo é a proximidade da vigência, sem evento fotográfico próprio. A matéria abre com foto ilustrativa de bomba de combustível em posto no Brasil, de Harry Wood, via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 2.0, com o crédito junto a ela.</li>
</ul>
"""


def corpo_igpm_dezembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 29 de dezembro de 2026.</strong> A FGV IBRE divulgou nesta terça o IGP-M de
dezembro, com alta de 0,43 por cento no mês e de 6,73 por cento no acumulado de 2026. O índice
desacelerou bastante em relação aos 1,24 por cento de novembro, e o alívio veio do atacado. O preço
ao consumidor dentro do índice acelerou, de 0,39 para 0,74 por cento. Em dezembro de 2025, o
acumulado de 12 meses do IGP-M era de queda de 1,05 por cento, então o fechamento de 2026 inverte o
sinal do ano anterior. A próxima divulgação, a de janeiro, está marcada para 28 de janeiro de
2027.</p>
</div>

<figure class="foto">
<img src="foto-temperos.jpg" width="1200" height="675" fetchpriority="high"
alt="Temperos e especiarias em banca de feira livre no bairro da Saúde, em São Paulo"/>
<figcaption>Temperos em banca da feira livre do bairro da Saúde, em São Paulo, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Spices_of_Sa%C3%BAde_flea_market,_S%C3%A3o_Paulo,_Brazil.jpg">Wilfredo Rodríguez, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.pt">licença Creative Commons Atribuição-CompartilhaIgual 4.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso.</figcaption>
</figure>

<p class="resposta">Quem tem contrato reajustado pelo IGP-M fecha 2026 com um número redondo para a
conta do aniversário. O acumulado do ano é de <strong>6,73 por cento</strong>, e é esse percentual que entra
nos contratos que usam o índice de dezembro como referência. O mês, sozinho, foi de desaceleração,
porque as matérias-primas brutas caíram depois de uma alta forte em novembro. Mas o pedaço do índice
que mede o consumo subiu quase o dobro do mês anterior, puxado por energia elétrica, passagem aérea
e alimentos.</p>

<h2>Os três pedaços do índice</h2>
<p>O IGP-M junta três índices da FGV IBRE. O IPA, dos preços ao produtor, responde por cerca de 60
por cento do índice. O IPC, dos preços ao consumidor, por cerca de 30 por cento. E o INCC, do custo
da construção, por cerca de 10 por cento. A coleta vai do dia 21 do mês anterior ao dia 20 do mês de
referência. Em dezembro, os três andaram em ritmos bem diferentes.</p>
<ul>
<li><strong>IPA, atacado.</strong> Alta de 0,37 por cento em dezembro, depois de 1,62 por cento em novembro, e
7,23 por cento no ano. Dentro dele, as matérias-primas brutas caíram 0,94 por cento, depois de
subirem 2,82 por cento em novembro, enquanto os bens intermediários e os bens finais aceleraram.</li>
<li><strong>IPC, consumo.</strong> Alta de 0,74 por cento em dezembro, depois de 0,39 por cento em novembro, e
4,89 por cento no ano. Cinco das oito classes de despesa aceleraram, e a habitação passou de queda
de 0,09 por cento para alta de 1,31 por cento.</li>
<li><strong>INCC, construção.</strong> Alta de 0,22 por cento em dezembro, abaixo dos 0,30 por cento de
novembro, e 6,78 por cento no ano. A mão de obra subiu 7,59 por cento em 2026, acima dos 6,20 por
cento de materiais, equipamentos e serviços.</li>
</ul>
<p>Segundo André Braz, economista do FGV IBRE, a desaceleração do mês refletiu principalmente a
queda dos preços das matérias-primas brutas, com destaque para suínos, leite in natura e laranja. No
ano, a leitura dele é a inversa, porque os preços ao produtor foram a principal fonte de pressão do
IGP-M em 2026. A expectativa dos economistas ouvidos pela Reuters para dezembro era de alta de 0,38
por cento, um pouco abaixo dos 0,43 por cento que saíram.</p>

<h2>O ano inteiro na coleta do próprio site</h2>
<p>Desta vez o índice da manchete é uma série que o Observatório coleta. O gráfico abaixo é um embed
da <a href="../../retransmissora.html">Retransmissora</a> com o IGP-M mensal, série 189 do SGS do
Banco Central, com dados da FGV IBRE. Na nossa coleta, dezembro já entrou com os mesmos 0,43 por
cento divulgados, sem divergência. Recomputando o ano a partir dos 12 valores mensais da série, o
produto das variações dá 6,7322 por cento, que arredonda para os 6,73 por cento da FGV.</p>
<figure class="embed">
<iframe src="../../embed.html?s=189&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IGP-M mensal, série histórica do Observatório de Taxas"></iframe>
<figcaption>IGP-M, variação mensal em por cento, série 189 do SGS do Banco Central, com dados da
FGV IBRE. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da
série fica em <a href="../../indicadores/igp-m/">IGP-M</a>.</figcaption>
</figure>
<p>O ano foi de sobe e desce. O IGP-M caiu em quatro meses de 2026, com o fundo em julho, em menos
1,16 por cento, e teve o pico em abril, com 2,73 por cento. A sequência de janeiro a dezembro na
nossa coleta é esta, em por cento: 0,41, menos 0,73, 0,52, 2,73, 0,84, menos 0,50, menos 1,16, menos
0,22, 1,57, 1,47, 1,24 e 0,43. É esse caminho inteiro, e não o mês de dezembro sozinho, que produz o
acumulado de 6,73 por cento.</p>

<h2>O que muda para quem tem contrato</h2>
<p>O IGP-M é o índice de reajuste anual de muitos contratos de aluguel e de prestação de serviços. O
que vale no aniversário do contrato é o acumulado de 12 meses até o mês de referência escrito na
cláusula, e não a variação do mês isolada. Para os contratos que usam o acumulado até dezembro de
2026, a conta com a aplicação integral dos 6,73 por cento fica assim.</p>
<ul>
<li><strong>Aluguel de 1.000 reais.</strong> Vai a 1.067,30 reais, um aumento de 67,30 reais por mês.</li>
<li><strong>Aluguel de 1.500 reais.</strong> Vai a 1.600,95 reais.</li>
<li><strong>Aluguel de 2.000 reais.</strong> Vai a 2.134,60 reais.</li>
<li><strong>Aluguel de 2.500 reais.</strong> Vai a 2.668,25 reais.</li>
<li><strong>Aluguel de 3.000 reais.</strong> Vai a 3.201,90 reais.</li>
</ul>
<p>A comparação com o outro índice que aparece em contrato ajuda a dimensionar. Na nossa coleta, o
IPCA acumulado em 12 meses até novembro de 2026 está em 4,82 por cento, na série 13522 do Banco
Central. O IPCA de dezembro ainda não saiu, ele sai em janeiro, então a comparação é entre períodos
vizinhos e não idênticos. Com esses números, um aluguel de 2.000 reais reajustado pelo IPCA iria a
2.096,40 reais, e a diferença para o reajuste pelo IGP-M é de 38,20 reais por mês. Quem está
negociando contrato novo encontra essa diferença aberta, mês a mês, na nossa
<a href="../../reajuste/">calculadora de reajuste</a>.</p>
<p>Este texto é informativo e não é recomendação financeira nem orientação jurídica. Para reajustar
um contrato, confira o índice e o período escritos na cláusula.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/igp-m/">Indicador do IGP-M</a> <a class="pill" href="../../indicadores/igp-di/">Indicador do IGP-DI</a> <a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a> <a class="pill" href="../../reajuste/">Calculadora de reajuste</a> <a class="pill" href="../../correcao/">Correção monetária</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>FGV IBRE. IGP-M de dezembro de 2026, divulgação de 29 de dezembro de 2026: alta de 0,43 por cento no mês e de 6,73 por cento em 2026, IPA em 0,37 por cento no mês e 7,23 por cento no ano, matérias-primas brutas em menos 0,94 por cento, IPC em 0,74 por cento no mês e 4,89 por cento no ano, habitação de menos 0,09 para 1,31 por cento, INCC em 0,22 por cento no mês e 6,78 por cento no ano, mão de obra em 7,59 por cento no ano e declaração do economista André Braz. O portal da FGV não respondeu direto deste ambiente na manhã da divulgação, então a conferência foi feita sobre o release reproduzido na íntegra por Reuters, UOL e G1, com os mesmos números nos três veículos.</li>
<li>Banco Central do Brasil, SGS série 189, IGP-M mensal, dezembro de 2026 em 0,43 por cento e os 12 valores mensais de 2026, consultada na API pública do Banco Central e na coleta do Observatório em 29 de dezembro de 2026, sem divergência com a divulgação da FGV. O acumulado recomputado dos 12 meses é de 6,7322 por cento. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.189/dados/ultimos/14?formato=json">Valores recentes da série 189</a>.</li>
<li>Banco Central do Brasil, SGS série 13522, IPCA acumulado em 12 meses até novembro de 2026 em 4,82 por cento, na coleta do Observatório em 29 de dezembro de 2026.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa de temperos em banca de feira livre no bairro da Saúde, em São Paulo, de Wilfredo Rodríguez, via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 4.0, com o crédito junto a ela.</li>
</ul>
"""

def corpo_pnad_novembro() -> str:
    cit1 = marca_citacao(
        1,
        "PNAD Contínua: taxa de desocupação é de 5,0 por cento no trimestre encerrado em novembro",
        "Desocupação de 5,0 por cento, a menor da série iniciada em 2012, população ocupada "
        "recorde de 103,8 milhões e rendimento médio real de 3.843 reais no trimestre de "
        "setembro a novembro de 2026.",
        "https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/49191-taxa-de-desocupacao-e-de-5-0-e-taxa-de-subutilizacao-e-de-12-7-no-trimestre-encerrado-em-novembro",
        "IBGE")
    cit2 = marca_citacao(
        2,
        "SGS, série 24369: taxa de desocupação da PNAD Contínua",
        "O trimestre encerrado em novembro de 2026 marca 5,0 por cento, sem divergência com a "
        "divulgação do IBGE, e a sequência de 2026 cai de 5,4 por cento em janeiro a 5,0 por "
        "cento em novembro.",
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.24369/dados/ultimos/14?formato=json",
        "Banco Central do Brasil")
    cit3 = marca_citacao(
        3,
        "SGS, séries 432 e 13522: meta da Selic e IPCA em 12 meses",
        "Meta da Selic em 13,75 por cento ao ano e IPCA acumulado em 12 meses até novembro de "
        "2026 em 4,82 por cento, na coleta do Observatório em 29 de dezembro de 2026.")
    return f"""
<div class="situacao">
<p><strong>Situação em 29 de dezembro de 2026.</strong> O IBGE divulgou nesta terça a PNAD Contínua
do trimestre de setembro a novembro de 2026. A taxa de desocupação caiu para 5,0 por cento, a menor
da série histórica da pesquisa, iniciada em 2012. Eram 5,3 por cento no trimestre encerrado em
agosto e 5,2 por cento no mesmo trimestre de 2025, comparação que o IBGE trata como estabilidade.
A população ocupada bateu recorde, com 103,8 milhões de pessoas, e o rendimento médio real também,
com 3.843 reais. A próxima divulgação, a do trimestre encerrado em dezembro, está marcada para 29
de janeiro de 2027.</p>
</div>

<figure class="foto">
<img src="foto-trabalhador.jpg" width="1200" height="675" fetchpriority="high"
alt="Trabalhador eletricista trabalhando em um motor na porta da oficina, em São Paulo"/>
<figcaption>Trabalhador eletricista em oficina de São Paulo, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Electrician_at_the_Eletrotecnica_Bene_workshop,_Sao_Paulo.jpg">Wilfredo Rodríguez, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.pt">licença Creative Commons Atribuição-CompartilhaIgual 4.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso e deixa de fora a placa da oficina, que
tinha telefone; a foto original é quase quadrada.</figcaption>
</figure>

<p class="resposta">O Brasil fechou o trimestre até novembro com o menor desemprego já medido pela
PNAD Contínua. A taxa de desocupação ficou em <strong>5,0 por cento</strong>, com 5,5 milhões de pessoas
procurando trabalho sem encontrar. Do outro lado, 103,8 milhões de pessoas estavam ocupadas, o maior
contingente da série, e quem trabalha ganhou em média 3.843 reais por mês, já descontada a inflação,
também um recorde. Segundo o analista da pesquisa no IBGE, William Kratochwill, o movimento reflete
a sazonalidade típica do segundo semestre, que aquece a demanda por trabalho até novembro.</p>

<h2>Os números da divulgação</h2>
<ul>
<li><strong>Desocupação em 5,0 por cento.</strong> Queda de 0,3 ponto percentual sobre os 5,3 por cento do
trimestre encerrado em agosto. Os desocupados somam 5,5 milhões de pessoas, 279 mil a menos que no
trimestre anterior, uma queda de 4,8 por cento.</li>
<li><strong>Ocupação em recorde.</strong> São 103,8 milhões de ocupados, alta de 0,3 por cento no trimestre
(mais 316 mil pessoas) e de 0,8 por cento em um ano (mais 775 mil). O nível da ocupação, que é a
parcela das pessoas em idade de trabalhar que está ocupada, ficou em 59,0 por cento.</li>
<li><strong>Renda em recorde.</strong> O rendimento médio real habitual de todos os trabalhos foi de 3.843
reais, estável no trimestre e com alta real de 2,8 por cento em um ano, mais 103 reais sobre os 3.739
reais do mesmo trimestre de 2025. A massa de rendimentos chegou a 394 bilhões de reais por mês,
também recorde, com alta de 3,5 por cento em um ano.</li>
<li><strong>Subutilização em 12,7 por cento.</strong> A taxa que soma desocupados, quem trabalha menos horas
do que poderia e quem poderia trabalhar mas não procurou caiu 0,4 ponto no trimestre. São 14,4 milhões
de pessoas subutilizadas, o menor contingente da série.</li>
<li><strong>Informalidade em 37,4 por cento.</strong> São 38,8 milhões de trabalhadores informais entre os
ocupados. Os empregados com carteira no setor privado somam 39,4 milhões, com estabilidade no
trimestre e no ano, e os trabalhadores por conta própria, 26,1 milhões.</li>
</ul>

<h2>O que essa taxa mede, e o que ela não mede</h2>
<p>A PNAD Contínua não mede um mês isolado. Cada divulgação traz um trimestre móvel, desta vez
setembro, outubro e novembro de 2026, e a comparação oficial é com o trimestre encerrado três meses
antes, o de junho a agosto. Conta como desocupada a pessoa de 14 anos ou mais que estava sem
trabalho e procurou uma ocupação no período de referência. Quem está sem trabalho e não procurou,
por achar que não encontraria, entra em outra conta, a dos desalentados, que somaram 2,4 milhões de
pessoas. É por isso que a taxa de 5,0 por cento e a subutilização de 12,7 por cento contam histórias
diferentes do mesmo mercado, e as duas saíram na mesma divulgação.</p>

<h2>A sequência na coleta do próprio site</h2>
<p>Desta vez o índice da manchete é uma série que o Observatório coleta. O gráfico abaixo é um embed
da <a href="../../retransmissora.html">Retransmissora</a> com a taxa de desocupação, série 24369 do
SGS do Banco Central, com dados do IBGE. Na nossa coleta, o trimestre encerrado em novembro já
entrou com os mesmos 5,0 por cento divulgados pelo IBGE, sem divergência. A sequência de 2026 na
série, trimestre encerrado em cada mês, em por cento, é esta: 5,4 em janeiro, 5,8 em fevereiro, 6,1
em março, 5,8 em abril, 5,6 em maio, 5,4 em junho, 5,3 em julho, 5,3 em agosto, 5,2 em setembro, 5,1
em outubro e 5,0 em novembro. Depois do pico de março, a taxa caiu em quase todos os trimestres do
ano, e cada ponto novo empurrou o recorde um pouco mais para baixo.</p>
<figure class="embed">
<iframe src="../../embed.html?s=24369&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Taxa de desocupação, série histórica do Observatório de Taxas"></iframe>
<figcaption>Taxa de desocupação, em por cento, série 24369 do SGS do Banco Central, com dados do
IBGE (PNAD Contínua, trimestres móveis). Gráfico vivo do Observatório de Taxas, atualizado a cada
coleta, com revisão conferida em 29 de dezembro de 2026. A página completa da série fica em
<a href="../../indicadores/desemprego/">Taxa de desemprego</a>.</figcaption>
</figure>

<h2>Emprego recorde com a Selic em 13,75 por cento</h2>
<p>O recorde de emprego e de renda chega com o juro básico ainda alto. Na coleta do site, a meta da
Selic está em 13,75 por cento ao ano, na série 432 do Banco Central, e o IPCA acumulado em 12 meses
até novembro está em 4,82 por cento, na série 13522. Mercado de trabalho apertado costuma aparecer
nas discussões do Banco Central porque renda crescendo acima da inflação sustenta o consumo e pode
pressionar os preços de serviços, que dependem de mão de obra. É esse o pano de fundo que o leitor
encontra nas páginas de juros do site, e é também o que liga esta notícia às contas de quem assina
contrato.</p>
<p>Na prática, a renda recorde muda o tamanho das contas que o site explica. O rendimento médio de
3.843 reais equivale a 2,2 vezes o salário mínimo de 2027, de 1.743 reais, que vale a partir de 1º de
janeiro. A massa de 394 bilhões de reais por mês é a renda que paga aluguel, prestação e fatura, e é
sobre ela que incidem os reajustes e os juros que as calculadoras do site simulam. Quem vai comparar
o peso de uma prestação nova no orçamento encontra a conta aberta em
<a href="../../emprestimos-e-financiamentos/">empréstimos e financiamentos</a>, e quem quer ver o
efeito do juro básico no próprio dinheiro encontra em <a href="../../simulador-cdi/">simulador de
CDI</a>. Este texto é informativo e não é recomendação financeira nem orientação jurídica.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/desemprego/">Indicador do desemprego</a> <a class="pill" href="../../indicadores/meta-selic/">Indicador da Selic</a> <a class="pill" href="../../indicadores/salario-minimo/">Indicador do salário mínimo</a> <a class="pill" href="../../emprestimos-e-financiamentos/">Empréstimos e financiamentos</a> <a class="pill" href="../../simulador-cdi/">Simulador de CDI</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>{cit1}IBGE, Agência IBGE Notícias. PNAD Contínua do trimestre encerrado em novembro de 2026, divulgação de 29 de dezembro de 2026: taxa de desocupação de 5,0 por cento, a menor da série histórica iniciada em 2012, queda de 0,3 ponto sobre os 5,3 por cento do trimestre encerrado em agosto e estabilidade ante os 5,2 por cento do mesmo trimestre de 2025, população desocupada de 5,5 milhões (queda de 4,8 por cento, menos 279 mil pessoas), população ocupada recorde de 103,8 milhões (alta de 0,3 por cento no trimestre e de 0,8 por cento no ano), nível da ocupação de 59,0 por cento, subutilização de 12,7 por cento e 14,4 milhões de pessoas, informalidade de 37,4 por cento (38,8 milhões), empregados com carteira de 39,4 milhões, conta própria de 26,1 milhões, desalentados de 2,4 milhões, rendimento real habitual recorde de 3.843 reais (estável no trimestre e alta de 2,8 por cento no ano, mais 103 reais), massa de rendimento recorde de 394 bilhões de reais (alta de 3,5 por cento no ano), declaração do analista William Kratochwill sobre a sazonalidade do segundo semestre e próxima divulgação em 29 de janeiro de 2027. <a href="https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/49191-taxa-de-desocupacao-e-de-5-0-e-taxa-de-subutilizacao-e-de-12-7-no-trimestre-encerrado-em-novembro">Release do IBGE</a>.</li>
<li>{cit2}Banco Central do Brasil, SGS série 24369, taxa de desocupação da PNAD, trimestre encerrado em novembro de 2026 em 5,0 por cento e a sequência mensal de 2026, consultada na coleta do Observatório em 29 de dezembro de 2026, sem divergência com a divulgação do IBGE. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.24369/dados/ultimos/14?formato=json">Valores recentes da série 24369</a>.</li>
<li>{cit3}Banco Central do Brasil, SGS séries 432 e 13522, meta da Selic em 13,75 por cento ao ano e IPCA acumulado em 12 meses até novembro de 2026 em 4,82 por cento, na coleta do Observatório em 29 de dezembro de 2026.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa de um trabalhador eletricista em oficina de São Paulo, de Wilfredo Rodríguez, via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 4.0, com o crédito junto a ela.</li>
</ul>
"""


def corpo_tesouro_novembro() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 29 de dezembro de 2026.</strong> A Secretaria do Tesouro Nacional divulgou
nesta terça o Resultado do Tesouro Nacional de novembro. O governo central, que junta Tesouro
Nacional, Previdência Social e Banco Central, teve déficit primário de <strong>9,061 bilhões de
reais</strong> no mês, contra um déficit de 20,148 bilhões em novembro de 2025. Recomputando a partir
dos dois valores, a queda é de 55,0 por cento. O resultado veio melhor que a mediana das
expectativas do Prisma Fiscal, do Ministério da Fazenda, que apontava déficit de 11,9 bilhões de
reais. O resultado fechado de 2026 sai no fim de janeiro.</p>
</div>

<figure class="foto">
<img src="foto-congresso.jpg" width="1200" height="675" fetchpriority="high"
alt="Congresso Nacional ao amanhecer, em Brasília, com as torres e as cúpulas refletidas no espelho de água"/>
<figcaption>Congresso Nacional ao amanhecer, em Brasília, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Congresso_Nacional_(39856414471).jpg">Pedro França/Agência Senado, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso, a foto original é em 3 por 2.</figcaption>
</figure>

<p class="resposta">O déficit de novembro caiu pela metade porque a arrecadação cresceu bem mais
rápido que a despesa. E o acumulado do ano pede cuidado na leitura, porque o mesmo release traz
dois resultados diferentes para janeiro a novembro. Pelo resultado do período, o acumulado é um
<strong>déficit de 47,042 bilhões de reais</strong>. Pelo critério da meta fiscal, que exclui as despesas
que a lei permite deixar fora da meta, o acumulado é um <strong>superávit de 13,8 bilhões de
reais</strong>. Os dois estão certos, cada um no seu critério, e misturar os dois é o erro mais comum
na leitura desta divulgação.</p>

<h2>O mês em números</h2>
<p>Déficit primário é a conta antes dos juros da dívida. Em novembro, o governo central arrecadou
mais e gastou mais que no ano anterior, só que em velocidades bem diferentes.</p>
<ul>
<li><strong>Receita líquida de 193,3 bilhões de reais.</strong> Alta real de 10,5 por cento sobre novembro
de 2025, um acréscimo de 18,3 bilhões de reais em termos reais, já descontadas as transferências
para estados e municípios.</li>
<li><strong>Despesa total de 202,4 bilhões de reais.</strong> Alta real de 3,2 por cento, um acréscimo de
6,3 bilhões de reais em termos reais.</li>
<li><strong>Resultado de menos 9,061 bilhões de reais.</strong> Em outubro o sinal tinha sido o contrário,
com superávit de 52,268 bilhões de reais, o que mostra o tamanho da oscilação mensal desta conta,
que concentra receitas e despesas em meses específicos do ano.</li>
</ul>
<p>A diferença entre as duas velocidades, receita subindo 10,5 por cento e despesa subindo 3,2 por
cento em termos reais, é o que derruba o déficit de 20,148 bilhões para 9,061 bilhões em um ano.</p>

<h2>Os dois acumulados, cada um no seu critério</h2>
<p>Pelo <strong>resultado do período</strong>, com todas as despesas primárias dentro da conta, o governo
central acumula déficit de 47,042 bilhões de reais de janeiro a novembro de 2026. No mesmo período
de 2025 o déficit era de 83,8 bilhões de reais, então a redução é de cerca de 43,9 por cento em
valores nominais. Em 12 meses até novembro, o déficit primário soma 23,8 bilhões de reais, o
equivalente a 0,18 por cento do PIB.</p>
<p>Pelo <strong>critério da meta fiscal</strong>, a conta exclui as despesas que a lei autoriza deixar fora
da apuração da meta. Até novembro, essas despesas somavam 60,9 bilhões de reais, e elas incluem
parte dos gastos com precatórios, saúde, educação e o subsídio ao diesel. Excluídas elas, o
acumulado de janeiro a novembro vira superávit de 13,8 bilhões de reais. A meta de 2026 é de
superávit de 0,25 por cento do PIB, cerca de 34,3 bilhões de reais, com faixa de tolerância de 0,25
ponto percentual para mais ou para menos, o que coloca o limite inferior em resultado zero. É
contra esse limite inferior, e não contra o centro da meta, que o superávit de 13,8 bilhões se
compara neste momento do ano.</p>
<p>Quem lê só um dos dois números perde metade da história. O déficit de 47 bilhões mede o caixa do
período com tudo dentro. O superávit de 13,8 bilhões mede o cumprimento da regra que o governo se
deu. São perguntas diferentes, e o release responde as duas.</p>

<h2>O gráfico, com a série fiscal do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a
ferramenta de gráficos do Observatório, com o resultado primário do setor público consolidado
acumulado em 12 meses, em por cento do PIB, a série 5793 do SGS do Banco Central, que é a série que
este site coleta. Dois avisos de leitura. O recorte da série é mais largo que o do Tesouro, porque
ela junta estados, municípios e estatais ao governo central. E a convenção de sinal é a do Banco
Central nesta série, em que valor positivo é déficit e valor negativo é superávit. Na nossa coleta,
o último ponto é o de <strong>outubro de 2026, com 0,40 por cento do PIB</strong> de déficit acumulado em
12 meses. Em dezembro de 2025, a série marcava 0,43 por cento. O ponto de novembro entra na série
quando o Banco Central publicar as estatísticas fiscais do mês.</p>
<figure class="embed">
<iframe src="../../embed.html?s=5793&amp;de=2016-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Resultado primário do setor público consolidado, série histórica do Observatório de Taxas"></iframe>
<figcaption>Resultado primário do setor público consolidado, acumulado em 12 meses em por cento do
PIB, série 5793 do SGS do Banco Central. Na convenção desta série, valor positivo é déficit. Gráfico
vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/resultado-primario/">Indicador de resultado primário</a>.</figcaption>
</figure>
<p>Comparando os recortes com cuidado, o sentido é o mesmo nos dois. O déficit em 12 meses do
governo central, de 0,18 por cento do PIB na conta do Tesouro, e o do setor público consolidado, de
0,40 por cento do PIB em outubro na série do Banco Central, estão bem abaixo dos níveis que a
própria série registrava no começo da década, e a melhora de 2026 aparece nas duas leituras.</p>

<h2>O que isso faz com a dívida e com os juros</h2>
<p>Déficit primário menor pede menos financiamento novo, e é por esse caminho que o resultado do mês
conversa com a dívida. Só que a dívida bruta não depende só do primário, porque os juros entram na
conta pelo resultado nominal, que este site acompanha na série do
<a href="../../indicadores/resultado-nominal/">resultado nominal</a>. Na nossa coleta, a
<a href="../../indicadores/divida-bruta/">dívida bruta do governo geral</a> estava em 83,28 por
cento do PIB em outubro de 2026, na série 13762 do Banco Central, contra 78,16 por cento no
fechamento de 2025. E o próprio Tesouro projetou, no Relatório de Projeções Fiscais publicado
ontem, que ela segue subindo até 92,1 por cento do PIB em 2031, como mostramos na matéria das
<a href="../divida-bruta-pico-92-1-por-cento-2031-tesouro/">projeções fiscais do Tesouro</a>.</p>
<p>Ou seja, o mês de novembro melhora a foto do primário sem mudar a trajetória que o Tesouro mesmo
desenhou para a dívida, porque o peso maior nessa trajetória é o juro. Segundo o secretário do
Tesouro Nacional, Daniel Leal, o governo central deve fechar 2026 com déficit primário efetivo
entre 0,4 e 0,5 por cento do PIB. Para o encerramento do ano, o Tesouro trabalha com déficit de 77
bilhões de reais no resultado do período, já considerada a limitação de empenho e movimentação
financeira de 12,3 bilhões de reais. Dezembro concentra despesas fortes, como o restante do décimo
terceiro, então a distância entre o acumulado de novembro e o fechamento do ano é parte normal
desta conta. O número que fecha 2026 sai no fim de janeiro, e é ele que entra na comparação final
com a meta.</p>
<p>Este texto é informativo e não é recomendação financeira nem orientação jurídica. Os números do
mês e dos acumulados são os do Resultado do Tesouro Nacional de novembro de 2026, e os números de
série são os da coleta do próprio site.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/resultado-primario/">Resultado primário</a> <a class="pill" href="../../indicadores/divida-bruta/">Dívida bruta do governo geral</a> <a class="pill" href="../../indicadores/divida-liquida/">Dívida líquida do setor público</a> <a class="pill" href="../../indicadores/resultado-nominal/">Resultado nominal</a> <a class="pill" href="../divida-bruta-pico-92-1-por-cento-2031-tesouro/">Projeções fiscais: pico da dívida em 92,1 por cento em 2031</a> <a class="pill" href="../../indicadores/meta-selic/">Meta Selic</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Secretaria do Tesouro Nacional, Ministério da Fazenda. <a href="https://www.tesourotransparente.gov.br/publicacoes/boletim-resultado-do-tesouro-nacional-rtn/2026/11">Boletim Resultado do Tesouro Nacional, novembro de 2026</a>, publicado em 29 de dezembro de 2026 no Tesouro Transparente, com o boletim, o sumário executivo, a apresentação e as tabelas anexas: déficit primário do governo central de 9,1 bilhões de reais em novembro, ante 20,1 bilhões em novembro de 2025, receita líquida com acréscimo real de 18,3 bilhões de reais (10,5 por cento) e despesa total com crescimento real de 6,3 bilhões de reais (3,2 por cento).</li>
<li>Resultado do Tesouro Nacional de novembro de 2026, valores exatos reproduzidos da divulgação da STN: déficit de 9,061 bilhões de reais em novembro de 2026 contra 20,148 bilhões em novembro de 2025, superávit de 52,268 bilhões em outubro de 2026, mediana do Prisma Fiscal de déficit de 11,9 bilhões, acumulado de janeiro a novembro em déficit de 47,042 bilhões de reais pelo resultado do período (contra 83,8 bilhões no mesmo período de 2025), despesas fora da meta de 60,9 bilhões de reais e superávit de 13,8 bilhões pelo critério da meta, déficit de 23,8 bilhões em 12 meses (0,18 por cento do PIB), meta de superávit de 34,3 bilhões de reais (0,25 por cento do PIB) com limite inferior em zero e previsão de déficit de 77 bilhões no encerramento do ano, considerada a limitação de 12,3 bilhões. A queda de 55,0 por cento de novembro foi recomputada pelo Observatório a partir de 9,061 e 20,148 bilhões.</li>
<li>Reuters. <a href="https://www.reuters.com/pt/economia/C2YN557ENZMNHM2OIR637VLIK4-2026-12-29/">Governo central tem déficit primário de R$ 9,061 bi em novembro</a>, 29 de dezembro de 2026: confirmação dos valores exatos do mês e a declaração do secretário do Tesouro Nacional, Daniel Leal, de que o governo central deve fechar 2026 com déficit primário efetivo entre 0,4 e 0,5 por cento do PIB.</li>
<li>Banco Central do Brasil, SGS série 5793, resultado primário do setor público consolidado acumulado em 12 meses em por cento do PIB, outubro de 2026 em 0,40 por cento e dezembro de 2025 em 0,43 por cento, na convenção da série em que valor positivo é déficit, consultada na coleta do Observatório em 29 de dezembro de 2026. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.5793/dados/ultimos/4?formato=json">Valores recentes da série 5793</a>.</li>
<li>Banco Central do Brasil, SGS série 13762, dívida bruta do governo geral em por cento do PIB, outubro de 2026 em 83,28 por cento e dezembro de 2025 em 78,16 por cento, consultada na coleta do Observatório em 29 de dezembro de 2026.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa do Congresso Nacional ao amanhecer, de Pedro França/Agência Senado, via Wikimedia Commons, sob a licença Creative Commons Atribuição 2.0, com o crédito junto a ela.</li>
</ul>
"""


def corpo_caged_novembro() -> str:
    cit1 = marca_citacao(
        1,
        "Ministério do Trabalho e Emprego: Novo Caged de novembro de 2026",
        "Saldo de novembro de 2026 negativo em 12.751 vagas formais, com 1.909.758 admissões "
        "e 1.922.509 desligamentos, estoque de 48.359.047 vínculos e acumulado de janeiro a "
        "novembro de 1.248.384 vagas, na divulgação de 30 de dezembro de 2026.",
        "",
        "Ministério do Trabalho e Emprego")
    cit2 = marca_citacao(
        2,
        "Reuters: projeções dos economistas para o Caged de novembro",
        "Os economistas ouvidos pela Reuters esperavam criação líquida de 20 mil vagas "
        "formais em novembro de 2026.",
        "https://www.reuters.com/pt/economia/2XHGQK4N3ZI65EEQZ7Z4NWATG4-2026-12-30/",
        "Reuters")
    cit3 = marca_citacao(
        3,
        "SGS, série 24369: taxa de desocupação da PNAD Contínua",
        "O trimestre encerrado em novembro de 2026 marca 5,0 por cento, sem divergência com a "
        "divulgação do IBGE, e a sequência de 2026 cai de 5,4 por cento em janeiro a 5,0 por "
        "cento em novembro.",
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.24369/dados/ultimos/14?formato=json",
        "Banco Central do Brasil")
    cit4 = marca_citacao(
        4,
        "SGS, séries 432 e 13522: meta da Selic e IPCA em 12 meses",
        "Meta da Selic em 13,75 por cento ao ano e IPCA acumulado em 12 meses até novembro de "
        "2026 em 4,82 por cento, na coleta do Observatório em 30 de dezembro de 2026.")
    return f"""
<div class="situacao">
<p><strong>Situação em 30 de dezembro de 2026.</strong> O Ministério do Trabalho e Emprego divulgou
nesta quarta o Novo Caged de novembro de 2026. O saldo do emprego formal ficou negativo em 12.751
vagas, o primeiro novembro negativo desde o início da série do Novo Caged, em 2020, e o primeiro mês
negativo desde dezembro de 2025. Os economistas ouvidos pela Reuters esperavam a criação de 20 mil
vagas. O Observatório não coleta o Caged, e esta matéria diz isso de saída: o gráfico embutido mais
abaixo é o da desocupação da PNAD Contínua, a série de emprego que o site coleta, que está na mínima
histórica de 5,0 por cento. A divulgação do Caged de dezembro está prevista para o fim de janeiro
de 2027.</p>
</div>

<figure class="foto">
<img src="foto-obra.jpg" width="1200" height="675" fetchpriority="high"
alt="Trabalhadores de capacete e colete refletivo caminhando em canteiro de obra em São Paulo, entre tapumes e redes de proteção laranja"/>
<figcaption>Trabalhadores em canteiro de obra em São Paulo, em foto ilustrativa. A construção foi o
setor que mais fechou vagas em novembro. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Obras_na_ciade_de_S%C3%A3o_Paulo_-_1665_(16182121816).jpg">Pedro Mendonça, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/2.0/deed.pt">licença Creative Commons Atribuição-CompartilhaIgual 2.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso.</figcaption>
</figure>

<p class="resposta">O Brasil fechou <strong>12.751 vagas</strong> com carteira assinada em novembro.
Foram 1.909.758 admissões e 1.922.509 desligamentos no mês. No mesmo novembro, a PNAD Contínua
mostrou a desocupação em 5,0 por cento, a menor da série histórica. Não há contradição entre os
dois números, porque eles medem coisas diferentes: o Caged conta o fluxo de vínculos formais de um
mês, e a PNAD fotografa o estoque do mercado de trabalho inteiro, com o trabalho informal dentro da
foto. A foto segue na melhor marca da série. O fluxo é que virou, e virou pelo segundo mês seguido.</p>

<h2>Os números da divulgação</h2>
<ul>
<li><strong>Saldo negativo de 12.751 vagas.</strong> Os desligamentos superaram as admissões pela
primeira vez em um mês de novembro desde 2020, quando a série do Novo Caged começou. O estoque de
empregos formais ficou em 48.359.047 vínculos, queda de 0,03 por cento no mês.</li>
<li><strong>Expectativa frustrada.</strong> A projeção dos economistas ouvidos pela Reuters era de
criação de 20 mil vagas. O resultado veio 32.751 vagas abaixo do esperado.</li>
<li><strong>Outubro revisado para baixo.</strong> O saldo de outubro, que já tinha sido o mais fraco
do ano, caiu de 3.271 vagas na divulgação original para 711 vagas na série atualizada. Com a
revisão, o fluxo formal praticamente parou em outubro e ficou negativo em novembro.</li>
<li><strong>Três setores fecharam vagas.</strong> A construção fechou 41.933 postos, a indústria,
36.691, e a agropecuária, 19.323, um fechamento somado de 97.947 vagas. Comércio e serviços
seguraram o outro lado, com 55.969 vagas (quase todas no varejo, 55.453) e 29.232. Os vínculos sem
classificação setorial fecharam 5, e é assim que a conta fecha no saldo de 12.751.</li>
<li><strong>A comparação com um ano antes é dura.</strong> Em novembro de 2025, o saldo tinha sido
positivo em 79.641 vagas. Comércio e serviços, juntos, criaram 85.201 vagas agora, contra 148.678
em novembro de 2025, uma diferença de 63.477 vagas a menos nos dois setores que costumam carregar o
fim de ano.</li>
<li><strong>No ano, o saldo ainda é positivo, mas bem menor.</strong> De janeiro a novembro de 2026,
o acumulado é de 1.248.384 vagas, com alta de 2,65 por cento no estoque. É 34,3 por cento abaixo
dos 1.900.569 do mesmo período de 2025 e o menor acumulado de janeiro a novembro desde 2020.</li>
<li><strong>Quem tem carteira padrão perdeu mais.</strong> Os vínculos que o ministério classifica
como típicos fecharam 25.332 vagas, enquanto os não típicos, como intermitentes e temporários,
criaram 12.581 e compensaram parte da perda.</li>
<li><strong>Salário de admissão menor.</strong> O salário médio real de admissão foi de 2.414,72
reais, abaixo dos 2.430,55 reais de outubro e dos 2.423,74 reais de novembro de 2025. Em 14 das 27
unidades da federação, o saldo do mês foi negativo.</li>
</ul>

<h2>O que o Caged mede, e por que ele não é a PNAD</h2>
<p>O Novo Caged é um registro administrativo: as empresas declaram ao governo cada admissão e cada
desligamento de empregado com carteira assinada, e o saldo é a diferença entre as duas pontas. Ele
cobre só o emprego formal regido pela CLT, não conta o trabalhador por conta própria, o informal,
o servidor público nem o desempregado, e pode ser revisado nas divulgações seguintes, quando
chegam declarações fora do prazo, como aconteceu agora com outubro. A PNAD Contínua é outra
ferramenta: uma pesquisa domiciliar do IBGE que fotografa o mercado inteiro em trimestres móveis,
incluindo quem trabalha sem carteira e quem procura trabalho sem encontrar. É a PNAD que produz a
taxa de desocupação. O Observatório coleta a PNAD, na série 24369 do Banco Central, e não coleta o
Caged. Por isso o gráfico desta matéria é o da PNAD, nomeado como tal, e os números do Caged entram
como o que são: a divulgação oficial do Ministério do Trabalho e Emprego, citada nas fontes.</p>

<h2>A sequência na coleta do próprio site</h2>
<p>Na coleta do Observatório, a taxa de desocupação do trimestre encerrado em novembro já entrou
com os mesmos 5,0 por cento divulgados pelo IBGE, sem divergência. A sequência de 2026 na série,
trimestre encerrado em cada mês, em por cento, é esta: 5,4 em janeiro, 5,8 em fevereiro, 6,1 em
março, 5,8 em abril, 5,6 em maio, 5,4 em junho, 5,3 em julho, 5,3 em agosto, 5,2 em setembro, 5,1
em outubro e 5,0 em novembro. O trimestre da PNAD que termina em novembro cobre setembro, outubro
e novembro em média móvel, então o enfraquecimento do fluxo formal de outubro e novembro ainda
aparece pouco na foto. Se o fluxo seguir fraco, é nos próximos trimestres da PNAD que ele cobraria
a conta, e o dado de hoje não diz quando, nem se, a taxa vai subir. O que ele diz é que a margem
que sustentava a queda acabou: o emprego formal parou de crescer no ritmo que vinha.</p>
<figure class="embed">
<iframe src="../../embed.html?s=24369&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Taxa de desocupação, série histórica do Observatório de Taxas"></iframe>
<figcaption>Taxa de desocupação, em por cento, série 24369 do SGS do Banco Central, com dados do
IBGE (PNAD Contínua, trimestres móveis). Gráfico vivo do Observatório de Taxas, atualizado a cada
coleta, com revisão conferida em 30 de dezembro de 2026. A página completa da série fica em
<a href="../../indicadores/desemprego/">Taxa de desemprego</a>.</figcaption>
</figure>

<h2>Fluxo fraco com o juro em 13,75 por cento</h2>
<p>Na apresentação dos dados, o ministro do Trabalho, Luiz Marinho, atribuiu o resultado à
desaceleração da economia sob juros altos, a guerras no exterior e às tarifas dos Estados Unidos,
e disse que o fechamento de vagas não tem relação com o fim da escala 6x1. São as explicações do
ministro: o Caged, sozinho, não identifica causas. Na coleta do site, a meta da Selic está em 13,75
por cento ao ano, na série 432 do Banco Central, e o IPCA acumulado em 12 meses até novembro está
em 4,82 por cento, na série 13522.</p>
<p>Para o leitor, a ligação prática é com o crédito. O emprego formal é a base do consignado e do
crédito com desconto em folha, e é a renda de carteira assinada que sustenta boa parte das
prestações em aberto. Um fluxo de admissões que para, com o salário de entrada caindo, aperta essa
renda na margem, no mesmo mês em que a inadimplência do crédito bateu o recorde de 5,2 por cento,
como o Observatório mostrou em <a href="../inadimplencia-recorde-novembro-2026-juros-50-por-cento/">Inadimplência bate recorde de 5,2%</a>.
Quem quer ver quanto custa o crédito de cada banco encontra as taxas em
<a href="../../taxas-de-juros/">juros por banco</a>, e quem vai comparar uma prestação nova com o
próprio orçamento encontra a conta aberta em
<a href="../../emprestimos-e-financiamentos/">empréstimos e financiamentos</a>. Este texto é
informativo e não é recomendação financeira nem orientação jurídica.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/desemprego/">Indicador do desemprego</a> <a class="pill" href="../../indicadores/meta-selic/">Indicador da Selic</a> <a class="pill" href="../../taxas-de-juros/">Juros por banco</a> <a class="pill" href="../../emprestimos-e-financiamentos/">Empréstimos e financiamentos</a> <a class="pill" href="../desocupacao-5-por-cento-novembro-2026-menor-serie/">A notícia da PNAD de novembro</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>{cit1}Ministério do Trabalho e Emprego, Novo Caged de novembro de 2026, divulgação de 30 de dezembro de 2026: saldo negativo de 12.751 vagas formais, o primeiro novembro negativo da série iniciada em 2020 e o primeiro mês negativo desde dezembro de 2025, com 1.909.758 admissões e 1.922.509 desligamentos, estoque de 48.359.047 vínculos (queda de 0,03 por cento no mês), saldo de outubro revisado de 3.271 para 711 vagas, construção com menos 41.933 vagas, indústria com menos 36.691, agropecuária com menos 19.323, comércio com mais 55.969 (55.453 no varejo), serviços com mais 29.232, vínculos sem classificação com menos 5, vínculos típicos com menos 25.332 e não típicos com mais 12.581, saldo de novembro de 2025 em 79.641 vagas, comércio e serviços de novembro de 2025 em 148.678 vagas, acumulado de janeiro a novembro de 2026 em 1.248.384 vagas (alta de 2,65 por cento no estoque e 34,3 por cento abaixo dos 1.900.569 do mesmo período de 2025), salário médio real de admissão de 2.414,72 reais (2.430,55 em outubro e 2.423,74 em novembro de 2025), 14 das 27 unidades da federação com saldo negativo e próxima divulgação, a de dezembro, prevista para o fim de janeiro de 2027.</li>
<li>{cit2}Reuters, pesquisa com economistas sobre o Caged de novembro de 2026: expectativa de criação líquida de 20 mil vagas formais, contra o saldo negativo de 12.751 divulgado. <a href="https://www.reuters.com/pt/economia/2XHGQK4N3ZI65EEQZ7Z4NWATG4-2026-12-30/">Notícia da Reuters</a>.</li>
<li>{cit3}Banco Central do Brasil, SGS série 24369, taxa de desocupação da PNAD, trimestre encerrado em novembro de 2026 em 5,0 por cento e a sequência mensal de 2026, consultada na coleta do Observatório em 30 de dezembro de 2026, sem divergência com a divulgação do IBGE. O Observatório não coleta o Novo Caged. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.24369/dados/ultimos/14?formato=json">Valores recentes da série 24369</a>.</li>
<li>{cit4}Banco Central do Brasil, SGS séries 432 e 13522, meta da Selic em 13,75 por cento ao ano e IPCA acumulado em 12 meses até novembro de 2026 em 4,82 por cento, na coleta do Observatório em 30 de dezembro de 2026.</li>
<li>Declaração do ministro do Trabalho, Luiz Marinho, na apresentação do Novo Caged de novembro, em 30 de dezembro de 2026, atribuindo o resultado à desaceleração da economia sob juros altos, a guerras no exterior e às tarifas dos Estados Unidos, e negando relação com o fim da escala 6x1. A atribuição é do ministro; os dados do Caged não identificam causas.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa de trabalhadores em canteiro de obra em São Paulo, de Pedro Mendonça, via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 2.0, com o crédito junto a ela.</li>
</ul>
"""


def corpo_ir_2027_acerto_anual() -> str:
    cit1 = marca_citacao(
        1,
        "Lei 15.270/2025, artigo 11-A da Lei 9.250/1995: tabela de redução do ajuste anual",
        "Até 60.000 reais, redução de até 2.694,15 reais, de modo que o imposto devido seja zero; "
        "de 60.000,01 a 88.200 reais, redução de 8.429,73 menos 0,095575 vez os rendimentos "
        "tributáveis sujeitos ao ajuste anual, limitada ao imposto calculado pela tabela "
        "progressiva anual.",
        "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm",
        "Presidência da República, Planalto")
    cit2 = marca_citacao(
        2,
        "Lei 15.270/2025: redução mensal, dividendos e tributação mínima de altas rendas",
        "Artigo 3º-A com a redução mensal de até 5.000 reais; artigo 6º-A com a retenção de 10 por "
        "cento sobre dividendos acima de 50.000 reais por mês de uma mesma empresa; artigo 16-A com "
        "a tributação mínima para rendimentos acima de 600.000 reais no ano, com alíquota de até 10 "
        "por cento.",
        "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm",
        "Presidência da República, Planalto")
    cit3 = marca_citacao(
        3,
        "Receita Federal: tabela anual do exercício de 2027 e limites de dedução",
        "Tabela de incidência anual a partir do exercício de 2027, ano-calendário de 2026, com a "
        "primeira faixa isenta até 29.145,60 reais de base de cálculo; dedução anual de 2.275,08 "
        "reais por dependente, limite de 3.561,50 reais com instrução e teto de 17.640 reais para o "
        "desconto simplificado.",
        "https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas",
        "Receita Federal")
    cit4 = marca_citacao(
        4,
        "SGS, série 1619: salário mínimo nacional em reais",
        "Salário mínimo de 1.621 reais em dezembro de 2026, na coleta do Observatório. É a série "
        "embutida nesta matéria, como régua do teto de isenção.",
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.1619/dados/ultimos/14?formato=json",
        "Banco Central do Brasil")
    return f"""
<div class="situacao">
<p><strong>Situação em 31 de dezembro de 2026.</strong> O ano de 2026 fecha hoje como o primeiro
ano da Lei 15.270, de 26 de novembro de 2025. Durante o ano, a isenção ampliada do Imposto de Renda
apareceu no contracheque, mês a mês. O que ainda não aconteceu é o acerto anual dela, e ele estreia
na declaração de 2027, que se entrega em 2027 sobre a renda de 2026. No ajuste, a redução nova zera
o imposto de quem teve até <strong>60.000 reais</strong> de rendimentos tributáveis no ano e
diminui o imposto, numa conta que cai aos poucos, de quem teve até <strong>88.200 reais</strong>. A
Receita Federal já publicou a tabela anual do exercício de 2027. As regras da declaração, com prazo
de entrega, critérios de quem é obrigado a declarar e o programa, ainda não foram publicadas.
Quando saírem, esta matéria será atualizada aqui mesmo, neste endereço.</p>
</div>

<figure class="foto">
<img src="foto-fazenda.jpg" width="1200" height="675" fetchpriority="high"
alt="Fachada de mármore do prédio do Ministério da Fazenda na Esplanada dos Ministérios, em Brasília, com o nome do ministério em letras de metal na parede e o totem da Receita Federal ao lado"/>
<figcaption>Prédio do Ministério da Fazenda na Esplanada dos Ministérios, em Brasília, onde fica
também um dos órgãos regionais da Receita Federal, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Fotos_produzidas_pelo_Senado_(34682038923).jpg">Pillar Pedreira, da Agência Senado, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso e corta a parte baixa da rua, a partir do
original de 4512 por 3008.</figcaption>
</figure>

<p class="resposta">A declaração de 2027 é a primeira em que a isenção de 5.000 reais por mês passa
pelo acerto do ano inteiro. Quem somou até <strong>60.000 reais</strong> de rendimentos tributáveis
em 2026 não deve imposto no ajuste, porque a redução criada pela Lei 15.270 cobre o imposto inteiro
calculado pela tabela. Quem ficou entre 60.000,01 e 88.200 reais tem uma redução que encolhe real a
real até sobrar quase nada no teto. E a mesma lei cobra o outro extremo pela primeira vez no ajuste:
quem somou mais de <strong>600.000 reais</strong> de rendimentos no ano entra na tributação mínima,
e os dividendos acima de 50.000 reais por mês pagos por uma mesma empresa, que já sofrem retenção de
10 por cento desde janeiro de 2026, entram nessa conta como antecipação.</p>

<h2>A regra do ano, escrita na lei</h2>
<p>O acerto anual está no artigo 11-A da Lei 9.250, de 1995, incluído pela Lei 15.270. Ele vale a
partir do exercício de 2027, ano-calendário de 2026, e tem duas faixas de redução sobre o imposto
calculado pela tabela progressiva anual:</p>
<ul>
<li><strong>Até 60.000 reais de rendimentos tributáveis no ano:</strong> redução de até 2.694,15
reais, de modo que o imposto devido seja zero.</li>
<li><strong>De 60.000,01 a 88.200 reais:</strong> redução de 8.429,73 reais menos 0,095575 vez os
rendimentos tributáveis do ano. É uma reta que desce até zerar no teto. Na conta do teto, 8.429,73
menos 0,095575 vez 88.200 dá 0,015 real, o quase nada que a própria lei descreve ao dizer que a
redução zera para rendimentos a partir de 88.200 reais.</li>
<li><strong>Acima de 88.200 reais:</strong> sem redução, pelo parágrafo 2º do artigo.</li>
</ul>
<p>A redução nunca passa do imposto calculado pela tabela, diz o parágrafo 1º do mesmo artigo. É
esse limite que amarra a conta de quem ganha menos, como os exemplos abaixo mostram. A lógica é a
mesma da regra mensal que valeu durante 2026, a do artigo 3º-A: até 5.000 reais por mês, imposto
zero, com redução parcial até 7.350 reais. Os limites do ano são os do mês vezes doze, porque 5.000
vezes doze dá os 60.000 e 7.350 vezes doze dá os 88.200. A diferença é que a declaração olha o ano
inteiro de uma vez, e quem teve mês acima e mês abaixo do limite acerta a diferença nela.</p>

<h2>A conta aberta em três exemplos</h2>
<p>Os exemplos consideram uma pessoa com renda só de salário, sem dependentes, que usa o desconto
simplificado da declaração. O desconto simplificado troca as deduções detalhadas por 20 por cento
dos rendimentos tributáveis, com um teto que a mesma Lei 15.270 elevou de 16.754,34 para
<strong>17.640 reais</strong> a partir da renda de 2026. Sobre o que sobra, a base de cálculo, entra
a tabela anual que a Receita publicou para o exercício de 2027, com a primeira faixa isenta até
29.145,60 reais de base. Por último, sobre o imposto calculado, entra a redução do artigo 11-A, que
olha os rendimentos tributáveis do ano, e não a base.</p>
<ul>
<li><strong>55.000 reais no ano, média de 4.583,33 por mês.</strong> Desconto simplificado de 11.000
reais e base de 44.000. O imposto pela tabela é de 1.870,09 reais. A redução cobre o imposto inteiro
e o imposto devido no ajuste é zero. Sem a redução da lei nova, a conta fecharia nos mesmos 1.870,09
reais.</li>
<li><strong>70.000 reais no ano, média de 5.833,33 por mês.</strong> Desconto de 14.000 reais e base
de 56.000. O imposto pela tabela é de 4.495,34 reais. A redução, pela fórmula, é de 8.429,73 menos
0,095575 vez 70.000, que dá 1.739,48 reais. O imposto devido cai para <strong>2.755,86
reais</strong>.</li>
<li><strong>88.000 reais no ano, média de 7.333,33 por mês.</strong> Desconto de 17.600 reais e base
de 70.400. O imposto pela tabela é de 8.455,34 reais. A redução encolheu para 19,13 reais, e o
imposto devido fica em <strong>8.436,21 reais</strong>. Perto do teto, a ajuda da lei é quase
simbólica, que é o desenho de uma faixa de transição que termina em 88.200 reais.</li>
</ul>
<p>O ponto do meio ajuda a conferir a régua. Com 60.000 reais no ano, a base pelo desconto
simplificado é de 48.000 reais e o imposto pela tabela é de exatamente 2.694,15 reais, o teto da
redução da primeira faixa. A lei foi calibrada sobre essa conta, e é por isso que o imposto zera
nesse ponto. Quem tem deduções maiores que o desconto simplificado, como despesas de saúde, faz a
declaração completa e os valores mudam, mas a redução é a mesma, porque ela depende dos rendimentos
tributáveis. O saldo final de cada pessoa ainda depende do imposto retido na fonte durante 2026,
que a declaração compensa: imposto devido menor que o retido vira restituição, e imposto devido
maior que o retido vira saldo a pagar.</p>
<p>Para contas vizinhas desta, o site mantém a página do <a href="../../darf-em-atraso/">DARF em
atraso</a>, com multa e juros de quem paga imposto fora do prazo, e o hub de
<a href="../../calculadoras/">calculadoras</a>, com as contas tributárias e financeiras gratuitas.
Este texto é informativo e não é orientação jurídica nem contábil.</p>

<h2>O outro extremo entra no mesmo acerto</h2>
<p>A Lei 15.270 também criou a tributação mínima das altas rendas, no artigo 16-A da Lei 9.250, e
ela estreia no mesmo ajuste anual de 2027. Quem somou mais de <strong>600.000 reais</strong> de
rendimentos recebidos em 2026 entra na conta. A base soma os rendimentos do ano, inclusive os
isentos e os tributados de forma exclusiva ou definitiva, e a lei lista o que fica fora dela, como
a remuneração da poupança, de LCI e de LCA e a maior parte dos ganhos de capital. Sobre essa base,
a alíquota é de 10 por cento para quem passou de 1.200.000 reais. Entre 600.000 e 1.200.000 reais,
ela cresce em linha reta de zero a 10 por cento, pela fórmula do próprio artigo: a alíquota, em por
cento, é os rendimentos divididos por 60.000, menos 10. Do imposto mínimo se desconta o imposto já
apurado no ajuste anual e o retido nas fontes sobre esses rendimentos, e o que sobrar entra no
saldo da declaração.</p>
<p>Os dividendos são a ponte entre os dois extremos da lei. Desde janeiro de 2026, pelo artigo
6º-A, lucros e dividendos pagos por uma mesma empresa a uma mesma pessoa física em valor acima de
<strong>50.000 reais num mesmo mês</strong> sofrem retenção de 10 por cento sobre o total pago, sem
nenhuma dedução da base. Na declaração de 2027, essa retenção aparece pela primeira vez no acerto,
como antecipação do imposto mínimo. Ficaram fora da retenção os dividendos de resultados apurados
até 2025 cuja distribuição tenha sido aprovada até 31 de dezembro de 2025.</p>

<h2>O teto de isenção medido em salários mínimos</h2>
<p>O Observatório <strong>não coleta nenhuma série de Imposto de Renda</strong>, e dizemos isso
abertamente. A série coletada que conversa com esta pauta é a do salário mínimo, porque ela dá a
medida do teto novo: 5.000 reais por mês são 3,1 salários mínimos de 2026, que vale 1.621 reais. O
gráfico abaixo é a série 1619 do SGS do Banco Central, o salário mínimo nacional em reais, na coleta
do site. Ele mostra o piso em 1.518 reais em 2025 e em 1.621 reais em 2026. O valor de 2027, de
1.743 reais, já foi fixado pelo Decreto 13.219, de 23 de dezembro de 2026, e entra na série quando a
coleta de janeiro registrar o novo piso, como contamos na matéria do
<a href="../salario-minimo-2027-1743-reais/">salário mínimo de 2027</a>.</p>
<figure class="embed">
<iframe src="../../embed.html?s=1619&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Salário mínimo nacional, série histórica do Observatório de Taxas"></iframe>
<figcaption>Salário mínimo nacional em reais, série 1619 do SGS do Banco Central. Gráfico vivo do
Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/salario-minimo/">Salário mínimo</a>. O site não coleta série de Imposto
de Renda; a série embutida é a régua do teto de isenção, e os números do imposto são os da lei e da
tabela anual da Receita, citados nas fontes.</figcaption>
</figure>
<p>Medido nessa régua, o teto anual de 60.000 reais equivale a 37 salários mínimos de 2026. Quando
o piso sobe em janeiro e o teto do imposto fica onde a lei deixou, a distância entre os dois muda um
pouco a cada ano, e é essa distância que decide quanta gente o acerto anual alcança.</p>

<h2>O que ainda falta sair</h2>
<p>Até hoje, 31 de dezembro de 2026, a Receita Federal <strong>não publicou as regras da declaração
de 2027</strong>: prazo de entrega, critérios de obrigatoriedade, programa e calendário de
restituição seguem sem publicação. Em 2026, essas regras saíram em março, perto da abertura do
prazo. O que já está publicado é a tabela anual do exercício de 2027 e os limites de dedução do ano,
de 2.275,08 reais por dependente e de 3.561,50 reais por pessoa com despesas de instrução, além do
teto de 17.640 reais do desconto simplificado. A redução e a tributação mínima estão na lei e não
dependem dessa publicação para existir, mas o detalhe operacional da declaração, incluindo como o
programa vai mostrar as duas contas novas, só aparece com a instrução normativa. Quando ela sair,
esta matéria será atualizada neste mesmo endereço.</p>
<p>Um aviso que a própria conta impõe: imposto zero no ajuste não é o mesmo que dispensa da
declaração. A obrigação de declarar segue critérios próprios, de valor dos rendimentos, de bens e de
operações, que a Receita define na instrução normativa de cada ano. E quem teve imposto retido em
algum mês de 2026, mesmo sem imposto devido no ano, pode ter restituição a receber, e restituição só
sai para quem declara.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/salario-minimo/">Salário mínimo</a> <a class="pill" href="../salario-minimo-2027-1743-reais/">Salário mínimo de 2027, 1.743 reais</a> <a class="pill" href="../../calculadoras/">Calculadoras</a> <a class="pill" href="../../darf-em-atraso/">DARF em atraso</a> <a class="pill" href="../lci-lca-imposto-de-renda-5-por-cento/">LCI e LCA novas vão pagar Imposto de Renda de 5 por cento</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>{cit1}Brasil, Lei nº 15.270, de 26 de novembro de 2025, texto no Planalto, que incluiu o artigo 11-A na Lei nº 9.250, de 1995: redução do ajuste anual de até 2.694,15 reais para rendimentos tributáveis de até 60.000,00 reais; de 60.000,01 a 88.200,00 reais, redução de 8.429,73 menos 0,095575 vez os rendimentos tributáveis sujeitos ao ajuste anual; parágrafo 1º limita a redução ao imposto calculado pela tabela progressiva anual vigente no ano-calendário; parágrafo 2º nega a redução a quem passou de 88.200,00 reais. Os exemplos numéricos desta matéria foram calculados pelo Observatório a partir dessa fórmula e da tabela anual da Receita, com o desconto simplificado, e a conta de cada exemplo está aberta no texto.</li>
<li>{cit2}Brasil, Lei nº 15.270, de 26 de novembro de 2025, texto no Planalto: artigo 3º-A da Lei nº 9.250, com a redução mensal de até 312,89 reais para rendimentos de até 5.000,00 reais e a fórmula de 978,62 menos 0,133145 vez os rendimentos entre 5.000,01 e 7.350,00 reais; artigo 6º-A, com a retenção de 10 por cento sobre lucros e dividendos acima de 50.000,00 reais num mesmo mês, pagos por uma mesma pessoa jurídica a uma mesma pessoa física, a partir de janeiro de 2026, com a exceção dos resultados apurados até 2025 com distribuição aprovada até 31 de dezembro de 2025; artigo 10, inciso X, com o limite do desconto simplificado anual de 17.640,00 reais a partir do ano-calendário de 2026; artigo 16-A, com a tributação mínima para a soma de rendimentos acima de 600.000,00 reais no ano, alíquota de 10 por cento a partir de 1.200.000,00 reais e crescimento linear entre os dois pontos pela fórmula de rendimentos divididos por 60.000, menos 10, com as deduções e exclusões dos parágrafos 1º a 6º.</li>
<li>{cit3}Receita Federal, página de tabelas do Imposto de Renda, tributação de 2026, consultada em 31 de dezembro de 2026: tabela de incidência anual a partir do exercício de 2027, ano-calendário de 2026, com base de cálculo isenta até 29.145,60 reais, alíquota de 7,5 por cento e parcela a deduzir de 2.185,92 reais até 33.919,80, de 15 por cento e 4.729,91 até 45.012,60, de 22,5 por cento e 8.105,85 até 55.976,16 e de 27,5 por cento e 10.904,66 acima disso; dedução anual de 2.275,08 reais por dependente, limite anual de 3.561,50 reais com despesas de instrução e teto de 17.640,00 reais do desconto simplificado. Até a mesma data, a Receita não havia publicado a instrução normativa com prazo, critérios de obrigatoriedade e programa da declaração de 2027.</li>
<li>{cit4}Banco Central do Brasil, SGS série 1619, salário mínimo nacional, em 1.621 reais com referência em dezembro de 2026, consultada na coleta do Observatório em 31 de dezembro de 2026. É a série do gráfico embutido, pela proximidade do tema, como régua do teto de isenção: 5.000 reais são 3,1 salários mínimos de 2026 e 60.000 reais são 37 salários mínimos de 2026, proporções recomputadas pelo Observatório. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.1619/dados/ultimos/14?formato=json">Valores recentes da série 1619</a>.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa do prédio do Ministério da Fazenda, em Brasília, de Pillar Pedreira, da Agência Senado, via Wikimedia Commons, sob a licença Creative Commons Atribuição 2.0, com o crédito junto a ela. O recorte em 16 por 9 é nosso.</li>
</ul>
"""


def corpo_divida_federal_rmd_novembro() -> str:
    cit1 = marca_citacao(
        1,
        "Relatório Mensal da Dívida de novembro de 2026, Tesouro Nacional",
        "Dívida pública federal em 9.673,78 bilhões de reais em novembro de 2026, alta de "
        "1,82 por cento no mês e de 12,03 por cento no ano, com juros apropriados de 985,44 "
        "bilhões no ano e emissão líquida de 53,25 bilhões.",
        "https://www.tesourotransparente.gov.br/publicacoes/relatorio-mensal-da-divida-rmd/2026/11",
        "Secretaria do Tesouro Nacional")
    cit2 = marca_citacao(
        2,
        "SGS, série 13762: dívida bruta do governo geral em por cento do PIB",
        "Novembro de 2026 em 83,61 por cento, na coleta do Observatório. É a série embutida "
        "nesta matéria, porque o site não coleta o estoque da dívida pública federal do "
        "Relatório Mensal da Dívida.",
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.13762/dados/ultimos/14?formato=json",
        "Banco Central do Brasil")
    cit3 = marca_citacao(
        3,
        "SGS, série 432: meta da taxa Selic",
        "Meta da taxa Selic em 13,75 por cento ao ano, na coleta do Observatório em 31 de "
        "dezembro de 2026.")
    return f"""
<div class="situacao">
<p><strong>Situação em 31 de dezembro de 2026.</strong> O Tesouro Nacional publicou ontem, 30 de
dezembro, o Relatório Mensal da Dívida de novembro. A dívida pública federal fechou o mês em
<strong>9.673,78 bilhões de reais</strong>, alta de 1,82 por cento sobre outubro, e acumula alta de
12,03 por cento no ano. A faixa do Plano Anual de Financiamento de 2026 para o estoque vai de
9.700 a 10.300 bilhões de reais, então novembro ainda ficou abaixo do piso, e é o resultado de
dezembro que diz se o ano fecha dentro da faixa. O relatório de dezembro sai no fim de janeiro.</p>
</div>

<figure class="foto">
<img src="foto-esplanada.jpg" width="1200" height="675" fetchpriority="high"
alt="Prédios dos ministérios na Esplanada dos Ministérios, em Brasília, ao entardecer, com a Catedral ao fundo, o gramado à frente e a via do Eixo Monumental em primeiro plano"/>
<figcaption>Esplanada dos Ministérios, em Brasília, onde fica a sede do Ministério da Fazenda e do
Tesouro Nacional, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Esplanada_dos_Minist%C3%A9rios_em_Bras%C3%ADlia.JPG">Joehawkins, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/4.0/">licença Creative Commons Atribuição CompartilhaIgual 4.0</a>,
que permite uso com crédito. A foto original já é em 16 por 9 e foi reduzida para 1200 por 675.</figcaption>
</figure>

<p class="resposta">A dívida federal cresceu no ano quase sem o Tesouro tomar dinheiro novo no
mercado. Dos <strong>1.038,68 bilhões de reais</strong> que o estoque ganhou de janeiro a novembro,
<strong>985,44 bilhões são juros apropriados</strong>, 94,9 por cento da alta, e a emissão líquida,
que é o que o Tesouro emite acima do que resgata, responde por só 53,25 bilhões. A conta é a do
próprio relatório, e ela fecha: 985,44 mais 53,25 dá os 1.038,68 bilhões do ano. Quem explica a
dívida de 2026 é o juro sobre a dívida que já existia.</p>

<h2>O mês e o ano em números</h2>
<ul>
<li><strong>Estoque total de 9.673,78 bilhões de reais.</strong> Eram 9.500,57 bilhões em outubro e
8.635,09 bilhões em dezembro de 2025. A alta do mês é de 173,20 bilhões de reais, e a do ano, de
1.038,68 bilhões.</li>
<li><strong>Dívida interna de 9.304,52 bilhões de reais.</strong> A dívida pública mobiliária
federal interna subiu 1,81 por cento no mês, com juros apropriados de 79,18 bilhões e emissão
líquida de 86,24 bilhões.</li>
<li><strong>Dívida externa de 369,26 bilhões de reais.</strong> A dívida pública federal externa
subiu 2,15 por cento no mês e é a menor parte do estoque, 3,81 por cento dele na parcela atrelada
ao câmbio.</li>
<li><strong>No mês, a alta se divide.</strong> Os juros apropriados de novembro somaram 87,88
bilhões de reais e a emissão líquida, 85,33 bilhões, e a soma dos dois fecha nos 173,20 bilhões da
alta mensal. No mês, portanto, os juros são cerca de metade da história. Os 95 por cento são a
conta do ano, não a do mês, e confundir as duas é o erro que esta matéria quer evitar.</li>
</ul>

<h2>Por que a Selic entra direto nessa conta</h2>
<p>A composição do estoque explica a velocidade dos juros apropriados. Em novembro,
<strong>51,69 por cento da dívida é de taxa flutuante</strong>, 5.000,03 bilhões de reais, e quase
tudo isso é um título só, a LFT, com 4.995,99 bilhões. A LFT rende a Selic do dia, então essa
metade do estoque é corrigida mês a mês pela taxa básica. O restante se divide em 21,38 por cento
de prefixado, 23,12 por cento de índice de preços e 3,81 por cento de câmbio.</p>
<p>A meta da Selic está em <strong>13,75 por cento ao ano</strong>, na série 432 que este site
coleta. Uma conta simples, e é só uma conta simples, mostra o tamanho da engrenagem: um ponto
percentual de Selic sobre o estoque flutuante de 5,0 trilhões de reais equivale a cerca de
<strong>50 bilhões de reais por ano</strong> de juros apropriados. É por isso que a discussão sobre
quando a Selic cai é, ao mesmo tempo, uma discussão sobre quanto a dívida cresce por conta
própria, sem nenhuma emissão nova.</p>
<p>O custo médio do estoque em 12 meses subiu de 12,72 para <strong>12,87 por cento ao ano</strong>
em novembro (na dívida interna, de 12,99 para 13,01 por cento). Esse é, em média, o juro que o
Tesouro paga sobre o que deve. Já o custo médio das emissões novas caiu um pouco, de 13,78 para
13,74 por cento ao ano, o que mostra o preço do dinheiro novo que entra, distinto do custo do
estoque inteiro que já está na praça.</p>

<h2>Esta dívida não é a dívida bruta de ontem</h2>
<p>Vale separar duas medidas que aparecem nas notícias com nomes parecidos. A desta matéria é a
<strong>dívida pública federal, a DPF do Tesouro Nacional</strong>: só a União, só a dívida em
mercado, medida em reais, no Relatório Mensal da Dívida. A de ontem é a <strong>dívida bruta do
governo geral, a DBGG do Banco Central</strong>, que junta União, estados e municípios e é medida
em por cento do PIB. Em novembro ela ficou em 83,6 por cento do PIB, como mostramos na matéria da
<a href="../divida-bruta-novembro-2026-83-6-por-cento/">dívida bruta de novembro</a>. Os dois
números contam histórias parentes, a do endividamento público brasileiro, mas não são o mesmo
número e não se somam nem se substituem.</p>
<p>O Observatório <strong>não coleta o estoque da DPF</strong> do Relatório Mensal da Dívida, e
dizemos isso abertamente. O gráfico abaixo é o da série coletada mais próxima, a DBGG, série 13762
do SGS do Banco Central, em por cento do PIB. Ela serve para ver a trajetória do endividamento do
governo geral, que é o pano de fundo desta matéria, e não para conferir o estoque em reais do
Tesouro, que está nos números do relatório citados aqui.</p>
<figure class="embed">
<iframe src="../../embed.html?s=13762&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Dívida bruta do governo geral, série histórica do Observatório de Taxas"></iframe>
<figcaption>Dívida bruta do governo geral, em por cento do PIB, série 13762 do SGS do Banco
Central. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da
série fica em <a href="../../indicadores/divida-bruta/">Indicador de dívida bruta</a>. O estoque
da dívida pública federal, em reais, é o do Relatório Mensal da Dívida do Tesouro e não tem série
própria na coleta do site.</figcaption>
</figure>

<h2>Vencimentos, prazo e o colchão de liquidez</h2>
<ul>
<li><strong>Vencimentos em 12 meses de 20,25 por cento do estoque</strong>, 1.958,82 bilhões de
reais. É a parcela que o Tesouro precisa rolar ou pagar ao longo de 2027.</li>
<li><strong>Prazo médio de 3,98 anos</strong>, contra 4,04 anos em outubro. O estoque encurtou um
pouco, o que aproxima os vencimentos e aumenta a parcela do estoque que repactua juro em menos
tempo.</li>
<li><strong>Reserva de liquidez de 1.182,70 bilhões de reais</strong>, queda de 5,69 por cento no
mês sobre os 1.254,09 bilhões de outubro, e de 2,53 por cento sobre novembro de 2025. Mesmo menor,
o colchão garante 5,80 meses de vencimentos, na conta do relatório.</li>
</ul>

<h2>O que isso muda para quem lê o próprio dinheiro</h2>
<p><strong>Quem tem Tesouro Selic é credor deste estoque.</strong> A LFT, que sozinha soma
4.995,99 bilhões de reais, é o título que está por trás do Tesouro Selic que a pessoa compra no
Tesouro Direto. Quando o relatório diz que a metade flutuante do estoque rende a Selic, está
falando também do rendimento dessa aplicação, que acompanha a mesma taxa que encarece a dívida.</p>
<p><strong>O custo médio de 12,87 por cento ao ano é o outro lado da mesma moeda.</strong> É o que
o Tesouro paga em média sobre o estoque, enquanto quem empresta recebe os juros dos títulos que
tem. Selic alta rende mais para o credor e custa mais para o devedor, e nesta matéria o devedor é
o Tesouro, com 9,674 trilhões de reais de estoque.</p>
<p>Este texto é informativo e não é recomendação de investimento. Os números são os do Relatório
Mensal da Dívida de novembro de 2026, publicado pelo Tesouro Nacional em 30 de dezembro de 2026.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/divida-bruta/">Dívida bruta do governo geral</a> <a class="pill" href="../../indicadores/meta-selic/">Meta da Selic</a> <a class="pill" href="../../tesouro-direto/">Tesouro Direto</a> <a class="pill" href="../divida-bruta-novembro-2026-83-6-por-cento/">Dívida bruta de novembro, 83,6 por cento do PIB</a> <a class="pill" href="../paf-2027-divida-federal-11-5-trilhoes/">PAF 2027 da dívida federal</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>{cit1}Secretaria do Tesouro Nacional, Relatório Mensal da Dívida Pública Federal de novembro de 2026, publicado em 30 de dezembro de 2026 na página do Tesouro Transparente (publicação do relatório de novembro de 2026, com o PDF do relatório): estoque da DPF de 9.673,78 bilhões de reais em novembro, contra 9.500,57 bilhões em outubro (alta de 1,82 por cento, 173,20 bilhões) e 8.635,09 bilhões em dezembro de 2025 (alta de 12,03 por cento no ano, 1.038,68 bilhões); no mês, juros apropriados de 87,88 bilhões e emissão líquida de 85,33 bilhões; no ano, juros apropriados de 985,44 bilhões e emissão líquida de 53,25 bilhões, e a proporção de 94,9 por cento dos juros na alta do ano foi recomputada pelo Observatório (985,44 dividido por 1.038,68); DPMFi de 9.304,52 bilhões (mais 1,81 por cento, juros de 79,18 bilhões e emissão líquida de 86,24 bilhões) e DPFe de 369,26 bilhões (mais 2,15 por cento); composição com taxa flutuante de 51,69 por cento (5.000,03 bilhões, LFT com 4.995,99 bilhões), prefixado de 21,38 por cento, índice de preços de 23,12 por cento e câmbio de 3,81 por cento; custo médio do estoque em 12 meses da DPF de 12,72 para 12,87 por cento ao ano e da DPMFi de 12,99 para 13,01, e custo médio das emissões de 13,78 para 13,74 por cento ao ano; vencimentos em 12 meses de 20,25 por cento do estoque (1.958,82 bilhões), prazo médio de 4,04 para 3,98 anos, reserva de liquidez de 1.254,09 para 1.182,70 bilhões de reais (queda de 5,69 por cento no mês e de 2,53 por cento em 12 meses), suficiente para 5,80 meses de vencimentos; faixa do PAF 2026 para o estoque de 9.700 a 10.300 bilhões de reais.</li>
<li>{cit2}Banco Central do Brasil, SGS série 13762, dívida bruta do governo geral em por cento do PIB, novembro de 2026 em 83,61 por cento, consultada na coleta do Observatório em 31 de dezembro de 2026. É a série do gráfico embutido, pela proximidade do tema, e não mede o estoque da DPF em reais, como o texto explica. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.13762/dados/ultimos/14?formato=json">Valores recentes da série 13762</a>.</li>
<li>{cit3}Banco Central do Brasil, SGS série 432, meta da taxa Selic, em 13,75 por cento ao ano, consultada na coleta do Observatório em 31 de dezembro de 2026. A conta de um ponto percentual sobre o estoque flutuante de 5,0 trilhões de reais equivaler a cerca de 50 bilhões de reais por ano é uma conta simples do Observatório, feita só com esses dois números e rotulada como conta simples no texto.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa da Esplanada dos Ministérios, em Brasília, de Joehawkins, via Wikimedia Commons, sob a licença Creative Commons Atribuição CompartilhaIgual 4.0, com o crédito junto a ela.</li>
</ul>
"""


def corpo_divida_bruta_novembro() -> str:
    cit1 = marca_citacao(
        1,
        "Nota para a Imprensa: Estatísticas Fiscais de novembro de 2026",
        "Dívida bruta do governo geral em 83,6 por cento do PIB (11,378 trilhões de reais), "
        "dívida líquida em 69,6 por cento e déficit primário consolidado de 12,4 bilhões de "
        "reais em novembro de 2026.",
        "https://www.bcb.gov.br/estatisticas/estatisticasfiscais",
        "Banco Central do Brasil")
    cit2 = marca_citacao(
        2,
        "SGS, série 13762: dívida bruta do governo geral em por cento do PIB",
        "Novembro de 2026 em 83,61 por cento, outubro revisado para 83,28 e dezembro de 2025 "
        "em 78,16. Para um nível maior que o de novembro é preciso voltar a março de 2021, "
        "com 85,10 por cento.",
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.13762/dados/ultimos/14?formato=json",
        "Banco Central do Brasil")
    cit3 = marca_citacao(
        3,
        "SGS, séries 5793 e 4513: resultado primário e dívida líquida",
        "Resultado primário do setor público consolidado acumulado em 12 meses em 0,38 por "
        "cento do PIB em novembro de 2026 e dívida líquida em 69,64 por cento, na coleta do "
        "Observatório.")
    return f"""
<div class="situacao">
<p><strong>Situação em 30 de dezembro de 2026.</strong> O Banco Central divulgou nesta quarta as
estatísticas fiscais de novembro. A dívida bruta do governo geral chegou a <strong>83,6 por cento
do PIB</strong>, 11,378 trilhões de reais, alta de 0,3 ponto sobre outubro, que foi revisado de
83,7 para 83,3 por cento. É o maior nível da série desde março de 2021. O déficit primário do
setor público consolidado no mês foi de 12,4 bilhões de reais, menor que os 14,4 bilhões de
novembro de 2025, e mesmo assim a dívida subiu, porque a conta que a empurra é a dos juros. O
fechamento de 2026 sai no fim de janeiro.</p>
</div>

<figure class="foto">
<img src="foto-planalto.jpg" width="1200" height="675" fetchpriority="high"
alt="Palácio do Planalto iluminado à noite, em Brasília, com as colunas brancas e o espelho de água à frente"/>
<figcaption>Palácio do Planalto à noite, em Brasília, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Pal%C3%A1cio_do_Planalto_(8721928846).jpg">Leandro Neumann Ciuffo, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso, a foto original é quase em 16 por 9.</figcaption>
</figure>

<p class="resposta">A dívida subiu em um mês de primário melhor que o do ano anterior porque o
primário é só uma das forças da conta. Em novembro, os juros nominais apropriados somaram
<strong>101,0 bilhões de reais</strong>, mais de oito vezes o déficit primário do mês, de 12,4 bilhões.
Enquanto o resultado antes dos juros não virar superávit suficiente para cobrir essa fatura, o
estoque continua crescendo, e é isso que a série que o próprio site coleta mostra mês após mês.</p>

<h2>O mês em números</h2>
<ul>
<li><strong>Dívida bruta do governo geral em 83,6 por cento do PIB.</strong> São 11,378 trilhões de
reais. A alta é de 0,3 ponto no mês e de 5,4 pontos no ano, sobre os 78,16 por cento do fechamento
de 2025. Para encontrar um nível maior é preciso voltar a março de 2021, quando a série marcou
85,10 por cento, ainda no rescaldo dos gastos da pandemia.</li>
<li><strong>Dívida líquida do setor público em 69,6 por cento do PIB.</strong> Cerca de 9,5 trilhões de
reais, alta de 0,3 ponto no mês. A dívida líquida desconta os ativos do setor público, como as
reservas internacionais, e por isso anda abaixo da bruta.</li>
<li><strong>Déficit primário consolidado de 12,4 bilhões de reais.</strong> O governo central respondeu
por 10,2 bilhões do déficit, as empresas estatais por 2,4 bilhões, e os governos regionais tiveram
superávit de 148 milhões de reais. Em novembro de 2025, o déficit consolidado tinha sido de 14,4
bilhões.</li>
<li><strong>Juros nominais de 101,0 bilhões de reais no mês.</strong> Dentro deles, a perda com as
operações de swap cambial foi de 8,8 bilhões de reais, contra um ganho de 5,4 bilhões em novembro
de 2025.</li>
</ul>

<h2>A conta da alta de novembro</h2>
<p>O Banco Central decompõe a variação mensal da dívida bruta, e a conta fecha. Os juros nominais
incorporados adicionaram 0,7 ponto do PIB ao estoque e a desvalorização do câmbio, 0,1 ponto. Do
outro lado, o crescimento do PIB nominal tirou 0,5 ponto, porque o denominador maior dilui a
relação. Somando os três efeitos, 0,7 mais 0,1 menos 0,5, chega-se aos 0,3 ponto de alta do mês.
Sem o crescimento do PIB nominal, a alta teria sido de 0,8 ponto em um único mês.</p>
<p>Tem também uma revisão no retrovisor. O nível de outubro, divulgado no fim de novembro como
83,7 por cento, foi revisado para 83,3 por cento nesta divulgação, e é contra esse nível
revisado que a alta de 0,3 ponto se mede. Quem guardou o 83,7 da divulgação anterior pode estranhar
a aritmética, e a diferença é a revisão, não um erro de conta.</p>

<h2>O gráfico, com a série da dívida do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a
ferramenta de gráficos do Observatório, com a dívida bruta do governo geral em por cento do PIB,
a série 13762 do SGS do Banco Central, que é a série que este site coleta. Na nossa coleta, o
ponto de novembro já entrou com os mesmos <strong>83,61 por cento</strong> da divulgação, sem
divergência. A sequência de 2026 na série sobe sem interrupção, de 78,20 por cento em janeiro a
83,61 em novembro, e o trecho de 2021 no gráfico mostra o último período em que a dívida esteve
acima do nível de hoje.</p>
<figure class="embed">
<iframe src="../../embed.html?s=13762&amp;de=2020-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="Dívida bruta do governo geral, série histórica do Observatório de Taxas"></iframe>
<figcaption>Dívida bruta do governo geral, em por cento do PIB, série 13762 do SGS do Banco
Central. Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da
série fica em <a href="../../indicadores/divida-bruta/">Indicador de dívida bruta</a>.</figcaption>
</figure>

<h2>Em 12 meses, a fatura é a dos juros</h2>
<p>No acumulado de 12 meses até novembro, o déficit primário do setor público consolidado soma
51,4 bilhões de reais, 0,38 por cento do PIB, na mesma série que este site coleta. Os juros
nominais do mesmo período somam <strong>1.229,8 bilhões de reais</strong>, 9,04 por cento do PIB, e o
déficit nominal, que junta as duas contas, chega a 1.281,3 bilhões de reais, 9,41 por cento do
PIB. A proporção é a do mês, ampliada. Para cada real de déficit primário em 12 meses, o setor
público pagou quase 24 reais de juros.</p>
<p>É essa proporção que explica a aparente contradição das notícias fiscais recentes. Ontem,
mostramos que o <a href="../deficit-governo-central-novembro-2026-cai-55-por-cento/">déficit do
governo central caiu 55 por cento em novembro</a> na conta do Tesouro, e a melhora do primário é
real. Só que ela atua sobre a menor das duas parcelas. A trajetória da dívida é decidida na
parcela maior, a dos juros, que por sua vez responde à Selic de 13,75 por cento ao ano e ao
tamanho do estoque já acumulado.</p>

<h2>O dado realizado encontra a projeção do Tesouro</h2>
<p>Na segunda-feira, o Tesouro Nacional projetou, no Relatório de Projeções Fiscais, a dívida
bruta fechando 2026 em 83,8 por cento do PIB e subindo até o pico de 92,1 por cento em 2031, como
mostramos na matéria das <a href="../divida-bruta-pico-92-1-por-cento-2031-tesouro/">projeções
fiscais do Tesouro</a>. O dado realizado de novembro, de 83,6 por cento, já encosta nesse
fechamento projetado, a 0,2 ponto dele, com dezembro ainda por vir. Dezembro é um mês que costuma
adicionar despesa e emissão à conta, então o fechamento do ano, que sai no fim de janeiro, é o
primeiro teste da trajetória que o Tesouro desenhou.</p>
<p>Para quem assina contrato, a leitura prática é a do juro. Uma dívida bruta nesse nível, e
crescendo pela parcela dos juros, é parte do motivo de o juro básico seguir alto por mais tempo,
e é nesse patamar que financiamentos, renegociações e aplicações atreladas à Selic e ao CDI estão
sendo precificados agora. As páginas do site que acompanham essa conta são as da
<a href="../../indicadores/divida-bruta/">dívida bruta</a>, da
<a href="../../indicadores/divida-liquida/">dívida líquida</a>, do
<a href="../../indicadores/resultado-nominal/">resultado nominal</a> e da
<a href="../../indicadores/meta-selic/">meta da Selic</a>.</p>
<p>Este texto é informativo e não é recomendação financeira nem orientação jurídica. Os números
do mês e dos acumulados são os das Estatísticas Fiscais do Banco Central de novembro de 2026, e
os números de série são os da coleta do próprio site.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../indicadores/divida-bruta/">Dívida bruta do governo geral</a> <a class="pill" href="../../indicadores/divida-liquida/">Dívida líquida do setor público</a> <a class="pill" href="../../indicadores/resultado-primario/">Resultado primário</a> <a class="pill" href="../../indicadores/resultado-nominal/">Resultado nominal</a> <a class="pill" href="../divida-bruta-pico-92-1-por-cento-2031-tesouro/">Projeções fiscais: pico da dívida em 92,1 por cento em 2031</a> <a class="pill" href="../deficit-governo-central-novembro-2026-cai-55-por-cento/">Déficit do governo central em novembro</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>{cit1}Banco Central do Brasil. Nota para a Imprensa, Estatísticas Fiscais, publicada em 30 de dezembro de 2026, com os dados de novembro de 2026: dívida bruta do governo geral de 83,6 por cento do PIB (11,378 trilhões de reais), alta de 0,3 ponto no mês e de 5,4 pontos no ano, dívida líquida do setor público de 69,6 por cento do PIB (cerca de 9,5 trilhões de reais), déficit primário consolidado de 12,4 bilhões de reais em novembro (governo central com déficit de 10,2 bilhões, empresas estatais com déficit de 2,4 bilhões e governos regionais com superávit de 148 milhões de reais), contra 14,4 bilhões em novembro de 2025, juros nominais de 101,0 bilhões de reais no mês, com perda de 8,8 bilhões nas operações de swap cambial, e, em 12 meses, déficit primário de 51,4 bilhões de reais (0,38 por cento do PIB), juros nominais de 1.229,8 bilhões (9,04 por cento do PIB) e déficit nominal de 1.281,3 bilhões (9,41 por cento do PIB). A decomposição da alta mensal, juros com mais 0,7 ponto, câmbio com mais 0,1 e PIB nominal com menos 0,5, somando 0,3 ponto, é a da própria nota e foi recomputada pelo Observatório.</li>
<li>{cit2}Banco Central do Brasil, SGS série 13762, dívida bruta do governo geral em por cento do PIB: novembro de 2026 em 83,61 por cento, outubro de 2026 revisado para 83,28, dezembro de 2025 em 78,16 e março de 2021 em 85,10, consultada na coleta do Observatório em 30 de dezembro de 2026, sem divergência com a divulgação. <a href="https://api.bcb.gov.br/dados/serie/bcdata.sgs.13762/dados/ultimos/14?formato=json">Valores recentes da série 13762</a>.</li>
<li>{cit3}Banco Central do Brasil, SGS série 5793, resultado primário do setor público consolidado acumulado em 12 meses em por cento do PIB, novembro de 2026 em 0,38 por cento, e série 4513, dívida líquida do setor público em por cento do PIB, novembro de 2026 em 69,64 por cento e outubro em 69,34, consultadas na coleta do Observatório em 30 de dezembro de 2026.</li>
<li>Reuters. <a href="https://www.reuters.com/pt/economia/F5NM57I4DZN5NNZ5BQI3VUXBOU-2026-12-30/">Dívida bruta brasileira sobe a 83,6% do PIB em novembro, maior nível desde março de 2021</a>, 30 de dezembro de 2026: confirmação do nível de novembro, da revisão de outubro de 83,7 para 83,3 por cento e da dívida líquida de 69,6 por cento.</li>
<li>Imagem: esta notícia não tem foto do fato. A matéria abre com foto ilustrativa do Palácio do Planalto à noite, em Brasília, de Leandro Neumann Ciuffo, via Wikimedia Commons, sob a licença Creative Commons Atribuição 2.0, com o crédito junto a ela.</li>
</ul>
"""




def corpo_focus_fim_de_ano() -> str:
    return """
<div class="situacao">
<p><strong>Situação em 29 de dezembro de 2026.</strong> O Banco Central divulgou ontem, segunda-feira, o último
Boletim Focus de 2026, com as estatísticas de 24 de dezembro. A mediana do IPCA de 2026 subiu de 5,20 para
5,21 por cento e a do PIB de 2026 caiu de 1,69 para 1,67 por cento. Para 2027, o boletim não mexeu em nada.
A notícia do fechamento do ano não é a mexida de um centésimo, e sim o retrato que ela confirma, porque o
mercado termina 2026 esperando a inflação acima do teto da meta neste ano e no ano que vem.</p>
</div>

<figure class="foto">
<img src="foto-bcb.jpg" width="1200" height="675" fetchpriority="high"
alt="Topo do edifício-sede do Banco Central do Brasil em Brasília, com as torres de concreto e vidro contra o céu"/>
<figcaption>Edifício-sede do Banco Central do Brasil em Brasília, em recorte da parte superior da torre. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Edif%C3%ADcio_%22Sede%22_do_Banco_Central_do_Brasil_em_Bras%C3%ADlia.jpg">Banco Central do Brasil, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by/2.0/">licença Creative Commons Atribuição 2.0</a>,
que permite uso com crédito. O recorte é nosso, a foto original é vertical.</figcaption>
</figure>

<p class="resposta">O ano das expectativas fecha com a inflação esperada acima do teto nos dois anos que
importam para o contrato de hoje. A mediana do IPCA de 2026 ficou em <strong>5,21 por cento</strong> e a de 2027, em
<strong>5,38 por cento</strong>, contra um teto de 4,50 por cento e um centro de meta de 3 por cento. Ao mesmo tempo, o
mercado espera o PIB de 2027 crescendo só 0,60 por cento e a Selic terminando o ano que vem em 12,75 por
cento ao ano. São 151 instituições respondentes na projeção do IPCA, 124 na do PIB e 149 na da Selic, na
estatística de 24 de dezembro consultada na API do Banco Central e conferida na coleta do próprio
Observatório, que republica a mesma fonte na página do <a href="../../focus/">Boletim Focus</a>.</p>

<h2>A tabela do fechamento do ano</h2>
<p>O Focus é a mediana das projeções das instituições que respondem à pesquisa do Banco Central, que só
calcula as estatísticas. A tabela abaixo é a do relatório de 28 de dezembro, conferida registro a registro
na coleta do site, que busca a mesma fonte na API Olinda do Banco Central, serviço Expectativas, recurso
ExpectativasMercadoAnuais, com baseCalculo 0 e data de estatística de 24 de dezembro de 2026. Não houve
divergência entre a tabela do relatório e a nossa coleta em nenhum dos indicadores abaixo.</p>
<ul>
<li><strong>IPCA.</strong> 5,21 por cento em 2026 (era 5,20), 5,38 por cento em 2027 (mantido), 4,10 por cento em
2028 (era 4,07) e 4,00 por cento em 2029 (mantido). A alta de 2028 é a segunda seguida.</li>
<li><strong>PIB.</strong> 1,67 por cento em 2026 (era 1,69, na segunda queda semanal seguida), 0,60 por cento em
2027 (mantido), 1,60 por cento em 2028 (mantido) e 1,94 por cento em 2029 (era 1,97).</li>
<li><strong>Selic no fim do ano.</strong> A taxa de hoje é de 13,75 por cento ao ano. Para o fim de 2027, a mediana
ficou em 12,75 por cento, e para o fim de 2028, em 11,00 por cento, as duas mantidas.</li>
<li><strong>Câmbio no fim do ano.</strong> 5,68 reais por dólar em 2026, 5,55 reais em 2027 e 5,60 reais em 2028,
tudo mantido. Na coleta do site, a mediana exata do fim de 2026 é de 5,675 reais, que a tabela do relatório
arredonda para 5,68.</li>
<li><strong>IGP-M.</strong> 6,77 por cento em 2026 e 4,77 por cento em 2027, nas medianas da coleta do site.</li>
</ul>
<p>Para o mês de dezembro, a mediana do IPCA subiu de 0,70 para 0,71 por cento no relatório. A conta fecha
com o ano, porque o IPCA acumulado de janeiro a novembro está em 4,47 por cento, e 4,47 com mais 0,71 no mês
dá 5,21 por cento no ano. É esse dezembro forte que o mercado embutiu no fechamento.</p>
<p>Projeção não é resultado. O que já foi medido é o IPCA de novembro, que subiu 0,36 por cento no mês e
acumula 4,82 por cento em 12 meses, e a prévia de dezembro, o IPCA-15, que
<a href="../ipca-15-dezembro-2026-fecha-2026-em-5-08/">fechou 2026 em 5,08 por cento</a>. O IPCA cheio de
dezembro sai em janeiro e diz se o ano terminou onde o mercado projetou.</p>

<h2>A inflação medida, no gráfico do próprio site</h2>
<p>O gráfico abaixo é um embed da <a href="../../retransmissora.html">Retransmissora</a>, a ferramenta de
gráficos do Observatório, mostrando a série 13522 do Banco Central, que é o IPCA acumulado em 12 meses. Ele
se atualiza sozinho a cada coleta, então este texto continua mostrando o número mais recente sem ninguém
precisar trocar a imagem.</p>
<figure class="embed">
<iframe src="../../embed.html?s=13522&amp;de=2023-01&amp;tema=claro&amp;h=400" width="100%" height="400"
style="border:0;width:100%;max-width:100%" loading="lazy"
title="IPCA acumulado em 12 meses, série histórica do Observatório de Taxas"></iframe>
<figcaption>IPCA acumulado em 12 meses, série 13522 do SGS do Banco Central, com o IPCA calculado pelo IBGE.
Gráfico vivo do Observatório de Taxas, atualizado a cada coleta. A página completa da série fica em
<a href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>. As expectativas do Focus, com fonte, recurso
da API e data de estatística, ficam na página do <a href="../../focus/">Boletim Focus</a>.</figcaption>
</figure>
<p>O que a série mostra é a régua medida contra a régua projetada. O acumulado de 12 meses está em 4,82 por
cento em novembro, acima do teto de 4,50 por cento pelo terceiro mês seguido. O Focus projeta o fechamento
de 2026 acima disso, em 5,21 por cento, e o de 2027 ainda em 5,38 por cento. Na leitura do mercado, a
inflação não volta para dentro do intervalo da meta nem no ano que vem, e a mediana de 2028, em 4,10 por
cento, só entra no intervalo no ano seguinte ao próximo.</p>

<h2>Onde o Focus acertou e onde errou em 2026</h2>
<p>O fechamento do ano permite conferir o boletim contra o que já saiu, e o placar é misto.</p>
<ul>
<li><strong>Câmbio, quase cravado.</strong> A mediana do dólar no fim de 2026 ficou em 5,68 reais. A PTAX de venda
de hoje, 29 de dezembro, fechou em 5,6797 reais na série 1 da nossa coleta, praticamente o número do
boletim. Falta o fechamento de amanhã, 30 de dezembro, para a palavra final do ano.</li>
<li><strong>IGP-M, erro pequeno para cima.</strong> O Focus esperava o IGP-M de 2026 em 6,77 por cento. Hoje de manhã,
a FGV IBRE divulgou o fechamento em 6,73 por cento, como mostramos na
<a href="../igp-m-dezembro-2026-fecha-ano-6-73-por-cento/">notícia do IGP-M de dezembro</a>. O mercado
passou 0,04 ponto acima do resultado.</li>
<li><strong>IPCA, correndo atrás no fim do ano.</strong> Na estatística de 13 de novembro, a mediana do IPCA de 2026
estava em 5,11 por cento. Depois ela passou por 5,18 por cento em 4 de dezembro e 5,20 por cento em 11 e em
18 de dezembro, até os 5,21 por cento de agora. A prévia oficial do mês, o IPCA-15, fechou o ano em 5,08 por
cento, abaixo da projeção do ano cheio, e o teste final é o IPCA de dezembro, em janeiro.</li>
<li><strong>PIB de 2027, a maior revisão do ano.</strong> A mediana estava em 1,41 por cento no fim de setembro. No
retrato de quatro semanas atrás, na estatística de 26 de novembro, o IPCA de 2027 estava em 5,19 por cento
e o PIB de 2027, em 0,90 por cento. De lá para cá, a inflação esperada de 2027 subiu 0,19 ponto e o
crescimento esperado caiu 0,30 ponto, até os 5,38 e os 0,60 por cento de hoje, como contamos no
<a href="../focus-ipca-2027-5-38-pib-0-60/">boletim de 21 de dezembro</a>.</li>
</ul>
<p>Vale lembrar o que o boletim é. Ele mede expectativa, e expectativa é insumo de preço, de contrato e de
decisão, mesmo quando erra. Quem reajusta, financia ou precifica em 2027 está usando estes números agora,
e não o resultado que só sai depois.</p>

<h2>A conta que muda para contratos e para o bolso</h2>
<p><strong>Juro real esperado de 2027.</strong> Com a Selic esperada em 12,75 por cento e o IPCA esperado em 5,38
por cento, o juro real embutido nas duas medianas é de 6,99 por cento. A conta é 1,1275 dividido por 1,0538,
menos 1. É esse número que separa o rendimento nominal do ganho de poder de compra em aplicações atreladas
à Selic e ao CDI, e a nossa página de <a href="../../juro-real-hoje/">juro real hoje</a> faz essa conta com os
valores medidos.</p>
<p><strong>Reajuste pelo IGP-M ou pelo IPCA.</strong> Para 2027, o Focus espera o IPCA em 5,38 por cento e o IGP-M
em 4,77 por cento. Quem tem contrato pelo IPCA carrega uma expectativa de reajuste maior que a de quem está
no IGP-M, na leitura de hoje. Vale o índice do contrato e o acumulado de 12 meses no aniversário dele, e a
nossa <a href="../../reajuste/">calculadora de reajuste</a> faz essa conta com as séries coletadas. Para o
fechamento de 2026, o que entra nos contratos de aniversário em dezembro é o IGP-M medido, de 6,73 por
cento, e não a projeção de 6,77.</p>
<p><strong>Câmbio de contrato.</strong> A mediana do dólar no fim de 2026, de 5,68 reais, ficou no nível da PTAX de
hoje, de 5,6797 reais na venda. Contrato que liquida pela PTAX fecha o ano olhando para uma taxa perto da
atual, e a mediana do fim de 2027, de 5,55 reais, embute um alívio pequeno no ano que vem. É uma expectativa,
não uma promessa, e a nossa página <a href="../../quanto-vale-o-dolar-hoje/">quanto vale o dólar hoje</a>
acompanha a taxa medida.</p>
<p><strong>Crédito.</strong> Com a Selic de hoje em 13,75 por cento e o corte esperado concentrado ao longo de 2027,
o desenho do boletim é de juro alto por mais tempo. Quem financia ou renegocia agora precifica nesse
patamar, e a expectativa de inflação acima do teto é parte do motivo de o corte esperado ser tão gradual.</p>
<p>Este texto é informativo e não é recomendação de investimento. Projeção de mercado não é promessa de
resultado, e os números aqui têm data porque eles mudam.</p>

<h2>O que observar nas próximas semanas</h2>
<p>Amanhã, 30 de dezembro, sai a PTAX de fechamento do ano, que confirma ou desmente o quase acerto do
câmbio. Na segunda-feira que vem, 4 de janeiro de 2027, sai o primeiro Focus do ano novo, e as medianas de
2027 passam a ser o ano corrente do boletim. E em janeiro o IBGE divulga o IPCA de dezembro, que fecha a
conta de 2026 e diz se o ano terminou nos 5,21 por cento que o mercado projetou ou em outro número.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../focus/">Boletim Focus no site</a>
<a class="pill" href="../../indicadores/ipca-12-meses/">IPCA de 12 meses</a>
<a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a>
<a class="pill" href="../../copom/">Página do Copom</a>
<a class="pill" href="../../juro-real-hoje/">Juro real hoje</a>
<a class="pill" href="../../quanto-vale-o-dolar-hoje/">Quanto vale o dólar hoje</a>
<a class="pill" href="../../reajuste/">Calculadora de reajuste</a>
<a class="pill" href="../../retransmissora.html">Retransmissora de gráficos</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Banco Central do Brasil, Relatório Focus de Mercado divulgado em 28 de dezembro de 2026, o último de 2026, com estatísticas de 24 de dezembro de 2026. Medianas de IPCA, PIB, Selic e câmbio para 2026, 2027, 2028 e 2029 e a mediana mensal do IPCA de dezembro, de 0,71 por cento, lidas na tabela do relatório e conferidas na coleta abaixo.</li>
<li>Banco Central do Brasil, API Olinda, serviço Expectativas, recurso ExpectativasMercadoAnuais com baseCalculo 0. Estatísticas de 24 de dezembro e de 26 de novembro de 2026 para IPCA, PIB Total, Selic, Câmbio e IGP-M, consultadas em 29 de dezembro de 2026 na coleta do Observatório (arquivo data/focus.json), sem divergência com a tabela do relatório. A página do <a href="../../focus/">Boletim Focus no site</a> usa a mesma fonte e já traz a estatística de 24 de dezembro.</li>
<li>Banco Central do Brasil, SGS série 13522, IPCA acumulado em 12 meses, série 433, IPCA variação mensal, série 432, meta da taxa Selic, e série 1, PTAX de venda. Valores de novembro de 2026 e de 29 de dezembro de 2026 consultados na coleta do Observatório em 29 de dezembro de 2026. A PTAX de venda de 29 de dezembro fechou em 5,6797 reais.</li>
<li>FGV IBRE, IGP-M de dezembro de 2026, divulgado em 29 de dezembro de 2026, com o acumulado do ano em 6,73 por cento, tratado na <a href="../igp-m-dezembro-2026-fecha-ano-6-73-por-cento/">notícia do Observatório sobre o IGP-M</a>. IBGE, IPCA-15 de dezembro de 2026, com o acumulado do ano em 5,08 por cento, tratado na <a href="../ipca-15-dezembro-2026-fecha-2026-em-5-08/">notícia do Observatório sobre o IPCA-15</a>.</li>
<li>Imagem: foto do edifício-sede do Banco Central do Brasil, de Banco Central do Brasil via Wikimedia Commons, sob a licença Creative Commons Atribuição 2.0, com o crédito junto à foto no corpo do texto. Nenhuma foto específica desta divulgação foi usada.</li>
</ul>
"""


def corpo_gasolina_janeiro_2027() -> str:
    cit1 = marca_citacao(
        1,
        "Decreto nº 13.226, de 30 de dezembro de 2026",
        "De 1º a 31 de janeiro de 2027, o coeficiente de redução do PIS/Pasep e da Cofins "
        "da gasolina fica em 0,8738, com alíquotas de 17,81 e de 82,21 reais por metro "
        "cúbico. A Cide da gasolina segue zerada até 31 de janeiro de 2027 e o etanol "
        "hidratado mantém a redução integral.",
        "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13226.htm",
        "Planalto")
    cit2 = marca_citacao(
        2,
        "Ministério da Fazenda, nota de 31 de dezembro de 2026",
        "O desconto federal da gasolina cai de 0,89 para 0,79 real por litro de gasolina A, "
        "com impacto fiscal estimado de 1,78 bilhão de reais, contra 2 bilhões de reais na "
        "configuração anterior.",
        "https://www.gov.br/fazenda/pt-br/assuntos/noticias/2026/dezembro/desoneracao-da-gasolina-sera-prorrogada-ate-31-de-janeiro-com-novo-valor",
        "Ministério da Fazenda")
    return f"""
<div class="situacao">
<p><strong>Situação em 31 de dezembro de 2026.</strong> O Decreto nº 13.226, de 30 de dezembro de
2026, saiu no Diário Oficial da União de hoje e mexe na desoneração federal da gasolina já a partir
de amanhã. De 1º a 31 de janeiro de 2027, o desconto continua, mas fica menor, e parte da cobrança
de PIS/Pasep e de Cofins volta sobre a gasolina A, a que sai da refinaria. O etanol hidratado
segue com a cobrança zerada no mesmo período, e a Cide da gasolina continua em zero. Em fevereiro
entra uma segunda conta, a do ICMS estadual, que já tratamos em outra matéria e que não se soma a
esta como se fosse um reajuste só.</p>
</div>

<figure class="foto">
<img src="foto-posto.jpg" width="1200" height="675" fetchpriority="high"
alt="Bomba de posto em São Paulo com os bicos de gasolina comum, gasolina aditivada e etanol lado a lado"/>
<figcaption>Bomba de posto em São Paulo, com os bicos de gasolina comum, gasolina aditivada e etanol
lado a lado, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Tambore_ethanol_pump_SAO_01_2011_800.JPG">Mariordo (Mario Roberto Duran Ortiz), via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/3.0/">licença Creative Commons Atribuição-CompartilhaIgual 3.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso, a foto original é em 3 por 2.</figcaption>
</figure>

<p class="resposta">A desoneração da gasolina foi prorrogada até 31 de janeiro de 2027, mas com
valor novo. O desconto federal cai de <strong>0,89 para 0,79 real por litro</strong> de gasolina A,
segundo o Ministério da Fazenda{cit2}, porque o coeficiente de redução do PIS/Pasep e da Cofins
passa de 1, a redução integral que valia até hoje, para <strong>0,8738</strong> em janeiro{cit1}.
Na prática, voltam <strong>100,02 reais de tributo federal por mil litros</strong> de gasolina A,
o que dá 0,10002 real por litro. Como a gasolina do posto tem 32 por cento de etanol anidro na
mistura, a mistura E32, o efeito potencial na bomba é de cerca de <strong>0,068 real por litro de
gasolina C</strong>, uns 3,40 reais num tanque de 50 litros, e só se o repasse for integral.</p>

<h2>O que o decreto muda, número por número</h2>
<ul>
<li><strong>Coeficiente de redução de 0,8738.</strong> Até 31 de dezembro de 2026, o coeficiente era
1, redução integral, pelo Decreto nº 13.200, de 9 de dezembro de 2026, e a cobrança estava zerada.
Em janeiro, o coeficiente de 0,8738 deixa passar uma fatia da alíquota cheia.</li>
<li><strong>PIS/Pasep de 17,81 reais por metro cúbico.</strong> É a alíquota que resulta da aplicação
do coeficiente novo, escrita no próprio decreto.</li>
<li><strong>Cofins de 82,21 reais por metro cúbico.</strong> Somando as duas, são 100,02 reais por mil
litros de gasolina e suas correntes, ou 0,10002 real por litro de gasolina A.</li>
<li><strong>Gasolina de aviação fora da regra.</strong> O decreto excetua a gasolina de aviação tanto
no coeficiente quanto nas alíquotas.</li>
<li><strong>Cide-Combustíveis segue zerada.</strong> A alíquota da Cide da gasolina fica em zero de
10 de outubro de 2026 a 31 de janeiro de 2027, sem mudança nesta rodada.</li>
<li><strong>Etanol hidratado segue zerado.</strong> O coeficiente de redução do etanol hidratado
continua em 1, a redução integral, até 31 de janeiro de 2027, então o PIS/Pasep e a Cofins dele
continuam em zero. A Fazenda diz que gasolina e etanol são tratados juntos para manter a vantagem
competitiva do etanol.</li>
</ul>
<p>O desconto que a Fazenda anuncia, de 0,89 para 0,79 real por litro, é a leitura da mesma conta
pelo lado do desconto. A diferença entre os dois valores é de 0,10 real por litro de gasolina A, e
ela bate com os 0,10002 real por litro que o decreto volta a cobrar, com a diferença de
arredondamento. O impacto fiscal estimado da prorrogação com o valor novo é de
<strong>1,78 bilhão de reais</strong>, contra 2 bilhões de reais na configuração anterior, segundo a
nota da Fazenda.</p>

<h2>A conta do efeito na bomba</h2>
<p>A cobrança volta sobre a gasolina A, que é a gasolina pura que sai da refinaria e do importador.
A gasolina que o posto vende, a gasolina C, leva 32 por cento de etanol anidro na mistura, a
mistura E32, então só 68 por cento de cada litro é gasolina A tributada. A conta do repasse
integral fica assim.</p>
<ul>
<li><strong>Por litro de gasolina C.</strong> 0,10002 real vezes 0,68 dá 0,068 real, cerca de 7
centavos por litro.</li>
<li><strong>Num tanque de 50 litros.</strong> Cerca de 3,40 reais a mais, se o repasse for integral
do começo ao fim da cadeia.</li>
<li><strong>Sobre a bomba de hoje.</strong> Na semana de 20 a 26 de dezembro de 2026, a média do
Brasil na pesquisa da ANP ficou em 6,44 reais por litro de gasolina comum, então os 0,068 real
seriam perto de 1,06 por cento desse preço.</li>
</ul>
<p>Repasse integral é hipótese de conta, não promessa de preço. O preço do posto é livre e responde
também ao petróleo, ao câmbio, à mistura e à concorrência da rua, então a bomba de janeiro pode
subir mais ou menos que o tributo, ou nem se mexer em alguns postos. O que está publicado e tem
data é o tributo, e é ele que esta matéria registra. Como contexto da mesma nota da Fazenda, a
subvenção ao diesel de 2,12 reais por litro foi renovada por 30 dias a partir de 27 de dezembro,
pela Portaria MF nº 3.832, publicada no Diário Oficial da União de 24 de dezembro, e ela é paga a
produtores e importadores do diesel A de uso rodoviário.</p>

<h2>O preço que a ANP mede, na coleta do próprio site</h2>
<p>O Observatório coleta toda semana o Levantamento de Preços de Combustíveis da ANP. Na semana
mais recente publicada, a de 20 a 26 de dezembro de 2026, coletada pelo site em 29 de dezembro, a
média do Brasil ficou em 6,44 reais por litro de gasolina comum, 6,73 reais por litro de diesel e
116,00 reais no botijão de 13 quilos, e o etanol hidratado ficou em 4,38 reais por litro. O gráfico
abaixo é dessa coleta, com o histórico mensal da gasolina e do diesel desde 2021, e é ele que
permite conferir nas próximas semanas se e quanto a bomba se mexeu depois que a cobrança voltar.</p>
<figure class="embed">
<svg viewBox="0 0 800 300" width="100%" role="img" aria-label="Histórico mensal do preço médio da gasolina comum e do diesel no Brasil, de janeiro de 2021 a novembro de 2026, na coleta da ANP republicada pelo Observatório de Taxas" style="display:block;width:100%;max-width:100%;height:auto;border:1px solid var(--linha);border-radius:10px;background:#fff">
<line x1="46" y1="276" x2="790" y2="276" stroke="#9aa39d" stroke-width="1"/>
<line x1="46" y1="26" x2="790" y2="26" stroke="#e3e3e3" stroke-width="1"/>
<text x="46" y="18" font-size="12" fill="#555">máx 7,46 reais</text>
<text x="46" y="292" font-size="12" fill="#555">mín 3,70 reais</text>
<path d="M46.0 214.5 L56.6 192.6 L67.3 157.2 L77.9 159.6 L88.5 149.3 L99.1 143.8 L109.8 135.8 L120.4 127.4 L131.0 117.8 L141.7 100.3 L152.3 73.6 L162.9 78.5 L173.5 80.8 L184.2 83.1 L194.8 55.8 L205.4 40.3 L216.1 38.0 L226.7 39.9 L237.3 119.7 L247.9 163.5 L258.6 189.4 L269.2 196.7 L279.8 186.7 L290.5 191.4 L301.1 186.1 L311.7 183.4 L322.3 154.9 L333.0 155.5 L343.6 163.5 L354.2 164.2 L364.9 148.9 L375.5 142.2 L386.1 134.3 L396.7 140.9 L407.4 147.5 L418.0 149.5 L428.6 151.5 L439.3 139.6 L449.9 140.2 L460.5 136.3 L471.1 132.3 L481.8 132.9 L492.4 120.3 L503.0 115.7 L513.7 117.7 L524.3 117.0 L534.9 116.3 L545.5 113.7 L556.2 111.0 L566.8 99.1 L577.4 100.4 L588.1 101.7 L598.7 104.4 L609.3 107.7 L619.9 109.0 L630.6 110.4 L641.2 110.4 L651.8 109.7 L662.5 111.7 L673.1 110.4 L683.7 101.7 L694.3 103.0 L705.0 83.8 L715.6 73.8 L726.2 80.5 L736.9 81.8 L747.5 85.1 L758.1 87.8 L768.7 87.1 L779.4 89.1 L790.0 91.8" fill="none" stroke="#B8912A" stroke-width="2"/>
<path d="M46.0 276.0 L56.6 259.1 L67.3 239.1 L77.9 242.4 L88.5 224.6 L99.1 222.3 L109.8 216.7 L120.4 215.2 L131.0 207.5 L141.7 187.2 L152.3 165.5 L162.9 166.3 L173.5 156.4 L184.2 150.1 L194.8 103.8 L205.4 83.0 L216.1 67.2 L226.7 43.3 L237.3 26.0 L247.9 49.9 L258.6 66.5 L269.2 85.8 L279.8 84.4 L290.5 99.1 L301.1 101.1 L311.7 119.0 L322.3 130.9 L333.0 138.9 L343.6 164.8 L354.2 188.1 L364.9 193.4 L375.5 155.5 L386.1 117.7 L396.7 117.7 L407.4 117.7 L418.0 128.3 L428.6 132.3 L439.3 129.6 L449.9 132.3 L460.5 130.9 L471.1 130.9 L481.8 131.6 L492.4 127.0 L503.0 126.3 L513.7 127.0 L524.3 126.3 L534.9 124.3 L545.5 121.0 L556.2 117.7 L566.8 97.7 L577.4 99.7 L588.1 108.4 L598.7 119.0 L609.3 125.0 L619.9 125.0 L630.6 123.0 L641.2 123.6 L651.8 124.3 L662.5 123.0 L673.1 122.3 L683.7 119.7 L694.3 120.3 L705.0 58.5 L715.6 38.0 L726.2 58.5 L736.9 71.2 L747.5 82.5 L758.1 89.8 L768.7 76.5 L779.4 57.2 L790.0 57.2" fill="none" stroke="#2E7D52" stroke-width="2"/>
<circle cx="790" cy="91.8" r="3.5" fill="#B8912A"/>
<circle cx="790" cy="57.2" r="3.5" fill="#2E7D52"/>
<g font-size="12" fill="#555"><text x="46" y="298">2021</text><text x="174" y="298">2022</text><text x="301" y="298">2023</text><text x="429" y="298">2024</text><text x="556" y="298">2025</text><text x="684" y="298">2026</text></g>
<g font-size="13"><text x="560" y="48" fill="#2E7D52">Diesel, 6,99 reais em novembro</text><text x="560" y="112" fill="#B8912A">Gasolina, 6,47 reais em novembro</text></g>
</svg>
<figcaption>Preço médio mensal de revenda da gasolina comum (linha dourada) e do diesel (linha
verde) no Brasil, em reais por litro, de janeiro de 2021 a novembro de 2026. Fonte: Levantamento de
Preços de Combustíveis da ANP, na coleta do Observatório de Taxas, retrato de 29 de dezembro de
2026. A média semanal mais recente, a da semana de 20 a 26 de dezembro de 2026, e a média de cada
estado ficam na página completa, em <a href="../../combustiveis/">Combustíveis</a>.</figcaption>
</figure>
<p>Quem quer acompanhar a bomba encontra a média da semana e a de cada estado em
<a href="../../combustiveis/">Combustíveis</a>, e o retrato por estado do custo do combustível
fica no <a href="../../combustiveis/indice/">Índice de Combustíveis por Estado, o ICE-UF</a>, que o
site calcula a partir da mesma coleta da ANP.</p>

<h2>Janeiro é federal, fevereiro é estadual</h2>
<p>Esta cobrança federal vale só em janeiro e termina em 31 de janeiro de 2027, salvo novo decreto.
No dia seguinte, 1º de fevereiro de 2027, entra o reajuste do ICMS dos combustíveis decidido pelo
Confaz, com a gasolina passando de 1,57 para 1,64 real por litro, que tratamos na matéria do
<a href="../icms-gasolina-diesel-glp-sobe-fevereiro-2027/">ICMS de gasolina, diesel e GLP que sobe
em fevereiro de 2027</a>. São dois movimentos com donos, datas e instrumentos diferentes, o federal
por decreto do presidente e o estadual por convênio do Confaz, e eles não devem ser somados como
se fossem um reajuste só. Quando a desoneração de janeiro acabar ou for prorrogada de novo, esta
mesma matéria será atualizada.</p>
<p>Este texto é informativo e não é recomendação financeira. Preço de combustível muda por vários
motivos além do tributo, e a média nacional não é o preço do posto da sua rua.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../combustiveis/">Combustíveis, preços da ANP</a> <a class="pill" href="../../combustiveis/indice/">Índice de Combustíveis por Estado, ICE-UF</a> <a class="pill" href="../icms-gasolina-diesel-glp-sobe-fevereiro-2027/">ICMS dos combustíveis em fevereiro de 2027</a> <a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>{cit1}Presidência da República, Decreto nº 13.226, de 30 de dezembro de 2026, publicado no Diário Oficial da União de 31 de dezembro de 2026, que altera os Decretos nº 5.059 e nº 5.060, de 2004, e o Decreto nº 13.134, de 2026. Coeficiente de redução de 0,8738 para as gasolinas e suas correntes, exceto a gasolina de aviação, de 1º a 31 de janeiro de 2027, com alíquotas de PIS/Pasep de 17,81 reais e de Cofins de 82,21 reais por metro cúbico; Cide da gasolina com alíquota zero de 10 de outubro de 2026 a 31 de janeiro de 2027; etanol hidratado com coeficiente de redução de um inteiro até 31 de janeiro de 2027. <a href="https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13226.htm">Texto do Decreto nº 13.226 no Planalto</a>.</li>
<li>{cit2}Ministério da Fazenda, <a href="https://www.gov.br/fazenda/pt-br/assuntos/noticias/2026/dezembro/desoneracao-da-gasolina-sera-prorrogada-ate-31-de-janeiro-com-novo-valor">Desoneração da gasolina será prorrogada até 31 de janeiro, com novo valor</a>, nota de 31 de dezembro de 2026. Desconto federal de 0,89 para 0,79 real por litro de gasolina A, impacto fiscal estimado de 1,78 bilhão de reais contra 2 bilhões de reais na configuração anterior, etanol hidratado com desoneração total mantida e subvenção ao diesel de 2,12 reais por litro renovada por 30 dias a partir de 27 de dezembro pela Portaria MF nº 3.832, publicada no Diário Oficial da União de 24 de dezembro de 2026.</li>
<li>Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), Levantamento de Preços de Combustíveis, semana de 20 a 26 de dezembro de 2026 e histórico mensal até novembro de 2026, na coleta do Observatório de Taxas de 29 de dezembro de 2026, publicada em <a href="../../combustiveis/">Combustíveis</a>. Médias do Brasil de 6,44 reais por litro de gasolina comum, 6,73 reais por litro de diesel, 4,38 reais por litro de etanol hidratado e 116,00 reais no botijão de 13 quilos.</li>
<li>Observatório de Taxas, <a href="../icms-gasolina-diesel-glp-sobe-fevereiro-2027/">ICMS da gasolina, do diesel e do gás de cozinha sobe em 1º de fevereiro de 2027</a>, com os Convênios ICMS nº 127 e nº 128, de 2026, do Confaz, e a gasolina passando de 1,57 para 1,64 real por litro. A conta de 0,10002 vezes 0,68 igual a 0,068 real por litro de gasolina C, e a de 3,40 reais no tanque de 50 litros, são contas do Observatório feitas só com os números do decreto e com a mistura E32, rotuladas no texto como efeito potencial com repasse integral.</li>
<li>Imagem: esta notícia não tem foto do fato. O fato é um decreto publicado no Diário Oficial, sem evento fotográfico próprio. A matéria abre com foto ilustrativa de bomba de posto em São Paulo, de Mariordo (Mario Roberto Duran Ortiz), via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 3.0, com o crédito junto a ela.</li>
</ul>
"""

CORPOS = {
    "gasolina-janeiro-2027-desconto-cai-079-por-litro": corpo_gasolina_janeiro_2027,
    "imposto-de-renda-2027-isencao-ate-60-mil-no-ano": corpo_ir_2027_acerto_anual,
    "divida-federal-novembro-2026-juros-95-por-cento-da-alta": corpo_divida_federal_rmd_novembro,
    "caged-novembro-2026-fecha-12751-vagas-formais": corpo_caged_novembro,
    "divida-bruta-novembro-2026-83-6-por-cento": corpo_divida_bruta_novembro,
    "focus-fim-de-ano-2026-acima-do-teto": corpo_focus_fim_de_ano,
    "icms-gasolina-diesel-glp-sobe-fevereiro-2027": corpo_icms_combustiveis,
    "deficit-governo-central-novembro-2026-cai-55-por-cento": corpo_tesouro_novembro,
    "desocupacao-5-por-cento-novembro-2026-menor-serie": corpo_pnad_novembro,
    "igp-m-dezembro-2026-fecha-ano-6-73-por-cento": corpo_igpm_dezembro,
    "dataset-aberto-nove-analises": corpo_dataset_notebooks,
    "confianca-da-industria-dezembro-2026-estoques": corpo_confianca_industria,
    "divida-bruta-pico-92-1-por-cento-2031-tesouro": corpo_divida_bruta_proj,
    "inadimplencia-recorde-novembro-2026-juros-50-por-cento": corpo_credito_novembro,
    "ataque-dos-eua-a-cuba-dolar-e-combustiveis": corpo_ataque_cuba,
    "ipca-15-dezembro-2026-fecha-2026-em-5-08": corpo_ipca15_dezembro,
    "focus-ipca-2027-5-38-pib-0-60": corpo_focus_21_12,
    "el-nino-19-bilhoes-prejuizo-prevencao": corpo_el_nino_prevencao,
    "onibus-sao-paulo-escala-5x2-1-bilhao-sptrans": corpo_tarifa_onibus_sp,
    "paf-2027-divida-federal-11-5-trilhoes": corpo_paf_2027,
    "rpm-dezembro-2026-ipca-acima-do-teto-em-2027": corpo_rpm_dezembro,
    "ipc-s-dezembro-2026-conta-de-luz": corpo_ipc_s_dezembro,
    "escala-5x2-42-horas-valor-da-hora": corpo_escala_5x2,
    "ptax-dezembro-2026-dolar-do-contrato": corpo_ptax_dezembro,
    "nova-cesta-ipca-2027-plano-de-saude-maior-peso": corpo_cesta_ipca,
    "igp-10-dezembro-2026-atacado-alivia-consumo-nao": corpo_igp10_dezembro,
    "salario-minimo-2027-1743-reais": corpo_salario_minimo_2027,
    "focus-ipca-2026-5-20-por-cento": corpo_focus_ipca,
    "lci-lca-imposto-de-renda-5-por-cento": corpo_lci_lca,
}


def url_compartilhada(url: str, rede: str) -> str:
    return (f"{url}?utm_source={rede}&utm_medium=social"
            f"&utm_campaign=compartilhar-noticia")


def compartilhar(artigo: dict, url: str, posicao: str = "início") -> str:
    """Botões de compartilhar da notícia, sem script de terceiros.

    WhatsApp, Facebook e X têm endereço oficial de compartilhamento.
    Instagram não tem: o botão usa o compartilhamento nativo do aparelho
    (docs/compartilhar.js) e, sem ele, copia o link com confirmação.

    O bloco sai duas vezes na página (topo e fim do artigo) e cada um é um
    landmark de navegação: o nome diz a posição para quem navega por
    landmarks não ouvir o mesmo nome duas vezes (auditoria de 19/12/2026,
    achado L2; WCAG 1.3.1 e 2.4.6).
    """
    titulo = artigo["titulo"]
    wa = "https://wa.me/?text=" + quote(f"{titulo} {url_compartilhada(url, 'whatsapp')}")
    fb = "https://www.facebook.com/sharer/sharer.php?u=" + quote(url_compartilhada(url, "facebook"), safe="")
    x = ("https://twitter.com/intent/tweet?text=" + quote(titulo)
         + "&url=" + quote(url_compartilhada(url, "x"), safe=""))
    insta = url_compartilhada(url, "instagram")
    copiar = url_compartilhada(url, "copiar-link")
    icone = (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        'aria-hidden="true" focusable="false">{}</svg>'
    )
    return f"""
<nav class="compartilhar" aria-label="Compartilhar esta notícia ({posicao} do artigo)">
<a href="{e(wa)}" target="_blank" rel="noopener"
 aria-label="Compartilhar no WhatsApp">{icone.format('<path d="M21 11.5a8.5 8.5 0 0 1-12.4 7.5L3 21l2-5.4A8.5 8.5 0 1 1 21 11.5z"/>')}<span>WhatsApp</span></a>
<button type="button" data-compartilhar-nativo data-url="{e(insta)}"
 data-titulo="{e(titulo)}" aria-label="Compartilhar no Instagram">{icone.format('<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.2" cy="6.8" r=".6" fill="currentColor"/>')}<span>Instagram</span></button>
<a href="{e(fb)}" target="_blank" rel="noopener"
 aria-label="Compartilhar no Facebook">{icone.format('<path d="M15 3h-2.5A4.5 4.5 0 0 0 8 7.5V10H5.5v4H8v7h4v-7h3l.5-4H12V7.8c0-.5.4-.8.9-.8H15z"/>')}<span>Facebook</span></a>
<a href="{e(x)}" target="_blank" rel="noopener"
 aria-label="Compartilhar no X">{icone.format('<path d="M4 4l16 16M20 4L4 20"/>')}<span>X</span></a>
<button type="button" data-copiar-link data-url="{e(copiar)}"
 aria-label="Copiar link da notícia">{icone.format('<path d="M10 14a5 5 0 0 0 7.1 0l2-2a5 5 0 0 0-7.1-7.1l-1.2 1.1"/><path d="M14 10a5 5 0 0 0-7.1 0l-2 2a5 5 0 0 0 7.1 7.1l1.2-1.1"/>')}<span>Copiar</span></button>
<span class="confirmacao" role="status" aria-live="polite"></span>
</nav>
"""


def duracao_texto(segundos: int) -> str:
    """Duração do áudio como o leitor vê: 754 vira '12 min 34 s'."""
    minutos, resto = divmod(int(segundos), 60)
    if minutos and resto:
        return f"{minutos} min {resto} s"
    if minutos:
        return f"{minutos} min"
    return f"{resto} s"


def duracao_iso(segundos: int) -> str:
    """Duração no formato ISO 8601 do JSON-LD: 754 vira 'PT12M34S'."""
    minutos, resto = divmod(int(segundos), 60)
    saida = "PT"
    if minutos:
        saida += f"{minutos}M"
    if resto or not minutos:
        saida += f"{resto}S"
    return saida


def tempo_relogio(segundos: int) -> str:
    """Tempo no formato do relógio do player: 754 vira '12:34'."""
    minutos, resto = divmod(int(segundos), 60)
    return f"{minutos}:{resto:02d}"


TAXAS_OUVIR = [
    ("0.5", "0,5×"),
    ("0.75", "0,75×"),
    ("1", "1×"),
    ("1.25", "1,25×"),
    ("1.5", "1,5×"),
    ("1.75", "1,75×"),
    ("2", "2×"),
]


def ouvir(artigo: dict) -> str:
    """Player 'Ouvir esta notícia', só quando a notícia tem narração.

    O desenho é o porte estático da família AudioPlayer do Refy Design
    (@refy-design/web 1.43.0, especificação lida pelo MCP do Refy em
    29/12/2026, PR 2 do mapa de ajustes): título, descrição, capa
    (artwork), duração conhecida antes de carregar, arquivo que só
    baixa no play (preload="none"), linha do tempo com tempo decorrido
    e total, saltos de 15 segundos para trás e para frente e o contrato
    de teclado da família (Tab anda entre tocar, voltar, linha do tempo
    e avançar; Enter ou Espaço toca ou pausa; as setas na linha do
    tempo movem um segundo, que é o step="1" do input range).

    O áudio mora na pasta da própria notícia (campo "audio" do artigo) e
    a página sem áudio não mostra nada: sem buraco e sem peso extra. A
    capa do player é a foto da própria matéria (campo "imagem"), em
    recorte quadrado de 56px com object-fit:cover; o alt vai vazio
    porque a mesma foto aparece no corpo com o alt completo e o
    crédito, e repetir a descrição anunciaria a imagem duas vezes. Ela
    substitui a foto redonda do autor do cartão anterior. A descrição
    sob o título junta o que a narração é e a duração por extenso
    ("Narração por voz sintetizada · 11 min 37 s"); o total da linha do
    tempo sai de "audio_segundos" no formato de relógio (tempo_relogio)
    antes de qualquer byte do MP3, como manda a prop duration da
    família, e o script refina com a duração real dos metadados se ela
    divergir.

    O elemento <audio> perde os controles nativos e fica visualmente
    oculto (o mesmo recorte do span .ouvir-oculto): quem dirige a
    reprodução é docs/ouvir.js, que só entra na página de quem tem
    áudio. O script também mantém o que o cartão anterior já fazia: o
    contador de reproduções (primeiro play de cada carregamento, no
    mesmo Worker público das reações, sem bloquear a reprodução) e a
    velocidade, uma pílula única no canto direito da linha do topo que
    mostra a taxa atual (padrão 1×) e abre um menu suspenso compacto
    com as taxas de TAXAS_OUVIR. A família oferece as taxas num botão
    que gira (playbackRates); aqui fica o menu da casa, que já cobre as
    sete taxas e reaplica a escolhida a cada começo de reprodução,
    porque o Safari do iPhone descarta a taxa gravada antes do play.
    Escolher uma opção do menu fecha o menu, troca o rótulo da pílula e
    aplica o playbackRate. Pílula e menu são de vidro, nos tokens do
    cartão, e a opção atual ganha destaque em dourado suave
    (--ouvir-ouro, token próprio do componente: o --carimbo das
    páginas é reapontado pelo tema Vidro para o azul de destaque, então
    var(--carimbo) pintaria o destaque de azul, como aconteceu com a
    fileira de pílulas do PR #188). Os botões do player declaram a
    largura e margin:0 porque a regra genérica de button da base das
    páginas (width:100%, margin-top:14px) vazava para a fileira antiga
    e empilhava as pílulas em largura total. Ao lado do título segue o
    símbolo universal de acessibilidade em SVG inline, pequeno (19px),
    no azul do símbolo (--ouvir-azul, token próprio do componente pelo
    mesmo motivo do --ouvir-ouro), para deixar claro que a narração é
    um recurso de acessibilidade com voz sintetizada. O ícone é
    decorativo para tecnologia assistiva (aria-hidden), o significado
    vai num span visualmente oculto junto dele e a dica visual é o
    atributo title do próprio SVG: um elemento <title> filho do SVG
    vazaria para o título da página na auditoria de SEO
    (scripts/seo_audit.py concatena o texto de todo <title> do
    documento). Os ícones dos botões de controle seguem o mesmo par
    aria-hidden/focusable, porque o nome acessível deles é o aria-label
    do botão; os tempos escritos (decorrido e total) são aria-hidden
    porque a posição já é anunciada pelo aria-valuetext da linha do
    tempo, atualizado pelo script no formato "2:34 de 11:37".
    """
    if not artigo.get("audio"):
        return ""
    segundos = int(artigo.get("audio_segundos") or 0)
    duracao = duracao_texto(segundos)
    total = tempo_relogio(segundos)
    opcoes = "\n".join(
        f'<button type="button" role="option" data-ouvir-taxa="{valor}" '
        f'aria-selected="{"true" if valor == "1" else "false"}">{rotulo}</button>'
        for valor, rotulo in TAXAS_OUVIR
    )
    capa = ""
    if artigo.get("imagem"):
        capa = (f'<img class="ouvir-capa" src="{e(artigo["imagem"])}" alt="" '
                f'width="56" height="56" loading="lazy">\n')
    return f"""
<section class="ouvir" aria-label="Ouvir esta notícia">
<div class="ouvir-topo">
{capa}<div class="ouvir-textos">
<span class="ouvir-rotulo">Ouvir esta notícia</span>
<span class="ouvir-descricao">Narração por voz sintetizada · {e(duracao)}</span>
</div>
<svg class="ouvir-icone" width="19" height="19" viewBox="0 0 24 24" title="Recurso de acessibilidade" aria-hidden="true" focusable="false"><path d="M12 2c1.1 0 2 .9 2 2s-.9 2-2 2-2-.9-2-2 .9-2 2-2zm9 7h-6v13h-2v-6h-2v6H9V9H3V7h18v2z"/></svg>
<span class="ouvir-oculto">Recurso de acessibilidade, narração por voz sintetizada</span>
<div class="ouvir-velocidade">
<button type="button" class="velocidade-botao" data-ouvir-botao aria-haspopup="listbox" aria-expanded="false" aria-label="Velocidade da narração: 1×">1×</button>
<div class="velocidade-menu" role="listbox" aria-label="Velocidade da narração" hidden>
{opcoes}
</div>
</div>
</div>
<div class="ouvir-controles">
<button type="button" class="ouvir-botao" data-player-voltar aria-label="Voltar 15 segundos"><svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M11 6L2.5 12 11 18V6zM20 6L11.5 12 20 18V6z"/></svg></button>
<button type="button" class="ouvir-botao ouvir-play" data-player-play aria-label="Ouvir a narração" aria-pressed="false"><svg data-player-icone-play width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5v14l11-7z"/></svg><svg data-player-icone-pausa width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" focusable="false" hidden><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg></button>
<button type="button" class="ouvir-botao" data-player-avancar aria-label="Avançar 15 segundos"><svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M13 6l8.5 6-8.5 6V6zM4 6l8.5 6L4 18V6z"/></svg></button>
<span class="ouvir-tempo" data-player-decorrido aria-hidden="true">0:00</span>
<input type="range" class="ouvir-linha" data-player-linha min="0" max="{segundos}" step="1" value="0" aria-label="Linha do tempo da narração" aria-valuetext="0:00 de {e(total)}">
<span class="ouvir-tempo" data-player-total aria-hidden="true">{e(total)}</span>
</div>
<audio preload="none" src="{e(artigo['audio'])}" data-ouvir="{e(artigo['slug'])}"
 aria-label="Narração desta notícia"></audio>
</section>
"""


REACOES = [
    ("📈", "subindo"),
    ("📉", "caindo"),
    ("😮", "surpresa"),
    ("🤔", "pensando"),
    ("👏", "aplausos"),
]


def reacoes(artigo: dict) -> str:
    """Reações com emoji, sem login e sem dado pessoal.

    A contagem vive num Worker público separado (reacoes/) e a escolha
    do leitor fica só no navegador dele (docs/reacoes.js).
    """
    # O data-nome guarda o nome da reação para o reacoes.js remontar o
    # aria-label com a contagem quando ela aparece na tela (ver pintar()
    # lá): o texto visível do botão é o emoji mais a contagem, e o nome
    # acessível precisa conter esse texto (WCAG 2.5.3).
    botoes = "\n".join(
        f'<button type="button" data-emoji="{emoji}" data-nome="{nome}" '
        f'aria-pressed="false" '
        f'aria-label="Reagir com {nome}">{emoji}'
        f'<span class="contagem"></span></button>'
        for emoji, nome in REACOES)
    return f"""
<section class="reacoes" data-reacoes="{e(artigo['slug'])}"
 aria-label="Reações a esta notícia">
<p>Como você reagiu a esta notícia?</p>
<div class="pilulas">
{botoes}
</div>
<span class="reacoes-aviso" role="status" aria-live="polite"></span>
</section>
"""


def _nav_continuar(corpo: str) -> str:
    """Envolve os links de "Para continuar a conta" num <nav> nomeado.

    O bloco é uma lista de links de navegação (pílulas para as séries e as
    ferramentas citadas na notícia). Fora de um elemento de navegação, a
    medição do AccessMonitor de 19/12/2026 apontou "links adjacentes fora
    de nav" (nível A) na notícia do RPM. O <nav> ganha o nome do próprio
    título da seção por aria-labelledby, e o padrão vale para toda notícia
    que tenha o bloco, não só para a medida.

    Na remedição depois do PR #195, a notícia do RPM seguiu com 1 caso:
    dentro do <nav>, as pílulas continuavam irmãs adjacentes dentro de um
    <p>, sem agrupamento em lista. A lista (<ul> de <li>) é o agrupamento
    canônico de links de navegação e fecha o padrão nas duas leituras da
    regra (nav e lista), então o bloco sai como lista dentro do <nav>.
    """
    # O texto da pílula é rótulo puro, sem tag dentro: [^<]* em vez de .*?
    # impede a regex de cruzar a tag e de retroceder sobre muitas pílulas.
    padrao = re.compile(
        r'(<h2)(>Para continuar a conta</h2>)\s*<p>(\s*(?:<a class="pill"[^>]*>[^<]*</a>\s*)+)</p>',
        re.S)
    def troca(m: re.Match) -> str:
        itens = "\n".join(
            f"<li>{a}</li>"
            for a in re.findall(r'<a class="pill"[^>]*>[^<]*</a>', m.group(3), re.S))
        return (f'{m.group(1)} id="continuar-conta"{m.group(2)}\n'
                f'<nav aria-labelledby="continuar-conta">'
                f'<ul class="continuar-lista">\n{itens}\n</ul></nav>')
    return padrao.sub(troca, corpo)


def pagina_artigo(artigo: dict) -> str:
    url = f"{URL_HUB}{artigo['slug']}/"
    crumb_html, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Notícias", URL_HUB),
        (artigo["h1"], url),
    ])
    organizacao = {
        "@type": "Organization",
        "name": NOME_PUBLICACAO,
        "url": f"{BASE_URL}/",
        "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/icon-512.png",
                 "width": 512, "height": 512},
    }
    if artigo.get("imagem"):
        imagem_ld = {"@type": "ImageObject",
                     "url": f"{url}{artigo['imagem']}",
                     "width": artigo["imagem_largura"],
                     "height": artigo["imagem_altura"]}
    else:
        imagem_ld = {"@type": "ImageObject",
                     "url": f"{BASE_URL}/og-image.png",
                     "width": 1200, "height": 630}
    noticia = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": artigo["h1"],
        "description": artigo["desc"],
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "inLanguage": "pt-BR",
        "datePublished": instante_iso(artigo["publicado"]),
        "dateModified": instante_iso(artigo["revisado"]),
        "author": {"@type": "Person", "name": "Leandro Borges Pereira",
                   "url": f"{BASE_URL}/sobre/"},
        "publisher": organizacao,
        "image": [imagem_ld],
        "isPartOf": {"@id": f"{BASE_URL}/#website"},
    }
    if artigo.get("audio"):
        noticia["audio"] = {
            "@type": "AudioObject",
            "contentUrl": f"{url}{artigo['audio']}",
            "duration": duracao_iso(artigo.get("audio_segundos") or 0),
            "inLanguage": "pt-BR",
        }
    jsonld = (jsonld_script(noticia) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    corpo = _nav_continuar(CORPOS[artigo["slug"]]())
    pagina = cabecalho(artigo["titulo"], artigo["desc"], url, jsonld, crumb_html, artigo)
    if "cit-marca" in corpo:
        # Piloto do padrão Citation (Refy): a folha da citação só entra nas
        # notícias que usam o marcador, para o piloto não tocar nas demais.
        pagina = pagina.replace(
            "</head>", '<link rel="stylesheet" href="../../citacao.css"/>\n</head>', 1)
    return (pagina
            + f"""
<article class="noticia">
<header>
<h1>{e(artigo["h1"])}</h1>
<p class="mut">Por Leandro Borges Pereira, do Observatório de Taxas. Publicado em <time datetime="{artigo["publicado"].isoformat()}">{dia(artigo["publicado"])}</time>.
Última revisão em <time datetime="{artigo["revisado"].isoformat()}">{dia(artigo["revisado"])}</time>.</p>
</header>
{ouvir(artigo)}{compartilhar(artigo, url, "início")}
{corpo}
{reacoes(artigo)}
{compartilhar(artigo, url, "fim")}
<p class="mut"><a href="../">Todas as notícias</a> · <a href="../../sobre/#correcoes">Política de correções</a></p>
<script src="../../compartilhar.js" defer></script>
<script src="../../reacoes.js" defer></script>
{f'<script src="../../ouvir.js?v=6" defer></script>' if artigo.get("audio") else ""}{f'<script src="../../citacao.js" defer></script>' if 'cit-marca' in corpo else ""}
</article>
""" + RODAPE)


# Notícias por página do arquivo: 10. É o tamanho que o Leandro
# chamou de confortável na casa de 9 a 12 (30/12/2026): com as 24
# matérias daquele dia o arquivo fecha em 3 páginas (10, 10 e 4) e a
# página-mãe deixa de esticar a cada matéria nova. A página 1 segue em
# /noticias/, a URL já citada e compartilhada; as demais moram em
# /noticias/pagina/N/, cada uma com canonical própria, rel prev/next
# no cabeçalho e a navegação numerada sob a lista.
POR_PAGINA = 10


def _url_pagina(n: int) -> str:
    return URL_HUB if n == 1 else f"{URL_HUB}pagina/{n}/"


def _href_pagina(de: int, para: int) -> str:
    """Href relativo da página `de` do arquivo para a página `para`."""
    if de == 1:
        return f"pagina/{para}/"
    if para == 1:
        return "../../"
    return f"../{para}/"


def _total_paginas() -> int:
    return max(1, -(-len(ARTIGOS) // POR_PAGINA))


def hub(pagina: int = 1) -> str:
    total_paginas = _total_paginas()
    pagina = min(max(1, pagina), total_paginas)
    inicio = (pagina - 1) * POR_PAGINA
    da_pagina = ARTIGOS[inicio:inicio + POR_PAGINA]
    prefixo = "" if pagina == 1 else "../../"
    titulo = "Notícias do Observatório de Taxas com fonte e conta aberta"
    desc = ("Mudanças de regra, decisões e divulgações explicadas com fonte aberta, data de revisão "
            "e a conta que muda para quem usa os números.")
    url = _url_pagina(pagina)
    crumbs = [("Observatório de Taxas", f"{BASE_URL}/"),
              ("Notícias", URL_HUB)]
    if pagina > 1:
        titulo = f"Notícias do Observatório de Taxas, página {pagina} do arquivo"
        desc += (f" Página {pagina} de {total_paginas} do arquivo, "
                 "da mais recente para a mais antiga.")
        crumbs.append((f"Página {pagina}", url))
    crumb_html, crumb_ld = migalhas(crumbs)

    def item(a: dict) -> str:
        texto = (f'<strong>{e(a["h1"])}</strong><span>{e(a["resumo"])}</span>'
                 f'<time datetime="{a["publicado"].isoformat()}">Publicado em {dia(a["publicado"])}'
                 f' e revisado em {dia(a["revisado"])}</time>')
        foto = miniatura(a, f'{prefixo}{a["slug"]}/')
        if not foto:
            return f'<a href="{prefixo}{a["slug"]}/">{texto}</a>'
        return (f'<a class="com-foto" href="{prefixo}{a["slug"]}/">{foto}'
                f'<span class="texto">{texto}</span></a>')

    itens = "".join(item(a) for a in da_pagina)
    lista_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Notícias",
        "description": desc,
        "url": url,
        "inLanguage": "pt-BR",
        "isPartOf": {"@id": f"{BASE_URL}/#website"},
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": inicio + n,
                 "url": f"{URL_HUB}{a['slug']}/", "name": a["h1"]}
                for n, a in enumerate(da_pagina, start=1)
            ],
        },
    }
    jsonld = (jsonld_script(lista_ld) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    html = cabecalho(titulo, desc, url, jsonld, crumb_html)
    links = ""
    if pagina > 1:
        links += f'<link rel="prev" href="{_url_pagina(pagina - 1)}"/>\n'
    if pagina < total_paginas:
        links += f'<link rel="next" href="{_url_pagina(pagina + 1)}"/>\n'
    if links:
        html = html.replace("</head>", links + "</head>", 1)
    paginacao = ""
    if total_paginas > 1:
        numeros = "".join(
            f'<span class="atual" aria-current="page">{n}</span>'
            if n == pagina
            else f'<a href="{_href_pagina(pagina, n)}">{n}</a>'
            for n in range(1, total_paginas + 1))
        anterior = (
            f'<a class="vai" rel="prev" href="{_href_pagina(pagina, pagina - 1)}">'
            "← Notícias mais recentes</a>" if pagina > 1 else "")
        proxima = (
            f'<a class="vai" rel="next" href="{_href_pagina(pagina, pagina + 1)}">'
            "Notícias mais antigas →</a>" if pagina < total_paginas else "")
        paginacao = (
            f'<nav class="paginacao" aria-label="Paginação das notícias">'
            f"{anterior}"
            f'<span class="numeros">{numeros}</span>'
            f"{proxima}"
            f'<span class="contagem">Página {pagina} de {total_paginas}</span>'
            "</nav>")
    intro_extra = ""
    if pagina > 1:
        intro_extra = (
            f'\n<p class="mut">Arquivo de notícias, página {pagina} de '
            f'{total_paginas}. As mais recentes estão na '
            '<a href="../../">primeira página</a>.</p>')
    return (html
            + f"""
<article class="noticia">
<header>
<h1>Notícias</h1>
<p class="resposta">O que mudou, desde quando vale, quem é afetado e qual conta muda na prática.
Cada texto traz fonte aberta, data de revisão e link para o indicador ou a calculadora relacionada.</p>{intro_extra}
</header>
<nav class="lista-noticias" aria-label="Notícias">{itens}</nav>
{paginacao}
<p class="mut"><a href="{prefixo}feed.xml">Assinar o RSS de Notícias</a></p>
</article>
""" + RODAPE)


def feed() -> str:
    itens = []
    for artigo in ARTIGOS:
        url = f"{URL_HUB}{artigo['slug']}/"
        # Meio-dia em Brasília, para a data do item não virar no fuso de quem lê.
        publicado = format_datetime(datetime(
            artigo["publicado"].year, artigo["publicado"].month, artigo["publicado"].day,
            12, 0, tzinfo=timezone(timedelta(hours=-3))))
        itens.append(
            "    <item>\n"
            f"      <title>{xml_escape(artigo['h1'])}</title>\n"
            f"      <link>{xml_escape(url)}</link>\n"
            f"      <guid isPermaLink=\"true\">{xml_escape(url)}</guid>\n"
            f"      <pubDate>{publicado}</pubDate>\n"
            f"      <description>{xml_escape(artigo['resumo'])}</description>\n"
            "    </item>"
        )
    ultimo = max(a["revisado"] for a in ARTIGOS)
    atualizado = format_datetime(datetime(
        ultimo.year, ultimo.month, ultimo.day, 12, 0,
        tzinfo=timezone(timedelta(hours=-3))))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        "    <title>Notícias do Observatório de Taxas</title>\n"
        f"    <link>{URL_HUB}</link>\n"
        "    <description>Mudanças de regra, decisões e divulgações explicadas com fonte aberta e conta aberta.</description>\n"
        "    <language>pt-BR</language>\n"
        f"    <lastBuildDate>{atualizado}</lastBuildDate>\n"
        f'    <atom:link href="{URL_FEED}" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(itens) + "\n"
        "  </channel>\n"
        "</rss>\n"
    )


def sitemap_noticias(agora: datetime | None = None) -> str:
    """Sitemap de notícias no formato do Google News.

    Só entram matérias publicadas nas últimas 48 horas contadas de
    `agora` (padrão, o instante do build em Brasília), cada uma com o
    nome e o idioma da publicação, a data de publicação com fuso e o
    título. Fora da janela a matéria continua no sitemap comum e no
    arquivo de notícias, só sai deste arquivo.
    """
    if agora is None:
        agora = datetime.now(FUSO_BRASILIA)
    if agora.tzinfo is None:
        agora = agora.replace(tzinfo=FUSO_BRASILIA)
    limite = agora - timedelta(hours=48)
    itens = []
    for artigo in ARTIGOS:
        publicado = instante(artigo["publicado"])
        if not (limite <= publicado <= agora):
            continue
        url = f"{URL_HUB}{artigo['slug']}/"
        itens.append(
            "  <url>\n"
            f"    <loc>{xml_escape(url)}</loc>\n"
            "    <news:news>\n"
            "      <news:publication>\n"
            f"        <news:name>{xml_escape(NOME_PUBLICACAO)}</news:name>\n"
            "        <news:language>pt</news:language>\n"
            "      </news:publication>\n"
            f"      <news:publication_date>{publicado.isoformat()}</news:publication_date>\n"
            f"      <news:title>{xml_escape(artigo['h1'])}</news:title>\n"
            "    </news:news>\n"
            "  </url>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'
        + "\n".join(itens) + ("\n" if itens else "")
        + "</urlset>\n"
    )


def gerar(agora: datetime | None = None) -> dict[str, str]:
    saida = {"noticias/index.html": hub(1), "noticias/feed.xml": feed(),
             "sitemap-noticias.xml": sitemap_noticias(agora)}
    for n in range(2, _total_paginas() + 1):
        saida[f"noticias/pagina/{n}/index.html"] = hub(n)
    for artigo in ARTIGOS:
        saida[f"noticias/{artigo['slug']}/index.html"] = pagina_artigo(artigo)
    return saida


def main() -> None:
    saida = gerar()
    for rel, texto in saida.items():
        out = DOCS / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(texto, encoding="utf-8")
    print(f"Notícias geradas: {len(ARTIGOS)} texto(s), hub e feed.")


if __name__ == "__main__":
    main()
