"""PASSO 6: abertura de ABERTURA_DUR s com os ABERTURA_TOP melhores momentos.
Prioridade: coluna "top" em momentos.tsv (1 = melhor); senão, maior nota.
Janela de cada lance: começa em fala_inicio + abertura_offset (padrão -12 s: nesta live
o lance aparece 10-20 s antes da fala do narrador)."""
from config import *
from render import gerar_locucao, gerar_musica, juntar, render_overlay, sons

momentos = carregar_momentos()
top = sorted(momentos, key=lambda m: (m.get("top", 99), -m["nota"]))[:ABERTURA_TOP]
top.sort(key=lambda m: m["fala_inicio"])        # ordem cronológica

n = len(top)
d = (ABERTURA_DUR + XFADE * (n - 1)) / n          # compensa a sobreposição dos crossfades
PERGUNTA_T = 25.9                                 # s em que a pergunta bate no overlay (overlays/abertura)
ini = [m["fala_inicio"] + m.get("abertura_offset", -12) for m in top]
trechos = [(i, i + d) for i in ini]
for m in top:
    print(f"  [{m['nota']}] {m['categoria']}: {m['descricao']}")
SAIDA.mkdir(parents=True, exist_ok=True)

# locução (fish.audio): o resumo do vídeo falado ("locucao" no corrida.json, escrita no passo 4). Com pergunta,
# a última fala (a pergunta) entra junto com a do overlay; sem ela, a locução começa logo no início.
# Vem antes dos renders longos: se a chave ou o tamanho falharem, para em segundos.
locucao = None
if INFO.get("locucao"):
    print("  locução (fish.audio)", flush=True)
    wav, ultima, dur_loc = gerar_locucao(INFO["locucao"], proximo_livre(CORTES / "locucao"))
    ini_loc = max(0.3, PERGUNTA_T - ultima) if INFO.get("pergunta", "").strip() else 0.3
    if ini_loc + dur_loc > ABERTURA_DUR - 0.2:
        raise SystemExit(f"locução de {dur_loc:.1f} s não cabe na abertura (começa em {ini_loc:.1f} s): encurte as falas")
    print(f"  locução: {dur_loc:.1f} s, entra em {ini_loc:.1f} s", flush=True)
    locucao = (wav, ini_loc)

# overlay animado: título com pista e carro, faixa, contador de lances e a pergunta do fim
# ("pergunta" no corrida.json, escrita no passo 4; vazia = sem pergunta)
print("  overlay (HyperFrames)", flush=True)
overlay = render_overlay("abertura", {
    "titulo": ABERTURA_TITULO, "pista": INFO["pista"].upper(), "carro": INFO["carro"].upper(),
    "classe": INFO.get("classe", "").upper(), "pergunta": INFO.get("pergunta", "").upper(),
    "cortes": json.dumps([round(k * (d - XFADE), 3) for k in range(1, n)]),   # onde começa cada crossfade
}, proximo_livre(CORTES / "abertura_overlay.mov"))
musica = None
if MUSICA_ESTILO:                       # trilha nova a cada corrida, ~3 min (ACE-Step)
    print("  música (ACE-Step)", flush=True)
    musica = gerar_musica(proximo_livre(CORTES / "abertura_musica.wav"), ABERTURA_DUR + 2, int(INFO["data"]))
# efeitos: os do SFX + um impacto quando o número do contador de lances bate (troca de lance)
# e outro quando a pergunta do fim bate (tempos de overlays/abertura)
extra = [("impacto", k * (d - XFADE) + 0.25) for k in range(1, n)]
if INFO.get("pergunta", "").strip():
    extra.append(("impacto", PERGUNTA_T))
# fade-in no áudio: o play não começa com o volume no máximo
juntar(trechos, proximo_livre(SAIDA / "abertura_30s.mp4"), fade_fim=0.5, fade_ini=FADE_INICIO,
       sobrepor=[(overlay, 0)], musica=musica, efeitos=sons("abertura", 0, extra), locucao=locucao)
