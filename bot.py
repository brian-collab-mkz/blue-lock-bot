"""Blue Lock Bot — carreira solo: treino, evolução, arma própria, Flow,
habilidades escondidas e partida 11x11 ao vivo.

Inspirado em Blue Lock. Sem cartas: o jogador é um atacante só.

- Estilo: tipo de jogo/finalizacao com bonus em % (ex: de primeira = +15% chute,
  +10% precisao; driblador +30% drible; defensivo reduz gol adversario).
  SO o estilo tem %. A arma e so nome/recebe/bate pra narracao — sem % nenhum.
- Evolucao: 20 niveis. Cada treino/partida sobe XP; nivel sobe atributos.
- Flow: estado de fluidez que aparece quando voce encadeia boas acoes
  (gols/dribles seguidos) — bonus temporario em partida.
- Habilidades ESCONDIDAS (Metavision, Olho de Predador, etc): NAO aparecem
  no /perfil nem em menu. O bot observa o que o jogador FAZ em campo
  (chutes certos, passes, dribles, leitura) e libera sozinho na evolucao.
  Quem joga nao sabe quais sao — so descobre quando desperta.

Comandos:
  /comecar        cria seu jogador (uma vez)
  /tutorial       passo a passo de como jogar (sem entregar habilidades escondidas)
  /perfil         ve nome, nivel, atributos, arma, Flow e gols (SEM habilidades escondidas)
  /treinar        treina 1 atributo (escolha no menu)
  /arma           escolhe seu estilo (% de jogo) OU sua arma (nome p/ narracao)
  /ego            libera/usa o modo EGO nos niveis altos
  /jogar          joga uma partida 11x11 ao vivo (voce e o atacante nº9)
  /carreira       ve a fase atual (Primeira Selecao, Pique-Pega, 100 gols, Time de 3, Selecao Final)
  /carreira       fase atual (Pique-Pega, 1a/2a Selecao, Selecao Final, Liga Neo Egoista, Copa do Mundo)
  /piquepega      fuja do pegador com a bola (Oni Pretend, velocidade/drible)
  /time3          escolhe 2 parceiros pro torneio 3x3
  /clube          escolhe seu clube europeu U-20 na Liga Neo Egoista
  /wildcard       segunda chance secreta de quem foi eliminado (so 1 sobrevive)
  /sideb          proposta do Buratsuta: aceito/recuso/voltar (Side-B)
  /ranking        ranking de gols entre jogadores conhecidos
  /reset          apaga seu jogador (recomeça do zero)

Save: por enquanto em memória (vale enquanto o processo está no ar).
O painel HTTP mostra o estado, igual ao bot do Tokyo Ghoul.
"""
import os
import random
import asyncio
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import discord
from discord.ext import commands
from discord.ui import Button, Select, View

VERSAO_BOT = "blue-lock-carreira-26"
TOKEN = os.getenv("DISCORD_TOKEN", "")
BASE = Path(__file__).parent

# ---------------- estado em memória (sem save por enquanto) ----------------
# uid -> dict do jogador. Morre ao reiniciar de propósito (save é próximo passo).
JOGADORES: dict[str, dict] = {}
_LOCK = threading.Lock()

ATRIBUTOS = ["Chute", "Velocidade", "Drible", "Passe", "Finalizacao", "Instinto"]
NOME_ATTR = {
    "Chute": "Chute", "Velocidade": "Velocidade", "Drible": "Drible",
    "Passe": "Passe", "Finalizacao": "Finalização", "Instinto": "Instinto",
}
# Estilos = tipos de finalizacao. Cada um da bonus em % nos atributos
# (aplicado na hora do chute: atributo efetivo = base * (1 + %/100)).
# "Precisao" aqui e o atributo Finalizacao.
ESTILOS = {
    "de_primeira": {
        "nome": "De primeira",
        "recebe": "a bola vem qualquer",
        "bate": "de primeira, sem dominar",
        "bonus": {"Chute": 15, "Finalizacao": 10, "Instinto": 5},
        "desc": "Nao domina, nao pensa: a bola chegou, bateu. Chute forte e rapido.",
    },
    "colocado": {
        "nome": "Colocada no canto",
        "recebe": "dominando no peito",
        "bate": "colocado, no canto oposto",
        "bonus": {"Chute": 5, "Finalizacao": 25, "Instinto": 10},
        "desc": "Pouca forca, muita precisao: no angulo onde o goleiro nao chega.",
    },
    "potencia": {
        "nome": "De potencia",
        "recebe": "na entrada da area",
        "bate": "com o corpo todo, explodindo a rede",
        "bonus": {"Chute": 30, "Finalizacao": -5},
        "desc": "Chute absurdo de forte (+30%), mas perde um pouco de precisao (-5%).",
    },
    "voleio": {
        "nome": "De voleio",
        "recebe": "de voleio, no peito",
        "bate": "de voleio, num pe so",
        "bonus": {"Chute": 10, "Finalizacao": 5, "Instinto": 20},
        "desc": "Recebe no ar e bate de primeira no voleio (estilo Two Gun). Instinto la em cima.",
    },
    "cabeca": {
        "nome": "De cabeca",
        "recebe": "no cruzamento",
        "bate": "de cabeca, firme no canto",
        "bonus": {"Chute": 5, "Finalizacao": 20, "Instinto": 15},
        "desc": "Cruzou, ele subiu: precisao e leitura de cabeca.",
    },
    "equilibrada": {
        "nome": "Equilibrada (peito do pe)",
        "recebe": "dominando no peito",
        "bate": "de peito do pe, colocado",
        "bonus": {"Chute": 10, "Finalizacao": 10, "Instinto": 10},
        "desc": "O basico bem feito: +10% em chute, precisao e instinto.",
    },
    "driblador": {
        "nome": "Driblador",
        "recebe": "no meio da defesa, de frente pro marcador",
        "bate": "depois de deixar o zagueiro no chao",
        "bonus": {"Drible": 30, "Velocidade": 10, "Chute": 5},
        "desc": "Danca com a bola (+30% drible) e finaliza sozinho na cara do gol. Chute normal.",
    },
    "velocista": {
        "nome": "Velocista",
        "recebe": "em velocidade, no contra-ataque",
        "bate": "correndo, sem frear",
        "bonus": {"Velocidade": 30, "Chute": 10, "Instinto": 10},
        "desc": "Ninguem pega (+30% velocidade). Chega antes na bola e bate correndo.",
    },
    "passador": {
        "nome": "Passador (olho do jogo)",
        "recebe": "virando o jogo",
        "bate": "de primeira, quando o lance pede",
        "bonus": {"Passe": 30, "Instinto": 15, "Finalizacao": 5},
        "desc": "Ve o jogo todo (+30% passe): cria gols pro time e decide com o passe certo.",
    },
    "defensivo": {
        "nome": "Defensivo (volante)",
        "recebe": "recuperando a bola",
        "bate": "de raras, mas com potencia",
        "bonus": {"Chute": 10, "Instinto": 20, "Velocidade": 5, "Passe": 10},
        "desc": "Rouba, cobre e sai jogando. Adversario marca menos contra voce; quando chuta, e com perigo.",
    },
    "completo": {
        "nome": "Completo (indo e voltando)",
        "recebe": "de todo jeito",
        "bate": "do jeito que o lance pedir",
        "bonus": {"Chute": 10, "Finalizacao": 10, "Drible": 10, "Passe": 10, "Instinto": 10, "Velocidade": 10},
        "desc": "Um pouco de tudo: +10% em todos os atributos, em qualquer lance.",
    },
}
# compat: codigo antigo falava ARMAS
ARMAS = ESTILOS

def _bonus_texto(bonus: dict) -> str:
    """'Chute +15% • Precisão +10% • Instinto +5%' (ignora zeros)."""
    nomes = {"Chute": "Chute", "Finalizacao": "Precisão", "Instinto": "Instinto",
             "Velocidade": "Velocidade", "Drible": "Drible", "Passe": "Passe",
             "Defesa": "Defesa"}
    partes = []
    for k, v in (bonus or {}).items():
        if v:
            partes.append(f"{nomes.get(k, k)} {v:+d}%")
    return " • ".join(partes) if partes else "sem bonus"

POSICOES = ["Atacante", "Segundo atacante", "Meia-atacante", "Ponta"]

# Habilidades ESCONDIDAS: nunca aparecem em menu/perfil. O bot observa acoes
# em campo (estatisticas "feitos") e libera na evolucao quando o jogador
# alcanca o padrao. Cada uma tem: condicao (funcao dos feitos) e efeito.
# feitos = dict de contadores que o bot acumula sozinho em treino/partida.
def _hab_metavision(f):  # leu o jogo: muitos passes certos + instinto alto
    return f.get("passes_certos", 0) >= 12 and f.get("treinos_instinto", 0) >= 4
def _hab_predador(f):    # olho do predador: gols de rebote/segunda bola
    return f.get("gols_rebote", 0) >= 3
def _hab_flowmaster(f):  # entrou em Flow varias vezes
    return f.get("flows", 0) >= 4
def _hab_instinto_matador(f):  # gols seguidos em partidas diferentes
    return f.get("partidas_gol", 0) >= 5 and f.get("gols", 0) >= 12
def _hab_coracao_ego(f):  # venceu partidas como protagonista
    return f.get("vitorias_protagonista", 0) >= 6

HABILIDADES_ESCODIDAS = [
    {"id": "metavision", "nome": "Metavision", "cond": _hab_metavision,
     "efeito": "Ve o campo todo antes da bola chegar: +8% de chance de gol, +Passe util.",
     "bonus": {"gol_pct": 8}},
    {"id": "predador", "nome": "Olho de Predador", "cond": _hab_predador,
     "efeito": "Fareja rebote e segunda bola: gols de rebote ficam mais faceis.",
     "bonus": {"gol_pct": 6}},
    {"id": "flowmaster", "nome": "Mestre do Flow", "cond": _hab_flowmaster,
     "efeito": "Flow dura mais e carrega mais rapido.",
     "bonus": {"flow_pct": 25}},
    {"id": "matador", "nome": "Instinto Matador", "cond": _hab_instinto_matador,
     "efeito": "Quando decide, decide. +Gol em momentos decisivos.",
     "bonus": {"gol_pct": 5}},
    {"id": "coracao_ego", "nome": "Coracao Egoista", "cond": _hab_coracao_ego,
     "efeito": "Em partida empatada/decisiva, sua chance sobe muito.",
     "bonus": {"gol_pct": 6}},
]

def _bonus_habilidades(p: dict) -> dict:
    """Soma os bonus das habilidades escondidas ja despertadas."""
    total = {"gol_pct": 0, "flow_pct": 0}
    for h in HABILIDADES_ESCODIDAS:
        if h["id"] in p.get("habilidades", []):
            for k, v in h["bonus"].items():
                total[k] = total.get(k, 0) + v
    return total

def _checar_habilidades(p: dict):
    """Compara feitos x condicoes; desperta as novas. Retorna textos de revelacao."""
    feitos = p.setdefault("feitos", {})
    ja = set(p.get("habilidades", []))
    novas = []
    for h in HABILIDADES_ESCODIDAS:
        if h["id"] not in ja and h["cond"](feitos):
            p["habilidades"] = list(ja) + [h["id"]]
            ja.add(h["id"])
            novas.append(h)
    return novas


# ---------------- carreira Blue Lock (fases do anime) ----------------
# Sequencia de fases que o jogador atravessa treinando/jogando:
#  1 Primeira Selecao (times V/W/X/Y/Z) -> 2 Pique-Pega (rouba a bola do fugitivo)
#  3 Desafio dos 100 gols -> 4 Time de 3 (escolhe 2 parceiros) -> 5 Selecao Final
FASES_CARREIRA = [
    {"id": "piquepega", "nome": "Pique-Pega (Oni Pretend)", "desc": "Teste de entrada: não termine como o pegador. Fuja 3x com a bola em `/piquepega`."},
    {"id": "primeira", "nome": "Primeira Seleção", "desc": "Times V, W, X, Y e Z. Vença 3 partidas pra subir no seu time."},
    {"id": "cem_gols", "nome": "Segunda Seleção — 100 Gols", "desc": "Faça 100 gols na carreira contra o goleiro holograma."},
    {"id": "time3", "nome": "Segunda Seleção — Time de 3", "desc": "Escolha 2 parceiros e vença o torneio 3x3 (3 vitórias)."},
    {"id": "selecao_final", "nome": "Seleção Final vs Mundo (U-20)", "desc": "Encarar os 5 melhores do mundo e depois decidir contra o Japão U-20."},
    {"id": "neo_egoist", "nome": "Liga Neo Egoísta", "desc": "Treine num clube europeu U-20 e brilhe no torneio. Rumo aos 23 da Copa do Mundo U-20!"},
    {"id": "copa_mundo", "nome": "Copa do Mundo U-20", "desc": "Defenda o Japão no Mundial. A carreira continua — colecione gols e suba o ranking."},
]
PARCEIROS_TIME3 = [
    {"id": "bachira", "nome": "Bachira (drible maluco)", "bonus": {"Drible": 15}},
    {"id": "chigiri", "nome": "Chigiri (velocidade)", "bonus": {"Velocidade": 15}},
    {"id": "kunigami", "nome": "Kunigami (força)", "bonus": {"Chute": 15}},
    {"id": "nagi", "nome": "Nagi (toque de primo)", "bonus": {"Finalizacao": 15}},
    {"id": "reoo", "nome": "Reo (passe camaleão)", "bonus": {"Passe": 15}},
    {"id": "gioshi", "nome": "Gio (instinto)", "bonus": {"Instinto": 15}},
]

def _eh_sideb(p: dict) -> bool:
    return (p.get("carreira") or {}).get("lado") == "sideb"

def _texto_lado(p: dict) -> str:
    av = p.get("carreira") or {}
    if _eh_sideb(p):
        return f"Buratsuta 3 🐍 (Side-B) — um dos 26 do Japão U-20 (pontos na Copa: {av.get('sideb_pontos',0)})"
    return "Blue Lock do Ego Jinpachi 🔵"

def _fase_atual(p: dict) -> dict:
    idx = max(0, min(len(FASES_CARREIRA) - 1, int(p.get("carreira_fase", 0))))
    return FASES_CARREIRA[idx]

def _avancar_fase(p: dict) -> str:
    """Avança de fase se o requisito estiver cumprido. A carreira NÃO acaba:
    depois do U-20 vem a Liga Neo Egoísta e a Copa do Mundo U-20."""
    idx = int(p.get("carreira_fase", 0))
    f = p.setdefault("feitos", {})
    av = p.setdefault("carreira", {})
    msg = ""
    if idx == 0 and f.get("pique_fugas", 0) >= 3:
        p["carreira_fase"] = 1
        msg += "\n🏃 **Pique-Pega dominado!** Você fugiu do pegador 3 vezes. Bem-vindo à **Primeira Seleção** (times V/W/X/Y/Z)!"
    elif idx == 1 and p.get("vitorias", 0) >= 3:
        p["carreira_fase"] = 2
        msg += "\n🏁 **Primeira Seleção concluída!** Você venceu 3 partidas. Próxima: **100 Gols** contra o goleiro holograma!"
    elif idx == 2 and p.get("gols", 0) >= 100:
        p["carreira_fase"] = 3
        msg += "\n⚽ **100 GOLS!** Desafio cumprido! Próxima: **Time de 3** — escolha 2 parceiros com `/time3`."
    elif idx == 3 and av.get("time3_vitorias", 0) >= 3 and av.get("time3_parceiros"):
        p["carreira_fase"] = 4
        msg += "\n👥 **Time de 3 campeão!** Vocês venceram o torneio. Próxima: **Seleção Final vs Mundo (U-20)**!"
    elif idx == 4 and f.get("selecao_final_vencida", 0) >= 1:
        p["carreira_fase"] = 5
        msg += "\n🌍 **VOCÊ VENCEU O JAPÃO U-20!** O Ego ganhou carta branca. A carreira continua: **Liga Neo Egoísta** — escolha seu clube europeu com `/clube` e brilhe rumo aos 23 da Copa do Mundo U-20!"
    elif idx == 5 and av.get("neo_pontos", 0) >= 30:
        p["carreira_fase"] = 6
        msg += "\n🏆 **CONVOCADO!** Você está entre os 23 do Japão pra **Copa do Mundo U-20**! A carreira continua — colecione gols, suba no ranking e vire o nº1 do mundo!"
    return msg


