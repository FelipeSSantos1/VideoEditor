# Editor de corridas LMU in VR

Projeto que transforma a live de uma corrida (Le Mans Ultimate em VR, narrada em PT-BR) em vídeo de melhores momentos para o YouTube.
Para uma corrida nova, use a skill `/nova-corrida` (roteiro completo em `.claude/skills/nova-corrida/SKILL.md`).

## Estrutura
- `scripts/`: pipeline numerado (00 baixar → 01 transcrever + 02 posição (OCR) → 03 cortes → 04 corrida + FCPXML → 05 capítulos → 06 abertura → 09 Shorts → 07 juntar → 08 SEO; o 08 também roda sozinho com `/nova-corrida --seo-only`). `config.py` tem todos os parâmetros.
- `overlays/`: projetos HyperFrames (HTML → MOV transparente) da abertura, do selo de posição, do resumo da corrida, do card final e do título dos Shorts, com a identidade visual do canal.
- `assets/`: vinheta (`introdicao.MP4`), a versão convertida para 4K60 (`vinheta_4k60.mp4`, reaproveitada) e `sfx/` (efeitos sonoros CC0 das animações dos overlays; deixas em `SFX` no `config.py`).
- `bin/yt-dlp_macos`: downloader.
- `prompt_capa.md`: prompt da thumbnail (recebe a seção "Contexto para a capa" do youtube.md).
- Ferramentas globais (instaladas uma vez): `python3` do Mac com `mlx-whisper`, `Pillow` e `ocrmac` (comando completo no README; o `pyobjc` precisa ser < 12) e `ffmpeg`, `node` e `uv` do Homebrew (o `node` roda o HyperFrames, que gera os overlays animados de `overlays/`; o `uv` roda o ACE-Step em `~/Projects/Playground/ACE-Step-1.5`, que gera a música da abertura). A locução da abertura sai do fish.audio (chave em `FISH_API_KEY` ou no `~/.zshlocal`). Rode sempre `python3 scripts/XX.py <pasta da corrida>`. Sem venv.
- Cada corrida fica em `~/Documents/Streaming/<AAAAMMDD>/`. Durante a edição: `corrida.json`, `rawvideo.mp4` e `edicao/{transcricao,cortes,saida,logs}`. No fim (direto com `revisar=false`, o padrão; depois do OK com `revisar=true`): só `video_completo.mp4`, `youtube.md` e `shorts/`.

## Regras
- Responda em português do Brasil.
- Nunca sobrescreva arquivos. Os scripts geram `_v2`, `_v3`… sozinhos. Só apague na limpeza final da skill (com `revisar=false`, a própria chamada da skill autoriza; com `revisar=true`, depois do OK do usuário); fora disso, peça confirmação explícita.
- Se algo falhar ou ficar ambíguo, pergunte em vez de adivinhar.
- Renders longos (04, 06) rodam em background, com log em `edicao/logs/`.
- Anote quanto tempo cada etapa levou e informe no final.
- Mac M1 Pro: sem NVENC, encoder `h264_videotoolbox`.
