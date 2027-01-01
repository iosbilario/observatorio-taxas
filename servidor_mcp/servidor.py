"""
servidor.py — Servidor MCP remoto (Streamable HTTP) do Observatório de Taxas.

Uma implementação para ChatGPT e Claude: as duas plataformas conectam
servidores MCP remotos por HTTPS com o transporte Streamable HTTP.

    uvicorn servidor_mcp.servidor:app --host 0.0.0.0 --port 8000

Rotas:
  POST /mcp     endpoint MCP (JSON-RPC; respostas JSON, sem sessão)
  GET  /health  verificação de saúde (não consulta dados)
  GET  /.well-known/openai-apps-challenge  token de verificação de domínio da OpenAI

Variáveis de ambiente (todas opcionais):
  OBS_MCP_DADOS               URL base ou diretório dos JSON (padrão: site público)
  OBS_MCP_CACHE_SEG           cache dos JSON, em segundos (padrão 600)
  OBS_MCP_HOSTS               hosts aceitos, separados por vírgula (proteção DNS rebinding)
  OBS_MCP_LIMITE_POR_MINUTO   requisições por cliente por minuto (padrão 120)
  OBS_MCP_SALTOS_CONFIAVEIS   saltos de proxy confiáveis no fim do X-Forwarded-For,
                              só usados na falta do CF-Connecting-IP (padrão 1)
  OBS_MCP_LIBERAR_RESTRITAS   "1" expõe IBGE/FGV (só após confirmar os termos)
  OBS_MCP_OPENAI_CHALLENGE    token mostrado pela OpenAI na verificação de domínio
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from typing import Annotated, Any

from mcp.server.extension import Extension, MethodBinding, ResourceBinding
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.resources import TextResource
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.exceptions import MCPError
from mcp.types import RequestParams, ToolAnnotations
from pydantic import Field
from starlette.responses import JSONResponse, PlainTextResponse

from . import __version__
from . import ferramentas as f
from . import skill
from .dados import Dados

log = logging.getLogger("observatorio.mcp")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

MAX_RESPOSTA_BYTES = 256 * 1024
DADOS = Dados()

INSTRUCOES = (
    "Indicadores econômicos brasileiros publicados pelo Observatório de Taxas a partir do SGS do Banco Central, "
    "com cálculos de correção pelo produto das variações mensais. Cada resposta informa produtor, distribuidor, "
    "licença, unidade, data de referência e data da coleta. Os dados são conferidos em tentativas de hora em hora."
)

# ------------------------------------------------------- skill via MCP
# Extensão Skills (SEP-2640): declara io.modelcontextprotocol/skills na
# descoberta (revisão 2026-07-28) e serve a skill consultar-observatorio.
# O initialize das revisões antigas continua respondido pelo SDK, então
# clientes que não conhecem a extensão (o conector do ChatGPT, por exemplo)
# seguem usando as 4 ferramentas como antes. O SKILL.md também entra como
# resource, e é o resources/read do SDK que entrega os bytes dele.
class _SkillsListParams(RequestParams):
    cursor: str | None = None


class _SkillsGetParams(RequestParams):
    uri: str


async def _skills_list(_ctx, _params):
    return skill.resultado_lista()


async def _skills_get(_ctx, params):
    resultado = skill.resultado_get(params.uri)
    if resultado is None:
        raise MCPError(code=-32602, message=f"Unknown skill URI: {params.uri}")
    return resultado


class ExtensaoSkills(Extension):
    identifier = "io.modelcontextprotocol/skills"

    def resources(self):
        return [ResourceBinding(TextResource(
            uri=skill.URI, name=skill.NOME, title="Consultar o Observatório de Taxas",
            description=skill.DESCRICAO, mime_type="text/markdown", text=skill.TEXTO))]

    def methods(self):
        versoes = frozenset({"2026-07-28"})
        return [MethodBinding("skills/list", _SkillsListParams, _skills_list, protocol_versions=versoes),
                MethodBinding("skills/get", _SkillsGetParams, _skills_get, protocol_versions=versoes)]


mcp = MCPServer(name="observatorio-taxas", title="Observatório de Taxas", instructions=INSTRUCOES,
                website_url="https://observatoriodetaxas.tec.br/mcp/", version=__version__,
                extensions=[ExtensaoSkills()])

LEITURA = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

Indicador = Annotated[str, Field(min_length=1, max_length=40, description=(
    "Código SGS (ex.: 432) ou apelido: selic, selic-efetiva, selic-mensal, tr, tjlp, poupanca, poupanca-antiga, "
    "dolar, dolar-compra, euro, ibc-br, credito, juros-credito, inadimplencia, reservas, divida-liquida, pib. "
    "CDI, IPCA, IPCA-15, INPC, IGP-M, IGP-DI, desocupação e PIB podem estar suspensos por licenciamento."))]
Data = Annotated[str, Field(min_length=7, max_length=10, description="AAAA-MM-DD ou AAAA-MM")]


def _executar(nome: str, fn, *args) -> dict[str, Any]:
    t0 = time.monotonic()
    try:
        r = fn(DADOS, *args)
    except f.ErroConsulta as e:
        log.info("tool=%s erro=%s ms=%d", nome, e.dados["erro"], (time.monotonic() - t0) * 1000)
        raise ToolError(str(e)) from None
    tam = len(json.dumps(r, ensure_ascii=False).encode())
    if tam > MAX_RESPOSTA_BYTES:
        log.info("tool=%s erro=resposta_grande bytes=%d", nome, tam)
        raise ToolError(json.dumps({"erro": "resposta_grande", "mensagem": "Resposta acima do limite; reduza o período."},
                                   ensure_ascii=False))
    log.info("tool=%s ok bytes=%d ms=%d", nome, tam, (time.monotonic() - t0) * 1000)
    return r


@mcp.tool(name="get_latest_indicator", title="Último valor de um indicador", annotations=LEITURA)
def get_latest_indicator(indicador: Indicador) -> dict[str, Any]:
    """Retorna o valor mais recente publicado pelo Observatório para um indicador econômico brasileiro, com unidade,
    data de referência, data da coleta, produtor, código SGS, link da fonte e link da página no Observatório."""
    return _executar("get_latest_indicator", f.get_latest_indicator, indicador)


@mcp.tool(name="get_indicator_history", title="Série histórica de um indicador", annotations=LEITURA)
def get_indicator_history(indicador: Indicador, data_inicial: Data, data_final: Data) -> dict[str, Any]:
    """Retorna os pontos de um indicador entre duas datas (até 500 por chamada; se houver mais, informa
    paginacao.proxima_data_inicial), com unidade, fonte, intervalo disponível e versão dos dados."""
    return _executar("get_indicator_history", f.get_indicator_history, indicador, data_inicial, data_final)


@mcp.tool(name="calculate_adjustment", title="Calcular reajuste ou correção", annotations=LEITURA)
def calculate_adjustment(
    valor: Annotated[float, Field(gt=0, le=1e12, description="Valor original em reais")],
    indice: Indicador, data_inicial: Data, data_final: Data,
) -> dict[str, Any]:
    """Corrige um valor por um índice de variação mensal entre dois meses, com a mesma regra da calculadora de
    correção do Observatório: aplica as variações dos meses posteriores ao mês inicial até o mês final. Retorna
    taxa acumulada, fator, valor final, fórmula e memória de cálculo mês a mês."""
    return _executar("calculate_adjustment", f.calculate_adjustment, valor, indice, data_inicial, data_final)


@mcp.tool(name="compare_indicators", title="Comparar dois indicadores", annotations=LEITURA)
def compare_indicators(
    indicadores: Annotated[list[Indicador], Field(min_length=2, max_length=2, description="Dois indicadores")],
    data_inicial: Data, data_final: Data,
) -> dict[str, Any]:
    """Compara dois indicadores num período. Só alinha ponto a ponto séries de mesma natureza, unidade e
    periodicidade; caso contrário, resume cada uma separadamente e explica por que não são comparáveis."""
    return _executar("compare_indicators", f.compare_indicators, indicadores, data_inicial, data_final)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request):
    return JSONResponse({"status": "ok", "versao": __version__, "ferramentas": 4})


@mcp.custom_route("/.well-known/openai-apps-challenge", methods=["GET"])
async def desafio_openai(_request):
    """Verificação de domínio da submissão à OpenAI: devolve o token em texto puro."""
    token = os.environ.get("OBS_MCP_OPENAI_CHALLENGE", "").strip()
    if not token:
        return PlainTextResponse("not found", status_code=404)
    return PlainTextResponse(token)


@mcp.custom_route("/", methods=["GET"])
async def raiz(_request):
    return JSONResponse({"servico": "Observatório de Taxas — servidor MCP", "endpoint_mcp": "/mcp",
                         "documentacao": "https://observatoriodetaxas.tec.br/mcp/"})


# ------------------------------------------------------------------ limites
LIMITE_PADRAO_POR_MINUTO = 120


def _limite_da_env() -> int:
    """Limite por cliente vindo de OBS_MCP_LIMITE_POR_MINUTO; valor inválido cai no padrão."""
    bruto = os.environ.get("OBS_MCP_LIMITE_POR_MINUTO", "").strip()
    if not bruto:
        return LIMITE_PADRAO_POR_MINUTO
    try:
        valor = int(bruto)
    except ValueError:
        valor = 0
    if valor <= 0:
        log.warning("OBS_MCP_LIMITE_POR_MINUTO invalido (%r); usando o padrao %d", bruto, LIMITE_PADRAO_POR_MINUTO)
        return LIMITE_PADRAO_POR_MINUTO
    return valor


SALTOS_CONFIAVEIS_PADRAO = 1


def _saltos_da_env() -> int:
    """Saltos confiáveis no fim do X-Forwarded-For, de OBS_MCP_SALTOS_CONFIAVEIS; inválido cai no padrão."""
    bruto = os.environ.get("OBS_MCP_SALTOS_CONFIAVEIS", "").strip()
    if not bruto:
        return SALTOS_CONFIAVEIS_PADRAO
    try:
        valor = int(bruto)
    except ValueError:
        valor = -1
    if valor < 0:
        log.warning("OBS_MCP_SALTOS_CONFIAVEIS invalido (%r); usando o padrao %d", bruto, SALTOS_CONFIAVEIS_PADRAO)
        return SALTOS_CONFIAVEIS_PADRAO
    return valor


class LimiteDeTaxa:
    """Janela deslizante de 60 s por cliente (IP com hash, nunca guardado em claro) e um teto global."""

    def __init__(self, app, por_minuto: int | None = None, global_por_minuto: int = 1200,
                 saltos_confiaveis: int | None = None):
        self.app = app
        self.por_minuto = int(por_minuto) if por_minuto else _limite_da_env()
        self.global_por_minuto = global_por_minuto
        self.saltos_confiaveis = int(saltos_confiaveis) if saltos_confiaveis is not None else _saltos_da_env()
        self._janelas: dict[str, list[float]] = {}
        self._global: list[float] = []
        self._lock = threading.Lock()
        self._sal = os.urandom(16)

    def _cliente(self, scope) -> str:
        cab = dict(scope.get("headers") or [])
        # Fonte confiável: a borda do Render é a Cloudflare, que sobrescreve
        # o CF-Connecting-IP com o IP real de quem conectou nela (e rejeita
        # com 403/1000 um pedido que já traga esse cabeçalho forjado). O
        # True-Client-IP recebe o mesmo tratamento de sobrescrita e fica de
        # reserva. Nenhum dos dois é escrevível pelo cliente.
        for nome in (b"cf-connecting-ip", b"true-client-ip"):
            valor = cab.get(nome, b"").split(b",")[0].strip()
            if valor:
                return hashlib.sha256(self._sal + valor).hexdigest()[:16]
        # Sem o cabeçalho da borda (desenvolvimento local, outro provedor),
        # o X-Forwarded-For só vale contado PELA DIREITA: o Render anexa à
        # cadeia que o cliente escreveu, sem limpar nada, então tudo à
        # esquerda é forjável. Pulam-se os saltos finais, que são a
        # infraestrutura confiável do proxy (pela evidência recolhida, o
        # último salto é um proxy da cadeia e o IP real está à esquerda
        # dele), e vale o primeiro IP fora dessa zona confiável. O número
        # de saltos é configurável por OBS_MCP_SALTOS_CONFIAVEIS.
        cadeia = [p.strip() for p in cab.get(b"x-forwarded-for", b"").split(b",") if p.strip()]
        if len(cadeia) > self.saltos_confiaveis:
            ip = cadeia[-1 - self.saltos_confiaveis]
        else:
            # Cadeia curta demais: tudo nela é proxy confiável, então quem
            # define o cliente é o par direto da conexão.
            ip = (scope.get("client") or ("?",))[0].encode()
        return hashlib.sha256(self._sal + ip).hexdigest()[:16]

    def permitido(self, chave: str) -> tuple[bool, int]:
        agora = time.monotonic()
        with self._lock:
            self._global = [t for t in self._global if agora - t < 60]
            j = [t for t in self._janelas.get(chave, []) if agora - t < 60]
            if len(j) >= self.por_minuto or len(self._global) >= self.global_por_minuto:
                self._janelas[chave] = j
                espera = int(60 - (agora - (j[0] if j else self._global[0]))) + 1
                return False, espera
            j.append(agora)
            self._global.append(agora)
            self._janelas[chave] = j
            if len(self._janelas) > 50_000:
                self._janelas = {k: v for k, v in self._janelas.items() if v and agora - v[-1] < 60}
            return True, 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/health":
            return await self.app(scope, receive, send)
        ok, espera = self.permitido(self._cliente(scope))
        if not ok:
            log.info("limite_de_taxa path=%s", scope.get("path"))
            r = JSONResponse({"erro": "limite_de_taxa", "mensagem": "Muitas requisições. Tente de novo em instantes.",
                              "tentar_em_segundos": espera}, status_code=429, headers={"Retry-After": str(espera)})
            return await r(scope, receive, send)
        return await self.app(scope, receive, send)


def criar_app(por_minuto: int | None = None):
    hosts = [h.strip() for h in os.environ.get("OBS_MCP_HOSTS", "").split(",") if h.strip()]
    seguranca = TransportSecuritySettings(enable_dns_rebinding_protection=bool(hosts),
                                          allowed_hosts=hosts, allowed_origins=[])
    base = mcp.streamable_http_app(stateless_http=True, json_response=True, max_request_body_size=64 * 1024,
                                   transport_security=seguranca, host="0.0.0.0")
    return LimiteDeTaxa(base, por_minuto=por_minuto)


app = criar_app()
