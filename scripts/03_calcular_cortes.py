"""PASSO 3 + 4: lê cortes/momentos.tsv, aplica atraso da narração, une trechos
e ajusta a duração para ALVO_MIN..ALVO_MAX. Saída: cortes/cortes.json e cortes/resumo.txt.

"""
import json, subprocess
from config import *

# segundos antes da fala, por tipo de lance (15 a 20)
PRE_CATEGORIA = {"largada": 20, "ultrapassagem": 20, "disputa": 20, "bandeirada": 20,
                 "batida": 18, "contato": 18, "rodada": 18, "saida": 18, "erro": 18,
                 "pit": 15}

dur_video = float(subprocess.check_output(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(VIDEO)]))
momentos = carregar_momentos()
for i, m in enumerate(momentos):
    m["id"] = i


def montar(sel, pos_extra=0.0):
    trechos = []
    for m in sorted(sel, key=lambda m: m["fala_inicio"]):
        pre = m.get("pre", PRE_CATEGORIA.get(m["categoria"], PRE_PADRAO))
        ini = max(SKIP_INICIO, m["fala_inicio"] - pre)
        fim = min(dur_video, m["fala_fim"] + m.get("pos", POS_FALA) + pos_extra)
        if trechos and ini - trechos[-1]["fim"] < GAP_UNIR:
            trechos[-1]["fim"] = max(trechos[-1]["fim"], fim)
            trechos[-1]["momentos"].append(m["id"])
        else:
            trechos.append({"inicio": ini, "fim": fim, "momentos": [m["id"]]})
    return trechos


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
    pior = min(candidatos, key=lambda m: (m["nota"], m["fala_fim"] - m["fala_inicio"]))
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
    linhas.append(f"#{n:02d} {hms(t['inicio'])} -> {hms(t['fim'])} ({t['fim'] - t['inicio']:.0f}s)")
    for i in t["momentos"]:
        m = momentos[i]
        linhas.append(f"     [{m['nota']}] {m['categoria']}: {m['descricao']}")
linhas += ["", "REMOVIDOS:"] + [f"  [{m['nota']}] {hms(m['fala_inicio'])} {m['categoria']}: {m['descricao']}"
                                for m in removidos]
(CORTES / "resumo.txt").write_text("\n".join(linhas))
print("\n".join(linhas[:1]))
