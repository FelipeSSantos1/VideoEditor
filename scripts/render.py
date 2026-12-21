"""Funções de render usadas por 04_render_final.py, 06_abertura.py, 07_juntar.py e 09_shorts.py.
1) extrai cada trecho do rawvideo.mp4 para um clipe intermediário (cache em cortes/clips/)
2) junta tudo com xfade (vídeo) + acrossfade (áudio) num único encode final."""
import json, os, re, subprocess, urllib.request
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


def render_overlay(nome, variaveis, mov, resolucao="landscape-4k", fps=60, fim=None):
    """Renderiza overlays/<nome>/index.html em MOV ProRes 4444 com transparência (até fim s, se dado)."""
    subprocess.run([*HYPERFRAMES, "render", str(OVERLAYS / nome), "--format", "mov", "--quiet",
                    "--resolution", resolucao, "--fps", str(fps), *(["--end", f"{fim:.3f}"] if fim else []),
                    "--variables", json.dumps(variaveis, ensure_ascii=False), "-o", str(mov)], check=True)
    return mov


def gerar_musica(saida, dur, seed):
    """Trilha instrumental de dur s no estilo MUSICA_ESTILO (ACE-Step, ~3 min; usa ~10 GB de memória)."""
    subprocess.run(["uv", "run", "--project", str(ACE_STEP), "python", "-I", str(EDITOR / "scripts" / "musica_ace.py"),
                    str(ACE_STEP), str(saida), MUSICA_ESTILO, str(MUSICA_BPM), str(dur), str(seed)], check=True)
    return saida


def _fish_chave():
    if os.environ.get("FISH_API_KEY"):
        return os.environ["FISH_API_KEY"]
    chave = subprocess.run(["zsh", "-c", f'source "{FISH_CHAVE_ARQUIVO}" >/dev/null 2>&1; printf %s "$FISH_API_KEY"'],
                           capture_output=True, text=True).stdout
    if not chave:
        raise SystemExit(f"FISH_API_KEY não está no ambiente nem em {FISH_CHAVE_ARQUIVO}")
    return chave


def _fish_fala(texto, voz, arq, chave):
    req = urllib.request.Request(
        "https://api.fish.audio/v1/tts",
        data=json.dumps({"text": texto, "reference_id": voz, "format": "mp3"}).encode(),
        headers={"Authorization": f"Bearer {chave}", "Content-Type": "application/json", "model": LOCUCAO_MODELO})
    try:
        arq.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"fish.audio HTTP {e.code}: {e.read().decode()[:300]}")
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(arq)]))


def gerar_locucao(falas, pasta):
    """falas: [[quem (chave de LOCUCAO_VOZES), texto], ...]. Gera cada fala no fish.audio em pasta/NN.mp3
    e junta tudo com LOCUCAO_PAUSA s entre elas em pasta/locucao.wav.
    Devolve (wav, s em que começa a última fala, duração do wav). Fala com duração fora do normal (ruído) é gerada de novo
    uma vez; se repetir, para."""
    chave = _fish_chave()
    pasta.mkdir(parents=True)
    wavs, t, ultima = [], 0.0, 0.0
    for n, (quem, texto) in enumerate(falas, 1):
        palavras = len(re.sub(r"\[[^\]]*\]", "", texto).split())
        mp3 = pasta / f"{n:02d}.mp3"
        for tentativa in (1, 2):
            dur = _fish_fala(texto, LOCUCAO_VOZES[quem], mp3, chave)
            if dur <= palavras * 0.6 + 1.5:          # ~0,4 s por palavra; bem acima disso é ruído
                break
            print(f"  fala {n}: {dur:.1f} s para {palavras} palavras, gerando de novo", flush=True)
        else:
            raise SystemExit(f"fala {n} saiu com {dur:.1f} s para {palavras} palavras duas vezes: {mp3}")
        print(f"  fala {n} ({quem}): {dur:.1f} s", flush=True)
        wav = pasta / f"{n:02d}.wav"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(mp3), "-ac", "1",
                        "-af", f"aresample=48000,apad=pad_dur={LOCUCAO_PAUSA}", str(wav)], check=True)
        wavs.append(wav)
        ultima, t = t, t + dur + LOCUCAO_PAUSA
    lista = pasta / "lista.txt"
    lista.write_text("".join(f"file '{w.name}'\n" for w in wavs))
    saida = pasta / "locucao.wav"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lista), "-c", "copy", str(saida)], check=True)
    return saida, ultima, t


def mixar_locucao(f, a, entrada, ini):
    """Acrescenta a f os filtros que põem a locução (input número `entrada`) em ini s por cima do áudio `a`,
    que abaixa enquanto ela fala. Devolve o rótulo do áudio mixado."""
    f.append(f"[{entrada}:a]loudnorm=I={LOCUCAO_LUFS}:TP=-1.5,aresample=48000,"
             f"adelay={ini * 1000:.0f}:all=1,apad,asplit[lo][lk]")
    f.append(f"{a}[lk]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[ld]")
    f.append("[ld][lo]amix=inputs=2:duration=first:normalize=0[al]")
    return "[al]"


def mixar_musica(f, a, entrada, dur):
    """Acrescenta a f os filtros que mixam a música (input número `entrada`) por baixo do áudio `a`;
    ela abaixa quando o jogo/narração sobe. Devolve o rótulo do áudio mixado."""
    f.append(f"[{entrada}:a]atrim=0:{dur:.3f},loudnorm=I={MUSICA_LUFS}:TP=-2,aresample=48000,"
             f"afade=t=in:d=0.5,afade=t=out:st={max(dur - 1.7, 0):.3f}:d=1.7[mu]")
    f.append(f"{a}asplit[ao][ak]")
    f.append("[mu][ak]sidechaincompress=threshold=0.25:ratio=3:attack=30:release=500[md]")
    f.append("[ao][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9[am]")
    return "[am]"


