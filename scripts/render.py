"""Funções de render usadas por 04_render_final.py, 06_abertura.py e 07_juntar.py.
1) extrai cada trecho do rawvideo.mp4 para um clipe intermediário (cache em cortes/clips/)
2) junta tudo com xfade (vídeo) + acrossfade (áudio) num único encode final."""
import subprocess
from config import *

CLIPS = CORTES / "clips"


def extrair(ini, fim):
    CLIPS.mkdir(parents=True, exist_ok=True)
    out = CLIPS / f"clip_{int(ini * 1000):08d}_{int(fim * 1000):08d}.mp4"
    if not out.exists():
        tmp = out.with_suffix(".tmp.mp4")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ini:.3f}",
                        "-i", str(VIDEO), "-t", f"{fim - ini:.3f}", "-map", "0:v:0", "-map", "0:a:0",
                        *VCODEC_INTERMEDIARIO, *ACODEC, str(tmp)], check=True)
        tmp.rename(out)
    return out


def duracao(arq):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                          "-show_entries", "stream=duration", "-of", "csv=p=0", str(arq)]))


def gerar_titulo(texto, png, W=3840, H=2160):
    """PNG transparente com o título numa faixa colorida no canto superior esquerdo."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fonte = ImageFont.truetype(ABERTURA_FONTE, H // 18)
    x0, y0, x1, y1 = d.textbbox((0, 0), texto, font=fonte)
    m, pad = H // 27, H // 54                     # margem da tela e respiro dentro da faixa
    d.rectangle([0, m, m + pad * 2 + x1 - x0, m + pad * 2 + y1 - y0], fill=ABERTURA_COR_FUNDO)
    d.text((m + pad - x0, m + pad - y0), texto, font=fonte, fill=ABERTURA_COR_TEXTO)
    img.save(png)
    return png


def juntar(trechos, saida, fade_fim=0.0, sobrepor=None, sobrepor_ultimos=0.0):
    """trechos: lista de (inicio, fim) em segundos do rawvideo.
    sobrepor: PNG transparente do tamanho do vídeo, aplicado por cima o tempo todo
    (ou só nos últimos sobrepor_ultimos s, se > 0)."""
    clips = []
    for n, (ini, fim) in enumerate(trechos, 1):
        print(f"  clipe {n}/{len(trechos)}", flush=True)
        clips.append(extrair(ini, fim))
    durs = [duracao(c) for c in clips]

    f, v, a, acum = [], "[0:v]", "[0:a]", durs[0]
    for i in range(1, len(clips)):
        off = acum - XFADE
        f.append(f"{v}[{i}:v]xfade=transition=fade:duration={XFADE}:offset={off:.3f}[v{i}]")
        f.append(f"{a}[{i}:a]acrossfade=d={XFADE}[a{i}]")
        v, a, acum = f"[v{i}]", f"[a{i}]", acum + durs[i] - XFADE
    if sobrepor:
        quando = f":enable='gte(t,{acum - sobrepor_ultimos:.3f})'" if sobrepor_ultimos else ""
        f.append(f"{v}[{len(clips)}:v]overlay=0:0{quando}[vo]")
        v = "[vo]"
    if fade_fim:
        st = acum - fade_fim
        f.append(f"{v}fade=out:st={st:.3f}:d={fade_fim}[vf]")
        f.append(f"{a}afade=out:st={st:.3f}:d={fade_fim}[af]")
        v, a = "[vf]", "[af]"
    if len(clips) == 1 and not fade_fim and not sobrepor:
        f.append("[0:v]null[vf]"); f.append("[0:a]anull[af]"); v, a = "[vf]", "[af]"

    script = saida.with_suffix(".filtergraph.txt")
    script.write_text(";\n".join(f))
    inputs = [x for c in clips for x in ("-i", str(c))]
    if sobrepor:
        inputs += ["-i", str(sobrepor)]
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats", "-y", *inputs,
                    "-/filter_complex", str(script), "-map", v, "-map", a,
                    *VCODEC, *ACODEC, "-movflags", "+faststart", str(saida)], check=True)
    print(f"  pronto: {saida} ({acum / 60:.2f} min)")
