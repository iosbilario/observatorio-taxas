"""
fetch.py — Coletor de séries do SGS/BACEN.

Lê `config.yml`, consulta a API pública do Banco Central (SGS) e mantém, para
cada série, a SÉRIE TEMPORAL acumulada em `data/<codigo>_history.json` —
lista de {data, valor} por data de referência do BACEN. O Git versiona esses
arquivos: cada commit é um ponto no tempo.

Arquivos gerados em data/ (e espelhados em docs/data/ para o GitHub Pages):
  - data/<codigo>_history.json  -> série temporal [{data, valor}, ...] ordenada.
  - data/<codigo>.json          -> último ponto bruto (+ codigo, nome).
  - data/series.json            -> manifesto (codigo, nome, valor_atual, ...).

Quando o valor de um ponto NOVO difere do anterior, uma linha é anexada ao
CHANGELOG.md e — se houver — uma frase-resumo em PT-BR (grátis, local).

A coleta busca os ÚLTIMOS N pontos (cobre execuções perdidas) e funde por data,
sem duplicar. A carga inicial de 2 anos é feita por scripts/backfill.py.

A API do SGS é pública (sem autenticação). Falha de uma série não derruba o job.

Se a interface principal (api.bcb.gov.br) falhar numa série, a coleta tenta
a interface OData da nova plataforma do SGS como reserva, só para aquela
chamada, e registra no log qual interface respondeu. A principal continua
sendo a fonte normal; o OData não é migração, é plano B para manhã de 503.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yml"
DATA_DIR = ROOT / "data"
DOCS_DATA_DIR = ROOT / "docs" / "data"  # espelho servido pelo GitHub Pages
CHANGELOG_PATH = ROOT / "CHANGELOG.md"

TIMEOUT = 30   # segundos por requisição
ULTIMOS = 8    # quantos últimos pontos buscar por execução (cobre dias perdidos)
# Séries que publicam datas futuras (a Meta Selic, 432, vem dia a dia até a
# próxima reunião do Copom): os ÚLTIMOS 8 pontos caem todos depois de hoje e
# são descartados, e a série para de receber os dias que já passaram. Para
# elas, a coleta pede também o intervalo dos últimos JANELA_FUTURA_DIAS dias
# até hoje. 180 dias cobrem o intervalo entre reuniões (~45 dias) com folga e
# preenchem, na primeira coleta, o buraco aberto em jul-nov/2026.
JANELA_FUTURA_DIAS = 180

# Brasil não adota horário de verão desde 2019 -> offset fixo, sem depender de tzdata.
BRT = timezone(timedelta(hours=-3))


# --------------------------------------------------------------------------- #
# Helpers reutilizados também por backfill.py
# --------------------------------------------------------------------------- #
def load_config() -> dict:
    with CONFIG_PATH.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def write_json(path: Path, payload) -> None:
    """Escreve JSON estável (UTF-8, indentado, newline final) p/ git diff limpo."""
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def read_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def _chave_data(s: str):
    """'dd/mm/aaaa' -> (aaaa, mm, dd) para ordenação cronológica."""
    try:
        d, m, a = str(s).split("/")
        return (int(a), int(m), int(d))
    except (ValueError, AttributeError):
        return (0, 0, 0)


def _fetch_pontos_principal(base_url: str, codigo, *, ultimos=None,
                            data_inicial=None, data_final=None) -> list[dict]:
    """Interface principal do SGS (api.bcb.gov.br), como sempre foi."""
    base = base_url.format(codigo=codigo)
    if ultimos:
        url = f"{base}/ultimos/{ultimos}?formato=json"
    else:
        url = f"{base}?formato=json&dataInicial={data_inicial}&dataFinal={data_final}"
    resp = requests.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    dados = resp.json()
    if not isinstance(dados, list):
        raise ValueError("resposta em formato inesperado")
    pontos = [{"data": p["data"], "valor": p["valor"]}
              for p in dados if "data" in p and "valor" in p]
    if not pontos:
        raise ValueError("resposta vazia")
    return pontos


# Interface OData da nova plataforma do SGS (lançada em 15/12/2026), usada
# só como reserva quando a principal falha. Defeitos medidos no lançamento:
# teto rígido de 500 itens por página mesmo pedindo mais, @odata.nextLink
# apontando para host interno do BC (paginação é manual, com $skip) e
# código inválido ou período vazio devolvendo HTTP 200 com lista vazia,
# que aqui é falha, nunca série vazia válida. E espaço na query precisa
# ir como %20: com o + que o requests usa por padrão, a plataforma
# responde 400, por isso a query é montada à mão com quote.
ODATA_URL = "https://www3.bcb.gov.br/sgspub/rest/odata/Valores"
ODATA_PAGINA = 500        # teto da plataforma por requisição
ODATA_MAX_PAGINAS = 100   # trava contra paginação infinita (50 mil pontos)


def _fetch_pontos_odata(codigo, *, ultimos=None,
                        data_inicial=None, data_final=None) -> list[dict]:
    """Reserva OData: mesmos pontos, convertidos para {data, valor} com
    data em dd/mm/aaaa e valor como texto, igual à interface principal.
    O parse_float=str preserva a formatação do número como veio (1621.00,
    5.10), para a reserva não gerar diff de formatação no histórico."""
    filtro = f"CodigoSerie eq {int(codigo)}"
    if ultimos:
        ordem, limite = "Data desc", int(ultimos)
    else:
        ini = datetime.strptime(data_inicial, "%d/%m/%Y").date().isoformat()
        fim = datetime.strptime(data_final, "%d/%m/%Y").date().isoformat()
        filtro += f" and Data ge {ini} and Data le {fim}"
        ordem, limite = "Data asc", None

    pontos: list[dict] = []
    for pagina in range(ODATA_MAX_PAGINAS):
        top = ODATA_PAGINA if limite is None else min(ODATA_PAGINA, limite - len(pontos))
        if top <= 0:
            break
        query = urlencode({"$filter": filtro, "$orderby": ordem,
                           "$format": "json", "$top": top,
                           "$skip": pagina * ODATA_PAGINA}, quote_via=quote)
        resp = requests.get(f"{ODATA_URL}?{query}", timeout=TIMEOUT)
        resp.raise_for_status()
        dados = resp.json(parse_float=str, parse_int=str)
        valores = dados.get("value") if isinstance(dados, dict) else None
        if not isinstance(valores, list):
            raise ValueError("resposta OData em formato inesperado")
        if not valores and not pontos:
            raise ValueError("resposta OData vazia")
        for v in valores:
            if "Data" in v and "Valor" in v:
                iso = str(v["Data"])[:10]
                pontos.append({"data": f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}",
                               "valor": str(v["Valor"])})
        if len(valores) < top:
            break
    else:
        raise ValueError("paginação OData não terminou")
    if not pontos:
        raise ValueError("resposta OData vazia")
    return sorted(pontos, key=lambda p: _chave_data(p["data"]))


def fetch_pontos(base_url: str, codigo, *, ultimos=None,
                 data_inicial=None, data_final=None) -> list[dict]:
    """
    Busca pontos da API do SGS e devolve [{data, valor}, ...].
    - ultimos=N         -> /dados/ultimos/N
    - data_inicial/final -> /dados?dataInicial=&dataFinal=  (intervalo histórico)

    Se a interface principal falhar, tenta a reserva OData da mesma série
    e registra no log. Principal saudável, OData nem é chamado. Se as
    duas falharem, o erro traz as duas causas.
    """
    try:
        return _fetch_pontos_principal(base_url, codigo, ultimos=ultimos,
                                       data_inicial=data_inicial,
                                       data_final=data_final)
    except Exception as exc_principal:
        try:
            pontos = _fetch_pontos_odata(codigo, ultimos=ultimos,
                                         data_inicial=data_inicial,
                                         data_final=data_final)
        except Exception as exc_odata:
            raise RuntimeError(
                f"interface principal: {exc_principal}; reserva OData: {exc_odata}"
            ) from exc_odata
        print(f"[reserva] série {codigo}: interface principal falhou "
              f"({exc_principal}); OData respondeu com {len(pontos)} ponto(s).",
              file=sys.stderr)
        return pontos


def completa_janela(base_url: str, codigo, novos: list[dict], hoje) -> list[dict]:
    """Se a série devolveu datas futuras, junta o intervalo dos últimos
    JANELA_FUTURA_DIAS dias até hoje (ver JANELA_FUTURA_DIAS). Sem data
    futura, devolve `novos` como veio. Uma data aparece uma vez só."""
    corte = (hoje.year, hoje.month, hoje.day)
    if not any(_chave_data(p["data"]) > corte for p in novos):
        return novos
    ini = (hoje - timedelta(days=JANELA_FUTURA_DIAS)).strftime("%d/%m/%Y")
    intervalo = fetch_pontos(base_url, codigo, data_inicial=ini, data_final=hoje.strftime("%d/%m/%Y"))
    por_data = {p["data"]: p for p in intervalo}
    por_data.update({p["data"]: p for p in novos})
    return sorted(por_data.values(), key=lambda p: _chave_data(p["data"]))


def mesmo_valor(a, b) -> bool:
    """Igualdade de valor da série como número, não como texto: o SGS pode
    devolver o mesmo número com outra formatação (1621 e 1621.00) e isso
    não é revisão. Sem número dos dois lados, compara o texto."""
    try:
        return float(str(a).replace(",", ".")) == float(str(b).replace(",", "."))
    except ValueError:
        return str(a) == str(b)


def merge_history(existing: list[dict], novos: list[dict]) -> list[dict]:
    """Funde por data (novos sobrescrevem revisões), remove duplicatas, ordena."""
    por_data = {p["data"]: {"data": p["data"], "valor": p["valor"]} for p in existing}
    for p in novos:
        por_data[p["data"]] = {"data": p["data"], "valor": p["valor"]}
    return sorted(por_data.values(), key=lambda p: _chave_data(p["data"]))


def data_ultima_mudanca(history: list[dict]):
    """Data de referência do ponto mais recente cujo valor diferiu do anterior."""
    ultima = history[0]["data"] if history else None
    for i in range(1, len(history)):
        if not mesmo_valor(history[i]["valor"], history[i - 1]["valor"]):
            ultima = history[i]["data"]
    return ultima


def identidade_ultima_mudanca(history: list[dict]):
    """(data, valor) do ponto mais recente cujo valor diferiu do anterior.

    É a identidade da mudança que a página da série exibe: se ela muda
    entre o histórico anterior e o fundido, foi esta coleta que observou
    a mudança."""
    data = data_ultima_mudanca(history)
    if data is None:
        return None
    valor = next(p["valor"] for p in reversed(history) if p["data"] == data)
    return (data, valor)


def _mesma_mudanca(a, b) -> bool:
    """Compara identidades com o valor como número: '5.6797' e '5.67970'
    são a mesma mudança, embora o texto difira."""
    if a is None or b is None:
        return a is b
    return a[0] == b[0] and mesmo_valor(a[1], b[1])


def carimbo_ultima_mudanca(anterior: dict | None, existing: list[dict],
                           merged: list[dict], agora: datetime) -> str | None:
    """Instante (ISO, horário de Brasília) em que a coleta observou a
    última mudança da série, para o campo ultima_mudanca_em do manifesto.

    Carimbo novo quando a identidade da mudança difere da que o histórico
    anterior produzia; preserva o carimbo guardado quando a mudança é a
    mesma. Sem retroativo: mudança que o histórico já trazia antes deste
    registro existir fica sem carimbo (None), e a página segue mostrando
    só a data até a próxima mudança observada."""
    identidade = identidade_ultima_mudanca(merged)
    if identidade is None:
        return None
    if _mesma_mudanca(identidade_ultima_mudanca(existing), identidade):
        return (anterior or {}).get("ultima_mudanca_em")
    return agora.isoformat(timespec="seconds")


def manifest_entry(codigo, nome: str, history: list[dict], grupo: str = None,
                   ultima_mudanca_em: str | None = None) -> dict:
    ultimo = history[-1] if history else {}
    return {
        "codigo": codigo,
        "nome": nome,
        "grupo": grupo or "Outros",
        "valor_atual": ultimo.get("valor"),
        "data_referencia": ultimo.get("data"),
        "ultima_mudanca": data_ultima_mudanca(history),
        "ultima_mudanca_em": ultima_mudanca_em,
        "pontos": len(history),
    }


def write_series_files(codigo, nome: str, history: list[dict]) -> None:
    """Persiste o histórico (data/ + espelho docs/data/) e o último ponto bruto."""
    DATA_DIR.mkdir(exist_ok=True)
    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    write_json(DATA_DIR / f"{codigo}_history.json", history)
    write_json(DOCS_DATA_DIR / f"{codigo}_history.json", history)
    ultimo = history[-1] if history else {}
    write_json(DATA_DIR / f"{codigo}.json",
               {**ultimo, "codigo": codigo, "nome": nome})


def write_manifest(manifesto: list[dict]) -> None:
    write_json(DATA_DIR / "series.json", manifesto)
    write_json(DOCS_DATA_DIR / "series.json", manifesto)


CONFERENCIA_MIN_HORAS = 6  # registro de conferência no meta.json, no máximo a cada 6 h


def _instante(valor) -> datetime | None:
    try:
        return datetime.fromisoformat(str(valor))
    except ValueError:
        return None


def meta_atualizado(anterior: dict, agora: datetime, houve_mudanca: bool) -> dict | None:
    """Meta novo, ou None quando nada precisa ser gravado.

    ``gerado_em`` continua sendo a última publicação de dados novos e só
    anda quando uma série muda. ``conferido_em`` é o sinal de vida da
    coleta: anda na mudança e, sem mudança, no máximo a cada
    CONFERENCIA_MIN_HORAS. É ele que o aviso de coleta velha lê, para um
    fim de semana quieto não parecer coleta parada, e para uma coleta que
    parou de verdade continuar aparecendo. O monitor tenta rodar de hora
    em hora porque o agendamento do GitHub atrasa e pula execuções; o
    limite de 6 horas aqui evita um commit de sinal de vida por tentativa.
    """
    conferido = _instante(anterior.get("conferido_em")) or _instante(anterior.get("gerado_em"))
    if not houve_mudanca and conferido and agora - conferido < timedelta(hours=CONFERENCIA_MIN_HORAS):
        return None
    meta = dict(anterior)
    if houve_mudanca or not anterior.get("gerado_em"):
        meta["gerado_em"] = agora.isoformat(timespec="seconds")
        meta["gerado_em_fmt"] = agora.strftime("%d/%m/%Y às %H:%M")
    meta["conferido_em"] = agora.isoformat(timespec="seconds")
    meta["conferido_em_fmt"] = agora.strftime("%d/%m/%Y às %H:%M")
    meta["timezone"] = "America/Sao_Paulo (UTC-3)"
    return meta


def write_meta(agora: datetime | None = None, houve_mudanca: bool = True) -> None:
    """Registra publicação e conferência da coleta no meta.json.

    Sem mudança de série e com conferência recente registrada, não grava
    nada: a tentativa horária do monitor segue idempotente e sem commit.
    """
    agora = agora or datetime.now(timezone.utc).astimezone(BRT)
    meta = meta_atualizado(read_json(DATA_DIR / "meta.json", {}), agora, houve_mudanca)
    if meta is None:
        return
    write_json(DATA_DIR / "meta.json", meta)
    write_json(DOCS_DATA_DIR / "meta.json", meta)


# --------------------------------------------------------------------------- #
# O que mudou em cada coleta (página /mudancas/, scripts/build_mudancas.py)
# --------------------------------------------------------------------------- #
MUDANCAS_MAX = 30   # coletas guardadas; a página nunca lê o histórico do Git


def versao_anterior() -> str | None:
    """Commit dos dados publicados ANTES desta coleta (docs/data/versao.json)."""
    sha = str(read_json(DOCS_DATA_DIR / "versao.json", {}).get("sha", ""))
    return sha if len(sha) == 40 and all(c in "0123456789abcdef" for c in sha) else None


def compara(codigo, nome: str, existing: list[dict], novos: list[dict]) -> tuple[list, list]:
    """(observações novas, revisões) de uma série nesta coleta.

    Nova = data que não existia. Revisão = data que já existia com outro valor
    (o SGS reescreve o ponto e merge_history fica com o novo).

    A observação nova guarda a comparação com a referência imediatamente
    anterior da mesma série ("antes" e "antes_data"): a última data antes
    dela no histórico fundido, já com os valores desta coleta, de modo que
    duas novas seguidas se encadeiam. É a mesma noção de anterior que a
    página da série usa para a última mudança (data_ultima_mudanca): a
    virada do dia ou do mês com valor diferente é mudança nos dois lugares.
    Sem referência anterior (a nova é a primeira da história), a entrada
    fica sem "antes" e a página mostra "—"."""
    antigos = {p["data"]: str(p["valor"]) for p in existing}
    conhecidos = dict(antigos)
    for p in novos:
        conhecidos[p["data"]] = str(p["valor"])
    ordenadas = sorted(conhecidos, key=_chave_data)
    anterior_de = {d: (ordenadas[i - 1] if i else None) for i, d in enumerate(ordenadas)}
    obs, rev = [], []
    for p in sorted(novos, key=lambda p: _chave_data(p["data"])):
        if p["data"] not in antigos:
            entrada = {"codigo": codigo, "nome": nome, "data": p["data"], "valor": str(p["valor"])}
            anterior = anterior_de[p["data"]]
            if anterior is not None:
                entrada["antes_data"] = anterior
                entrada["antes"] = conhecidos[anterior]
            obs.append(entrada)
        elif not mesmo_valor(antigos[p["data"]], p["valor"]):
            rev.append({"codigo": codigo, "nome": nome, "data": p["data"],
                        "antes": antigos[p["data"]], "depois": str(p["valor"])})
    return obs, rev


def registra_mudancas(coleta: dict) -> None:
    """Põe a coleta no topo de data/mudancas.json (espelho em docs/data/).

    "commit" fica nulo aqui: o commit da coleta ainda não existe. O
    versao_dados.py preenche depois do commit, no mesmo job."""
    atual = read_json(DATA_DIR / "mudancas.json", {})
    payload = {"coletas": ([coleta] + list(atual.get("coletas", [])))[:MUDANCAS_MAX]}
    write_json(DATA_DIR / "mudancas.json", payload)
    write_json(DOCS_DATA_DIR / "mudancas.json", payload)


# --------------------------------------------------------------------------- #
# Resumo em PT-BR: grátis (local) por padrão; IA (paga) só se ANTHROPIC_API_KEY.
# --------------------------------------------------------------------------- #
def _fmt_num(valor) -> str:
    try:
        x = float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return str(valor)
    return f"{x:.4f}".rstrip("0").rstrip(".").replace(".", ",")


def frase_mudanca(nome: str, valor_antigo, valor_novo) -> str:
    """Resumo PT-BR 100% grátis e local (sem API/chave/custo)."""
    try:
        a = float(str(valor_antigo).replace(",", "."))
        b = float(str(valor_novo).replace(",", "."))
    except (TypeError, ValueError):
        return f"{nome}: {valor_antigo} -> {valor_novo}"
    if b > a:
        return f"{nome}: subiu de {_fmt_num(a)} para {_fmt_num(b)}."
    if b < a:
        return f"{nome}: caiu de {_fmt_num(a)} para {_fmt_num(b)}."
    return f"{nome}: manteve-se em {_fmt_num(b)}."


_summary_enabled = None  # None=não testado | True=ativa | False=desligada


def try_summary(diff_text: str):
    """Upgrade OPCIONAL via API da Anthropic (paga). Só tenta se houver chave."""
    global _summary_enabled
    if _summary_enabled is False:
        return None
    if not os.environ.get("ANTHROPIC_API_KEY"):
        _summary_enabled = False
        return None
    try:
        from diff_summary import summarize_change
        frase = summarize_change(diff_text)
        _summary_enabled = True
        return frase
    except Exception as exc:
        if _summary_enabled is None:
            print(f"[info] resumo via IA indisponível ({exc}); usando resumo grátis.",
                  file=sys.stderr)
        _summary_enabled = False
        return None


def append_changelog(linhas: list[str]) -> None:
    if not linhas:
        return
    cabecalho = "" if CHANGELOG_PATH.exists() else "# CHANGELOG — Observatório de Taxas\n\n"
    with CHANGELOG_PATH.open("a", encoding="utf-8") as fh:
        if cabecalho:
            fh.write(cabecalho)
        for linha in linhas:
            fh.write(linha + "\n")


# --------------------------------------------------------------------------- #
# Coleta periódica
# --------------------------------------------------------------------------- #
def main() -> None:
    config = load_config()
    base_url = config["base_url"]
    series = config.get("series", [])

    timestamp = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    # Descarta pontos com data de referência futura (ex.: Meta Selic vem com a
    # vigência até o próximo COPOM). O corte é "hoje" no fuso de Brasília.
    agora_coleta = datetime.now(timezone.utc).astimezone(BRT)
    hoje = agora_coleta.date()
    corte_hoje = (hoje.year, hoje.month, hoje.day)

    eventos: list[str] = []
    manifesto: list[dict] = []
    ok = falhas = 0
    houve_mudanca = False   # algum arquivo de série mudou? (controla o meta.json)
    observacoes: list[dict] = []
    revisoes: list[dict] = []
    series_novas: list[dict] = []
    base = versao_anterior()

    # Manifesto anterior — preserva entrada em caso de falha transitória da série.
    prev_manifesto = {s["codigo"]: s for s in read_json(DATA_DIR / "series.json", [])}

    for item in series:
        codigo = item["codigo"]
        nome = item.get("nome", str(codigo))
        try:
            novos = fetch_pontos(base_url, codigo, ultimos=ULTIMOS)
            novos = completa_janela(base_url, codigo, novos, hoje)
        except Exception as exc:
            falhas += 1
            print(f"[ERRO] série {codigo} ({nome}): {exc}", file=sys.stderr)
            if codigo in prev_manifesto:
                preservada = dict(prev_manifesto[codigo])
                preservada.setdefault("ultima_mudanca_em", None)
                manifesto.append(preservada)
            continue

        novos = [p for p in novos if _chave_data(p["data"]) <= corte_hoje]

        history_path = DATA_DIR / f"{codigo}_history.json"
        existing = read_json(history_path, [])
        datas_antigas = {p["data"] for p in existing}
        merged = [p for p in merge_history(existing, novos)
                  if _chave_data(p["data"]) <= corte_hoje]
        if merged != existing:          # ponto novo ou revisão -> haverá commit
            houve_mudanca = True
        if not existing:
            series_novas.append({"codigo": codigo, "nome": nome, "pontos": len(merged)})
        else:
            obs, rev = compara(codigo, nome, existing,
                               [p for p in novos if p["data"] in {m["data"] for m in merged}])
            observacoes += obs
            revisoes += rev
        pos = {p["data"]: i for i, p in enumerate(merged)}

        # Eventos: pontos novos cujo valor difere do ponto anterior na série.
        novas_datas = sorted((p["data"] for p in novos if p["data"] not in datas_antigas),
                             key=_chave_data)
        for nd in novas_datas:
            i = pos[nd]
            antigo = merged[i - 1]["valor"] if i > 0 else None
            novo = merged[i]["valor"]
            if antigo is not None and str(antigo) != str(novo):
                eventos.append(f"[{timestamp}] {nome}: {antigo} -> {novo}")
                frase = (try_summary(f"{nome}: {antigo} -> {novo}")
                         or frase_mudanca(nome, antigo, novo))
                eventos.append(f"    ↳ {frase}")
                print(f"[MUDOU] {nome}: {antigo} -> {novo} (ref. {nd})")

        write_series_files(codigo, nome, merged)
        carimbo = carimbo_ultima_mudanca(prev_manifesto.get(codigo), existing,
                                         merged, agora_coleta)
        manifesto.append(manifest_entry(codigo, nome, merged, item.get("grupo"),
                                        ultima_mudanca_em=carimbo))
        ok += 1
        if not novas_datas:
            print(f"[OK] {nome}: {merged[-1]['valor']} (sem ponto novo)")
        elif not any(e.startswith(f"[{timestamp}] {nome}:") for e in eventos):
            print(f"[OK] {nome}: {len(novas_datas)} ponto(s) novo(s), sem mudança de valor")

    write_manifest(manifesto)
    agora = datetime.now(timezone.utc).astimezone(BRT)
    if ok:
        # Sinal de vida mesmo sem mudança de série, com o limite de 6 horas
        # dentro de write_meta. Se nenhuma série respondeu, não registra:
        # conferência que falhou inteira não pode esconder a parada.
        write_meta(agora, houve_mudanca)
    if houve_mudanca:
        if observacoes or revisoes or series_novas:
            registra_mudancas({"gerado_em": agora.isoformat(timespec="seconds"), "base": base,
                               "commit": None, "novas": observacoes, "revisoes": revisoes,
                               "series_novas": series_novas})
    append_changelog(eventos)
    # IPCA por região e por grupo (IBGE SIDRA tabela 7060): retrato próprio em
    # data/ipca_regiao_grupo.json, coletado aqui para andar junto com a coleta
    # de hora em hora do monitor.yml. Em falha, o coletor mantém o retrato
    # guardado. As páginas são geradas depois, do retrato, sem rede
    # (build_indicadores.py), então o CI de PR não depende da API do IBGE.
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_ipca_regiao_grupo
        build_ipca_regiao_grupo.coletar()
    except Exception as exc:
        print(f"[aviso] IPCA por região e grupo: {exc}", file=sys.stderr)
    print(f"\nResumo: {ok} série(s) OK, {falhas} falha(s), "
          f"{len([e for e in eventos if not e.startswith('    ')])} mudança(s).")


if __name__ == "__main__":
    main()
