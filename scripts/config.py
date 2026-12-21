"""Configuração compartilhada. Todo script recebe a pasta da corrida como 1º argumento:
    .venv/bin/python scripts/03_calcular_cortes.py ~/Documents/Streaming/20261208
Os dados da corrida (início, pista, carro…) ficam em <pasta>/corrida.json, criado pelo 00_baixar.py."""
import json, sys
from pathlib import Path

EDITOR = Path(__file__).resolve().parents[1]         # pasta _editor
STREAMING = EDITOR.parent                            # onde ficam as pastas das corridas
VINHETA = EDITOR / "assets" / "introdicao.MP4"       # PASSO 7: fim do vídeo completo
VINHETA_4K60 = EDITOR / "assets" / "vinheta_4k60.mp4"
YTDLP = EDITOR / "bin" / "yt-dlp_macos"

if Path(sys.argv[0]).name not in ("00_baixar.py", "08_seo.py"):
    if len(sys.argv) < 2:
        raise SystemExit(f"uso: python {Path(sys.argv[0]).name} <pasta da corrida>")
    ROOT = Path(sys.argv[1]).expanduser().resolve()
    INFO = json.loads((ROOT / "corrida.json").read_text())
    VIDEO = ROOT / "rawvideo.mp4"
    SKIP_INICIO = INFO["inicio_s"]                   # PASSO 0: descarta intro/classificação
    EDICAO = ROOT / "edicao"
    TRANSCRICAO = EDICAO / "transcricao"
    CORTES = EDICAO / "cortes"
    SAIDA = EDICAO / "saida"
    LOGS = EDICAO / "logs"

WHISPER_MODEL = "mlx-community/whisper-large-v3-mlx"
IDIOMA = "pt"

# PASSO 2b: posição lida na tela (OCR)
OCR_PILOTO = r"[FS]\s*Felipe"   # nome do piloto como aparece nas tabelas Race e Relative
OCR_INTERVALO = 2            # s entre frames lidos
# disputa (só ataque) = gap para o carro da frente, lido na tabela Race, abaixo de DISPUTA_GAP s
DISPUTA_GAP = 1.0            # entra na disputa abaixo disto
DISPUTA_SAI = 1.2            # sai acima disto (folga contra leitura que oscila)
DISPUTA_BURACO = 15          # s sem leitura colada que ainda contam como a mesma disputa
DISPUTA_MIN = 15             # s de duração mínima
DISPUTA_EXTRA_MAX = 90       # PASSO 3: corte que cai no meio de uma disputa cresce no máximo X s em cada ponta
DISPUTA_COMECO = (10, 20)    # PASSO 3: se o começo ainda ficou de fora, trecho de X s antes a Y s depois dele
DISPUTA_FIM = (30, 10)       # PASSO 3: idem para o fim: os últimos X s da disputa e Y s depois

# PASSO 3
PRE_PADRAO = 20      # s antes da fala
POS_FALA = 5         # s depois do fim da fala
GAP_UNIR = 5         # une trechos a menos de X s
# pit do Felipe (categoria "box"): fala_inicio = entrada no pit lane, fala_fim = saída do box (tempos da tela).
# Só aparecem a entrada (X s antes a Y s depois) e a saída (X s antes a Y s depois); o carro parado fica de fora.
BOX_ENTRADA = (10, 10)
BOX_SAIDA = (3, 25)

# PASSO 4
ALVO_MIN = 20 * 60
ALVO_MAX = 25 * 60
XFADE = 0.5

# Encoder (Mac M1 Pro: sem NVENC -> VideoToolbox)
VCODEC = ["-c:v", "h264_videotoolbox", "-b:v", "80M", "-maxrate", "120M",
          "-profile:v", "high", "-pix_fmt", "yuv420p"]
VCODEC_INTERMEDIARIO = ["-c:v", "h264_videotoolbox", "-b:v", "160M",
                        "-profile:v", "high", "-pix_fmt", "yuv420p"]