def _numero_rank(p: dict) -> int:
    """Numero = ranking entre os 300 do Blue Lock (mangá cap. 1-3).
    Embaralhado na criacao; sobe quando o jogador faz gol/vitoria (o Ego
    reordena pelo que o jogador FEZ, igual a reclassificacao apos o pique-pega)."""
    n = p.get("numero_rank")
    if not isinstance(n, int) or n <= 0:
        n = random.randint(1, 300); p["numero_rank"] = n
    return n

def _subir_ranking(p: dict, pontos: int) -> int:
    """Cada gol/vitoria empurra o numero pra perto do topo (1 = melhor)."""
    ganho = max(0, pontos)
    if ganho <= 0: return _numero_rank(p)
    antes = _numero_rank(p)
    novo = max(1, antes - ganho)
    p["numero_rank"] = novo
    return novo

def _novo_jogador(nome: str) -> dict:
    return {
        "nome": nome or "Jogador",
        "uid": "",
        "posicao": "Atacante",      # definida na formacao do time (pedra-papel-tesoura, igual ao manga)
        "numero_rank": random.randint(1, 300),  # ranking EMBARALHADO entre os 300 (mangá: o numero e o ranking)
        "quarto": random.choice(["Z-201", "Z-202", "Z-203", "Z-204", "Z-205"]),  # dormitorio sorteado (voce nao escolhe)
        "treinos_desde_chamada": 0,     # treinar/jogar conta p/ a Anri chamar
        "chamada_anri": False,          # Anri Teieri te chamou pro treino especial?
        "posicao_definida_em": "",      # texto de quando definiu a posicao
        "quimica": {},                  # chave "uidA|uidB" -> 0..100 (tabela/assistencia sobem)
        "observacao": {},               # uid do outro -> passar|ignorar|rivalizar (pre-partida)
        "nivel": 1,
        "xp": 0,
        "gols": 0,
        "partidas": 0,
        "vitorias": 0,
        "arma_estilo": "equilibrada",
        "arma_custom": None,   # SO narracao: {"nome","recebe","bate","desc"} — arma NAO tem %
        "ego": 0,          # 0 = travado, 1 = liberado
        "ego_uso": 0,
        "atributos": {a: 10 for a in ATRIBUTOS},
        "stamina": 100,
        # Flow: fluidez acumulada 0..100; entra quando encadeia boas acoes
        "flow": 0,
        "flow_ativo": False,
        # feitos: contadores invisiveis que o bot observa p/ despertar habilidades
        "feitos": {
            "passes_certos": 0, "treinos_instinto": 0, "gols_rebote": 0,
            "gols_voleio": 0, "flows": 0, "partidas_gol": 0, "gols": 0,
            "vitorias_protagonista": 0, "dribles_certos": 0, "chutes_certos": 0,
            "pique_pegas_vencidos": 0, "pique_fugas": 0, "selecao_final_vencida": 0, "fases": 0, "wildcard_vencido": 0,
            "derrotas": 0, "propostas_buratsuta": 0, "sideb_vitorias": 0, "sideb_aceitou": 0, "sideb_recusou": 0, "sideb_desbloqueado_clube": 0,
            "interceptacoes": 0, "tabela_certa": 0, "assistencias_colega": 0, "duelos_vencidos": 0,
        },
        "habilidades": [],  # ids escondidas despertadas (nunca listar em menu)
        # carreira Blue Lock (fases do anime)
        "carreira_fase": 0,
        "carreira": {"time3_parceiros": [], "time3_vitorias": 0, "neo_clube": None, "neo_pontos": 0,
                     "lado": "ego", "sideb_pontos": 0, "sideb_etapa": "", "sideb_tabu": "", "sideb_tabu_attr": "",
                     "copa_pontos": 0},
    }

def _arma_atual(p: dict) -> dict:
    """Arma vigente SO pra narracao (nome/recebe/bate): a propria do jogador,
    se existir, senao o estilo. Nunca usar pra bonus % — isso e _bonus_estilo."""
    if p.get("arma_custom"):
        return p["arma_custom"]
    return ESTILOS.get(p.get("arma_estilo", "equilibrada"), ESTILOS["equilibrada"])

def _bonus_estilo(p: dict) -> dict:
    """Bonus % SO do estilo escolhido. A arma propria NUNCA entra aqui:
    arma e so nome/recebe/bate pra narracao, sem porcentagem."""
    return dict(ESTILOS.get(p.get("arma_estilo", "equilibrada"), ESTILOS["equilibrada"]).get("bonus") or {})

def _bonus_parceiros(p: dict) -> dict:
    """% dos parceiros do Time de 3 (so vale depois que escolhe)."""
    ids = set((p.get("carreira") or {}).get("time3_parceiros") or [])
    tot: dict[str, int] = {}
    for par in PARCEIROS_TIME3:
        if par["id"] in ids:
            for k, v in par["bonus"].items():
                tot[k] = tot.get(k, 0) + v
    return tot

def _atributo_efetivo(p: dict, attr: str) -> float:
    pct = _bonus_estilo(p).get(attr, 0) + _bonus_parceiros(p).get(attr, 0)
    return p["atributos"].get(attr, 10) * (1 + pct / 100)


NIVEL_MAX = 20

def _xp_precisa(nivel: int) -> int:
    return 40 + (nivel - 1) * 35


def _ganhar_xp(p: dict, xp: int) -> str:
    """Ganha XP, sobe de nivel (ate 20) e checa habilidades escondidas.
    Retorna texto com nivel + revelacoes (so chamado na evolucao)."""
    p["xp"] += xp
    msg = ""
    while p["nivel"] < NIVEL_MAX and p["xp"] >= _xp_precisa(p["nivel"]):
        p["xp"] -= _xp_precisa(p["nivel"])
        p["nivel"] += 1
        for a in ATRIBUTOS:
            p["atributos"][a] += 1
        msg += f"\n⭐ **Subiu pro nível {p['nivel']}!** +1 em todos os atributos."
    # habilidades escondidas despertam pela evolucao (feitos), nao por nivel fixo
    for h in _checar_habilidades(p):
        msg += f"\n✨ **Uma habilidade despertou em voce: {h['nome']}!** {h['efeito']}"
    msg += _avancar_fase(p)
    return msg


def _media(p: dict) -> int:
    return sum(p["atributos"].values()) // len(ATRIBUTOS)


def _get(uid) -> dict | None:
    with _LOCK:
        return JOGADORES.get(str(uid))


def _salvar(uid, p: dict) -> None:
    with _LOCK:
        JOGADORES[str(uid)] = p


def player_embed(p: dict) -> discord.Embed:
    arma = _arma_atual(p)
    estilo = ESTILOS.get(p.get("arma_estilo", "equilibrada"), ESTILOS["equilibrada"])
    linhas = "\n".join(
        f"**{NOME_ATTR[a]}:** {p['atributos'][a]}" for a in ATRIBUTOS
    )
    flow_txt = "🔥 EM FLOW" if p.get("flow_ativo") else f"{p.get('flow', 0)}/100"
    fase = _fase_atual(p)
    lado_txt = _texto_lado(p)
    _av = p.get("carreira") or {}
    if _av.get("sideb_etapa") == "taboo":
        lado_txt += " 🐍 Side-B: passou da Bird Cage — falta o Taboo Game (`/sideb`)"
    elif int(p.get("carreira_fase", 0)) >= 6 and not _eh_sideb(p):
        lado_txt += " 🐍 Side-B aberto na Copa! (`/sideb`)"
    bonus_txt = _bonus_texto(_bonus_estilo(p))
    _obs = p.get("observacao") or {}
    if _obs:
        _nomes_obs = {}
        with _LOCK:
            for _q in JOGADORES.values():
                _nomes_obs[str(_q.get("uid") or "")] = _q["nome"]
        _linhas_obs = "\n".join(
            f"👀 {_nomes_obs.get(k, k)}: **{v}**" for k, v in list(_obs.items())[:5])
        obs_txt = "\nObservação:\n" + _linhas_obs
    else:
        obs_txt = ""
    _qs = p.get("quimica") or {}
    if _qs:
        _nomes = {}
        with _LOCK:
            for _q in JOGADORES.values():
                _nomes[str(_q.get("uid") or "")] = _q["nome"]
                _nomes[_q["nome"]] = _q["nome"]
        _linhas_q = "\n".join(
            f"⚗️ **{(_nomes.get(ch.split('|')[0]) or ch.split('|')[0]) if ch.split('|')[0] in _nomes else ch}** — {v}/100"
            for ch, v in sorted(_qs.items(), key=lambda kv: -kv[1])[:5]
        )
        quimica_txt = "\n" + _linhas_q
    else:
        quimica_txt = ""
    e = discord.Embed(
        title=f"⚽ {p['nome']} — Nível {p['nivel']}/{NIVEL_MAX}",
        description=(
            f"Número (ranking): **{_numero_rank(p)}**/300 • Quarto: **{p.get('quarto','Z-201')}**\n"
            f"Posição: **{p['posicao']}**\n"
            f"Estilo: **{estilo['nome']}** ({bonus_txt})\n"
            f"Arma: **{arma['nome']}** — recebe {arma.get('recebe','')}, bate {arma.get('bate','')}\n"
            f"EGO: **{'Liberado 🔥' if p.get('ego') else 'Travado'}**"
            + (f" (usado {p['ego_uso']}×)" if p.get("ego") else "")
            + f"\nFlow: **{flow_txt}**\nCarreira: **{fase['nome']}** — {lado_txt}{quimica_txt}{obs_txt}"
        ),
        color=discord.Color.blue(),
    )
    e.add_field(name="Atributos", value=linhas, inline=True)
    e.add_field(
        name="Carreira",
        value=(
            f"Gols: **{p['gols']}**\nPartidas: **{p['partidas']}**\n"
            f"Vitórias: **{p['vitorias']}**\nXP: **{p['xp']}/{_xp_precisa(p['nivel'])}**"
        ),
        inline=True,
    )
    e.set_footer(text=f"Média { _media(p)} • Treine com /treinar")
    return e



# LOG do corpo do 429 (discord.py so loga a linha curta)
_orig_request = None
try:
    import discord.http as _dh
    _orig_request = _dh.HTTPClient.request
    async def _request_logado(self, route, *a, **k):
        try:
            return await _orig_request(self, route, *a, **k)
        except Exception as e:
            print(f"HTTP-ERRO {route.method} {route.path}: {type(e).__name__} status={getattr(e,'status',None)} text={getattr(e,'text','')[:400]}", flush=True)
            raise
    _dh.HTTPClient.request = _request_logado
except Exception as e:
    print(f"AVISO hook http: {e}", flush=True)

# ---------------- comandos ----------------
import logging
for _n in ("discord", "discord.http", "discord.gateway"):
    logging.getLogger(_n).setLevel(logging.DEBUG)
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="/", intents=intents)

_GUILD_TESTES = discord.Object(id=1586984786361057343)

@bot.event
async def on_ready():
    print(f"READY: Online como {bot.user} (id={bot.user.id}) versao {VERSAO_BOT}", flush=True)
    try:
        synced = await asyncio.wait_for(bot.tree.sync(guild=_GUILD_TESTES), timeout=30)
        print(f"SYNC GUILD OK: {len(synced)} comandos no servidor Testes: {[c.name for c in synced]}", flush=True)
    except Exception as e:
        print(f"AVISO: sync guild falhou: {type(e).__name__}: {e}", flush=True)


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="comecar", description="Criar seu jogador de Blue Lock (uma vez só)")
async def comecar(interaction: discord.Interaction):
    uid = str(interaction.user.id)
    with _LOCK:
        if uid in JOGADORES:
            await interaction.response.send_message(
                "Você já tem jogador! Use `/perfil` pra ver, `/treinar` pra evoluir e `/jogar` pra partida.",
                ephemeral=False,
            )
            return
        p = _novo_jogador(interaction.user.display_name)
        p["uid"] = uid
        JOGADORES[uid] = p
    await interaction.response.send_message(
        "Bem-vindo ao Blue Lock! ⚽🔥\nVocê é um atacante preso na seleção dos egoístas. "
        f"Seu **número de ranking é {_numero_rank(p)}** (embaralhado entre 1 e 300 — no mangá o número é o ranking, Isagi era 299!) "
        f"e seu **quarto é o {p.get('quarto','Z-201')}** (sorteado, você não escolhe o time). "
        "Treine, crie sua arma, entre em Flow, libere o EGO e vire o nº1.\n\n"
        "Comece com `/treinar`, depois `/posicao` (pedra-papel-tesoura pra escolher a posição), `/arma`, `/ego` e `/jogar`. "
        "🏃 Treine/jogue que a **Anri Teieri** pode te chamar pro treino especial.",
        embed=player_embed(p),
        ephemeral=False,
    )


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="perfil", description="Ver seu jogador, atributos, arma e ego")
async def perfil(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message(
            "Você ainda não tem jogador. Use `/comecar` primeiro!", ephemeral=False
        )
        return
    await interaction.response.send_message(embed=player_embed(p), ephemeral=True)


class TreinoSelect(Select):
    def __init__(self, uid: str):
        super().__init__(
            placeholder="Escolha o atributo pra treinar",
            options=[
                discord.SelectOption(label=NOME_ATTR[a], value=a) for a in ATRIBUTOS
            ],
        )
        self.uid = uid

    async def callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.uid:
            await interaction.response.send_message("Só o dono do jogador pode treinar.", ephemeral=True)
            return
        p = _get(self.uid)
        if p is None:
            await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False)
            return
        attr = self.values[0]
        # treino: +1 a +3 no atributo, +XP; stamina cai um pouco
        ganho = random.choice([1, 1, 2, 2, 3])
        p["atributos"][attr] += ganho
        p["stamina"] = max(0, p["stamina"] - 8)
        if attr == "Instinto":
            p.setdefault("feitos", {} )["treinos_instinto"] = p.get("feitos", {}).get("treinos_instinto", 0) + 1
        p["treinos_desde_chamada"] = p.get("treinos_desde_chamada", 0) + 1
        msg_xp = _ganhar_xp(p, 25)
        msg_xp += _checar_chamada_anri(p)
        # EGO libera no nível 6
        ego_msg = ""
        if p["nivel"] >= 6 and not p.get("ego"):
            p["ego"] = 1
            ego_msg = "\n🔥 **EGO LIBERADO!** Use `/ego` e ative ele na partida."
        _salvar(self.uid, p)
        await interaction.response.send_message(
            f"🏋️ Treino de **{NOME_ATTR[attr]}**: +{ganho} (agora {p['atributos'][attr]})."
            f"{msg_xp}{ego_msg}",
            embed=player_embed(p),
            ephemeral=False,
        )


class TreinoView(View):
    def __init__(self, uid: str):
        super().__init__(timeout=60)
        self.add_item(TreinoSelect(uid))


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="treinar", description="Treinar um atributo pra evoluir")
async def treinar(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False)
        return
    await interaction.response.send_message(
        "Escolha o que treinar:", view=TreinoView(str(interaction.user.id)), ephemeral=False
    )


CRIAR_SENTINEL = "__criar_propria__"

