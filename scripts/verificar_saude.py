#!/usr/bin/env python3
"""Verificação gratuita de saúde do Observatório.

Confere, sem credencial nenhuma, se o site principal responde, se a
admin privada continua fechada para quem não logou, se as reações
respondem, se o servidor MCP responde e se a coleta não parou, pelo
carimbo conferido_em do meta.json público. Sai com código 1 quando
algo está fora do esperado, para o agendador que chamar isto poder
avisar. Não grava nada.
"""
from __future__ import annotations

import http.client
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

SITE = "https://observatoriodetaxas.tec.br"
ADMIN = "https://admin.observatoriodetaxas.tec.br"
REACOES = "https://reacoes.observatoriodetaxas.tec.br"
MCP = "https://observatorio-taxas-mcp.onrender.com"
# O MCP roda no plano gratuito do Render e dorme sem uso: acordar leva
# cerca de 1 minuto (é o mesmo teto de 90 segundos que o workflow
# mcp-acordado usa no curl ao /health). Timeout curto ou tentativa
# única confundiriam sono com queda e a rotina horária apitaria à toa.
TIMEOUT_MCP_SEGUNDOS = 90
# A coleta tenta de hora em hora e o carimbo de conferência anda no
# máximo a cada 6 horas. Passou de 13 horas sem conferência, parou.
LIMITE_COLETA_HORAS = 13


def ler_comeco(resposta) -> bytes:
    # Só o começo basta: meta.json é pequeno e página não precisa ser
    # baixada inteira para provar que respondeu. Resposta grande em
    # pedaços pode fechar no meio da leitura parcial, e o que já veio
    # serve, porque o status já foi conferido por quem chamou.
    try:
        return resposta.read(65536)
    except http.client.IncompleteRead as erro:
        return erro.partial or b""


def _cabecalhos(resposta) -> dict[str, str]:
    brutos = getattr(resposta, "headers", None) or getattr(
        resposta, "hdrs", None)
    if brutos is None:
        info = getattr(resposta, "info", None)
        brutos = info() if callable(info) else None
    if brutos is None:
        return {}
    try:
        itens = brutos.items()
    except AttributeError:
        return {}
    return {str(chave).lower(): str(valor) for chave, valor in itens}


def buscar(url: str, origem: str | None = None, timeout: int = 20,
           tentativas: int = 3) -> tuple[int, bytes, dict]:
    cabecalhos = {"User-Agent": "observatorio-verificar-saude"}
    if origem:
        cabecalhos["Origin"] = origem
    pedido = urllib.request.Request(url, headers=cabecalhos)

    class SemRedirecionar(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):  # noqa: D102
            return None

    abridor = urllib.request.build_opener(SemRedirecionar)
    # Falha de rede isolada não é queda: tenta de novo antes de acusar,
    # para o alerta de hora em hora não disparar por um soluço.
    for tentativa in range(tentativas):
        try:
            with abridor.open(pedido, timeout=timeout) as resposta:
                return resposta.status, ler_comeco(resposta), _cabecalhos(resposta)
        except urllib.error.HTTPError as erro:
            return erro.code, ler_comeco(erro), _cabecalhos(erro)
        except (urllib.error.URLError, TimeoutError, OSError,
                http.client.HTTPException):
            if tentativa < tentativas - 1:
                time.sleep(1)
    return 0, b"", {}


def buscar_mcp(url: str, origem: str | None = None) -> tuple[int, bytes, dict]:
    # Como buscar, mas com o timeout generoso que o Render gratuito
    # pede para acordar (TIMEOUT_MCP_SEGUNDOS) e só 2 tentativas de
    # rede, para a espera total continuar comportada.
    return buscar(url, origem, timeout=TIMEOUT_MCP_SEGUNDOS, tentativas=2)


def _desempacotar(resultado) -> tuple[int, bytes, dict[str, str]]:
    # Aceita o retorno novo (status, corpo, cabeçalhos) e o antigo
    # (status, corpo), para quem chama com uma função de busca própria.
    if len(resultado) == 3:
        status, corpo, cabecalhos = resultado
        normalizados = {
            str(chave).lower(): str(valor)
            for chave, valor in (cabecalhos or {}).items()}
        return status, corpo, normalizados
    status, corpo = resultado
    return status, corpo, {}


def _host_access(cabecalhos: dict[str, str]) -> bool:
    # O Cloudflare Access intercepta antes do worker e redireciona
    # para a página de login dele, num host *.cloudflareaccess.com.
    # Confere o host parseado, e não um trecho solto da URL, para um
    # destino parecido em outro domínio não passar por Access.
    destino = cabecalhos.get("location", "")
    if not destino:
        return False
    host = urllib.parse.urlparse(destino).hostname or ""
    return host == "cloudflareaccess.com" or host.endswith(
        ".cloudflareaccess.com")


def _pagina_login_access(corpo: bytes) -> bool:
    # A página de login do Access se anuncia no título e usa o
    # caminho próprio dele. O domínio em si só é conferido pelo host
    # parseado, em _host_access, e nunca por trecho solto de texto.
    texto = (corpo or b"").lower()
    return b"cloudflare access" in texto or b"/cdn-cgi/access/" in texto


