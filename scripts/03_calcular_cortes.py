"""PASSO 3 + 4: lê cortes/momentos.tsv, aplica atraso da narração, une trechos
e ajusta a duração para ALVO_MIN..ALVO_MAX. Saída: cortes/cortes.json e cortes/resumo.txt.

"""
import json, subprocess
from config import *

# segundos antes da fala, por tipo de lance (15 a 20)
PRE_CATEGORIA = {"largada": 20, "ultrapassagem": 20, "disputa": 20, "bandeirada": 20,
                 "batida": 18, "contato": 18, "rodada": 18, "saida": 18, "erro": 18,
                 "pit": 15}
# desempate na remoção (mesma nota): a disputa fica (a ultrapassagem feita já é sempre 5; a sofrida entra no resto)
PRIORIDADE = {"disputa": 1}

dur_video = float(subprocess.check_output(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(VIDEO)]))
momentos = carregar_momentos()
for i, m in enumerate(momentos):
    m["id"] = i
# disputas lidas na tela pelo 02 (colado no carro da frente); sem o arquivo, os cortes não mudam
DISPUTAS = EDICAO / "posicao" / "disputas.tsv"
disputas = [(seg(c[0]), seg(c[1])) for c in (l.split("\t") for l in DISPUTAS.read_text().splitlines()[1:])
            if c[0]] if DISPUTAS.exists() else []


def montar(sel, pos_extra=0.0):
    pedacos = []                                   # (inicio, fim, id do momento ou None)
    for m in sel:
        if m["categoria"] == "box":                # pit do Felipe: só a entrada e a saída, sem ele parado no box
            pedacos.append((m["fala_inicio"] - m.get("pre", BOX_ENTRADA[0]), m["fala_inicio"] + BOX_ENTRADA[1], m["id"]))
            pedacos.append((m["fala_fim"] - BOX_SAIDA[0], m["fala_fim"] + m.get("pos", BOX_SAIDA[1]) + pos_extra, None))
        else:
            pre = m.get("pre", PRE_CATEGORIA.get(m["categoria"], PRE_PADRAO))
            pedacos.append((m["fala_inicio"] - pre, m["fala_fim"] + m.get("pos", POS_FALA) + pos_extra, m["id"]))
    trechos = []
    for ini, fim, mid in sorted(pedacos, key=lambda p: p[0]):
        ini, fim = max(SKIP_INICIO, ini), min(dur_video, fim)
        if trechos and ini - trechos[-1]["fim"] < GAP_UNIR:
            trechos[-1]["fim"] = max(trechos[-1]["fim"], fim)
            if mid is not None:
                trechos[-1]["momentos"].append(mid)
        elif mid is None:                          # saída do box: sem capítulo próprio
            trechos.append({"inicio": ini, "fim": fim, "momentos": [], "parte": "box"})
        else:
            trechos.append({"inicio": ini, "fim": fim, "momentos": [mid]})
    # corte que começa ou termina no meio de uma disputa vai até o começo ou o fim dela,
    # para a briga não ser cortada no meio (no máximo DISPUTA_EXTRA_MAX s em cada ponta)
    for t in trechos:
        for d_ini, d_fim in disputas:
            if d_ini < t["inicio"] < d_fim:
                t["inicio"] = max(SKIP_INICIO, d_ini, t["inicio"] - DISPUTA_EXTRA_MAX); t["disputa"] = True
            if d_ini < t["fim"] < d_fim:
                t["fim"] = min(dur_video, d_fim, t["fim"] + DISPUTA_EXTRA_MAX); t["disputa"] = True
    # briga longa que entrou no vídeo: se o começo ou o fim dela ainda ficou de fora, entra um trecho
    # de retomada (sem momento próprio), para quem assiste ver como começou e como terminou
    retomadas = []
    for d_ini, d_fim in disputas:
        if not any(t["inicio"] < d_fim and t["fim"] > d_ini for t in trechos):
            continue
        if not any(t["inicio"] <= d_ini <= t["fim"] for t in trechos):
            retomadas.append({"inicio": max(SKIP_INICIO, d_ini - DISPUTA_COMECO[0]), "fim": d_ini + DISPUTA_COMECO[1],
                              "momentos": [], "disputa": True, "parte": "inicio"})
        if not any(t["inicio"] <= d_fim <= t["fim"] for t in trechos):
            retomadas.append({"inicio": d_fim - DISPUTA_FIM[0], "fim": min(dur_video, d_fim + DISPUTA_FIM[1]),
                              "momentos": [], "disputa": True, "parte": "fim"})
    trechos += retomadas
    unidos = []                                   # os que passaram a se encostar viram um só
    for t in sorted(trechos, key=lambda t: t["inicio"]):
        if unidos and t["inicio"] - unidos[-1]["fim"] < GAP_UNIR:
            unidos[-1]["fim"] = max(unidos[-1]["fim"], t["fim"])
            unidos[-1]["momentos"] += t["momentos"]
            if t.get("disputa"):
                unidos[-1]["disputa"] = True
        else:
            unidos.append(t)
    return unidos


def duracao(trechos):
    return sum(t["fim"] - t["inicio"] for t in trechos) - XFADE * max(0, len(trechos) - 1)


sel = list(momentos)
trechos = montar(sel)
removidos = []
# remove menor nota (empate: o mais curto de fala, por ordem) até caber
while duracao(trechos) > ALVO_MAX:
    candidatos = [m for m in sel if not m.get("essencial")]
    if not candidatos:
        raise SystemExit("Só sobraram momentos essenciais e ainda passa de ALVO_MAX")
    pior = min(candidatos, key=lambda m: (m["nota"], PRIORIDADE.get(m["categoria"], 0),
                                         m["fala_fim"] - m["fala_inicio"]))
    sel.remove(pior); removidos.append(pior)
    trechos = montar(sel)

pos_extra = 0.0
while duracao(trechos) < ALVO_MIN and pos_extra < 30:
    pos_extra += 1
    trechos = montar(sel, pos_extra)

for t in trechos:
    t["inicio"], t["fim"] = round(t["inicio"], 2), round(t["fim"], 2)
(CORTES / "cortes.json").write_text(json.dumps(trechos, ensure_ascii=False, indent=1))


def hms(t):
    t = int(t); return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"


linhas = [f"Duração final estimada: {duracao(trechos) / 60:.1f} min | {len(trechos)} trechos | "
          f"{len(sel)} momentos usados, {len(removidos)} removidos | pós-fala extra: +{pos_extra:.0f}s", ""]
for n, t in enumerate(trechos, 1):
    linhas.append(f"#{n:02d} {hms(t['inicio'])} -> {hms(t['fim'])} ({t['fim'] - t['inicio']:.0f}s)"
                  + (" (" + {"inicio": "começo da disputa", "fim": "fim da disputa", "box": "saída do box"}[t["parte"]] + ")"
                     if not t["momentos"]
                     else " +disputa" if t.get("disputa") else ""))
    for i in t["momentos"]:
        m = momentos[i]
        linhas.append(f"     [{m['nota']}] {m['categoria']}: {m['descricao']}")
linhas += ["", "REMOVIDOS:"] + [f"  [{m['nota']}] {hms(m['fala_inicio'])} {m['categoria']}: {m['descricao']}"
                                for m in removidos]
(CORTES / "resumo.txt").write_text("\n".join(linhas))
print("\n".join(linhas[:1]))