class ArmaSelect(Select):
    def __init__(self, uid: str):
        opts = [
            discord.SelectOption(label=v["nome"], value=k, description=_bonus_texto(v.get("bonus")))
            for k, v in ARMAS.items()
        ]
        opts.append(discord.SelectOption(
            label="✍️ Criar minha arma própria", value=CRIAR_SENTINEL,
            description="So nome/recebe/bate pra narracao — arma NAO tem %"))
        super().__init__(placeholder="Escolha seu estilo de finalizacao", options=opts)
        self.uid = uid

    async def callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.uid:
            await interaction.response.send_message("Só o dono pode escolher a arma.", ephemeral=True)
            return
        p = _get(self.uid)
        if p is None:
            await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False)
            return
        escolha = self.values[0]
        if escolha == CRIAR_SENTINEL:
            await interaction.response.send_message(
                "✍️ Bora criar sua arma! Arma e SO o nome/recebe/bate da narracao — sem % (%% e so do estilo). Usa assim:\n"
                "`/arma-propria nome:Chute de Voleio recebe:de voleio bate:de primeira`\n"
                "Seu estilo (% de jogo) continua o mesmo de antes, escolhido em `/arma`.",
                ephemeral=True,
            )
            return
        p["arma_estilo"] = escolha
        # trocar o estilo (%) NAO apaga a arma propria (narracao)
        _salvar(self.uid, p)
        arma = ESTILOS[escolha]
        await interaction.response.send_message(
            f"🦵 Estilo escolhido: **{arma['nome']}**! Bonus %: {_bonus_texto(arma.get('bonus'))}. "
            f"Recebe {arma['recebe']}, bate {arma['bate']}. {arma['desc']}",
            embed=player_embed(p),
            ephemeral=True,
        )


class ArmaView(View):
    def __init__(self, uid: str):
        super().__init__(timeout=60)
        self.add_item(ArmaSelect(uid))


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="arma", description="Escolher seu estilo de finalizacao ou criar o seu")
async def arma(interaction: discord.Interaction, propria: str = None):
    """Escolhe estilo; com texto, ja cria a arma propria (atalho)."""
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False)
        return
    if propria:
        p_patch = _parse_arma_propria(propria, p)
        if p_patch:
            await interaction.response.send_message(embed=player_embed(p), ephemeral=True)
            return
    await interaction.response.send_message(
        "Qual estilo (com %) combina com voce? Sua arma propria (nome/recebe/bate) fica separada em `/arma-propria`.",
        view=ArmaView(str(interaction.user.id)), ephemeral=True,
    )


def _parse_arma_propria(texto: str, p: dict) -> dict | None:
    """Formato: nome:... recebe:... bate:... desc:...
    Aceita tambem 'recebe'/'bate' sem dois-pontos. Retorna a arma ou None."""
    import re as _re
    def _campo(chave, padrao=""):
        # corta no proximo campo nomeado (recebe:/bate:/desc:) p/ nao misturar
        m = _re.search(chave + r"\s*:?\s*(.+?)(?=\s+(?:nome|recebe|bate|desc|chute|precisao|finalizacao|instinto|drible|velocidade|passe|defesa)\s*:|$)", texto, _re.I | _re.S)
        v = m.group(1).strip() if m else padrao
        return v.strip()
    nome = _campo("nome")
    if not nome:
        return None
    recebe = _campo("recebe", "de qualquer jeito")
    bate = _campo("bate", "do seu jeito")
    desc = _campo("desc", "Sua arma propria, criada por voce.")
    # Arma NAO tem % nenhum: so nome/recebe/bate pra narracao. % e so do estilo.
    arma = {
        "nome": nome[:60], "recebe": recebe[:60], "bate": bate[:60], "desc": desc[:140],
    }
    p["arma_custom"] = arma
    # NAO mexe em arma_estilo: estilo (%) e arma (narracao) sao coisas separadas
    _salvar(str(p.get("_uid", "")), p) if p.get("_uid") else None
    return arma


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="arma-propria", description="Criar sua arma (so nome/recebe/bate, sem %)")
async def arma_propria(interaction: discord.Interaction, nome: str = None, recebe: str = None, bate: str = None, texto: str = None):
    """Preenche os campos do formulario do Discord (nome/recebe/bate).
    Aceita tambem o texto antigo: nome:X recebe:Y bate:Z.
    Arma e SO narracao — % e so do estilo, que nao muda aqui. Resposta privada."""
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=True)
        return
    if nome:
        arma = {
            "nome": nome.strip()[:60],
            "recebe": (recebe or "de qualquer jeito").strip()[:60],
            "bate": (bate or "do seu jeito").strip()[:60],
            "desc": "Sua arma propria, criada por voce.",
        }
        p["arma_custom"] = arma
        _salvar(interaction.user.id, p)
    elif texto:
        p["_uid"] = str(interaction.user.id)
        arma = _parse_arma_propria(texto, p)
        p.pop("_uid", None)
        if not arma:
            await interaction.response.send_message(
                "Formato: `/arma-propria nome:Chute de Voleio recebe:de voleio bate:de primeira` "
                "ou preenche os campos nome/recebe/bate do formulario (arma nao tem %; % e so do estilo).",
                ephemeral=True,
            )
            return
        _salvar(interaction.user.id, p)
    else:
        await interaction.response.send_message(
            "Preenche os campos do formulario: **nome** (ex.: Chute de Voleio), **recebe** (ex.: de voleio) e **bate** (ex.: de primeira). "
            "Arma nao tem % — % e so do estilo (`/arma`), que continua o mesmo.",
            ephemeral=True,
        )
        return
    await interaction.response.send_message(
        f"✍️ **Sua arma propria:** {arma['nome']}! Recebe {arma['recebe']}, bate {arma['bate']}. {arma['desc']} (arma sem % — seu estilo continua {ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']} com {_bonus_texto(_bonus_estilo(p))})",
        embed=player_embed(p), ephemeral=True,
    )


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="ego", description="Liberar/usar o modo EGO (nível 6+)")
async def ego_cmd(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False)
        return
    if not p.get("ego"):
        if p["nivel"] >= 6:
            p["ego"] = 1
            _salvar(interaction.user.id, p)
            await interaction.response.send_message(
                "🔥 **EGO LIBERADO!** Na próxima partida seus chutes ganham força. Boa partida, egoísta.",
                embed=player_embed(p), ephemeral=False,
            )
        else:
            await interaction.response.send_message(
                f"EGO travado. Chegue no **nível 6** (você está no {p['nivel']}) treinando com `/treinar`.",
                ephemeral=False,
            )
        return
    await interaction.response.send_message(
        "🔥 Seu EGO já está liberado. Ele ativa sozinho nas partidas — chute com tudo!",
        embed=player_embed(p), ephemeral=False,
    )


def _lance_pela_arma(p: dict, sucesso: bool, gol: bool = False) -> str:
    """Narracao usando a arma DO JOGADOR: nome, como recebe e como bate.
    Vale pra arma propria criada em /arma-propria e pros estilos prontos."""
    arma = _arma_atual(p)
    nome_arma = arma.get("nome", "sua arma")
    recebe = (arma.get("recebe") or "de qualquer jeito").strip()
    bate = (arma.get("bate") or "do seu jeito").strip()
    jogador = p["nome"]
    bonus_txt = _bonus_texto(_bonus_estilo(p))
    estilo_nome = ESTILOS.get(p.get("arma_estilo", "equilibrada"), ESTILOS["equilibrada"])["nome"]
    if gol:
        modelos = [
            f"Usou sua arma **{nome_arma}** no estilo **{estilo_nome}** ({bonus_txt}): recebeu {recebe} e bateu {bate} — GOOOL do {jogador}!",
            f"**{nome_arma}** em acao! {jogador} recebeu {recebe}, bateu {bate} e mandou na rede!",
            f"A bola chegou {recebe} pro {jogador}... ele bateu {bate}. **GOOOL!** E a {nome_arma} funcionou!",
            f"Ele preparou do jeito dele — {recebe} — e soltou {bate}. **GOOOL do {jogador}!**",
        ]
    elif sucesso:
        modelos = [
            f"{jogador} recebeu {recebe} e bateu {bate}... passou raspando!",
            f"Quase! A **{nome_arma}** do {jogador} funcionou: recebeu {recebe}, bateu {bate}, mas o goleiro voou.",
            f"{jogador} tentou a sua: recebeu {recebe} e bateu {bate} — a bola saiu do lado da trave!",
        ]
    else:
        modelos = [
            f"{jogador} chutou... o goleiro pegou! (ele tinha recebido {recebe} e tentado bater {bate})",
            f"Bateu {bate}, mas o goleiro leu a **{nome_arma}** do {jogador}.",
        ]
    return random.choice(modelos)


# TABOO GAME do Side-B: a proibicao tira a sua MELHOR estatistica (igual ao
# Nagi: dominio era o ponto forte dele, entao o Buratsuta proibiu dominar).
TABU_POR_ATRIBUTO = {
    "Instinto": "dominar a bola",
    "Chute": "chutar",
    "Velocidade": "correr / arrancar com a bola",
    "Drible": "driblar",
    "Passe": "passar a bola",
    "Finalizacao": "finalizar colocado",
}

def _atributo_mais_forte(p: dict) -> str:
    """Atributo efetivo mais alto do jogador (base + % do estilo/parceiros).
    Em empate, deterministico pela ordem de ATRIBUTOS."""
    melhor, maior = "Instinto", -1.0
    for a in ATRIBUTOS:
        v = _atributo_efetivo(p, a)
        if v > maior:
            melhor, maior = a, v
    return melhor

def _tabu_atributo(p: dict) -> str:
    """Atributo proibido no Taboo Game: o mais forte do jogador agora."""
    return (p.get("carreira") or {}).get("sideb_tabu_attr") or _atributo_mais_forte(p)

def _chance_gol_taboo(p: dict, ego_ativo: bool) -> float:
    """Como _chance_gol, mas SEM a estatistica mais forte: ela e zerada no
    calculo (o torneio nao deixa voce usar o seu melhor recurso)."""
    tabu = _tabu_atributo(p)
    def usa(a):
        return 0.0 if a == tabu else _atributo_efetivo(p, a)
    base = 6 + usa("Finalizacao") * 0.40 + usa("Chute") * 0.22 + usa("Instinto") * 0.18 \
        + (usa("Drible") - 10) * 0.50 + (usa("Velocidade") - 10) * 0.40
    if ego_ativo:
        base += 10
    base += _bonus_habilidades(p).get("gol_pct", 0) * 0.5  # tambem cortado pela metade
    return max(3.0, min(60.0, base))


# ---------------- partida 11x11 ao vivo ----------------
def _chance_gol(p: dict, ego_ativo: bool, flow_ativo: bool = False) -> float:
    # estilo aplica % nos atributos (todos efetivos, nao so chute)
    chute = _atributo_efetivo(p, "Chute")
    fin = _atributo_efetivo(p, "Finalizacao")
    inst = _atributo_efetivo(p, "Instinto")
    drible = _atributo_efetivo(p, "Drible")
    veloc = _atributo_efetivo(p, "Velocidade")
    base = 6 + fin * 0.40 + chute * 0.22 + inst * 0.18 + (drible - 10) * 0.50 + (veloc - 10) * 0.40
    if ego_ativo:
        base += 10
    if flow_ativo:
        base += 12
    # bonus das habilidades escondidas: entra no calculo, nao aparece no perfil
    base += _bonus_habilidades(p).get("gol_pct", 0)
    return max(4.0, min(78.0, base))


def _outros_jogadores(p: dict) -> list:
    """Todos os OUTROS jogadores conhecidos nesta sessao (p/ encontros na partida)."""
    meu = str(p.get("uid") or "")
    with _LOCK:
        itens = [q for q in list(JOGADORES.values()) if str(q.get("uid") or "") != meu and q.get("nome") != p.get("nome")]
    return itens

def _mesmo_time(a: dict, b: dict) -> bool:
    """Mesmo time = mesmo lado E (fase >=5: mesmo clube; antes: mesma fase de carreira)."""
    ava, avb = a.get("carreira") or {}, b.get("carreira") or {}
    if (ava.get("lado") or "ego") != (avb.get("lado") or "ego"):
        return False
    if int(a.get("carreira_fase", 0)) >= 5 or int(b.get("carreira_fase", 0)) >= 5:
        return ava.get("neo_clube") == avb.get("neo_clube") and ava.get("neo_clube") is not None
    return int(a.get("carreira_fase", 0)) == int(b.get("carreira_fase", 0))

def _duelo(p: dict, outro: dict, tipo: str) -> bool:
    """Confronto direto: media/estilo dos dois disputam. Retorna se p venceu o lance."""
    def forca(q, attr):
        return _atributo_efetivo(q, attr)
    if tipo == "interceptar":
        return random.random() < 0.35 + (forca(p, "Instinto") - forca(outro, "Passe")) * 0.02
    if tipo == "driblar":
        return random.random() < 0.40 + (forca(p, "Drible") - forca(outro, "Instinto")) * 0.02
    if tipo == "desarmar":
        return random.random() < 0.40 + (forca(p, "Chute") - forca(outro, "Velocidade")) * 0.015
    return random.random() < 0.5


COPA_NIVEL_OBJETIVO = 30  # pontos (gol x3 + vitoria 5) por nível da Copa, padrao da Liga Neo

def _copa_nivel(p: dict) -> int:
    """Nivel atual na Copa do Mundo U-20 (campeonato sem fim, tipo ranking):
    1 = fase de grupos; cada 30 pontos em /jogar sobe 1 nivel (16 avos, 8as,
    quartas, semis, final...). Nunca bloqueia o jogo."""
    pts = (p.get("carreira") or {}).get("copa_pontos", 0) + (p.get("carreira") or {}).get("sideb_pontos", 0)
    return 1 + pts // COPA_NIVEL_OBJETIVO

def _copa_nome_nivel(nv: int) -> str:
    nomes = {1: "Fase de Grupos", 2: "16 avos de final", 3: "Oitavas de final",
             4: "Quartas de final", 5: "Semifinal", 6: "FINAL da Copa do Mundo U-20!"}
    return nomes.get(nv, f"Campeão da Copa (nível {nv}) — defendendo o título")

def _copa_adv_chance(p: dict, media: int, defesa_pct: int) -> float:
    """Na Copa (fase 6), os adversarios ficam mais fortes a cada nivel."""
    base = max(0.30, 0.75 - media * 0.004 - defesa_pct * 0.004)
    if int(p.get("carreira_fase", 0)) >= 6:
        base += (_copa_nivel(p) - 1) * 0.06
    return min(0.90, base)

QUIMICA_MAX = 100

def _chave_quimica(a: dict, b: dict) -> str:
    """Par ordenado de uids (quem mandou/trocou com quem)."""
    ua, ub = str(a.get("uid") or a.get("nome")), str(b.get("uid") or b.get("nome"))
    return f"{ua}|{ub}" if ua <= ub else f"{ub}|{ua}"

def _quimica_de(p: dict, outro: dict) -> int:
    return int((p.get("quimica") or {}).get(_chave_quimica(p, outro), 0))

def _subir_quimica(p: dict, outro: dict, pontos: int) -> int:
    """Tabela/assistencia sobem a quimica (0-100) dos dois."""
    if p.get("uid") == outro.get("uid"):
        return _quimica_de(p, outro)
    chave = _chave_quimica(p, outro)
    q = p.setdefault("quimica", {})
    q[chave] = max(0, min(QUIMICA_MAX, int(q.get(chave, 0)) + pontos))
    oq = outro.setdefault("quimica", {})
    oq[chave] = q[chave]
    p.setdefault("feitos", {})["quimica_ganha"] = p["feitos"].get("quimica_ganha", 0) + pontos
    return q[chave]

def _quimica_texto(p: dict, outro: dict) -> str:
    q = _quimica_de(p, outro)
    if q >= 80: return f"quimica **{q}/100 — REACAO QUIMICA!** 🔥⚗️"
    if q >= 50: return f"quimica **{q}/100** (alta)"
    if q >= 20: return f"quimica **{q}/100**"
    return f"quimica **{q}/100** (faca tabela/assistencia com ele pra subir)"

ASSISTIR_DELAY = 2.2  # segundos entre lances na narracao AO VIVO do /assistir
JOGAR_DELAY = 2.2  # segundos entre lances na propria partida (/jogar ao vivo)