def sons(nome, ini, extra=()):
    """Efeitos sonoros do overlay `nome` (SFX no config) que entra em ini s, mais as deixas `extra` [(som, s)].
    Devolve [(arquivo, ini, s)] para juntar(efeitos=...): o arquivo começa s depois de ini (o pico na deixa)."""
    return [(SFX_SONS[som][0], ini, t - SFX_SONS[som][1]) for som, t in (*SFX.get(nome, ()), *extra)]


def mixar_sons(f, a, entrada, efeitos, dur):
    """Acrescenta a f os efeitos [(arquivo, t s no vídeo)] por cima do áudio `a` (t < 0: o começo do som fica de
    fora). Cada arquivo distinto entra uma vez como input, a partir do número `entrada`.
    Devolve o rótulo do áudio e a lista de arquivos, na ordem em que os inputs têm que entrar."""
    efeitos = [(arq, t) for arq, t in efeitos if -2 < t < dur]
    arquivos = list(dict.fromkeys(arq for arq, _ in efeitos))
    rotulos = []
    for i, arq in enumerate(arquivos):
        ts = [t for x, t in efeitos if x == arq]
        f.append(f"[{entrada + i}:a]aresample=48000,volume={SFX_VOLUME}dB,asplit={len(ts)}"
                 + "".join(f"[s{i}_{k}]" for k in range(len(ts))))
        for k, t in enumerate(ts):
            corte = f"atrim=start={-t:.3f},asetpts=PTS-STARTPTS," if t < 0 else ""
            f.append(f"[s{i}_{k}]{corte}adelay={max(t, 0) * 1000:.0f}:all=1[d{i}_{k}]")
            rotulos.append(f"[d{i}_{k}]")
    if rotulos:
        f.append(f"{a}{''.join(rotulos)}amix=inputs={len(rotulos) + 1}:duration=first:normalize=0[as]")
        a = "[as]"
    return a, arquivos


def juntar(trechos, saida, fade_fim=0.0, fade_ini=0.0, sobrepor=(), musica=None, efeitos=(), locucao=None):
    """trechos: lista de (inicio, fim) em segundos do rawvideo.
    sobrepor: lista de (MOV transparente do render_overlay, ini[, ss, dur]): o MOV entra em ini s
    do vídeo (ini < 0: -ini s antes do fim); com ss/dur, só esse pedaço do MOV. O que passar do fim é cortado.
    musica: WAV mixado por baixo do áudio original, que abaixa quando o jogo/narração sobe.
    efeitos: efeitos sonoros dos overlays, como sons() devolve (ini igual ao do overlay em sobrepor).
    fade_ini: s de fade-in só no áudio (o vídeo começa direto); os efeitos ficam fora dele.
    locucao: (WAV, ini s) da gerar_locucao, por cima de tudo; o resto do áudio abaixa enquanto ela fala."""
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
    for k, (mov, ini, *_) in enumerate(sobrepor):
        ini = ini if ini >= 0 else acum + ini
        f.append(f"[{len(clips) + k}:v]{OVERLAY_FILTRO},setpts=PTS-STARTPTS+{ini:.3f}/TB[ov{k}]")
        f.append(f"{v}[ov{k}]overlay=0:0:eof_action=pass[vo{k}]")
        v = f"[vo{k}]"
    if musica:
        a = mixar_musica(f, a, len(clips) + len(sobrepor), acum)
    if fade_ini:
        f.append(f"{a}afade=t=in:d={fade_ini}[ai]")
        a = "[ai]"
    a, arq_sons = mixar_sons(f, a, len(clips) + len(sobrepor) + bool(musica),
                             [(arq, (ini if ini >= 0 else acum + ini) + t) for arq, ini, t in efeitos], acum)
    if locucao:
        a = mixar_locucao(f, a, len(clips) + len(sobrepor) + bool(musica) + len(arq_sons), locucao[1])
    if fade_fim:
        st = acum - fade_fim
        f.append(f"{v}fade=out:st={st:.3f}:d={fade_fim}[vf]")
        f.append(f"{a}afade=out:st={st:.3f}:d={fade_fim}[af]")
        v, a = "[vf]", "[af]"
    if len(clips) == 1 and not fade_fim and not fade_ini and not sobrepor and not musica and not arq_sons \
            and not locucao:
        f.append("[0:v]null[vf]"); f.append("[0:a]anull[af]"); v, a = "[vf]", "[af]"

    script = saida.with_suffix(".filtergraph.txt")
    script.write_text(";\n".join(f))
    inputs = [x for c in clips for x in ("-i", str(c))]
    for mov, _, *trecho in sobrepor:
        inputs += [*(["-ss", f"{trecho[0]:.3f}", "-t", f"{trecho[1]:.3f}"] if trecho else []), "-i", str(mov)]
    if musica:
        inputs += ["-i", str(musica)]
    for arq in arq_sons:
        inputs += ["-i", str(arq)]
    if locucao:
        inputs += ["-i", str(locucao[0])]
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats", "-y", *inputs,
                    "-/filter_complex", str(script), "-map", v, "-map", a,
                    *VCODEC, *ACODEC, "-movflags", "+faststart", str(saida)], check=True)
    print(f"  pronto: {saida} ({acum / 60:.2f} min)")
