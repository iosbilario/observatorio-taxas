#!/usr/bin/env python3
"""Teste de fumaça do site gerado, num Chromium headless.

Roda depois do build_site.py, no PR (validate.yml) e antes de o deploy.yml
publicar. Cobre o que a QA manual de 31/12/2026 não conseguiu ver:

- erro de console e exceção de JavaScript nas páginas principais;
- pedido ao próprio site que volta 4xx/5xx (um fetch de /data/ montado em
  tempo de execução, por exemplo);
- o embed na altura mínima que a Retransmissora aceita (220 px) e na largura
  de um celular, e as páginas no celular, sem rolagem lateral e com o gráfico
  desenhado;
- uma página em inglês;
- a busca do cabeçalho devolvendo resultado.

O site é servido de docs/ num servidor local. Pedidos ao domínio de produção
são atendidos com o arquivo local, e qualquer outro domínio (estatística,
VLibras, selos) é bloqueado, para o teste não depender de rede nem de
terceiro. Erro de console causado só por esse bloqueio é ignorado.

Não confere texto. Os erros de redação do embed ficam para os testes de
unidade de cada página.

Cada cenário que falha é repetido uma vez; só reprova se falhar de novo, e
passar na segunda vira aviso de instabilidade no log.

Precisa do lock requirements-navegador.txt e do navegador:

    pip install --require-hashes -r requirements-navegador.txt
    python -m playwright install --only-shell chromium
    python scripts/smoke_navegador.py
"""
from __future__ import annotations

import argparse
import mimetypes
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOMINIO = "observatoriodetaxas.tec.br"

DESKTOP = {"viewport": {"width": 1280, "height": 900}}
CELULAR = {"viewport": {"width": 390, "height": 844}, "is_mobile": True,
           "has_touch": True, "device_scale_factor": 2}
EMBED = {"viewport": {"width": 600, "height": 400}}
# A Retransmissora aceita altura a partir de 220 px e largura de 100% do
# layout, que num celular estreito fica perto de 320 px.
EMBED_BAIXO = {"viewport": {"width": 600, "height": 220}}
EMBED_CELULAR = {"viewport": {"width": 320, "height": 400}, "is_mobile": True, "has_touch": True}


@dataclass
class Cenario:
    nome: str
    caminho: str
    contexto: dict
    sem_rolagem_lateral: bool = False
    busca: bool = False
    # Elemento que precisa estar visível e com pelo menos 20 px de altura
    # depois do carregamento (o gráfico do embed, por exemplo).
    visivel: str | None = None


CENARIOS = [
    Cenario("capa", "/", DESKTOP, busca=True),
    Cenario("capa no celular", "/", CELULAR, sem_rolagem_lateral=True),
    Cenario("indicador", "/indicadores/ipca-12-meses/", DESKTOP),
    Cenario("indicador no celular", "/indicadores/ipca-12-meses/", CELULAR, sem_rolagem_lateral=True),
    Cenario("embed", "/embed.html?s=20539", EMBED, sem_rolagem_lateral=True, visivel="#wrap svg"),
    Cenario("embed baixo (220 px)", "/embed.html?s=20539", EMBED_BAIXO, sem_rolagem_lateral=True,
            visivel="#wrap svg"),
    Cenario("embed no celular (320 px)", "/embed.html?s=433", EMBED_CELULAR, sem_rolagem_lateral=True,
            visivel="#wrap svg"),
    Cenario("Retransmissora", "/retransmissora.html", DESKTOP),
    Cenario("Rebobinador", "/rebobinar.html", DESKTOP),
    Cenario("VAR", "/var.html", DESKTOP),
    Cenario("MCP", "/mcp/", DESKTOP),
    Cenario("histórico", "/historico/", DESKTOP),
    Cenario("combustíveis", "/combustiveis/", DESKTOP),
    Cenario("capa em inglês", "/en/", DESKTOP),
    Cenario("indicador em inglês no celular", "/en/indicadores/ipca-12-meses/", CELULAR,
            sem_rolagem_lateral=True),
]


def arquivo_do_site(raiz: Path, caminho: str) -> Path | None:
    """Arquivo que o GitHub Pages serviria para o caminho, ou None."""
    caminho = unquote(caminho)
    if ".." in Path(caminho).parts:
        return None
    rel = caminho.lstrip("/")
    candidatos = [raiz / rel / "index.html"] if (caminho.endswith("/") or not rel) else [
        raiz / rel, raiz / (rel + ".html"), raiz / rel / "index.html"]
    return next((c for c in candidatos if c.is_file()), None)