# FEED de partidas REAIS (Blue Lock de verdade: qualquer um pode assistir outro).
# Quando um jogador clica em Jogar, a simulacao roda SOB esse feed: cada lance
# publicado aqui e o MESMO que os outros veem em /assistir (ao vivo ou replay).
# _PARTIDAS_AOVIVO[uid] = {"lances": [...], "inicio": ts, "fim": ts|None, "resultado": {...}}
_PARTIDAS_AOVIVO: dict = {}
_ULTIMA_PARTIDA: dict = {}  # uid -> foto final da ultima partida real (replay)

def _nota_formatar(nota: float) -> str:
    """Nota no formato brasileiro: 9,5 (6,0 a 10,0, uma casa)."""
    return f"{max(6.0, min(10.0, round(nota * 2) / 2)):.1f}".replace(".", ",")

def _nota_rotulo(nota: float) -> str:
    if nota >= 9.5: return "partida de outro planeta 🌌"
    if nota >= 9.0: return "craque da partida ⭐"
    if nota >= 8.0: return "muito bem 👏"
    if nota >= 7.0: return "bom jogo"
    return "jogo normal"

# nomes pros companheiros/adversarios da partida assistida (partida de outro jogador)
NOMES_COMPANHEIROS = ["Bachira", "Chigiri", "Kunigami", "Nagi", "Reo", "Gio", "Isagi", "Barou"]
NOMES_ADVERSARIOS = ["Sae (U-20)", "Loki (PXG)", "Noa (Bastard)", "Lavinho (Barcha)", "Chris Prince (Manshine)", "Barou (Ubers)"]

def _contar_gol_lance(texto: str) -> tuple:
    """(jogador, time, adversario) a partir do TEXTO do lance narrado.
    Um criterio so, usado pelo placar parcial do /jogar e do /assistir e
    conferido contra o placar final da simulacao: nada de gol fantasma."""
    t = texto.lower()
    if "goleiro pegou" in t or "goleiro voou" in t or "goleiro leu" in t:
        return (0, 0, 0)
    if "gol do advers" in t:
        return (0, 0, 1)
    if "guardou" in t or "gol do companheiro" in t:
        return (0, 1, 0)
    if "ego" in t and "gol" in t:
        return (1, 1, 0)
    if "⚽" in texto:
        return (1, 1, 0)
    return (0, 0, 0)

def _classificar_lance(texto: str) -> tuple:
    """(chave, delta) da nota a partir do TEXTO do lance que o /jogar gerou.
    Assim a nota do /assistir sai da partida REAL que o jogador jogou."""
    t = texto.lower()
    if "gol" in t and ("⚽" in texto or "ego" in t):
        return ("gol", 1.0)
    if "goleiro pegou" in t or "goleiro voou" in t or "goleiro leu" in t:
        return ("defendido", -0.3)
    if "cortou" in t:
        return ("cortado", -0.2)
    if "intercept" in t:
        return ("interceptado", -0.3)
    if "passe" in t and ("assist" in t or "companheiro guardou" in t or "deixou" in t):
        return ("passe", 0.4)
    if "drib" in t:
        return ("drible", 0.3)
    if "flow" in t:
        return ("flow", 0.2)
    if "contra-ataque" in t:
        return ("defesa", 0.2)
    return ("outro", 0.0)

def _decidir_melhor_feed(estado: dict, nome: str, colega: str, rival: str) -> tuple:
    cand = estado["notas"].get(nome, 6.0) + estado["gols_j"] * 1.2
    coc = estado["notas"].get(colega, 6.0)
    riv = estado["notas"].get(rival, 6.0)
    if coc >= cand and coc >= riv:
        return (colega, "companheiro")
    if riv > cand and riv > coc:
        return (rival, "adversário")
    return (nome, "jogador assistido")

def _gerar_partida_outro(outro: dict):
    """Gerador da partida de OUTRO jogador, lance a lance (tempo real).
    Yields (minuto, texto, placar_dict) com placar/notas PARCIAIS apos cada lance.
    No fim, return placar_dict completo (com 'melhor' e 'notas').
    Nao altera o jogador real (trabalha numa copia)."""
    import copy
    q = copy.deepcopy(outro)
    ego_ativo = bool(q.get("ego"))
    nome = q["nome"]
    estado = {
        "gols_j": 0, "gols_t": 0, "gols_adv": 0,
        "nota": 6.0,  # comeca no neutro e sobe/desce por lance
        "melhor": None, "notas": {},
    }
    # candidatos a melhor da partida: o proprio jogador, um companheiro (mais gols)
    # e um adversario (mais gols contra) — quem decidir mais, leva.
    colega = random.choice(NOMES_COMPANHEIROS)
    rival = random.choice(NOMES_ADVERSARIOS)
    estado["notas"] = {nome: 6.0, colega: 6.0, rival: 6.0}
    def _ajusta(chave, delta):
        estado["notas"][chave] = max(6.0, min(10.0, estado["notas"].get(chave, 6.0) + delta))
    def _foto(minuto, texto):
        copia = dict(estado); copia["notas"] = dict(estado["notas"])
        copia["minuto"] = minuto; copia["texto"] = texto
        return copia
    def _decidir_melhor():
        return _decidir_melhor_feed(estado, nome, colega, rival)
    media = _media(q)
    defesa_pct = _bonus_estilo(q).get("Defesa", 0) + (15 if q.get("arma_estilo") == "defensivo" else 0)
    adv_chance = _copa_adv_chance(q, media, defesa_pct)
    ultimo_minuto = 90
    for minuto in range(10, 91, 15):
        ultimo_minuto = minuto
        r = random.random()
        if r < 0.38:
            if random.random() < _chance_gol(q, ego_ativo) / 100:
                estado["gols_j"] += 1; estado["gols_t"] += 1; _ajusta(nome, 1.0)
                ev = f"⚽ {minuto}' {_lance_pela_arma(q, sucesso=True, gol=True)}"
            else:
                _ajusta(nome, -0.3)
                ev = f"🧤 {minuto}' {_lance_pela_arma(q, sucesso=False)}"
        elif r < 0.62:
            _ajusta(nome, 0.4)
            ev = f"🎯 {minuto}' {nome} construiu a jogada no estilo {ESTILOS.get(q.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']} e deixou o time na cara do gol."
        elif r < 0.82:
            if random.random() < 0.5:
                _ajusta(nome, 0.3)
                ev = f"🕺 {minuto}' Que drible de {nome} no estilo {ESTILOS.get(q.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']}!"
            else:
                _ajusta(nome, -0.2)
                ev = f"🛡️ {minuto}' A defesa cortou o ataque de {nome}."
        else:
            _ajusta(nome, 0.2)
            ev = f"💨 {minuto}' Contra-ataque... a defesa de {nome} segurou."
        yield _foto(minuto, ev)
        if random.random() < 0.18:
            estado["gols_t"] += 1; _ajusta(colega, 0.8)
            yield _foto(minuto, f"⚽ {minuto}' Gol do companheiro de {nome} ({colega})!")
        if random.random() < adv_chance / 2:
            estado["gols_adv"] += 1; _ajusta(rival, 0.8)
            yield _foto(minuto, f"😖 {minuto}' O adversário balançou a rede contra {nome} ({rival}).")
    if ego_ativo and estado["gols_j"] == 0 and random.random() < 0.4:
        estado["gols_j"] += 1; estado["gols_t"] += 1; _ajusta(nome, 1.2)
        a = _arma_atual(q)
        yield _foto(ultimo_minuto, f"🔥 {ultimo_minuto}' **EGO de {nome}!** Decidiu sozinho com {a.get('nome','sua arma')} — GOOOL!")
    estado["nota"] = estado["notas"].get(nome, 6.0)
    estado["melhor"] = _decidir_melhor()
    return estado

def _simular_outra_partida(outro: dict) -> tuple:
    """Versao completa (de uma vez) da partida de outro jogador, via gerador.
    Mantida pra testes/outros usos; o /assistir usa o gerador ao vivo."""
    gen = _gerar_partida_outro(outro)
    eventos = []
    final = {"gols_j": 0, "gols_t": 0, "gols_adv": 0, "nota": 6.0, "melhor": None, "notas": {}}
    while True:
        try:
            foto = next(gen)
            eventos.append(foto["texto"])
        except StopIteration as stop:
            if stop.value:
                final = stop.value
            break
    return eventos, final["gols_j"], final["gols_t"], final["gols_adv"]

def _checar_chamada_anri(p: dict) -> str:
    """Anri Teieri observa quem treina/joga muito. Apos 6 treinos desde a
    ultima chamada, ela chama pro treino especial UMA vez (e o Ego
    reclassifica: numero do ranking sobe 15 posicoes)."""
    if p.get("chamada_anri"):
        return ""
    if p.get("treinos_desde_chamada", 0) < 6:
        return ""
    p["chamada_anri"] = True
    p["treinos_desde_chamada"] = 0
    antes = _numero_rank(p)
    _subir_ranking(p, 15)
    p.setdefault("feitos", {})["chamadas_anri"] = p["feitos"].get("chamadas_anri", 0) + 1
    return ("\n\n📱 **A Anri Teieri te chamou!** A assistente do Ego reparou nos seus treinos "
            "e te convocou pro **treino especial**. O Ego reclassificou você: ranking "
            f"**{antes} → {_numero_rank(p)}**.")


# ---------------- observacao pre-partida ----------------
# No inicio da partida o jogador olha quem esta em campo e decide, pra cada
# um: PASSAR (companheiro de tabela), IGNORAR (nao procura o lance com ele)
# ou RIVALIZAR (procura o duelo direto). A partida realiza a decisao.
OBS_OPCOES = [
    {"id": "passar", "nome": "Passar pra ele", "emoji": "🎯"},
    {"id": "ignorar", "nome": "Ignorar", "emoji": "🚫"},
    {"id": "rivalizar", "nome": "Rivalizar", "emoji": "⚔️"},
]
OBS_LABEL = {"passar": "passar", "ignorar": "ignorar", "rivalizar": "rivalizar"}

def _obs_map(p: dict) -> dict:
    """uid do outro jogador -> 'passar'|'ignorar'|'rivalizar' (observacao guardada)."""
    return dict(p.get("observacao") or {})

def _obs_obter(p: dict, outro: dict) -> str:
    return _obs_map(p).get(str(outro.get("uid") or ""), "")

def _salvar_observacao(p: dict, outro: dict, acao: str) -> None:
    obs = p.setdefault("observacao", {})
    obs[str(outro.get("uid") or "")] = acao
    p.setdefault("feitos", {})["observacoes"] = p["feitos"].get("observacoes", 0) + 1

