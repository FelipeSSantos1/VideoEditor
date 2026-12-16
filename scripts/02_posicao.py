"""PASSO 2b: lê a posição do piloto na tela (OCR do Apple Vision via ocrmac) a cada OCR_INTERVALO s.
Usa as duas tabelas do HUD:
- Relative: "23 [GT3] F Felipe": a posição vem colada no selo da classe.
- Race: "23 [logo] 6 F Felipe": os números à esquerda são a posição e o número do carro
  ("numero" no corrida.json, ou OCR_CARRO), que serve de âncora e é descartado.
As tabelas se mexem com a cabeça no VR; a Race fica inclinada, então a linha é seguida pela
inclinação entre o nome e o número do carro.
Saída (tempos absolutos no rawvideo.mp4, como a transcrição): edicao/posicao/posicao.tsv
(posição confirmada, uma linha a cada mudança), edicao/posicao/mudancas.txt (cada ganho ou perda de posição) e
edicao/posicao/leituras.tsv (bruto, frame a frame)."""
import re, subprocess, tempfile
from collections import Counter
from pathlib import Path
from config import *
from ocrmac import ocrmac

POSICAO = EDICAO / "posicao"
NOME = re.compile(OCR_PILOTO)
NUM = re.compile(r"\d{1,2}")


def linha(res, nome_box):
    """Tokens à esquerda do nome, com a distância vertical até a linha dele (y do Vision cresce para cima)."""
    x, y, w, h = nome_box
    cy = y + h / 2
    out = []
    for t, _, (x2, y2, w2, h2) in res:
        dx = x - (x2 + w2)
        if -0.01 < dx < 0.15 and abs(y2 + h2 / 2 - cy) < h * 2:
            out.append((dx, (y2 + h2 / 2) - cy, t.strip()))
    return sorted(out)


REL = re.compile(r"(\d{1,2})\s*[G68B][T1I]?3")             # Relative: "23 GT3" lido como "23 G13", "24 B3"…


def leituras(res, carro):
    """Posições lidas num frame: [('rel'|'race', pos)], uma por tabela em que o nome aparece."""
    pos = []
    for t, _, box in res:
        if not NOME.search(t):
            continue
        viz, h = linha(res, box), box[3]
        rel = [(abs(dy), m.group(1)) for dx, dy, t2 in viz
               if (m := REL.fullmatch(t2)) and abs(dy) < h * 0.6]
        if rel:
            pos.append(("rel", int(min(rel)[1])))
            continue
        # Race: âncora = número do carro, colado no nome; a posição vem antes dele, na mesma linha
        ancora = [(dx, dy, NUM.findall(t2)) for dx, dy, t2 in viz
                  if NUM.findall(t2) and NUM.findall(t2)[-1] == carro and abs(dy) < h * 0.6 and dx < 0.05]
        if not ancora:
            continue
        dxa, dya, nums = min(ancora)
        if len(nums) >= 2:                                      # "23 6" num pedaço só
            pos.append(("race", int(nums[-2])))
            continue
        incl = dya / max(dxa, 0.005)                            # inclinação da linha (painel torto no VR)
        cand = [(abs(dy - incl * dx), t2) for dx, dy, t2 in viz
                if re.fullmatch(r"\d{1,2}", t2) and dx > dxa + 0.01]
        if cand and min(cand)[0] < h * 0.45:
            pos.append(("race", int(min(cand)[1])))
    return pos


def hms(t):
    t = int(round(t))
    return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}"


POSICAO.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    print("  extraindo frames", flush=True)
    # só keyframes (~4x mais rápido que decodificar tudo) e um a cada OCR_INTERVALO s;
    # o showinfo dá o tempo real de cada frame salvo, na mesma ordem dos arquivos
    log = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "info", "-skip_frame", "nokey",
                          "-ss", str(SKIP_INICIO), "-i", str(VIDEO), "-vf",
                          f"select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,{OCR_INTERVALO})',"
                          "showinfo,scale=1920:-1", "-fps_mode", "passthrough", "-q:v", "3",
                          f"{tmp}/f_%05d.jpg"], capture_output=True, text=True, check=True).stderr
    tempos = [SKIP_INICIO + float(t) for t in re.findall(r"pts_time:([\d.]+)", log)]
    frames = sorted(Path(tmp).glob("f_*.jpg"))
    print(f"  OCR em {len(frames)} frames", flush=True)
    brutos = []
    for i, f in enumerate(frames):
        brutos.append(ocrmac.OCR(str(f), recognition_level="accurate", language_preference=["en-US"]).recognize())
        if i % 200 == 0:
            print(f"  {i}/{len(frames)}", flush=True)

carro = str(INFO.get("numero", OCR_CARRO))
por_frame = []
for i, res in enumerate(brutos):
    p = leituras(res, carro)
    por_frame.append((tempos[i], [v for _, v in p]))

# suavização: a posição só muda quando o novo valor aparece em 2 das últimas 3 leituras
# (no fim da corrida as leituras ficam raras, então não dá para exigir 2 por janela de tempo)
lidas = [(t, v) for t, vs in por_frame for v in vs]
tsv, mudancas, atual, ultimas = ["tempo\tposicao"], [], None, []
for t, v in lidas:
    ultimas = (ultimas + [(t, v)])[-3:]
    cont = Counter(x for _, x in ultimas)
    novo, n = cont.most_common(1)[0]
    if n >= 2 and novo != atual:
        quando = next(tt for tt, x in ultimas if x == novo)     # primeira leitura do valor novo
        if atual is not None:
            mudancas.append(f"{hms(quando)}  {atual}º → {novo}º  ({'ganhou' if novo < atual else 'perdeu'} "
                            f"{abs(atual - novo)})")
        atual = novo
    if atual is not None and (len(tsv) == 1 or not tsv[-1].endswith(f"\t{atual}")):
        tsv.append(f"{hms(t)}\t{atual}")
(POSICAO / "posicao.tsv").write_text("\n".join(tsv) + "\n")
(POSICAO / "leituras.tsv").write_text("tempo\tlidas\n" + "".join(          # bruto, frame a frame
    f"{hms(t)}\t{','.join(map(str, vs))}\n" for t, vs in por_frame if vs))
(POSICAO / "mudancas.txt").write_text("\n".join(mudancas) + "\n")
lidos = sum(1 for _, v in por_frame if v)
print(f"  frames com leitura: {lidos}/{len(por_frame)}; {len(mudancas)} mudanças de posição")
print(f"  pronto: {POSICAO / 'mudancas.txt'}")
