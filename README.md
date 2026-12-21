# Editor de corridas LMU in VR

Transforma a live de uma corrida (Le Mans Ultimate em VR, com narração) em um vídeo de melhores momentos pronto para o YouTube.

## Como disparar

1. Abra esta pasta (`~/Documents/Streaming/_editor`) no Claude Code.
2. Digite:

```
/nova-corrida <URL da live> inicio=<h:mm:ss> pista=<nome> carro=<nome> classe=<classe> [revisar=true]
```

Exemplo:

```
/nova-corrida https://www.youtube.com/live/XXXXXXXX inicio=18:00 pista=Silverstone carro=Corvette classe=GT3
```

Para revisar antes de juntar, acrescente `revisar=true`:

```
/nova-corrida https://www.youtube.com/live/XXXXXXXX inicio=18:00 pista=Silverstone carro=Corvette classe=GT3 revisar=true
```

Sem a skill, também funciona em texto livre: "edita a corrida <URL>, largada em 18:00, Silverstone, Corvette GT3".

## O que informar

| Dado | Obrigatório | Como achar |
|---|---|---|
| URL da live | ✅ | Link do vídeo no YouTube |
| `inicio` | ✅ | Tempo no vídeo em que a corrida começa, depois da intro e da classificação. Pode ser um pouco antes da largada (volta de apresentação). |
| `pista` | ✅ | Ex.: Silverstone, Spa, Monza |
| `carro` | ✅ | Ex.: Corvette, Ferrari, BMW |
| `classe` | opcional | GT3, Hypercar, LMP2… |
| `revisar` | opcional | `false` (padrão): faz tudo direto e entrega o vídeo final com a pasta limpa. `true`: para antes de juntar para você revisar. |

## O que acontece

1. **Download** da live em 4K para `~/Documents/Streaming/<AAAAMMDD>/`.
2. **Conferência da largada** nos frames. Se o `inicio` não bater, o Claude pergunta.
3. **Transcrição** da narração com Whisper (~6 min).
4. **Escolha dos momentos:** ultrapassagens, batidas, pit stops, largada e bandeirada, cada um com nota de 1 a 5.
5. **Render** do vídeo principal (20–25 min, com um selo a cada ganho ou perda de posição e o resumo da corrida antes do card final), da abertura de 30 s com "O QUE VEM POR AÍ" e de 5 Shorts verticais, um por lance da abertura.
6. **youtube.md** com título, descrição com capítulos, tags e contexto para a capa.
7. **Com `revisar=false` (padrão):** junta vinheta + abertura + corrida, confere, faz a limpeza e entrega o vídeo final.
   **Com `revisar=true`:** ⏸ pausa para revisão. Você recebe a abertura e a corrida em arquivos separados.

Do comando até o vídeo final (ou até a revisão): **~60–75 min**, mais o tempo do download.

Mesmo sem revisão, o Claude para e pergunta se algo falhar ou ficar ambíguo (largada fora do lugar, duração fora de 20–25 min, erro no render). Nesse caso nada é apagado.

## Revisão (só com `revisar=true`)

Assista aos arquivos e responda:

- **"ok"**: o Claude junta vinheta + abertura + corrida + vinheta e faz a limpeza.
- **Ajustes**, com os tempos do vídeo final. Por exemplo:
  - "em 13:25 não corta, deixa rolar mais 3 min"
  - "tira o lance de 8:40"
  - "começa o lance de 10:12 uns 5 s antes"
  - "troca o lance do Ryan na abertura"

A cada ajuste sai uma versão nova (`_v2`, `_v3`…), e o Claude pede o OK de novo.

## Resultado final

No fim (direto com `revisar=false`, ou depois do OK com `revisar=true`), a pasta da corrida fica **só** com:

```
~/Documents/Streaming/<AAAAMMDD>/
├── video_completo.mp4   ← para subir no YouTube
├── youtube.md           ← título, descrição, tags, Shorts e contexto da capa
└── shorts/short_1..5.mp4 ← Shorts verticais (1080x1920)
```

Todo o resto (vídeo bruto, transcrição, cortes, cache) é apagado de verdade, sem passar pela Lixeira. O vídeo bruto pode ser baixado de novo do YouTube. Com `revisar=false`, ajustes depois da entrega exigem baixar e editar de novo.

## Capa

Cole o `prompt_capa.md` no gerador de imagem:

1. Troque `[NOME DA PISTA]`, `[MARCA DO CARRO]` e `[CLASSE]`.
2. Cole a seção **"Contexto para a capa"** do `youtube.md` no lugar indicado.
3. Anexe a sua foto.

## Personalizar

Tudo fica em `scripts/config.py`:

| O quê | Variável |
|---|---|
| Duração alvo do vídeo | `ALVO_MIN`, `ALVO_MAX` |
| Texto da faixa da abertura | `ABERTURA_TITULO` |
| Texto do card final | `FINAL_TITULO` |
| Fade-in do áudio no começo do vídeo | `FADE_INICIO` |
| Duração e números do resumo da corrida | `RESUMO_DUR`, `RESUMO_CAMPOS` |
| Duração do selo de posição | `SELO_DUR` (tem que bater com `overlays/selo`) |
| Janela e duração dos Shorts | `SHORTS_ANTES`, `SHORTS_DEPOIS`, `SHORTS_MIN`, `SHORTS_MAX` |
| Estilo e volume da música da abertura (vazio = sem música) | `MUSICA_ESTILO`, `MUSICA_BPM`, `MUSICA_LUFS` |
| Visual dos overlays (cores, fonte, animação) | `overlays/<abertura, selo, resumo, final, short>/index.html` |
| Qualidade do vídeo | `VCODEC` |

Para trocar a vinheta, substitua `assets/introdicao.MP4` e apague `assets/vinheta_4k60.mp4`, que é recriada sozinha.

## Requisitos (já instalados neste Mac)

- `ffmpeg`, `node` e `uv` (Homebrew). O Node roda o HyperFrames (`npx hyperframes`), que transforma os overlays em HTML em vídeo com transparência.
- `python3` do Mac com `mlx-whisper`, `Pillow` e `ocrmac` (OCR da posição). O `pyobjc` 12 não roda no Python 3.9 do Mac, então fixe a versão 11:
  ```bash
  /usr/bin/python3 -m pip install --user mlx-whisper pillow "pyobjc-core<12" "pyobjc-framework-Vision<12" "pyobjc-framework-Cocoa<12" "pyobjc-framework-Quartz<12" "pyobjc-framework-CoreML<12" ocrmac
  ```
- ACE-Step 1.5 (música da abertura) em `~/Projects/Playground/ACE-Step-1.5` e modelos (~11 GB) em `~/.cache/ace-step`:
  ```bash
  git clone https://github.com/ace-step/ACE-Step-1.5.git ~/Projects/Playground/ACE-Step-1.5
  cd ~/Projects/Playground/ACE-Step-1.5 && uv sync && ln -s ~/.cache/ace-step checkpoints
  uv run acestep-download --dir ~/.cache/ace-step
  uv run acestep-download --dir ~/.cache/ace-step --model acestep-5Hz-lm-0.6B --skip-main
  ```
- Chave da API do fish.audio (locução da abertura) em `FISH_API_KEY`. Se ela não estiver no ambiente, o 06 lê do `~/.zshlocal` (`export FISH_API_KEY="..."`). Nunca no repositório. As vozes do narrador e da comentarista ficam em `LOCUCAO_VOZES` no `config.py`.
- `bin/yt-dlp_macos`. Se o download começar a falhar, atualize com `bin/yt-dlp_macos -U`.
- `deno` (Homebrew). O yt-dlp usa o deno para resolver o desafio JavaScript do YouTube. Sem ele, o YouTube só devolve imagens e nenhum formato de vídeo (`Only images are available`):
  ```bash
  brew install deno
  ```
- **Cookies do YouTube vindos do Brave.** Sem eles, o YouTube bloqueia com "Sign in to confirm you're not a bot". O arquivo `~/.config/yt-dlp/config` contém:
  ```
  --cookies-from-browser brave
  ```
  Isso exige:
  - Estar logado no YouTube no Brave.
  - Dar ao **Claude** o **Acesso Total ao Disco** (Ajustes do Sistema → Privacidade e Segurança) e reiniciar o app. Sem isso, o macOS bloqueia a leitura do perfil do Brave (`Operation not permitted`).
- **`noclobber` ligado no shell.** O `>` não sobrescreve arquivos que já existem, e o comando falha sem rodar. A skill usa `>|` nos logs. Ao rodar algo à mão, use `>|` ou um nome de arquivo novo.

## Estrutura

```
_editor/
├── README.md
├── CLAUDE.md                         regras para o Claude
├── prompt_capa.md                    prompt da thumbnail
├── .claude/skills/nova-corrida/      roteiro do /nova-corrida + exemplos
├── assets/                           vinheta
├── bin/yt-dlp_macos                  downloader
└── scripts/
    ├── config.py                     parâmetros
    ├── 00_baixar.py                  download + corrida.json
    ├── 01_transcrever.py             Whisper
    ├── 02_posicao.py                 posição na tela (OCR)
    ├── 03_calcular_cortes.py         cortes de 20–25 min
    ├── 04_render_final.py            vídeo principal + FCPXML (DaVinci)
    ├── 05_capitulos.py               capítulos do YouTube
    ├── 06_abertura.py                abertura de 30 s com título
    ├── 07_juntar.py                  vinheta + abertura + corrida + vinheta
    ├── 09_shorts.py                  Shorts verticais dos lances da abertura
    ├── 08_seo.py                     pesquisa de SEO (autocomplete, YouTube API, Trends, vidIQ)
    └── render.py                     funções de render
```