def _simular_partida(p: dict):
    """Retorna (eventos, gols_jogador, gols_time, gols_adv, ego_usado, msg, venceu, flow_txt)."""
    p["partidas"] += 1
    ego_ativo = bool(p.get("ego"))
    if ego_ativo:
        p["ego_uso"] += 1
    feitos = p.setdefault("feitos", {})
    flow_bonus = _bonus_habilidades(p).get("flow_pct", 0)
    # ENCONTROS com outros jogadores reais desta sessao:
    #  - mesmo time -> companheiro (tabela/assistencia)
    #  - time diferente -> rival (interceptacao/duelo direto)
    outros = _outros_jogadores(p)
    companheiros = [q for q in outros if _mesmo_time(p, q)]
    rivais = [q for q in outros if not _mesmo_time(p, q)]
    # OBSERVACAO pre-partida: quem o jogador marcou pra passar/ignorar/rivalizar
    _obs = _obs_map(p)
    _alvos_passe = [q for q in companheiros if _obs.get(str(q.get("uid") or "")) == "passar"]
    _alvos_rival = [q for q in rivais if _obs.get(str(q.get("uid") or "")) == "rivalizar"] or \
        [q for q in rivais if _obs.get(str(q.get("uid") or "")) != "ignorar"]
    _ignorados = {str(q.get("uid") or "") for q in outros if _obs.get(str(q.get("uid") or "")) == "ignorar"}
    colega = random.choice(_alvos_passe) if _alvos_passe else (random.choice(companheiros) if companheiros else None)
    rival = random.choice(_alvos_rival) if _alvos_rival else (random.choice(rivais) if rivais else None)
    # quem foi ignorado nem entra no lance
    if colega is not None and str(colega.get("uid") or "") in _ignorados:
        colega = None
    if rival is not None and str(rival.get("uid") or "") in _ignorados:
        rival = None
    eventos = []
    gols_jogador = 0
    cadeia = 0  # boas acoes seguidas -> Flow
    gols_time_extra = 0
    flow_foi = False
    for minuto in range(5, 91, 5):
        if gols_jogador >= 5:
            break
        r = random.random()
        if r < 0.34:
            if rival is not None and random.random() < 0.30:
                # encontro: rival direto no lance (interceptacao ou desarme)
                tipo = random.choice(["interceptar", "desarmar"])
                if _duelo(p, rival, tipo):
                    _riv_txt = " — você rivalizou com ele desde a observação!" if _obs.get(str(rival.get("uid") or "")) == "rivalizar" else ""
                    eventos.append(f"⚔️ {minuto}' **{p['nome']} venceu {rival['nome']}!** Ele passou pelo rival e criou a chance{_riv_txt}.")
                else:
                    feitos["interceptacoes"] = feitos.get("interceptacoes", 0) + 1
                    eventos.append(f"🛑 {minuto}' **{rival['nome']} interceptou {p['nome']}!** O rival leu o lance e cortou.")
                    cadeia = 0
                    continue
            elif colega is not None and random.random() < 0.35 and gols_jogador < 5:
                # encontro: tabela com companheiro -> gol assistido (observacao aumenta a chance)
                if random.random() < (0.75 if _obs.get(str(colega.get("uid") or "")) == "passar" else 0.65):
                    gols_jogador += 1
                    feitos["assistencias_colega"] = feitos.get("assistencias_colega", 0) + 1
                    feitos["tabela_certa"] = feitos.get("tabela_certa", 0) + 1
                    _subir_quimica(p, colega, 8)
                    _obs_txt = " — você observou ele antes do jogo e procurou o passe!" if _obs.get(str(colega.get("uid") or "")) == "passar" else ""
                    eventos.append(f"⚽ {minuto}' **Tabela!** {colega['nome']} deixou {p['nome']} na cara do gol{_obs_txt}: **GOOOL do {p['nome']}!** (_quimica_ com {colega['nome']}: {_quimica_de(p, colega)}/100)")
                    p["flow"] = min(100, p.get("flow", 0) + 14)
                    cadeia += 1
                    continue
            if random.random() < _chance_gol(p, ego_ativo, p.get("flow_ativo", False)) / 100:
                gols_jogador += 1
                feitos["chutes_certos"] = feitos.get("chutes_certos", 0) + 1
                cadeia += 1
                arma = _arma_atual(p)
                texto_arma = (arma.get("recebe", "") + " " + arma.get("bate", "")).lower()
                # narracao encaixa a arma dele (propria ou estilo)
                lance = _lance_pela_arma(p, sucesso=True, gol=True)
                if random.random() < 0.18:
                    # gol de rebote: so o "tipo" muda, a arma continua aparecendo
                    feitos["gols_rebote"] = feitos.get("gols_rebote", 0) + 1
                    lance += " Era rebote — e ele estava la com a sua arma!"
                if "voleio" in texto_arma:
                    feitos["gols_voleio"] = feitos.get("gols_voleio", 0) + 1
                eventos.append(f"⚽ {minuto}' {lance}")
                # Flow: 2 boas acoes seguidas sobem a fluidez
                p["flow"] = min(100, p.get("flow", 0) + 18 + flow_bonus // 4)
                if p["flow"] >= 60 and not p.get("flow_ativo"):
                    p["flow_ativo"] = True
                    flow_foi = True
                    feitos["flows"] = feitos.get("flows", 0) + 1
                    eventos.append(f"🌊 {minuto}' **FLOW!** {p['nome']} entrou no fluxo com a arma dele no estilo {ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']} — tudo encaixa!")
            else:
                eventos.append(f"🧤 {minuto}' {_lance_pela_arma(p, sucesso=False)}")
                cadeia = 0
                if p.get("flow_ativo") and random.random() < 0.5:
                    p["flow_ativo"] = False
                    p["flow"] = max(0, p["flow"] - 40)
        elif r < 0.58:
            passe_ef = _atributo_efetivo(p, "Passe")
            if rival is not None and random.random() < 0.22:
                if _duelo(p, rival, "interceptar"):
                    eventos.append(f"🎯 {minuto}' Que passe do {p['nome']}... **{rival['nome']}** tentou cortar mas a bola passou!")
                else:
                    feitos["interceptacoes"] = feitos.get("interceptacoes", 0) + 1
                    eventos.append(f"🛑 {minuto}' **{rival['nome']} interceptou o passe de {p['nome']}!** O rival estava esperto.")
                    cadeia = 0
                    continue
            if random.random() < max(0.05, min(0.85, 0.25 + (passe_ef - 10) * 0.03 + _bonus_estilo(p).get("Passe", 0) * 0.008)):
                # passe certo que vira chance pro time (passador brilha aqui)
                feitos["passes_certos"] = feitos.get("passes_certos", 0) + 1
                arma = _arma_atual(p)
                eventos.append(f"🎯 {minuto}' Que passe do {p['nome']} no estilo {ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']} (Passe {_bonus_texto({'Passe': _bonus_estilo(p).get('Passe',0)})})! Ele deixou o companheiro na cara do gol.")
                cadeia += 1
                p["flow"] = min(100, p.get("flow", 0) + 10)
                if random.random() < 0.45:
                    gols_time_extra += 1
                    quem = colega['nome'] if colega is not None else "companheiro"
                    if colega is not None:
                        _subir_quimica(p, colega, 5)
                    eventos.append(f"⚽ {minuto}' E {quem} guardou! Assistencia do {p['nome']}.")
            elif random.random() < 0.35:
                arma = _arma_atual(p)
                eventos.append(f"🎯 {minuto}' A bola chegou no {p['nome']} do jeito que ele gosta ({arma.get('recebe','')}), mas a jogada morreu na linha de fundo.")
            else:
                eventos.append(f"🎯 {minuto}' O time criou chance, mas a bola saiu pela linha de fundo.")
        elif r < 0.74:
            drible_ef = _atributo_efetivo(p, "Drible")
            if rival is not None and random.random() < 0.45:
                if _duelo(p, rival, "driblar"):
                    feitos["duelos_vencidos"] = feitos.get("duelos_vencidos", 0) + 1
                    eventos.append(f"🕺 {minuto}' **{p['nome']} deixou {rival['nome']} no chao!** Que drible no rival direto.")
                    cadeia += 1
                    p["flow"] = min(100, p.get("flow", 0) + 10)
                else:
                    eventos.append(f"🛑 {minuto}' **{rival['nome']} desarmou {p['nome']}!** O rival levou a melhor no mano a mano.")
                    cadeia = 0
                continue
            if random.random() < max(0.05, min(0.85, 0.15 + (drible_ef - 10) * 0.02 + _bonus_estilo(p).get("Drible", 0) * 0.012)):
                feitos["dribles_certos"] = feitos.get("dribles_certos", 0) + 1
                arma = _arma_atual(p)
                eventos.append(f"🕺 {minuto}' O {p['nome']} driblou todo mundo no estilo {ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']} e arrumou o lance!")
                cadeia += 1
                p["flow"] = min(100, p.get("flow", 0) + 10)
            else:
                eventos.append(f"🛡️ {minuto}' A defesa adversária cortou o ataque.")
                cadeia = 0
        else:
            defesa_pct = _bonus_estilo(p).get("Defesa", 0)
            inst_ef = _atributo_efetivo(p, "Instinto")
            segurou = random.random() < (0.45 + (inst_ef - 10) * 0.012 + defesa_pct * 0.008)
            if segurou:
                arma = _arma_atual(p)
                eventos.append(f"🧱 {minuto}' Contra-ataque deles... o {p['nome']} cortou no estilo {ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']}!")
                feitos["dribles_certos"] = feitos.get("dribles_certos", 0) + 1
                p["flow"] = min(100, p.get("flow", 0) + 8)
            else:
                eventos.append(f"💨 {minuto}' Contra-ataque deles... a defesa segurou.")
    # placar do time: gols do jogador + gols narrados do resto do time.
    # Cada gol do time/adversario entra como lance no feed (sem gol fantasma).
    _nomes_time = ["companheiro (Isagi)", "companheiro (Bachira)", "companheiro (Chigiri)", "companheiro (Kunigami)"]
    gols_time = gols_jogador + gols_time_extra
    for _i in range(random.randint(0, 2)):
        _min_gol = random.randint(10, 88)
        _quem_gol = random.choice(_nomes_time)
        gols_time += 1
        eventos.append(f"⚽ {_min_gol}' **Gol do {_quem_gol}!** O time balançou a rede.")
    eventos.sort(key=lambda _e: int((_e.split("'")[0].split()[-1] if "'" in _e else "90") or "90") if _e.split("'")[0].split() and _e.split("'")[0].split()[-1].isdigit() else 90)
    # adversario marca com chance inversamente ligada a media; cada gol vira lance narrado
    media = _media(p)
    defesa_pct = _bonus_estilo(p).get("Defesa", 0) + (15 if p.get("arma_estilo") == "defensivo" else 0)
    adv_chance = _copa_adv_chance(p, media, defesa_pct)
    gols_adv = 0
    for _trial in range(4):
        if random.random() < adv_chance / 2:
            _min_adv = random.randint(10, 88)
            gols_adv += 1
            eventos.append(f"😖 {_min_adv}' **Gol do adversário!** A rede balançou contra a gente.")
    eventos.sort(key=lambda _e: int((_e.split("'")[0].split()[-1] if "'" in _e else "90") or "90") if _e.split("'")[0].split() and _e.split("'")[0].split()[-1].isdigit() else 90)
    if ego_ativo and gols_jogador == 0 and random.random() < 0.4:
        # EGO salva: gol nos acréscimos
        gols_jogador += 1
        gols_time += 1
        arma = _arma_atual(p)
        eventos.append(f"🔥🔥 **EGO!** Nos acréscimos, você decidiu sozinho com a arma {arma.get('nome','sua')} no estilo {ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']} ({_bonus_texto(_bonus_estilo(p))}): recebeu {arma.get('recebe','')}, bateu {arma.get('bate','')} — GOOOL!")
    # NAO corta aqui: todos os lances vao pro feed (/assistir ve a partida real)
    # e quem chama (/jogar) decide quantos mostrar na tela.
    feitos["gols"] = feitos.get("gols", 0) + gols_jogador
    if gols_jogador > 0:
        feitos["partidas_gol"] = feitos.get("partidas_gol", 0) + 1
    p["gols"] += gols_jogador
    venceu = gols_time > gols_adv
    if venceu:
        p["vitorias"] += 1
        if gols_jogador >= 2:
            feitos["vitorias_protagonista"] = feitos.get("vitorias_protagonista", 0) + 1
    else:
        feitos["derrotas"] = feitos.get("derrotas", 0) + 1
    av = p.setdefault("carreira", {})
    if p.get("carreira_fase", 0) == 3 and venceu and av.get("time3_parceiros"):
        av["time3_vitorias"] = av.get("time3_vitorias", 0) + 1
    if p.get("carreira_fase", 0) == 4 and venceu and gols_jogador >= 1:
        feitos["selecao_final_vencida"] = feitos.get("selecao_final_vencida", 0) + 1
    if p.get("carreira_fase", 0) == 5 and av.get("neo_clube"):
        # Liga Neo Egoista: gol e vitoria dao pontos rumo aos 23
        av["neo_pontos"] = av.get("neo_pontos", 0) + gols_jogador * 3 + (5 if venceu else 0)
    # COPA (fase 6): pontos alimentam o nivel do campeonato (Grupos -> ... -> FINAL -> campeao).
    # Vale pro Ego (23) e pro Burstuta 3: os dois sobem de nivel na Copa do mesmo jeito.
    if p.get("carreira_fase", 0) >= 6:
        antes = _copa_nivel(p)
        av["copa_pontos"] = av.get("copa_pontos", 0) + gols_jogador * 3 + (5 if venceu else 0)
        depois = _copa_nivel(p)
        if depois > antes:
            feitos["copa_nivel"] = depois
    if _eh_sideb(p):
        av["sideb_pontos"] = av.get("sideb_pontos", 0) + gols_jogador * 3 + (5 if venceu else 0)
        if venceu:
            feitos["sideb_vitorias"] = feitos.get("sideb_vitorias", 0) + 1
    # Side-B do mangá NÃO aparece no meio da carreira: só abre na Copa (fase 6), via /sideb.
    proposta_msg = ""
    xp = 30 + gols_jogador * 25 + (40 if venceu else 0) + (20 if flow_foi else 0)
    msg_nivel = _ganhar_xp(p, xp)
    # ranking (mangá): gol/vitoria reordenam o numero — quem fez, sobe
    _antes_rank = _numero_rank(p)
    _subir_ranking(p, gols_jogador * 3 + (5 if venceu else 0))
    if _numero_rank(p) < _antes_rank:
        msg_nivel += f"\n📈 Ranking do Blue Lock: **{_antes_rank} → {_numero_rank(p)}** (gol/vitória reordenam!)"
    # Anri observa: treinar/jogar muito chama a atencao dela
    msg_nivel += _checar_chamada_anri(p)
    p["stamina"] = 100
    flow_txt = "🌊 Flow!" if flow_foi else ""
    return eventos, gols_jogador, gols_time, gols_adv, ego_ativo, msg_nivel, venceu, flow_txt, proposta_msg


# ---------------- observacao: menus antes da partida ----------------
class ObservacaoSelect(Select):
    """/observar: pra cada jogador em campo, o que voce decide com ele.
    Guardada no seu jogador e realizada na proxima partida (/jogar)."""
    def __init__(self, uid: str, alvo_uid: str):
        super().__init__(placeholder="O que fazer com ele?",
            options=[discord.SelectOption(label=o["nome"], value=o["id"]) for o in OBS_OPCOES],
            min_values=1, max_values=1)
        self.uid = uid; self.alvo_uid = alvo_uid
    async def callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.uid:
            await interaction.response.send_message("Só o dono observa.", ephemeral=True); return
        mine = _get(self.uid)
        if mine is None:
            await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
        alvo = next((q for q in _outros_jogadores(mine) if str(q.get("uid") or "") == self.alvo_uid), None)
        if alvo is None:
            await interaction.response.send_message("Esse jogador nao esta mais nesta sessao.", ephemeral=False); return
        acao = self.values[0]
        _salvar_observacao(mine, alvo, acao)
        _salvar(self.uid, mine)
        try:
            tipo = "companheiro" if _mesmo_time(mine, alvo) else "rival"
            await interaction.response.send_message(
                f"👀 **{mine['nome']} observou {alvo['nome']}** ({tipo}): decidiu **{OBS_LABEL.get(acao, acao)}** pra ele. "
                f"Vale na proxima partida: `/jogar` realiza a sua observacao!", ephemeral=False)
        except Exception:
            pass

class ObservacaoView(View):
    def __init__(self, uid: str, alvos: list):
        super().__init__(timeout=180)
        for q in alvos[:5]:
            self.add_item(ObservacaoSelect(uid, str(q.get("uid") or "")))

class JogarButton(Button):
    def __init__(self, uid: str):
        super().__init__(label="⚽ Jogar partida", style=discord.ButtonStyle.success)
        self.uid = uid

    async def callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.uid:
            await interaction.response.send_message("Só o dono pode jogar.", ephemeral=True)
            return
        p = _get(self.uid)
        if p is None:
            await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False)
            return
        await interaction.response.defer(ephemeral=False)
        # --- partida REAL, publicada no feed (quem assistir ve os mesmos lances) ---
        _uid = str(self.uid)
        _PARTIDAS_AOVIVO.setdefault(_uid, {"lances": [], "inicio": time.time(), "fim": None, "resultado": None})
        p["treinos_desde_chamada"] = p.get("treinos_desde_chamada", 0) + 1
        eventos, gj, gt, ga, ego_usado, msg_nivel, venceu, flow_txt, proposta_msg = _simular_partida(p)
        _feed = _PARTIDAS_AOVIVO.setdefault(_uid, {"lances": [], "inicio": time.time(), "fim": None, "resultado": None})
        _feed["lances"] = list(eventos)
        _feed["fim"] = time.time()
        # --- NARRACAO AO VIVO do dono: lance a lance, editando a mensagem ---
        _placar = {"gj": 0, "gt": 0, "ga": 0}
        def _contar(_t):
            _gj2, _gt2, _ga2 = _contar_gol_lance(_t)
            _placar["gj"] += _gj2; _placar["gt"] += _gt2; _placar["ga"] += _ga2
            return _contar_gol_lance(_t)
        _msg_vivo = None
        try:
            _e0 = discord.Embed(
                title=f"🔴 AO VIVO: Partida 11x11 — {p['nome']} (camisa 9)",
                description=f"Estilo: **{ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']}** ({_bonus_texto(_bonus_estilo(p))}) • Arma: **{_arma_atual(p).get('nome','-')}**\nBola rolando... 🟢",
                color=discord.Color.blue())
            _msg_vivo = await interaction.followup.send(embed=_e0, ephemeral=False)
        except Exception:
            _msg_vivo = None
        if _msg_vivo is not None:
            _vistos = []
            for _t in eventos:
                _contar(_t)
                _vistos.append(_t)
                _ea = discord.Embed(
                    title=f"🔴 AO VIVO: Partida 11x11 — {p['nome']} (camisa 9)",
                    description=(f"Estilo: **{ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']}** ({_bonus_texto(_bonus_estilo(p))}) • Arma: **{_arma_atual(p).get('nome','-')}**\n"
                                 f"Placar parcial: seu time **{_placar['gt']} × {_placar['ga']}** adversário — você fez **{_placar['gj']} gol(is)**"),
                    color=discord.Color.blue())
                _ea.add_field(name="Lances (ao vivo)", value="\n".join(_vistos[-8:]), inline=False)
                try:
                    await _msg_vivo.edit(embed=_ea)
                except Exception:
                    break
                await asyncio.sleep(JOGAR_DELAY)
        _msg_vivo_ref = _msg_vivo
        _salvar(self.uid, p)
        # monta a foto final (placar/notas/resultados) pro /assistir rever depois
        _colega_melhor = random.choice(NOMES_COMPANHEIROS); _rival_melhor = random.choice(NOMES_ADVERSARIOS)
        _notas = {p["nome"]: 6.0, _colega_melhor: 6.0, _rival_melhor: 6.0}
        for _txt in eventos:
            _chave, _delta = _classificar_lance(_txt)
            if _chave == "gol": _notas[p["nome"]] = min(10.0, _notas[p["nome"]] + _delta)
            elif _chave in ("defendido", "cortado", "interceptado"): _notas[p["nome"]] = max(6.0, _notas[p["nome"]] + _delta)
            else: _notas[p["nome"]] = min(10.0, max(6.0, _notas[p["nome"]] + _delta))
            if _chave == "gol": _notas[_colega_melhor] = min(10.0, _notas[_colega_melhor] + 0.3)
        _gols_colega = max(0, (gt - gj) - ga) if False else random.randint(0, max(0, gt - gj))
        _gols_rival = ga
        if _gols_colega: _notas[_colega_melhor] = min(10.0, _notas[_colega_melhor] + _gols_colega * 0.8)
        if _gols_rival: _notas[_rival_melhor] = min(10.0, _notas[_rival_melhor] + _gols_rival * 0.8)
        _foto = {"nome": p["nome"], "gols_j": gj, "gols_t": gt, "gols_adv": ga,
                 "nota": _notas[p["nome"]], "notas": dict(_notas), "melhor": None,
                 "lances": list(eventos)}
        _foto["melhor"] = _decidir_melhor_feed(_foto, p["nome"], _colega_melhor, _rival_melhor)
        _foto["minuto"] = 90; _foto["texto"] = eventos[-1] if eventos else ""
        _feed["resultado"] = _foto
        _ULTIMA_PARTIDA[_uid] = _foto
        resultado = "🏆 **VITÓRIA!**" if venceu else ("🤝 **EMPATE**" if gt == ga else "😖 **DERROTA**")
        outros_txt = ""
        _outros = _outros_jogadores(p)
        _cole = [q['nome'] for q in _outros if _mesmo_time(p, q)]
        _riv = [q['nome'] for q in _outros if not _mesmo_time(p, q)]
        for _q in _outros:
            if _mesmo_time(p, _q):
                outros_txt += f"\n⚗️ Química com {_q['nome']}: {_quimica_de(p, _q)}/100" + (" 🔥" if _quimica_de(p, _q) >= 80 else "")
        _obs = _obs_map(p)
        _obs_txt = ""
        for _q in _outros:
            _a = _obs.get(str(_q.get("uid") or "")) or ""
            if _a:
                _obs_txt += f"\n👀 Você observou {_q['nome']}: **{_a}**"
        outros_txt += _obs_txt
        if _cole: outros_txt += f"\n🤝 Companheiros em campo: {', '.join(_cole)}"
        if _riv: outros_txt += f"\n⚔️ Rivais em campo: {', '.join(_riv)}"
        e = discord.Embed(
            title=f"Partida 11x11 — {p['nome']} (camisa 9)",
            description=(
                f"Estilo: **{ESTILOS.get(p.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']}** ({_bonus_texto(_bonus_estilo(p))}) • Arma: **{_arma_atual(p).get('nome','-')}**\n"
                f"Seu time **{gt} × {ga}** adversário\n{resultado}\n"
                f"Você fez **{gj} gol(is)**" + (" 🔥 **EGO ATIVO**" if ego_usado else "") + (f" {flow_txt}" if flow_txt else "") + outros_txt + f"\n{msg_nivel}"
            ),
            color=discord.Color.green() if venceu else discord.Color.red(),
        )
        e.add_field(name="Lances", value="\n".join(eventos[-8:]) or "Sem lances.", inline=False)
        if _msg_vivo_ref is not None:
            try:
                await _msg_vivo_ref.edit(embed=e)
            except Exception:
                await interaction.followup.send(embed=e, ephemeral=False)
        else:
            await interaction.followup.send(embed=e, ephemeral=False)


