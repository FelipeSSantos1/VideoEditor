"""PASSO 7: vídeo completo = abertura + corrida + vinheta (vinheta só no final).
Usa a versão mais recente (por data) de abertura_30s*.mp4 e corrida_final*.mp4 em saida/.
A vinheta recebe o texto final (FINAL_TITULO), que o 04 já pôs nos últimos segundos da corrida.
A vinheta é convertida uma vez para o formato do resto (4K60, AAC 48 kHz) e depois tudo
é juntado sem reencodar (concat com -c copy). Cortes secos entre as partes."""
import subprocess
from config import *
from render import gerar_titulo


def mais_recente(padrao):
    arqs = sorted(SAIDA.glob(padrao), key=lambda p: p.stat().st_mtime)
    if not arqs:
        raise SystemExit(f"Nenhum arquivo {padrao} em {SAIDA}")
    return arqs[-1]


abertura = mais_recente("abertura_30s*.mp4")
corrida = mais_recente("corrida_final*.mp4")

vinheta = VINHETA_4K60                 # convertida uma vez e reaproveitada em todas as corridas
if not vinheta.exists():
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(VINHETA),
                    "-vf", "scale=3840:2160:flags=lanczos,fps=60", *VCODEC, *ACODEC, "-ac", "2",
                    "-video_track_timescale", "15360", str(vinheta)], check=True)

if FINAL_TITULO:                       # vinheta com o texto final, refeita a cada corrida (~5 s)
    titulo = gerar_titulo(FINAL_TITULO, CORTES / "final_titulo.png")
    com_texto = proximo_livre(CORTES / "vinheta_final.mp4")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(vinheta), "-i", str(titulo),
                    "-filter_complex", "[0:v]scale=3840:2160:flags=lanczos,fps=60[v];[v][1:v]overlay=0:0", *VCODEC, *ACODEC, "-ac", "2",
                    "-video_track_timescale", "15360", str(com_texto)], check=True)
    vinheta = com_texto

partes = [abertura, corrida, vinheta]
lista = CORTES / "video_completo_lista.txt"
lista.write_text("".join(f"file '{p}'\n" for p in partes))

saida = proximo_livre(SAIDA / "video_completo.mp4")
for p in partes:
    print(f"  {p.name}")
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "warning", "-f", "concat", "-safe", "0",
                "-i", str(lista), "-c", "copy", "-movflags", "+faststart", str(saida)], check=True)
print(f"  pronto: {saida}")