class Servidor(SimpleHTTPRequestHandler):
    """Serve docs/ como o Pages: /x vira x.html e pasta vira index.html."""

    def __init__(self, *args, raiz: Path, **kwargs):
        self.raiz = raiz
        super().__init__(*args, directory=str(raiz), **kwargs)

    def send_head(self):
        caminho = urlsplit(self.path).path
        alvo = arquivo_do_site(self.raiz, caminho)
        if alvo is not None and not (self.raiz / caminho.lstrip("/")).exists():
            self.path = "/" + alvo.relative_to(self.raiz).as_posix()
        return super().send_head()

    def log_message(self, *args):
        pass


def subir_servidor(raiz: Path) -> tuple[ThreadingHTTPServer, str]:
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Servidor, raiz=raiz))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor, f"http://127.0.0.1:{servidor.server_address[1]}"


# Conteúdo que passa da borda direita da janela. Vale também para página
# com overflow: hidden no body (o embed), onde o excesso não vira rolagem e
# simplesmente some. Elemento dentro de um contêiner com rolagem ou corte
# próprio que cabe na janela (tabela rolável, carrossel) não conta.
# Recebe a largura configurada da janela, porque no modo celular o Chromium
# afasta o zoom quando o conteúdo não cabe e o window.innerWidth cresce junto.
# Devolve [largura do conteúdo, largura da janela, elemento mais à direita].
JS_ROLAGEM_LATERAL = """(janela) => {
  const descrever = (el, r) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '')
    + (el.classList.length ? '.' + [...el.classList].join('.') : '')
    + ' (' + Math.round(r.right) + ' px)';
  const contidoPorAncestral = (el) => {
    for (let a = el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      const e = getComputedStyle(a);
      if (e.overflowX !== 'visible' || e.clip !== 'auto' || e.clipPath !== 'none') {
        if (a.getBoundingClientRect().right <= janela + 1) return true;
      }
    }
    return false;
  };
  let culpado = null, maior = janela + 1;
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1 || r.right <= maior) continue;
    const e = getComputedStyle(el);
    if (e.position === 'fixed' || e.visibility === 'hidden' || e.display === 'none') continue;
    if (contidoPorAncestral(el)) continue;
    maior = r.right;
    culpado = descrever(el, r);
  }
  const largura = Math.max(document.scrollingElement.scrollWidth, window.innerWidth,
                           Math.ceil(maior > janela + 1 ? maior : 0));
  return [largura, janela, culpado];
}"""


@dataclass
class Resultado:
    cenario: Cenario
    problemas: list[str] = field(default_factory=list)
    segundos: float = 0.0


def rotear(raiz: Path, origem: str, route) -> None:
    url = route.request.url
    partes = urlsplit(url)
    if url.startswith(origem) or partes.scheme in ("data", "blob"):
        route.continue_()
    elif partes.hostname == DOMINIO:
        alvo = arquivo_do_site(raiz, partes.path)
        if alvo is None:
            route.fulfill(status=404, body="não existe no build")
        else:
            tipo = mimetypes.guess_type(alvo.name)[0] or "application/octet-stream"
            route.fulfill(status=200, path=str(alvo), content_type=tipo)
    else:
        route.abort("blockedbyclient")


