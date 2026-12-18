"""PASSO 2b: lê a posição do piloto na tela (OCR do Apple Vision via ocrmac) a cada OCR_INTERVALO s.
Usa as duas tabelas do HUD:
- Relative: "23 [GT3] F Felipe": a posição vem colada no selo da classe.
- Race: "23 [logo] 6 F Felipe": os números à esquerda são a posição e o número do carro
  (o LMU sorteia um a cada corrida; é detectado aqui), que serve de âncora e é descartado.
As tabelas se mexem com a cabeça no VR; a Race fica inclinada, então a linha é seguida pela
inclinação entre o nome e o número do carro.
Saída (tempos absolutos no rawvideo.mp4, como a transcrição): edicao/posicao/posicao.tsv
(posição confirmada, uma linha a cada mudança), edicao/posicao/mudancas.txt (cada ganho ou perda de posição),
edicao/posicao/disputas.tsv (trechos colado no carro da frente, pelo gap da Race) e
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
GAP = re.compile(r"-(\d{1,3}\.\d)(?!\d)")                  # Race: "-1.0" (não pega "-0.114" nem "-0.28" do HUD)


def gap_frente(res, nome_box):
    """Gap para o carro da frente na Race. O gap é relativo ao piloto (linhas de cima negativas, a dele vazia),
    então o carro logo à frente é o negativo de menor valor; serve com a tabela torta. Só tokens à direita
    do nome e na altura da tabela (de 1 linha abaixo a ~5 acima), para não pegar o resto do HUD."""
    x, y, w, h = nome_box
    cy = y + h / 2
    gaps = [float(m.group(1)) for t, _, (x2, y2, w2, h2) in res
            if (m := GAP.match(t.strip())) and 0 < x2 - (x + w) < 0.25 and -h < y2 + h2 / 2 - cy < h * 10]
    return min(gaps, default=None)


def leituras(res, carro):
    """Posições lidas num frame: [('rel'|'race', pos)], uma por tabela em que o nome aparece,
    mais ('gap', s) com o gap para o carro da frente quando a Race aparece."""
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
        if (g := gap_frente(res, box)) is not None:
            pos.append(("gap", g))
        if len(nums) >= 2:                                     # "23 6" num pedaço só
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



def numero_do_carro(brutos):
    """O número do carro muda a cada corrida (o LMU sorteia). Na Race ele é o número colado à esquerda
    do nome; na Relative o que fica colado é o selo da classe ("3 GT3"), descartado. Vale o mais lido."""
    cont = Counter()
    for res in brutos:
        for t, _, box in res:
            if not NOME.search(t):
                continue
            perto = [(dx, t2) for dx, dy, t2 in linha(res, box) if abs(dy) < box[3] * 0.6 and dx < 0.05]
            if perto and re.fullmatch(r"[\d\s]+", t2 := min(perto)[1]):      # "29" ou "3 29"; nunca "GT3"
                cont[NUM.findall(t2)[-1]] += 1
    if not cont:
        raise SystemExit("número do carro não encontrado: o nome do piloto (OCR_PILOTO) não apareceu na tabela Race")
    carro, n = cont.most_common(1)[0]
    print(f"  número do carro: {carro} ({n} de {sum(cont.values())} leituras; outros: {cont.most_common(4)[1:]})",
          flush=True)
    return carro


carro = numero_do_carro(brutos)
por_frame = []
for i, res in enumerate(brutos):
    p = leituras(res, carro)
    por_frame.append((tempos[i], [v for k, v in p if k != "gap"], next((v for k, v in p if k == "gap"), None)))

# suavização: a posição só muda quando o novo valor aparece em 2 das últimas 3 leituras
# (no fim da corrida as leituras ficam raras, então não dá para exigir 2 por janela de tempo)
lidas = [(t, v) for t, vs, _ in por_frame for v in vs]
tsv, mudancas, atual, ultimas, serie = ["tempo\tposicao"], [], None, [], []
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
        tsv.append(f"{hms(quando)}\t{atual}")                 # mesmo tempo do mudancas.txt
        serie.append((quando, atual))

# disputas (só ataque): gap para o carro da frente abaixo de DISPUTA_GAP s por DISPUTA_MIN s ou mais.
# Uma leitura entre DISPUTA_GAP e DISPUTA_SAI não abre nem fecha; mais de DISPUTA_BURACO s sem
# leitura colada fecha.
abertas, d = [], None
for t, _, g in por_frame:
    if g is None:
        continue
    if d and (g > DISPUTA_SAI or t - d[1] > DISPUTA_BURACO):
        abertas.append(d); d = None
    if g < DISPUTA_GAP:
        d = [d[0], t, min(d[2], g)] if d else [t, t, g]
if d:
    abertas.append(d)
disputas = ["inicio\tfim\tgap_min\tposicao"]
for ini, fim, gmin in abertas:
    if fim - ini < DISPUTA_MIN:
        continue
    ps = [next((p for tt, p in reversed(serie) if tt <= ini), serie[0][1] if serie else "?")]
    ps += [p for tt, p in serie if ini < tt <= fim + 10]                # ultrapassagem no fim da disputa
    disputas.append(f"{hms(ini)}\t{hms(fim)}\t{gmin:.1f}\t{' → '.join(f'{p}º' for p in ps)}")

(POSICAO / "posicao.tsv").write_text("\n".join(tsv) + "\n")
(POSICAO / "leituras.tsv").write_text("tempo\tlidas\tgap\n" + "".join(          # bruto, frame a frame
    f"{hms(t)}\t{','.join(map(str, vs))}\t{'' if g is None else g}\n" for t, vs, g in por_frame
    if vs or g is not None))
(POSICAO / "mudancas.txt").write_text("\n".join(mudancas) + "\n")
(POSICAO / "disputas.tsv").write_text("\n".join(disputas) + "\n")
lidos = sum(1 for _, v, _ in por_frame if v)
com_gap = sum(1 for *_, g in por_frame if g is not None)
print(f"  frames com leitura: {lidos}/{len(por_frame)}; com gap: {com_gap}; {len(mudancas)} mudanças de posição; "
      f"{len(disputas) - 1} disputas")
print(f"  pronto: {POSICAO / 'mudancas.txt'}")
