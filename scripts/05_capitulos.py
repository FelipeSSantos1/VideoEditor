"""PASSO 5b: capítulos do YouTube (tempos no vídeo completo = abertura + corrida + vinheta).
Um capítulo por trecho de cortes.json, com o momento de maior nota. Saída: cortes/capitulos.txt.
Os textos são rascunho: reescreva curtos e chamativos no youtube.md."""
import json
from config import *

momentos = carregar_momentos()
trechos = json.loads((CORTES / "cortes.json").read_text())


def mmss(s):
    s = int(s); return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


linhas = ["0:00 O que vem por aí"]
t, comeco = ABERTURA_DUR, None
for tr in trechos:
    if not tr["momentos"]:          # retomada de disputa (03): o começo abre o capítulo seguinte; o fim, nenhum
        if tr.get("parte") == "inicio" and comeco is None:
            comeco = t
    else:
        m = max((momentos[i] for i in tr["momentos"]), key=lambda m: m["nota"])
        linhas.append(f"{mmss(t if comeco is None else comeco)} [{m['nota']}] {m['descricao']}")
        comeco = None
    t += tr["fim"] - tr["inicio"] - XFADE
(CORTES / "capitulos.txt").write_text("\n".join(linhas) + "\n")
print("\n".join(linhas))