def rodar_cenario(navegador, raiz: Path, origem: str, cenario: Cenario) -> Resultado:
    resultado = Resultado(cenario)
    problemas = resultado.problemas
    inicio = time.monotonic()
    contexto = navegador.new_context(**cenario.contexto, locale="pt-BR",
                                     timezone_id="America/Sao_Paulo",
                                     service_workers="block")
    try:
        contexto.route("**/*", partial(rotear, raiz, origem))
        pagina = contexto.new_page()

        def no_console(msg):
            if msg.type != "error":
                return
            texto = msg.text
            local = (msg.location or {}).get("url", "")
            # Recurso de terceiro bloqueado de propósito pelo rotear().
            if "ERR_BLOCKED_BY_CLIENT" in texto:
                return
            if local and not local.startswith(origem) and urlsplit(local).hostname != DOMINIO \
                    and texto.startswith("Failed to load resource"):
                return
            problemas.append(f"erro de console: {texto}" + (f" ({local})" if local else ""))

        def na_resposta(resposta):
            url = resposta.url
            if resposta.status >= 400 and (url.startswith(origem) or urlsplit(url).hostname == DOMINIO):
                problemas.append(f"HTTP {resposta.status} em {url.replace(origem, '')}")

        def no_pedido_falho(pedido):
            erro = pedido.failure or ""
            if pedido.url.startswith(origem) and "ERR_ABORTED" not in erro:
                problemas.append(f"pedido falhou: {pedido.url.replace(origem, '')} ({erro})")

        pagina.on("console", no_console)
        pagina.on("pageerror", lambda erro: problemas.append(f"exceção de JavaScript: {erro}"))
        pagina.on("response", na_resposta)
        pagina.on("requestfailed", no_pedido_falho)

        resposta = pagina.goto(origem + cenario.caminho, wait_until="load", timeout=30_000)
        if resposta is None or resposta.status >= 400:
            problemas.append(f"a página respondeu {resposta.status if resposta else 'nada'}")
        try:
            pagina.wait_for_load_state("networkidle", timeout=8_000)
        except Exception:  # noqa: BLE001 — página que mantém pedido aberto ainda é testável
            pass
        pagina.wait_for_timeout(300)

        if cenario.sem_rolagem_lateral:
            largura, janela, culpado = pagina.evaluate(
                JS_ROLAGEM_LATERAL, cenario.contexto["viewport"]["width"])
            if largura > janela + 1:
                problemas.append(f"rolagem lateral: conteúdo com {largura} px numa janela de {janela} px"
                                 + (f", a partir de {culpado}" if culpado else ""))

        if cenario.visivel:
            alvo = pagina.locator(cenario.visivel).first
            caixa = alvo.bounding_box() if alvo.count() else None
            if not caixa or not alvo.is_visible() or caixa["height"] < 20:
                problemas.append(f"{cenario.visivel} não aparece na tela"
                                 + (f" (altura {caixa['height']:.0f} px)" if caixa else ""))

        if cenario.busca:
            botao = pagina.locator("[data-busca-botao]:visible").first
            botao.click(timeout=5_000)
            entrada = pagina.locator("[data-busca-entrada]:visible").first
            entrada.fill("selic", timeout=5_000)
            try:
                pagina.wait_for_function(
                    "() => { const r = document.querySelector('[data-busca-resultados]');"
                    " return r && r.querySelector('a, [role=option]'); }",
                    timeout=8_000)
            except Exception:  # noqa: BLE001
                problemas.append("busca: 'selic' não trouxe nenhum resultado")
    except Exception as erro:  # noqa: BLE001 — qualquer falha do Playwright reprova o cenário
        problemas.append(f"falha ao testar: {str(erro).splitlines()[0]}")
    finally:
        contexto.close()
        resultado.segundos = time.monotonic() - inicio
    return resultado


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Teste de fumaça do site gerado, em navegador headless.")
    ap.add_argument("--raiz", type=Path, default=ROOT / "docs")
    args = ap.parse_args(argv)
    raiz = args.raiz.resolve()
    if not (raiz / "index.html").is_file():
        print(f"smoke_navegador: {raiz} não tem index.html; rode scripts/build_site.py antes.")
        return 1

    from playwright.sync_api import sync_playwright

    no_actions = "GITHUB_ACTIONS" in os.environ
    servidor, origem = subir_servidor(raiz)
    inicio = time.monotonic()
    reprovados: list[Resultado] = []
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            try:
                for cenario in CENARIOS:
                    r = rodar_cenario(navegador, raiz, origem, cenario)
                    if r.problemas:
                        primeira = r.problemas
                        r = rodar_cenario(navegador, raiz, origem, cenario)
                        if not r.problemas:
                            aviso = f"{cenario.nome}: passou só na segunda tentativa ({primeira[0]})"
                            print(f"::warning::{aviso}" if no_actions else f"  aviso: {aviso}")
                    situacao = "falhou" if r.problemas else "ok"
                    print(f"{situacao:>6}  {cenario.nome:<34} {cenario.caminho} ({r.segundos:.1f} s)")
                    for problema in r.problemas:
                        print(f"        {problema}")
                    if r.problemas:
                        reprovados.append(r)
            finally:
                navegador.close()
    finally:
        servidor.shutdown()

    total = time.monotonic() - inicio
    if reprovados:
        for r in reprovados:
            for problema in r.problemas:
                if no_actions:
                    print(f"::error title=smoke_navegador: {r.cenario.nome}::{problema}")
        print(f"smoke_navegador: {len(reprovados)} de {len(CENARIOS)} cenários falharam ({total:.0f} s).")
        return 1
    print(f"smoke_navegador: {len(CENARIOS)} cenários sem erro ({total:.0f} s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
