"""PASSO 6: abertura de ABERTURA_DUR s com os ABERTURA_TOP melhores momentos.
Prioridade: coluna "top" em momentos.tsv (1 = melhor); senão, maior nota.
Janela de cada lance: começa em fala_inicio + abertura_offset (padrão -12 s: nesta live
o lance aparece 10-20 s antes da fala do narrador)."""
from config import *
from render import juntar, gerar_titulo

momentos = carregar_momentos()
top = sorted(momentos, key=lambda m: (m.get("top", 99), -m["nota"]))[:ABERTURA_TOP]
top.sort(key=lambda m: m["fala_inicio"])        # ordem cronológica

n = len(top)
d = (ABERTURA_DUR + XFADE * (n - 1)) / n          # compensa a sobreposição dos crossfades
ini = [m["fala_inicio"] + m.get("abertura_offset", -12) for m in top]
trechos = [(i, i + d) for i in ini]
for m in top:
    print(f"  [{m['nota']}] {m['categoria']}: {m['descricao']}")
SAIDA.mkdir(parents=True, exist_ok=True)


titulo = gerar_titulo(ABERTURA_TITULO, CORTES / "abertura_titulo.png") if ABERTURA_TITULO else None
juntar(trechos, proximo_livre(SAIDA / "abertura_30s.mp4"), fade_fim=0.5, sobrepor=titulo)
