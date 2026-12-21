"""PASSO 6b: um Short vertical (1080x1920, 60 fps) para cada lance da abertura (os mesmos do 06).
Janela: começa SHORTS_ANTES s antes do lance (fala_inicio + abertura_offset, como na abertura) e vai
até SHORTS_DEPOIS s depois do fim da fala do narrador, entre SHORTS_MIN e SHORTS_MAX s.
Recorte central do vídeo 4K, título do lance no topo (overlays/short, com a descricao do
momentos.tsv) e uma trilha de rock por baixo (ACE-Step, uma para todos os Shorts).
Saída: saida/shorts/short_1.mp4 … (na ordem da corrida)."""
import subprocess
from config import *
from render import gerar_musica, mixar_musica, mixar_sons, render_overlay, sons

top = sorted(carregar_momentos(), key=lambda m: (m.get("top", 99), -m["nota"]))[:ABERTURA_TOP]
top.sort(key=lambda m: m["fala_inicio"])
pasta = SAIDA / "shorts"
pasta.mkdir(parents=True, exist_ok=True)

musica = None
if MUSICA_ESTILO:                       # ~3 min; não rode junto com o 06 (memória)
    print("  música (ACE-Step)", flush=True)
    musica = gerar_musica(proximo_livre(CORTES / "shorts_musica.wav"), SHORTS_MAX + 2, int(INFO["data"]) + 1)

legenda = " · ".join(x for x in (INFO["pista"], INFO["carro"], INFO.get("classe", "")) if x).upper()
for k, m in enumerate(top, 1):
    ini = m["fala_inicio"] + m.get("abertura_offset", -12) - SHORTS_ANTES
    fim = min(max(m["fala_fim"] + SHORTS_DEPOIS, ini + SHORTS_MIN), ini + SHORTS_MAX)
    dur = fim - ini
    print(f"  short {k}/{len(top)} ({dur:.0f} s): {m['descricao']}", flush=True)
    ov = render_overlay("short", {"titulo": m["descricao"].upper(), "pista": legenda},
                        proximo_livre(CORTES / f"short_{k}_overlay.mov"), resolucao="portrait", fps=30)
    f = ["[0:v]crop=ih*9/16:ih,scale=1080:1920:flags=lanczos[b]",
         "[1:v]format=yuva420p[o]",
         "[b][o]overlay=0:0:eof_action=pass,format=yuv420p[v]"]
    a = mixar_musica(f, "[0:a]", 2, dur) if musica else "[0:a]"
    a, arq_sons = mixar_sons(f, a, 2 + bool(musica), [(arq, t) for arq, _, t in sons("short", 0)], dur)
    f.append(f"{a}afade=t=out:st={dur - 0.8:.3f}:d=0.8[a]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{ini:.3f}", "-t", f"{dur:.3f}",
                    "-i", str(VIDEO), "-i", str(ov), *(["-i", str(musica)] if musica else []),
                    *[x for arq in arq_sons for x in ("-i", str(arq))],
                    "-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
                    "-c:v", "h264_videotoolbox", "-b:v", "20M", "-profile:v", "high", *ACODEC,
                    "-movflags", "+faststart", str(proximo_livre(pasta / f"short_{k}.mp4"))], check=True)
print(f"  pronto: {pasta}")