def _redirecionamento_access(status: int, cabecalhos: dict) -> bool:
    return status in (301, 302, 303, 307, 308) and _host_access(cabecalhos)


def idade_coleta_horas(meta: dict, agora: datetime) -> float | None:
    carimbo = meta.get("conferido_em") or meta.get("gerado_em")
    if not carimbo:
        return None
    try:
        instante = datetime.fromisoformat(str(carimbo).replace("Z", "+00:00"))
    except ValueError:
        return None
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    return (agora - instante).total_seconds() / 3600


def verificar(agora: datetime | None = None, buscar_fn=buscar) -> list[str]:
    agora = agora or datetime.now(timezone.utc)
    problemas: list[str] = []

    # Resposta fora do esperado também pode ser soluço da borda: em
    # 17/12 e em 18/12 a API da admin respondeu 301 uma vez, em vez do
    # 401 de sempre, e voltou ao normal na chamada seguinte, e uma
    # leitura cortada do meta.json já derrubou o carimbo uma vez.
    # Cada checagem repete até 3 vezes e só vira problema se falhar
    # em todas, para o alerta de hora em hora não disparar à toa.
    def checar(avaliar) -> str | None:
        problema = avaliar()
        for _ in range(2):
            if problema is None:
                break
            time.sleep(1)
            problema = avaliar()
        return problema

    def site_principal() -> str | None:
        status, _, _cab = _desempacotar(buscar_fn(f"{SITE}/"))
        if status != 200:
            return f"site principal respondeu {status}, esperado 200"
        return None

    def meta() -> str | None:
        status, corpo, _cab = _desempacotar(buscar_fn(f"{SITE}/data/meta.json"))
        if status != 200:
            return f"meta.json respondeu {status}, esperado 200"
        try:
            idade = idade_coleta_horas(json.loads(corpo), agora)
        except (ValueError, TypeError):
            idade = None
        if idade is None:
            return "meta.json sem carimbo de conferência legível"
        if idade > LIMITE_COLETA_HORAS:
            return (
                f"coleta parada: última conferência há {idade:.1f} horas, "
                f"limite de {LIMITE_COLETA_HORAS} horas")
        return None

    def admin_raiz() -> str | None:
        status, corpo, cabecalhos = _desempacotar(buscar_fn(f"{ADMIN}/"))
        # Padrão atual: o worker redireciona quem não logou para o login.
        if status in (301, 302, 303, 307, 308):
            return None
        # Com o Cloudflare Access na frente, a interceptação pode
        # responder direto com a página de login do Access.
        if _pagina_login_access(corpo):
            return None
        return (
            f"admin deslogada respondeu {status}, "
            "esperado redirecionar para o login")

    def admin_api() -> str | None:
        status, corpo, cabecalhos = _desempacotar(
            buscar_fn(f"{ADMIN}/api/stats"))
        # Padrão atual: o worker recusa quem não logou com 401.
        if status == 401:
            return None
        # Com o Cloudflare Access na frente, a API é interceptada
        # antes do worker: redireciona para o login do Access ou
        # responde com a página de login dele.
        if _redirecionamento_access(status, cabecalhos):
            return None
        if _pagina_login_access(corpo):
            return None
        return (
            f"API da admin deslogada respondeu {status}, "
            "esperado 401 ou interceptação do Cloudflare Access")

    def reacoes() -> str | None:
        status, _, _cab = _desempacotar(buscar_fn(
            f"{REACOES}/?slug=rpm-dezembro-2026-ipca-acima-do-teto-em-2027",
            origem=SITE))
        if status != 200:
            return f"reações responderam {status}, esperado 200"
        return None

    # Com a busca padrão, o MCP é chamado pela variante de timeout
    # generoso (buscar_mcp). Quem injeta uma busca própria (os testes)
    # a usa para todos os endereços, MCP incluído.
    buscar_mcp_fn = buscar_mcp if buscar_fn is buscar else buscar_fn

    def servidor_mcp() -> str | None:
        status, _, _cab = _desempacotar(buscar_mcp_fn(f"{MCP}/health"))
        if status != 200:
            return f"servidor MCP respondeu {status}, esperado 200"
        return None

    for avaliar in (site_principal, meta, admin_raiz, admin_api, reacoes):
        problema = checar(avaliar)
        if problema is not None:
            problemas.append(problema)

    # O MCP fora do checar comum de propósito: ele já espera acordando
    # dentro de cada chamada (timeout generoso na busca), então basta
    # uma nova tentativa antes de declarar problema. Três rodadas como
    # as outras checagens multiplicariam a espera à toa.
    problema_mcp = servidor_mcp()
    if problema_mcp is not None:
        time.sleep(1)
        problema_mcp = servidor_mcp()
    if problema_mcp is not None:
        problemas.append(problema_mcp)

    return problemas


def main() -> int:
    problemas = verificar()
    if problemas:
        for problema in problemas:
            print(f"PROBLEMA: {problema}", file=sys.stderr)
        return 1
    print("Observatório saudável: site, coleta, admin fechada, reações e MCP respondendo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