ACODEC = ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"]

# PASSO 6
ABERTURA_DUR = 30
ABERTURA_TOP = 5
ABERTURA_TITULO = "O QUE VEM POR AÍ"     # faixa fixa no canto da abertura
FADE_INICIO = 3.5      # s de fade-in no áudio do começo do vídeo (só o som; a imagem começa direto)

# Trilha de fundo da abertura, gerada a cada corrida pelo ACE-Step (seed = data da corrida,
# então a mesma corrida gera a mesma música). Vazio = sem música.
# Instalação: ACE_STEP clonado + `uv sync`; modelos em ~/.cache/ace-step (acestep-download).
MUSICA_ESTILO = ("high-energy racing trailer, aggressive electric guitar riffs, hard rock drums, "
                 "fast tempo, adrenaline, epic build-up, instrumental")
MUSICA_BPM = 140
MUSICA_LUFS = -19      # volume da música antes da mixagem (o jogo + narração ficam em ~-16)
ACE_STEP = Path.home() / "Projects" / "Playground" / "ACE-Step-1.5"

# Locução da abertura (fish.audio): o resumo do vídeo falado pelo narrador e pela comentarista da live.
# As falas vêm de "locucao" no corrida.json (escrita no passo 4); sem ela, a abertura sai sem locução.
# Cada fala é gerada numa chamada própria (o diálogo numa chamada só às vezes vira ruído).
# Chave em FISH_API_KEY; se não estiver no ambiente, é lida de FISH_CHAVE_ARQUIVO (um `export` do zsh).
LOCUCAO_VOZES = {"narrador": "560e05c0995141e08d3914d95a54792e",
                 "comentarista": "78238cd2ec684ec3a7dd417320ee4b25"}
LOCUCAO_MODELO = "s2.1-pro"
LOCUCAO_PAUSA = 0.3      # s entre as falas
LOCUCAO_LUFS = -14       # volume da locução (o resto da abertura abaixa enquanto ela fala)
FISH_CHAVE_ARQUIVO = Path.home() / ".zshlocal"

# PASSO 6b: Shorts (09_shorts.py), um por lance da abertura. Janela em s em volta do lance:
SHORTS_ANTES = 4       # antes do começo do lance (o mesmo da abertura)
SHORTS_DEPOIS = 2      # depois do fim da fala do narrador sobre ele
SHORTS_MIN = 15
SHORTS_MAX = 45        # overlays/short tem 45 s; não passe disso

# PASSO 4 e 7: texto nos últimos FINAL_DUR s do vídeo completo (fim da corrida + vinheta),
# junto com o card do YouTube que leva para a live completa. As setas são animadas no overlay.
FINAL_DUR = 10
FINAL_TITULO = "A CORRIDA INTEIRA, SEM CORTES"     # vazio = sem texto

# PASSO 4: selo de posição (overlays/selo) em cada mudança do posicao.tsv que entra nos cortes,
# verde quando ganha e vermelho quando perde. O slot de 4,5 s tem que bater com overlays/selo.
SELO_DUR = 4.5

# PASSO 4: resumo da corrida (gráfico da posição + números) nos RESUMO_DUR s antes do card final.
# Os números vêm de "resumo" no corrida.json (escrito no passo 4); o gráfico, de posicao/posicao.tsv.
# Sem "resumo" no corrida.json, o vídeo sai sem ele. A duração tem que bater com overlays/resumo.
RESUMO_DUR = 12
RESUMO_CAMPOS = [("ultrapassagens", "ULTRAPASSAGENS"), ("rodadas", "RODADAS"), ("batidas", "BATIDAS E TOQUES"),
                 ("amarelas", "BANDEIRA AMARELA"), ("pits", "PIT STOPS"), ("melhor_volta", "MELHOR VOLTA")]

