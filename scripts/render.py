"""Funções de render usadas por 04_render_final.py, 06_abertura.py e 07_juntar.py.
1) extrai cada trecho do rawvideo.mp4 para um clipe intermediário (cache em cortes/clips/)
2) junta tudo com xfade (vídeo) + acrossfade (áudio) num único encode final."""
import json, subprocess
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


OVERLAY_FILTRO = "scale=3840:2160:flags=lanczos,fps=60,format=yuva420p"


def render_overlay(nome, variaveis, mov):
    """Renderiza overlays/<nome>/index.html em MOV ProRes 4444 com transparência."""
    subprocess.run([*HYPERFRAMES, "render", str(OVERLAYS / nome), "--format", "mov", "--quiet",
                    "--resolution", "landscape-4k", "--fps", "60",
                    "--variables", json.dumps(variaveis, ensure_ascii=False), "-o", str(mov)], check=True)
    return mov


def juntar(trechos, saida, fade_fim=0.0, sobrepor=None, sobrepor_ultimos=0.0, musica=None):
    """trechos: lista de (inicio, fim) em segundos do rawvideo.
    sobrepor: MOV transparente (render_overlay), aplicado desde o começo
    (ou a partir dos últimos sobrepor_ultimos s, se > 0; o que sobrar do MOV é cortado).
    musica: WAV mixado por baixo do áudio original, que abaixa quando o jogo/narração sobe."""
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
        ini = acum - sobrepor_ultimos if sobrepor_ultimos else 0.0
        f.append(f"[{len(clips)}:v]{OVERLAY_FILTRO},setpts=PTS-STARTPTS+{ini:.3f}/TB[ov]")
        f.append(f"{v}[ov]overlay=0:0:eof_action=pass[vo]")
        v = "[vo]"
    if musica:
        m = len(clips) + (1 if sobrepor else 0)
        f.append(f"[{m}:a]atrim=0:{acum:.3f},loudnorm=I={MUSICA_LUFS}:TP=-2,aresample=48000,"
                 f"afade=t=in:d=0.5,afade=t=out:st={max(acum - 1.7, 0):.3f}:d=1.7[mu]")
        f.append(f"{a}asplit[ao][ak]")
        f.append("[mu][ak]sidechaincompress=threshold=0.25:ratio=3:attack=30:release=500[md]")
        f.append("[ao][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9[am]")
        a = "[am]"
    if fade_fim:
        st = acum - fade_fim
        f.append(f"{v}fade=out:st={st:.3f}:d={fade_fim}[vf]")
        f.append(f"{a}afade=out:st={st:.3f}:d={fade_fim}[af]")
        v, a = "[vf]", "[af]"
    if len(clips) == 1 and not fade_fim and not sobrepor and not musica:
        f.append("[0:v]null[vf]"); f.append("[0:a]anull[af]"); v, a = "[vf]", "[af]"

    script = saida.with_suffix(".filtergraph.txt")
    script.write_text(";\n".join(f))
    inputs = [x for c in clips for x in ("-i", str(c))]
    if sobrepor:
        inputs += ["-i", str(sobrepor)]
    if musica:
        inputs += ["-i", str(musica)]
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats", "-y", *inputs,
                    "-/filter_complex", str(script), "-map", v, "-map", a,
                    *VCODEC, *ACODEC, "-movflags", "+faststart", str(saida)], check=True)
    print(f"  pronto: {saida} ({acum / 60:.2f} min)")