class JogarView(View):
    def __init__(self, uid: str):
        super().__init__(timeout=120)
        self.add_item(JogarButton(uid))


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="jogar", description="Jogar uma partida 11x11 ao vivo (você é o 9)")
async def jogar(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False)
        return
    ego_txt = "🔥 EGO liberado — ativa na partida!" if p.get("ego") else "Treine até o nível 6 pra liberar o EGO."
    outros = _outros_jogadores(p)
    if outros and not _obs_map(p):
        _obs = _obs_map(p)
        _lista = "\n".join(
            f"• **{q['nome']}** ({'companheiro' if _mesmo_time(p, q) else 'rival'}"
            f"{(', químico ' + str(_quimica_de(p, q)) + '/100') if _quimica_de(p, q) else ''}"
            f"{(' — já decidiu: ' + _obs.get(str(q.get('uid') or ''), '')) if _obs.get(str(q.get('uid') or '')) else ''})"
            for q in outros[:10]
        )
        await interaction.response.send_message(
            f"👀 **Observação pré-partida** — olhe quem está em campo e decida com cada um "
            f"(passar / ignorar / rivalizar). Vale pra ESTA partida:\n{_lista}\n"
            f"Use os menus abaixo, decida, e use `/jogar` de novo pra apitar! {ego_txt}",
            view=ObservacaoView(str(interaction.user.id), outros[:5]), ephemeral=False
        )
        return
    await interaction.response.send_message(
        f"Pronto pra partida? {ego_txt}", view=JogarView(str(interaction.user.id)), ephemeral=False
    )


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="observar", description="Olhe quem está em campo e decida: passar, ignorar ou rivalizar")
async def observar(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    outros = _outros_jogadores(p)
    if not outros:
        await interaction.response.send_message(
            "👀 Ninguém mais nesta sessão ainda — convide amigos pra `/comecar` e depois observe quem tá em campo aqui.", ephemeral=False); return
    _obs = _obs_map(p)
    _lista = "\n".join(
        f"• **{q['nome']}** ({'companheiro' if _mesmo_time(p, q) else 'rival'}"
        f"{(' — químico ' + str(_quimica_de(p, q)) + '/100') if _quimica_de(p, q) else ''}"
        f"{(' — já decidiu: ' + _obs.get(str(q.get('uid') or ''), '')) if _obs.get(str(q.get('uid') or '')) else ''})"
        for q in outros[:10]
    )
    await interaction.response.send_message(
        f"👀 **Observação** — decida com cada jogador em campo (passar pra ele / ignorar / rivalizar). "
        f"A partida (`/jogar`) realiza a sua decisão:\n{_lista}",
        view=ObservacaoView(str(interaction.user.id), outros[:5]), ephemeral=False)


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="tutorial", description="Como jogar o Blue Lock: passo a passo do zero ao nº1")
async def tutorial(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    e = discord.Embed(
        title="⚽ Como jogar — Blue Lock",
        description=(
            "Bem-vindo, egoísta! Você é um atacante solo numa seleção de 11x11. "
            "Seu objetivo: evoluir, criar seu estilo e virar o nº1.\n\n"
            "**1. Comece** — `/comecar` cria seu jogador (1x só).\n"
            "**2. Treine** — `/treinar` sobe um atributo (+1 a +3) e dá XP. Treino também conta pro seu crescimento: o bot observa o que você faz, não só o nível.\n"
            "**3. Escolha seu estilo (esse tem %)** — estilo é o *tipo* de jogo/finalização, com bônus em %: de primeira (+15% chute/+10% precisão), colocada (+25% precisão), potência (+30% chute), vôlei, cabeça, **driblador** (+30% drible), **velocista** (+30% velocidade), **passador** (+30% passe), **defensivo** (adversário faz menos gol) e **completo** (+10% em tudo). `/arma` mostra os % de cada um.\n"
            "**3b. Crie sua ARMA (essa NÃO tem %)** — arma é só nome/recebe/bate pra narração: `/arma-propria nome:Chute de Voleio recebe:de voleio bate:de primeira`. Sem porcentagem nenhuma — % é só do estilo. Trocar o estilo não apaga sua arma, e trocar a arma não muda seu estilo!\n"
            "**4. Jogue** — `/jogar` abre a partida ao vivo, minuto a minuto. Você é o camisa 9. Gols, Flow e vitória dão XP.\n"
            "**5. Flow** 🌊 — boas ações seguidas (gol, passe certo, drible) sobem sua fluidez. Em Flow, seus chutes ganham bônus.\n"
            "**6. EGO** 🔥 — no **nível 6**, `/ego` libera o modo EGO: bônus de gol e chance de decidir nos acréscimos.\n"
            "**7. Evolua até o nível 20** — cada nível sobe +1 em tudo. `/perfil` mostra nível, atributos, arma, Flow e gols.\n"
            "**8. Siga a carreira Blue Lock** — `/carreira` mostra sua fase: **Pique-Pega** (Oni Pretend: fuja do pegador 3x com `/piquepega`) → **Primeira Seleção** (times V/W/X/Y/Z, vença 3) → **100 Gols** → **Time de 3** (`/time3`, 2 parceiros + 3 vitórias) → **Seleção Final vs Mundo/U-20** → **Liga Neo Egoísta** (`/clube`: Bastard München, Barcha, Manshine, Ubers ou PXG; faça 30 pontos) → **Copa do Mundo U-20**. 🃏 E se cair, tem o **Wild Card** (`/wildcard`): a segunda chance secreta — só 1 eliminado sobrevive, igual ao Kunigami!\n"
            "**9. Side-B do Buratsuta** 🐍 — igual ao mangá, ele **só existe no fim**: quando a Liga Neo Egoísta acaba e começa a **Copa do Mundo U-20**. O Buratsuta fez um acordo com o Ego (aprovou o orçamento da Blue Lock TV em troca de escolher as vagas finais dos 26 do Japão: Sae já tem uma, e **2 vagas vão pro Side-B**). Na fase de grupos da Copa, com `/sideb` você entra na seletiva com 301 jogadores: primeiro a **Bird Cage** (roubar a bola da jaula em 136 segundos — só 3 duplas passam), depois o **Taboo Game** (**proibido de usar sua estatística mais forte** — igual ao Nagi, cujo domínio era o ponto forte dele, então foi proibido de dominar; no jogo, seu melhor atributo é ignorado no cálculo). Passou? Você vira **Buratsuta 3** e entra nos 26 do Japão — o Ego jura que NÃO vai te escalar, mas a vaga é sua! E você entrega o controle da sua carreira pro Buratsuta. Como o mangá ainda tá avançando, a Copa **não acaba** na Bird Cage/Taboo: depois disso você **treina (`/treinar`) e joga (`/jogar`) pra subir de nível** na Copa (Grupos → 16 avos → oitavas → quartas → semi → final; depois é defender o título).\n"
            "**9b. Assista outros times** 📺 — com `/assistir` você vê **AO VIVO, lance a lance** (narração em tempo real, placar parcial, **nota de 6,0 a 10,0** subindo/descendo por lance e o **melhor da partida** no fim) a partida de outro jogador desta sessão, com a arma e o estilo dele. Útil enquanto a sua partida não rola ou já rolou: observe o rival, o companheiro... e entre pra próxima rodada sabendo o que te espera.\n"

            "**9c. Observação e química** 👀⚗️ — antes de jogar, **observe quem tá em campo** com `/observar` (ou no próprio `/jogar`): pra cada jogador você decide **passar pra ele**, **ignorar** ou **rivalizar** — e a partida realiza isso (tabela com ele, sem lance com ignorado, duelo direto com rivalizado). A química (0 a 100) sobe com tabela/assistência; 80+ é **reação química** na narração. `/quimica @Jogador` mostra a química com ele. (Não tem no mangá — ideia do Brian.)\n"
            "**10. Encontre outros jogadores** — quem mais está jogando aparece na sua partida: **mesmo time** (mesma fase/lado, ou mesmo clube na Liga Neo) vira **companheiro** — tabela, assistência nomeada e gol com ajuda dele. **Time diferente** vira **rival direto** — intercepta seu passe/chute, ganha ou perde o mano a mano no drible. Você vê os nomes no resultado da partida!\n"
            "**11. Racha com os outros** — `/ranking` mostra quem fez mais gols. `/reset` apaga e recomeça do zero.\n\n"
            "⚠️ **Segredo do Blue Lock:** algumas coisas só despertam quando seu jeito de jogar evolui — o bot percebe sozinho pelo que você faz em campo. Não tem lista em menu nenhum: quando despertar, você vai saber."
            + ("\n\n✅ Você já tem jogador! `/perfil` pra ver, `/treinar` pra evoluir." if p else "\n\n👉 Comece agora com `/comecar`.")
        ),
        color=discord.Color.blue(),
    )
    await interaction.response.send_message(embed=e, ephemeral=False)


CLUBES_NEO = [
    {"id": "bastard", "nome": "Bastard München (Alemanha)", "desc": "Foco em técnica e ego. Mestre: Noa."},
    {"id": "barcha", "nome": "FC Barcha (Espanha)", "desc": "Domínio de bola e drible. Mestre: Lavinho."},
    {"id": "manshine", "nome": "Manshine City (Inglaterra)", "desc": "Físico e velocidade. Mestre: Chris Prince."},
    {"id": "ubers", "nome": "Ubers (Itália)", "desc": "Defesa sólida e contra-ataque. Mestre: Barou."},
    {"id": "pxg", "nome": "Paris X Gen (França)", "desc": "Velocidade e talento bruto. Mestre: Loki."},
]

def _progresso_fase(p: dict) -> str:
    idx = int(p.get("carreira_fase", 0)); f = p.get("feitos", {}); av = p.get("carreira", {})
    if idx == 0: return f"Fugas no Pique-Pega: {f.get('pique_fugas',0)}/3 (não termine como o pegador!)"
    if idx == 1: return f"Vitórias: {p.get('vitorias',0)}/3 pra passar da Primeira Seleção"
    if idx == 2: return f"Gols na carreira: {p.get('gols',0)}/100"
    if idx == 3:
        par = ", ".join(av.get("time3_parceiros") or []) or "nenhum parceiro ainda"
        return f"Time de 3: parceiros ({par}) • vitórias no torneio: {av.get('time3_vitorias',0)}/3"
    if idx == 4: return "Vença a Seleção U-20 fazendo gol pra ir pra Liga Neo Egoísta"
    if idx == 5:
        clube = av.get("neo_clube") or "sem clube ainda — use `/clube`"
        return f"Liga Neo Egoísta: clube ({clube}) • pontos: {av.get('neo_pontos',0)}/30"
    nv = _copa_nivel(p); pts = av.get("copa_pontos", 0) + av.get("sideb_pontos", 0)
    falta = COPA_NIVEL_OBJETIVO - (pts % COPA_NIVEL_OBJETIVO)
    return (f"Copa do Mundo U-20 — **Nível {nv}: {_copa_nome_nivel(nv)}** "
            f"(pontos: {pts}; faltam {falta} pro próximo nível). Treine (`/treinar`), jogue (`/jogar`) e assista outros times (`/assistir`) enquanto a sua partida não rola. A Copa não acaba: depois da final é defender o título.")

def _progresso_lado(p: dict) -> str:
    av = p.get("carreira") or {}
    if _eh_sideb(p):
        return (f"Lado: {_texto_lado(p)} — você é um dos 26 do Japão U-20 pelo Buratsuta! "
                f"Na Copa você sobe de nível igual aos outros (agora: {_copa_nome_nivel(_copa_nivel(p))}). "
                f"Treine, jogue e use `/assistir` pra ver as partidas dos outros times enquanto a sua não rola.")
    if int(p.get("carreira_fase", 0)) >= 6:
        etapa = av.get("sideb_etapa", "")
        if etapa == "birdcage":
            return "🐍 **Side-B:** Bird Cage rodada — você é um dos pássaros! Use `/sideb` pro Taboo Game."
        if etapa == "taboo":
            tabu = av.get("sideb_tabu", "")
            tattr = av.get("sideb_tabu_attr", "")
            txt_attr = f" — sua melhor estatística (**{NOME_ATTR.get(tattr, tattr)}**) foi tirada" if tattr else ""
            return f"🐍 **Side-B:** você passou da Bird Cage! Agora o **Taboo Game** — proibido: {tabu}{txt_attr}. Use `/sideb`."
        return "🐍 **Side-B ABERTO!** Na Copa, o Buratsuta escolhe 2 vagas dos 26 do Japão entre 301 jogadores. Entre com `/sideb`!"
    return f"Lado: {_texto_lado(p)} — o Side-B do Buratsuta só abre na Copa do Mundo (fim da Liga Neo Egoísta)."

@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="carreira", description="Ver a fase atual da sua carreira Blue Lock")
async def carreira(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    idx = int(p.get("carreira_fase", 0)); fase = _fase_atual(p)
    mapa = "\n".join(
        ("✅" if i < idx else ("👉" if i == idx else "🔒") + f" **{f2['nome']}** — {f2['desc']}")
        for i, f2 in enumerate(FASES_CARREIRA)
    )
    e = discord.Embed(
        title=f"🏁 Carreira — {p['nome']}",
        description=f"**Fase atual: {fase['nome']}**\n{_progresso_fase(p)}\n{_progresso_lado(p)}\n\n{mapa}",
        color=discord.Color.blue(),
    )
    await interaction.response.send_message(embed=e, ephemeral=False)


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="piquepega", description="Pique-Pega (Oni Pretend): fuja do pegador com a bola por 136s (velocidade/drible)")
async def piquepega(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    await interaction.response.defer(ephemeral=False)
    fugitivo = random.choice(["o pegador (um zagueiro qualquer)", "o oni de plantão", "o menino da bola presa", "um meio-campo rápido"])
    chance = 0.35 + (_atributo_efetivo(p, "Velocidade") - 10) * 0.02 + (_atributo_efetivo(p, "Drible") - 10) * 0.015 + _bonus_habilidades(p).get("gol_pct", 0) * 0.01
    chance = max(0.15, min(0.85, chance))
    if random.random() < chance:
        p.setdefault("feitos", {})["pique_fugas"] = p["feitos"].get("pique_fugas", 0) + 1
        msg_xp = _ganhar_xp(p, 45)
        _salvar(interaction.user.id, p)
        await interaction.followup.send(
            f"🏃 **Fugiu!** Você escapou do {fugitivo} com a bola por 136 segundos e NÃO terminou como pegador! +45 XP{msg_xp}\nProgresso: {_progresso_fase(p)}",
            ephemeral=False)
    else:
        _ganhar_xp(p, 10)
        _salvar(interaction.user.id, p)
        await interaction.followup.send(
            f"😮‍💨 O {fugitivo} te pegou com a bola... você terminou como o pegador! Treine Velocidade/Drible com `/treinar` e tenta fugir de novo.",
            ephemeral=False)


class Time3Select(Select):
    def __init__(self, uid: str):
        super().__init__(placeholder="Escolha seus 2 parceiros", max_values=2, min_values=2,
            options=[discord.SelectOption(label=par["nome"], value=par["id"], description=_bonus_texto(par["bonus"])) for par in PARCEIROS_TIME3])
        self.uid = uid
    async def callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.uid:
            await interaction.response.send_message("Só o dono monta o time.", ephemeral=True); return
        p = _get(self.uid)
        if p is None:
            await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
        p.setdefault("carreira", {})["time3_parceiros"] = list(self.values)
        nomes = ", ".join(par["nome"] for par in PARCEIROS_TIME3 if par["id"] in self.values)
        _salvar(self.uid, p)
        await interaction.response.send_message(f"👥 **Time de 3 montado:** você + {nomes}! Agora vença 3 partidas com `/jogar` (ou `/time3` de novo).", ephemeral=False)

class Time3View(View):
    def __init__(self, uid: str):
        super().__init__(timeout=60); self.add_item(Time3Select(uid))

@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="time3", description="Escolher 2 parceiros pro Time de 3 (fase final da carreira)")
async def time3(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    await interaction.response.send_message(
        "Escolha **2 parceiros** pro seu Time de 3 (o bônus deles vale nos lances):",
        view=Time3View(str(interaction.user.id)), ephemeral=False)


class ClubeSelect(Select):
    def __init__(self, uid: str):
        super().__init__(placeholder="Escolha seu clube europeu U-20",
            options=[discord.SelectOption(label=c["nome"], value=c["id"], description=c["desc"]) for c in CLUBES_NEO])
        self.uid = uid
    async def callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.uid:
            await interaction.response.send_message("Só o dono escolhe o clube.", ephemeral=True); return
        p = _get(self.uid)
        if p is None:
            await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
        p.setdefault("carreira", {})["neo_clube"] = self.values[0]
        clube = next(c for c in CLUBES_NEO if c["id"] == self.values[0])
        _salvar(self.uid, p)
        await interaction.response.send_message(f"🌍 **Você escolheu {clube['nome']}!** {clube['desc']} Agora faça pontos na Liga Neo Egoísta jogando com `/jogar` (30 pontos = convocado pros 23).", ephemeral=False)

class ClubeView(View):
    def __init__(self, uid: str):
        super().__init__(timeout=60); self.add_item(ClubeSelect(uid))

@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="clube", description="Escolher seu clube europeu na Liga Neo Egoísta (fase 6)")
async def clube(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    await interaction.response.send_message(
        "Qual clube U-20 europeu você vai treinar na **Liga Neo Egoísta**?",
        view=ClubeView(str(interaction.user.id)), ephemeral=False)


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="wildcard", description="Wild Card: segunda chance secreta de quem foi eliminado (só 1 sobrevive)")
async def wildcard(interaction: discord.Interaction):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    await interaction.response.defer(ephemeral=False)
    chance = 0.25 + (_media(p) - 10) * 0.015 + _bonus_habilidades(p).get("gol_pct", 0) * 0.008
    chance = max(0.10, min(0.70, chance))
    if random.random() < chance:
        p.setdefault("feitos", {})["wildcard_vencido"] = p["feitos"].get("wildcard_vencido", 0) + 1
        msg_xp = _ganhar_xp(p, 80)
        _salvar(interaction.user.id, p)
        await interaction.followup.send(
            f"🃏 **WILD CARD VENCIDO!** De todos os eliminados, só VOCÊ ficou de pé — igual ao Kunigami! Segunda chance garantida. +80 XP{msg_xp}",
            ephemeral=False)
    else:
        _ganhar_xp(p, 15); _salvar(interaction.user.id, p)
        await interaction.followup.send(
            "🃏 O Wild Card te engoliu dessa vez... Treine mais (`/treinar`, `/jogar`) e tente a segunda chance de novo.",
            ephemeral=False)


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="sideb", description="Side-B do Buratsuta (só na Copa U-20): Bird Cage, depois Taboo Game")
async def sideb(interaction: discord.Interaction):
    """Side-B fiel ao mangá (caps. 311/327): só durante a fase de grupos da Copa do
    Mundo U-20. Buratsuta escolhe 2 dos 26 do Japão (Sae já tem a 3ª vaga). 301
    jogadores disputam: Bird Cage (136s sem deixar roubar; só 3 duplas passam) e
    Taboo Game (proibido de fazer uma ação). Vencer = Buratsuta 3, nos 26 do Japão.
    O Ego jura que não escala os vencedores."""
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    av = p.setdefault("carreira", {}); f = p.setdefault("feitos", {})
    if _eh_sideb(p):
        await interaction.response.send_message(
            f"🐍 **Você é Buratsuta 3!** Um dos 26 do Japão U-20 pelo Side-B do Buratsuta. "
            f"O Ego jurou que não vai te escalar... mas a vaga é sua. Pontos na Copa: {av.get('sideb_pontos',0)}. "
            f"Brilhe com `/jogar` e prove que ele está errado!", ephemeral=False); return
    if int(p.get("carreira_fase", 0)) < 6:
        await interaction.response.send_message(
            "🐍 O Side-B ainda nem existe... No mangá, o Buratsuta só monta a seleção dele "
            "**no fim**, durante a fase de grupos da **Copa do Mundo U-20** — depois que a Liga Neo Egoísta "
            "acaba e o Ego fecha os 23. Termine a Liga Neo (`/carreira`) e volte aqui na Copa.", ephemeral=False); return
    etapa = av.get("sideb_etapa", "")
    if etapa == "":
        # BIRD CAGE: 301 jogadores, 25 times (um de 13). Voce e um parceiro viram os
        # "passaros"; a jaula passa a bola por 136s. Se os passaros roubarem, passam.
        # So as 3 primeiras duplas passam (cap. 311/327).
        vel = _atributo_efetivo(p, "Velocidade"); inst = _atributo_efetivo(p, "Instinto")
        chance = 0.42 + (vel - 10) * 0.02 + (inst - 10) * 0.015 + _bonus_habilidades(p).get("gol_pct", 0) * 0.005
        chance = max(0.12, min(0.82, chance))  # só 3 duplas de 301 passam: tem que ser difícil
        parceiro = random.choice(["Kira Ryosuke", "Haneru Shindo", "Nishioka", "Mizuki", "Pondemizu"])
        if random.random() < chance:
            av["sideb_etapa"] = "taboo"
            tabu_attr = _atributo_mais_forte(p)
            av["sideb_tabu_attr"] = tabu_attr
            tabu = TABU_POR_ATRIBUTO.get(tabu_attr, "dominar a bola")
            av["sideb_tabu"] = tabu
            f["sideb_birdcage_venceu"] = f.get("sideb_birdcage_venceu", 0) + 1
            _salvar(interaction.user.id, p)
            await interaction.response.send_message(
                f"🐍 **BIRD CAGE VENCIDA!** De 301 jogadores, vocês foram uma das **3 primeiras duplas** "
                f"a roubar a bola da jaula em 136 segundos (você + {parceiro})! Agora a segunda etapa: o **Taboo Game** — "
                f"times de 6 disputam torneio, e o Buratsuta tirou sua melhor estatística: você está **PROIBIDO de {tabu}** "
                f"(**{NOME_ATTR[tabu_attr]}** — sua maior estatística, ignorada no Taboo Game; igual ao Nagi, cujo domínio era o forte dele e foi proibido). "
                f"Use `/sideb` de novo pra jogar o Taboo Game.", ephemeral=False); return
        _ganhar_xp(p, 10); _salvar(interaction.user.id, p)
        await interaction.response.send_message(
            f"🐍 A jaula segurou a bola por 136 segundos... você e {parceiro} não conseguiram roubar dessa vez. "
            f"Só **3 duplas** passam entre 301 jogadores. Treine Velocidade/Instinto com `/treinar` e tente a Bird Cage de novo com `/sideb`.", ephemeral=False); return
    if etapa == "taboo":
        # TABOO GAME: torneio de times de 6 com a sua MELHOR estatistica proibida.
        # A chance sai de _chance_gol_taboo (atributo mais forte zerado no calculo).
        chance = _chance_gol_taboo(p, bool(p.get("ego"))) / 100
        chance = max(0.08, min(0.65, chance + 0.10))
        tabu_attr = _tabu_atributo(p)
        tabu = av.get("sideb_tabu") or TABU_POR_ATRIBUTO.get(tabu_attr, "dominar a bola")
        if random.random() < chance:
            av["lado"] = "sideb"; av["sideb_etapa"] = "buratsuta3"; av["sideb_tabu"] = ""; av["sideb_tabu_attr"] = ""
            f["sideb_venceu"] = f.get("sideb_venceu", 0) + 1
            msg_xp = _ganhar_xp(p, 100); _salvar(interaction.user.id, p)
            await interaction.response.send_message(
                f"🐍🏆 **TABOO GAME VENCIDO — VOCÊ É BURATSUTA 3!** Mesmo sem **{NOME_ATTR[tabu_attr]}** (sua melhor estatística, proibida de {tabu}), você brilhou no torneio de 6! "
                f"O Buratsuta te escolheu: você entra nos **26 do Japão U-20** na Copa do Mundo (com Sae Itoshi, a outra vaga do Buratsuta). "
                f"O Ego jurou que NÃO vai te escalar, mas a vaga é sua — e você entregou o controle da carreira pro Buratsuta. "
                f"Prove que o Ego está errado jogando a Copa com `/jogar`! +100 XP{msg_xp}", ephemeral=False); return
        _ganhar_xp(p, 15); _salvar(interaction.user.id, p)
        await interaction.response.send_message(
            f"🐍 O Taboo Game te pegou: sem **{NOME_ATTR[tabu_attr]}** (proibido de {tabu}), seu time caiu no torneio... "
            f"Treine (`/treinar`), monte sua arma e tente de novo com `/sideb`.", ephemeral=False); return
    await interaction.response.send_message("🐍 Side-B: use `/sideb` pra disputar a seletiva do Buratsuta.", ephemeral=False)


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="assistir", description="Assistir partidas REAIS de outros jogadores (ao vivo ou replay da última)")
async def assistir(interaction: discord.Interaction):
    """Narração EM TEMPO REAL com NOTAS: placar parcial, nota do jogador assistido
    (6,0-10,0, sobe/desce por lance) e, no apito final, o MELHOR DA PARTIDA
    (pode ser ele, um companheiro ou um adversário) com sua nota."""
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    outros = _outros_jogadores(p)
    if not outros:
        await interaction.response.send_message(
            "📺 Nenhum outro jogador nesta sessão pra assistir ainda. Convide amigos pra usar `/comecar` — "
            "quando tiver gente jogando, as partidas deles aparecem aqui AO VIVO, com nota e melhor da partida. "
            "Enquanto isso, treine com `/treinar` e jogue com `/jogar`.", ephemeral=False); return
    # igual ao Blue Lock da vida real: quem esta AO VIVO jogando e assistivel;
    # sem ninguem ao vivo, da pra rever a ULTIMA partida real de outro jogador.
    ao_vivo = [q for q in outros if str(q.get("uid") or "") in _PARTIDAS_AOVIVO]
    if ao_vivo:
        alvo = random.choice(ao_vivo)
        uid_alvo = str(alvo.get("uid") or "")
        feed = _PARTIDAS_AOVIVO.get(uid_alvo) or {}
        foto_replay = _ULTIMA_PARTIDA.get(uid_alvo)
    else:
        com_replay = [q for q in outros if str(q.get("uid") or "") in _ULTIMA_PARTIDA]
        if not com_replay:
            await interaction.response.send_message(
                "📺 Ninguém jogando ao vivo agora, e nenhum outro jogador tem uma partida pra rever ainda. "
                "Quando um amigo clicar em `/jogar`, a partida dele aparece aqui — ao vivo enquanto ele joga, "
                "e pra rever depois. Enquanto isso, jogue você: com `/jogar` sua partida vira assistível pros outros!", ephemeral=False); return
        alvo = random.choice(com_replay)
        uid_alvo = str(alvo.get("uid") or "")
        feed = {}
        foto_replay = _ULTIMA_PARTIDA.get(uid_alvo)
    estilo_nome = ESTILOS.get(alvo.get('arma_estilo','equilibrada'), ESTILOS['equilibrada'])['nome']
    def _embed(foto, fim=False):
        nota = foto["nota"] if "nota" in foto else foto["notas"].get(alvo["nome"], 6.0)
        linhas_notas = "\n".join(
            f"⭐ **{n}**: {_nota_formatar(v)}" + (" ← você assistiu" if n == alvo["nome"] else "")
            for n, v in sorted(foto["notas"].items(), key=lambda kv: -kv[1])
        ) or "Sem notas ainda."
        desc = (f"Estilo de {alvo['nome']}: **{estilo_nome}** ({_bonus_texto(_bonus_estilo(alvo))}) • Arma: **{_arma_atual(alvo).get('nome','-')}**\n"
                f"Placar parcial: **{foto['gols_t']} × {foto['gols_adv']}** ...\n"
                f"{alvo['nome']} fez **{foto['gols_j']} gol(is)** — nota parcial: **{_nota_formatar(nota)}** ({_nota_rotulo(nota)})")
        if fim:
            melhor = foto.get("melhor") or (alvo["nome"], "jogador assistido")
            nota_melhor = foto["notas"].get(melhor[0], nota)
            desc = (f"Estilo de {alvo['nome']}: **{estilo_nome}** ({_bonus_texto(_bonus_estilo(alvo))}) • Arma: **{_arma_atual(alvo).get('nome','-')}**\n"
                    f"Placar final: **{foto['gols_t']} × {foto['gols_adv']}**\n"
                    f"**Nota de {alvo['nome']}: {_nota_formatar(nota)}** ({_nota_rotulo(nota)})\n"
                    f"🏆 **Melhor da partida: {melhor[0]}** ({melhor[1]}) — nota **{_nota_formatar(nota_melhor)}**")
        e = discord.Embed(
            title=(f"📺 Apito final (replay): {alvo['nome']}" if (fim and not ao_vivo) else (f"📺 Apito final: {alvo['nome']}" if fim else f"🔴 AO VIVO: {alvo['nome']}")),
            description=desc,
            color=discord.Color.green() if fim else discord.Color.blue(),
        )
        e.add_field(name="Notas em campo", value=linhas_notas, inline=False)
        return e
    foto0 = {"gols_j": 0, "gols_t": 0, "gols_adv": 0, "nota": 6.0, "melhor": None,
             "notas": {alvo["nome"]: 6.0}}
    e = _embed(foto0)
    e.add_field(name="Lances dele (ao vivo)", value="Bola rolando... 🟢", inline=False)
    await interaction.response.defer(ephemeral=False)
    msg = await interaction.followup.send(embed=e, ephemeral=False)
    lances = []
    foto_final = foto0
    # PARTIDA REAL: os lances que o dono publicou no feed ao clicar em /jogar.
    # /assistir apenas ASSISTE (e narra com o placar parcial) — nunca inventa partida.
    if feed.get("lances"):
        _colega_melhor_feed = random.choice(NOMES_COMPANHEIROS); _rival_melhor_feed = random.choice(NOMES_ADVERSARIOS)
        _n = {alvo["nome"]: 6.0, _colega_melhor_feed: 6.0, _rival_melhor_feed: 6.0}
        _gj = _gt = _ga = 0
        # placar parcial: conta gols a medida que os lances reais aparecem (mesmo criterio do /jogar)
        for _txt in feed["lances"]:
            _chave, _delta = _classificar_lance(_txt)
            _n[alvo["nome"]] = max(6.0, min(10.0, _n[alvo["nome"]] + _delta))
            _gj2, _gt2, _ga2 = _contar_gol_lance(_txt)
            _gj += _gj2; _gt += _gt2; _ga += _ga2
            if _gt2 and _gj2 == 0:
                _n[_colega_melhor_feed] = min(10.0, _n[_colega_melhor_feed] + 0.3)
            lances.append(_txt)
            foto = {"gols_j": _gj, "gols_t": _gt, "gols_adv": _ga,
                    "nota": _n[alvo["nome"]], "notas": dict(_n), "texto": _txt}
            # placar parcial do time/adversario vem do lance real do dono quando possivel;
            # aqui so acompanhamos os gols DELE (o resto fica no apito final via _ULTIMA_PARTIDA)
            foto_final = foto
            e = _embed(foto)
            e.add_field(name="Lances dele (ao vivo)", value="\n".join(lances[-8:]), inline=False)
            try:
                await msg.edit(embed=e)
            except Exception:
                pass
            await asyncio.sleep(ASSISTIR_DELAY)
        foto_final = _PARTIDAS_AOVIVO.get(uid_alvo, {}).get("resultado") or _ULTIMA_PARTIDA.get(uid_alvo) or foto_final
    elif foto_replay:
        # replay da ULTIMA partida real dele (ele ja terminou de jogar)
        for _txt in foto_replay.get("lances", []):
            lances.append(_txt)
            foto = {"gols_j": foto_replay["gols_j"], "gols_t": foto_replay["gols_t"], "gols_adv": foto_replay["gols_adv"],
                    "nota": foto_replay["nota"], "notas": dict(foto_replay["notas"]), "texto": _txt}
            foto_final = foto
            e = _embed(foto)
            e.add_field(name="Lances dele (ao vivo)", value="\n".join(lances[-8:]), inline=False)
            try:
                await msg.edit(embed=e)
            except Exception:
                pass
            await asyncio.sleep(ASSISTIR_DELAY)
        foto_final = foto_replay
    e = _embed(foto_final, fim=True)
    e.add_field(name="Lances dele (ao vivo)", value="\n".join(lances[-8:]) or "Sem lances.", inline=False)
    try:
        await msg.edit(embed=e)
    except Exception:
        pass


