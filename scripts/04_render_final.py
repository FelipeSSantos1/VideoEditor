"""PASSO 5: vídeo final + timeline FCPXML (DaVinci Resolve) a partir de cortes/cortes.json."""
import json, subprocess
from fractions import Fraction
from config import *
from render import juntar, render_overlay, sons

trechos = json.loads((CORTES / "cortes.json").read_text())
SAIDA.mkdir(parents=True, exist_ok=True)

# ---- FCPXML (só cortes; no Resolve: selecione tudo e Ctrl+T para adicionar dissolves)
fps = Fraction(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                        "stream=r_frame_rate", "-of", "csv=p=0", str(VIDEO)]).decode().strip())
dur_total = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                           "-of", "csv=p=0", str(VIDEO)]))
fd = 1 / fps


def rt(seg):  # segundos -> tempo racional em frames inteiros
    frames = round(Fraction(seg) * fps)
    return f"{frames * fd.numerator}/{fd.denominator}s"


clips, offset = [], 0.0
for t in trechos:
    d = t["fim"] - t["inicio"]
    clips.append(f'        <asset-clip ref="r2" offset="{rt(offset)}" start="{rt(t["inicio"])}" '
                 f'duration="{rt(d)}" name="{VIDEO.name}" format="r1" tcFormat="NDF"/>')
    offset += d
xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE fcpxml>
<fcpxml version="1.9">
  <resources>
    <format id="r1" frameDuration="{fd.numerator}/{fd.denominator}s" width="3840" height="2160"/>
    <asset id="r2" name="{VIDEO.name}" start="0s" duration="{rt(dur_total)}" hasVideo="1" hasAudio="1"
           format="r1" audioSources="1" audioChannels="2" audioRate="48000">
      <media-rep kind="original-media" src="{VIDEO.as_uri()}"/>
    </asset>
  </resources>
  <library>
    <event name="Corrida editada">
      <project name="Corrida - melhores momentos">
        <sequence format="r1" duration="{rt(offset)}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k">
          <spine>
{chr(10).join(clips)}
          </spine>
        </sequence>
      </project>
    </event>
  </library>
</fcpxml>
'''
video = proximo_livre(SAIDA / "corrida_final.mp4")          # corrida_final.mp4, _v2, _v3…
fcpxml = video.with_name(video.stem.replace("corrida_final", "timeline_final") + ".fcpxml")
fcpxml.write_text(xml)
print(f"FCPXML salvo: {fcpxml.name}")

# texto final: começa FINAL_DUR s antes do fim do vídeo completo, então na corrida fica só
# o começo do overlay (o 07 põe o resto dele por cima da vinheta)
vinheta_dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                             "-of", "csv=p=0", str(VINHETA)]))
ultimos = max(FINAL_DUR - vinheta_dur, 0.001)
sobrepor, efeitos = [], []
posicao = []                             # [(t no rawvideo, posição)], uma linha por mudança (02_posicao.py)
arq = EDICAO / "posicao" / "posicao.tsv"
for linha in (arq.read_text().splitlines()[1:] if arq.exists() else []):
    t, p = linha.split("\t")
    posicao.append((seg(t), int(p)))

# selos de posição: um por mudança que cai dentro dos cortes, no tempo em que aparece na tela.
# Mudanças a menos de SELO_DUR s umas das outras viram um selo só (de -> posição final).
dur_corrida = sum(t["fim"] - t["inicio"] for t in trechos) - XFADE * (len(trechos) - 1)
limite = dur_corrida - ultimos - (RESUMO_DUR if INFO.get("resumo") else 0) - SELO_DUR
selos, acum = [], 0.0
for t in trechos:
    for (_, de), (tm, para) in zip(posicao, posicao[1:]):
        if t["inicio"] <= tm < t["fim"] - 1 and (onde := acum + tm - t["inicio"]) < limite:
            if selos and onde - selos[-1][0] < SELO_DUR:
                selos[-1][2] = para
            else:
                selos.append([onde, de, para])
    acum += t["fim"] - t["inicio"] - XFADE
selos = [s for s in selos if s[1] != s[2]][:60]
if selos:
    print(f"  {len(selos)} selos de posição (HyperFrames)", flush=True)
    mov = render_overlay("selo", {"selos": json.dumps([[de, para] for _, de, para in selos])},
                         proximo_livre(CORTES / "selos_overlay.mov"), fim=len(selos) * SELO_DUR)
    sobrepor += [(mov, onde, k * SELO_DUR, SELO_DUR) for k, (onde, _, _) in enumerate(selos)]
    efeitos += [x for onde, _, _ in selos for x in sons("selo", onde)]
if resumo := INFO.get("resumo"):         # resumo da corrida, terminando onde começa o card final
    fim = trechos[-1]["fim"]
    serie = [[round((t - SKIP_INICIO) / 60, 2), p] for t, p in posicao if t <= fim]
    if serie:
        serie.append([round((fim - SKIP_INICIO) / 60, 2), serie[-1][1]])   # a linha vai até a bandeirada
    print("  overlay do resumo (HyperFrames)", flush=True)
    sobrepor.append((render_overlay("resumo", {
        "largada": str(resumo.get("largada", "")), "final": str(resumo.get("final", "")),
        "classe": INFO.get("classe", "").upper(),
        "geral": f"{resumo['geral']}º NO GERAL" if resumo.get("geral") else "",
        "serie": json.dumps(serie),
        "stats": json.dumps([[str(resumo[k]).upper(), rotulo] for k, rotulo in RESUMO_CAMPOS
                             if resumo.get(k) not in (None, "")]),
    }, proximo_livre(CORTES / "resumo_overlay.mov")), -(ultimos + RESUMO_DUR)))
    efeitos += sons("resumo", -(ultimos + RESUMO_DUR))
if FINAL_TITULO:
    sobrepor.append((render_overlay("final", {"titulo": FINAL_TITULO},
                                    proximo_livre(CORTES / "final_overlay.mov")), -ultimos))
    efeitos += sons("final", -ultimos)
juntar([(t["inicio"], t["fim"]) for t in trechos], video, sobrepor=sobrepor, efeitos=efeitos)
