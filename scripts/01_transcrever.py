"""PASSO 0 + 1: extrai o áudio a partir de SKIP_INICIO e transcreve com Whisper.
Timestamps salvos são ABSOLUTOS no rawvideo.mp4 (já somado SKIP_INICIO)."""
import json, subprocess, time
import mlx_whisper
from config import *

TRANSCRICAO.mkdir(parents=True, exist_ok=True)
wav = TRANSCRICAO / "audio_16k.wav"

t0 = time.time()
if not wav.exists():
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(SKIP_INICIO),
                    "-i", str(VIDEO), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
t1 = time.time()
print(f"audio extraido em {t1 - t0:.0f}s")

res = mlx_whisper.transcribe(str(wav), path_or_hf_repo=WHISPER_MODEL, language=IDIOMA,
                             condition_on_previous_text=False, verbose=False)
t2 = time.time()
print(f"transcricao em {t2 - t1:.0f}s")

segs = [{"id": i, "inicio": round(s["start"] + SKIP_INICIO, 2), "fim": round(s["end"] + SKIP_INICIO, 2),
         "texto": s["text"].strip()} for i, s in enumerate(res["segments"])]
(TRANSCRICAO / "transcricao.json").write_text(json.dumps(segs, ensure_ascii=False, indent=1))

def hms(t):
    t = int(t); return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"
(TRANSCRICAO / "transcricao.txt").write_text(
    "\n".join(f"[{hms(s['inicio'])} - {hms(s['fim'])}] {s['texto']}" for s in segs))
print(f"{len(segs)} segmentos salvos")