# ---------------- posicao: pedra-papel-tesoura (mangá: Time Z, Isagi venceu) ----------------
POSICOES = [
    {"id": "atacante", "nome": "Atacante (centroavante)", "bonus": {"Chute": 10, "Finalizacao": 10}, "desc": "Camisa 9: finalizar é o seu trabalho."},
    {"id": "segundo_atacante", "nome": "Segundo atacante", "bonus": {"Chute": 5, "Instinto": 10, "Drible": 5}, "desc": "Atrás do 9, armando e finalizando."},
    {"id": "meia", "nome": "Meia (armador)", "bonus": {"Passe": 15, "Instinto": 10}, "desc": "O cérebro: distribui e cria."},
    {"id": "ponta", "nome": "Ponta (beirada)", "bonus": {"Velocidade": 15, "Drible": 10}, "desc": "Velocidade e drible pela beirada."},
    {"id": "volante", "nome": "Volante", "bonus": {"Instinto": 10, "Passe": 5}, "desc": "Protege a defesa e sai jogando."},
    {"id": "zagueiro", "nome": "Zagueiro", "bonus": {"Chute": 5, "Instinto": 10}, "desc": "Corta o ataque deles (defesa no lance)."},
    {"id": "goleiro", "nome": "Goleiro", "bonus": {"Instinto": 15}, "desc": "O ultimo homem: reflexo e leitura."},
]
JOKENPO = ["🪨 pedra", "✂️ tesoura", "📄 papel"]