# Overlays animados (HyperFrames: HTML -> MOV com transparência). Visual e duração em
# overlays/<nome>/index.html (a duração lá tem que bater com ABERTURA_DUR e FINAL_DUR).
# Precisa de Node.js 22.19+ (brew install node).
OVERLAYS = EDITOR / "overlays"
HYPERFRAMES = ["npx", "--yes", "hyperframes@0.10.46"]

# Efeitos sonoros das animações dos overlays (assets/sfx, CC0; origem em CREDITOS.md).
# som -> (arquivo, s do começo do arquivo até o pico): o pico cai no tempo da deixa.
SFX_SONS = {"whoosh": (EDITOR / "assets" / "sfx" / "whoosh.wav", 0.25),
            "impacto": (EDITOR / "assets" / "sfx" / "impacto.wav", 0.0)}
SFX_VOLUME = -8      # dB sobre os arquivos (pico em -1 dB); o jogo + narração ficam em ~-16 LUFS
# deixas de cada overlay: (som, s depois que o overlay entra), batendo com a animação em overlays/<nome>.
# A abertura ganha também um impacto em cada troca de lance e na pergunta do fim (06_abertura.py).
SFX = {"selo": [("whoosh", 0.12), ("impacto", 0.6)],
       "resumo": [("whoosh", 0.2), ("impacto", 0.45), ("impacto", 0.95)],
       "final": [("whoosh", 0.15)],
       "abertura": [("whoosh", 0.1)],
       "short": [("whoosh", 0.25)]}

# PASSO 10: pesquisa de SEO (scripts/08_seo.py). Idioma -> (hl, gl) do autocomplete, da API e do Trends.
SEO_IDIOMAS = {"pt": ("pt", "BR"), "en": ("en", "US")}
SEO_SEMENTES_FIXAS = ["le mans ultimate", "lmu", "le mans ultimate vr", "sim racing vr"]
SEO_CACHE_H = 24             # horas de cache das respostas (autocomplete, API e Trends)
SEO_TERMOS_OUTLIERS = 4      # 3 a 5 termos na busca de outliers (cada search.list custa 100 unidades)
SEO_TRENDS_MAX = 8           # termos consultados no Google Trends (ele bloqueia rápido)
SEO_NICHO = ["le mans ultimate", "lmu", "sim racing", "simracing", "iracing", "vr", "simulador"]  # a busca de outliers só usa termos com um destes
SEO_DURACAO_MIN = 240        # s; vídeos mais curtos (Shorts) ficam fora dos outliers


def seg(hms):
    s = 0
    for p in str(hms).split(":"):
        s = s * 60 + float(p)
    return s


def proximo_livre(arq):
    """arq se não existir; senão arq_v2, arq_v3… (nunca sobrescreve)."""
    arq = Path(arq)
    if not arq.exists():
        return arq
    n = 2
    while (alvo := arq.with_name(f"{arq.stem}_v{n}{arq.suffix}")).exists():
        n += 1
    return alvo


def carregar_momentos():
    """Lê cortes/momentos.tsv (editável à mão). Colunas:
    fala_inicio fala_fim categoria nota essencial(1/vazio) pre(s, opcional) descricao
    [top (1..5)] [abertura_offset (s em relação à fala onde começa o lance na abertura)]
    [pos (s depois do fim da fala; substitui POS_FALA)]"""
    out = []
    for linha in (CORTES / "momentos.tsv").read_text().splitlines():
        if not linha.strip() or linha.startswith("#"):
            continue
        c = linha.split("\t") + [""] * 10
        m = {"fala_inicio": seg(c[0]), "fala_fim": seg(c[1]), "categoria": c[2], "nota": int(c[3]),
             "essencial": c[4] == "1", "descricao": c[6]}
        if c[5]:
            m["pre"] = float(c[5])
        if c[7]:
            m["top"] = int(c[7])
        if c[8]:
            m["abertura_offset"] = float(c[8])
        if c[9]:
            m["pos"] = float(c[9])
        out.append(m)
    return out