def _jokenpo_resultado(jogador: str, bot_escolha: str) -> int:
    """1 = jogador venceu, 0 = empate, -1 = bot venceu."""
    ordem = {"pedra": 0, "tesoura": 1, "papel": 2}
    j, b = ordem[jogador], ordem[bot_escolha]
    if j == b: return 0
    # pedra>tesoura, tesoura>papel, papel>pedra
    return 1 if (j == 0 and b == 1) or (j == 1 and b == 2) or (j == 2 and b == 0) else -1

class PosicaoSelect(Select):
    def __init__(self, uid: str, venceu: bool):
        super().__init__(placeholder="Escolha sua posição" if venceu else "Posição definida pelo time (voce perdeu no jokenpo)",
            options=[discord.SelectOption(label=c["nome"], value=c["id"], description=c["desc"]) for c in POSICOES],
            min_values=1, max_values=1)
        self.uid = uid; self.venceu = venceu
    async def callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.uid:
            await interaction.response.send_message("Só o dono escolhe a posição.", ephemeral=True); return
        p = _get(self.uid)
        if p is None:
            await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
        pos = next(c for c in POSICOES if c["id"] == self.values[0])
        if not self.venceu:
            # perdeu no jokenpo: time define (sorteia se voce insistir em outra)
            definida = random.choice(POSICOES)
            p["posicao"] = definida["nome"]
            p["posicao_definida_em"] = "definida pelo time (perdeu no pedra-papel-tesoura)"
            _salvar(self.uid, p)
            await interaction.response.send_message(
                f"🤷 Você perdeu no jokenpô — o time decidiu: **{definida['nome']}**. ({definida['desc']}) "
                f"Bônus da posição: {_bonus_texto(definida.get('bonus'))}. Treine com `/treinar` e tente o jokenpô de novo com `/posicao`.", ephemeral=True); return
        p["posicao"] = pos["nome"]
        p["posicao_definida_em"] = "voce venceu no pedra-papel-tesoura e escolheu"
        _salvar(self.uid, p)
        await interaction.response.send_message(
            f"🏆 **Você venceu no pedra-papel-tesoura!** Igual ao Isagi no Time Z: posição escolhida por você — **{pos['nome']}**. "
            f"({pos['desc']}) Bônus da posição: {_bonus_texto(pos.get('bonus'))}.", ephemeral=True)

class PosicaoView(View):
    def __init__(self, uid: str, venceu: bool):
        super().__init__(timeout=120); self.add_item(PosicaoSelect(uid, venceu))

@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="posicao", description="Pedra-papel-tesoura pra escolher sua posição no time (igual ao Time Z)")
async def posicao(interaction: discord.Interaction, escolha: str = None):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    esc = (escolha or "").strip().lower()
    if esc not in ("pedra", "papel", "tesoura"):
        await interaction.response.send_message(
            "✂️ **Formação do time — pedra, papel, tesoura!** "
            "No mangá, o Time Z jogou jokenpô pra decidir quem escolhia a posição (Isagi venceu e foi de atacante). "
            "Jogue: `/posicao pedra`, `/posicao papel` ou `/posicao tesoura`. "
            "Quem vence escolhe a posição; quem perde, o time define. Você não escolhe o quarto nem o time — isso o Blue Lock sorteia.",
            ephemeral=True); return
    bot_escolha = random.choice(["pedra", "papel", "tesoura"])
    res = _jokenpo_resultado(esc, bot_escolha)
    emoji = {"pedra": "🪨", "papel": "📄", "tesoura": "✂️"}
    if res == 0:
        await interaction.response.send_message(
            f"🤝 Empate! Você: {emoji[esc]} **{esc}** × Bot: {emoji[bot_escolha]} **{bot_escolha}**. "
            f"Jogue de novo: `/posicao pedra|papel|tesoura`.", ephemeral=False); return
    if res == 1:
        await interaction.response.send_message(
            f"🏆 **Você venceu!** Você: {emoji[esc]} **{esc}** × Bot: {emoji[bot_escolha]} **{bot_escolha}**. "
            f"Igual ao Isagi: agora VOCÊ escolhe a posição:",
            view=PosicaoView(str(interaction.user.id), True), ephemeral=True); return
    await interaction.response.send_message(
        f"😅 Você perdeu. Você: {emoji[esc]} **{esc}** × Bot: {emoji[bot_escolha]} **{bot_escolha}**. "
        f"O time define sua posição — escolha uma mesmo assim e o time sorteia outra:",
        view=PosicaoView(str(interaction.user.id), False), ephemeral=True)


# ---------------- quimica entre jogadores ----------------
@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="quimica", description="Ver sua química com outro jogador (nome) — sobe com tabela e assistência")
async def quimica(interaction: discord.Interaction, jogador: str = None):
    p = _get(interaction.user.id)
    if p is None:
        await interaction.response.send_message("Use `/comecar` primeiro!", ephemeral=False); return
    outros = _outros_jogadores(p)
    if jogador:
        alvo = next((q for q in outros if q["nome"].lower() == jogador.strip().lower()), None)
        if alvo is None:
            await interaction.response.send_message(
                f"🤷 Não achei **{jogador}** nesta sessão. Jogadores aqui: "
                + (", ".join(q["nome"] for q in outros) or "nenhum ainda — convide amigos pra `/comecar`.") + ".", ephemeral=False); return
    elif outros:
        alvo = random.choice(outros)
    else:
        await interaction.response.send_message(
            "⚗️ Química é com OUTRO jogador real. Ninguém mais nesta sessão ainda — convide amigos pra `/comecar`, "
            "depois observe ele com `/observar` e faça tabela/assistência em `/jogar`.", ephemeral=False); return
    await interaction.response.send_message(
        f"⚗️ {p['nome']} + {alvo['nome']} — {_quimica_texto(p, alvo)} "
        f"(mesmo time: {'sim 🤝' if _mesmo_time(p, alvo) else 'não ⚔️'}).\n"
        f"Suba com tabela/assistência em `/jogar` (+5 a +8) — e observar ele antes (`/observar`) aumenta a chance de tabela com ele.",
        ephemeral=True)



@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="ranking", description="Ranking do Blue Lock pelo número (menor = melhor)")
async def ranking(interaction: discord.Interaction):
    with _LOCK:
        itens = sorted(JOGADORES.values(), key=lambda x: (_numero_rank(x), -x["gols"], x["nome"]))
    if not itens:
        await interaction.response.send_message("Nenhum jogador ainda. Use `/comecar`!", ephemeral=False)
        return
    linhas = []
    for i, p in enumerate(itens[:10], 1):
        medalha = ["🥇", "🥈", "🥉"][i - 1] if i <= 3 else f"{i}º"
        linhas.append(f"{medalha} **{p['nome']}** — nº {_numero_rank(p)}/300, {p['gols']} gol(is), nível {p['nivel']}")
    e = discord.Embed(title="🏆 Ranking de gols", description="\n".join(linhas), color=discord.Color.gold())
    await interaction.response.send_message(embed=e, ephemeral=False)


@bot.tree.command(guild=discord.Object(id=1586984786361057343), name="reset", description="Apagar seu jogador e recomeçar do zero")
async def reset(interaction: discord.Interaction):
    with _LOCK:
        JOGADORES.pop(str(interaction.user.id), None)
    await interaction.response.send_message("Jogador apagado. Use `/comecar` pra recomeçar!", ephemeral=False)


# ---------------- painel HTTP ----------------
def _painel_html():
    with _LOCK:
        itens = sorted(JOGADORES.values(), key=lambda x: (-x["gols"], x["nome"]))
    linhas = []
    for p in itens:
        linhas.append(
            f"<tr><td>{p['nome']}</td><td>{p['gols']}</td><td>{p['partidas']}</td>"
            f"<td>{p['vitorias']}</td><td>{p['nivel']}</td></tr>"
        )
    if not linhas:
        linhas = ["<tr><td colspan='5'>Nenhum jogador ainda.</td></tr>"]
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Blue Lock Bot — Painel</title>
<style>
body{{font-family:system-ui,sans-serif;background:#0a0f1e;color:#eee;max-width:760px;margin:2rem auto;padding:0 1rem}}
h1{{color:#3aa0ff}} table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #24304d;padding:.5rem;text-align:left}} th{{background:#16203a}}
.badge{{background:#16203a;border-radius:999px;padding:.2rem .7rem;display:inline-block;margin:.2rem}}
code{{background:#16203a;padding:.15rem .4rem;border-radius:.3rem}}
</style></head><body>
<h1>Blue Lock Bot</h1>
<p><span class="badge">Online</span> <span class="badge">Versao <code>{VERSAO_BOT}</code></span> <span class="badge">Modo carreira solo (em memoria)</span></p>
<p>Treine, escolha seu estilo de finalizacao, libere o EGO e jogue partidas 11x11 ao vivo.</p>
<h2>Jogadores (sessão)</h2>
<table><tr><th>Jogador</th><th>Gols</th><th>Partidas</th><th>Vitórias</th><th>Nível</th></tr>{''.join(linhas)}</table>
<p style="color:#8aa0c8">Comandos: /comecar /tutorial /perfil /treinar /arma /arma-propria /ego /jogar /carreira /piquepega /time3 /clube /wildcard /sideb /assistir /posicao /observar /quimica /ranking /reset</p>
</body></html>"""


_http_server = None


def _subir_http():
    global _http_server
    if _http_server is not None:
        return
    porta = os.environ.get("PORT")
    if not porta:
        return
    try:
        _http_server = HTTPServer(("0.0.0.0", int(porta)), HealthHandler)
        threading.Thread(target=_http_server.serve_forever, daemon=True).start()
        print(f"Painel HTTP no ar na porta {porta}")
    except Exception as exc:
        print(f"AVISO: painel HTTP nao subiu ({exc})")


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/painel"):
            body = _painel_html().encode("utf-8", "ignore")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f"Blue Lock Bot running | versao {VERSAO_BOT}".encode())

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()


def _embrulhar():
    """Toda exceção de comando vira mensagem amigável, nunca mudez."""
    for cmd in bot.tree.get_commands():
        orig = cmd.callback
        if getattr(orig, "_blindado", False):
            continue

        async def _blindado(interaction, _orig=orig, *a, **k):
            try:
                return await _orig(interaction, *a, **k)
            except Exception as exc:
                print(f"ERRO comando: {type(exc).__name__}: {exc}")
                import traceback

                traceback.print_exc()
                msg = "Algo falhou, mas o Blue Lock Bot tá no ar. Tenta de novo em alguns segundos."
                try:
                    if interaction.response.is_done():
                        await interaction.followup.send(msg, ephemeral=False)
                    else:
                        await interaction.response.send_message(msg, ephemeral=False)
                except Exception:
                    pass

        _blindado._blindado = True
        try:
            cmd.callback = _blindado
        except Exception:
            pass


if __name__ == "__main__":
    _subir_http()
    if not TOKEN:
        print("AVISO: DISCORD_TOKEN nao definido; painel no ar, bot nao liga")
        raise SystemExit(0)
    _embrulhar()
    for _tent in range(1, 31):
        try:
            bot.run(TOKEN)
            break
        except Exception as exc:
            print(f"TENT {_tent}: login falhou ({type(exc).__name__}: {exc}); esperando 60s e tentando de novo...", flush=True)
            time.sleep(60)
    try:
        bot.run(TOKEN)
    except SystemExit:
        raise
    except Exception as exc:
        print(f"ERRO FATAL no bot: {exc}")
        while True:
            time.sleep(60)


# Painel no ar o quanto antes (mesmo antes do bot.run).
try:
    _subir_http()
except Exception:
    pass
