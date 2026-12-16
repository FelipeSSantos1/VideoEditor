---
name: nova-corrida
description: Edita uma live de corrida do Le Mans Ultimate (YouTube) em vídeo de melhores momentos com abertura de 30 s, vinheta e youtube.md. Use quando o usuário colar a URL de uma live nova ou digitar /nova-corrida.
argument-hint: URL inicio=h:mm:ss pista=<nome> carro=<nome> [classe=GT3] [numero=6] [revisar=false]
---

# /nova-corrida: roteiro completo

Entrada: `$ARGUMENTS`. São obrigatórios **URL**, **inicio** (momento da largada no vídeo do YouTube), **pista** e **carro**; **classe** é opcional (GT3, Hypercar, LMP2…). **numero** é opcional: o número do carro na tabela Race (padrão `OCR_CARRO` = 6); passe para o 00 com `--numero`. **revisar** é opcional, `true` ou `false`, e o padrão é `false`:
- `revisar=false` (ou sem a flag): faz tudo de ponta a ponta sem parar. No passo 8 confere e segue direto para o passo 9 (juntar, entregar e limpar). Chamar a skill sem `revisar=true` já é a autorização para apagar o resto da pasta no fim.
- `revisar=true`: para no passo 8 e espera o OK, como antes.

Nos dois modos, se algo falhar ou ficar ambíguo (largada fora do lugar no passo 2, resumo fora de 20 a 25 min, render ou conferência com erro), pare e pergunte. Nesse caso não apague nada. Se faltar algum obrigatório, pergunte antes de começar. Nada é baixado antes disso.

Sempre a partir de `~/Documents/Streaming/_editor`, com `PY=python3` (Python global do Mac, com mlx-whisper e Pillow instalados via `pip install --user`). Anote quanto tempo cada etapa levou (use `/usr/bin/time -p` ou `date`). Logs ficam em `<pasta>/edicao/logs/` (crie a pasta). O shell do usuário tem `noclobber` ligado: redirecione sempre com `>|` (nunca `>`), senão o comando falha sem rodar quando o arquivo de log ou de tempo já existe.

Use a lista de tarefas com estes passos e mantenha o usuário informado a cada etapa ("passo 3 de 9…").

## 1. Download (~5 a 15 min, em background)
```
$PY scripts/00_baixar.py "<URL>" --inicio <inicio> --pista "<pista>" --carro "<carro>" [--classe <classe>]
```
A primeira linha da saída é `PASTA: …`: essa é a `<pasta>` usada em todos os passos. Depois do download, confira com `ffprobe` se o vídeo é 3840x2160 e quantos fps tem. Se não for 4K60, avise o usuário: o FCPXML e a vinheta convertida assumem 4K60.

## 2. Conferir a largada (~2 min)
Extraia frames de `inicio-30`, `inicio`, `inicio+15` e `inicio+30` e olhe: a corrida precisa estar começando (relógio da corrida, bandeira verde, carros acelerando). Na corrida de 05/12/2026, por exemplo, o vídeo aos 18:00 ainda estava na volta de apresentação e a verde veio por volta de 18:09, o que está certo, porque a largada tem que caber no primeiro corte. Se `inicio` cair no meio da classificação ou já com a corrida andando, **pergunte** antes de seguir.

## 3. Transcrição (~6 min, em background)
```
$PY scripts/01_transcrever.py <pasta> >| <pasta>/edicao/logs/01_transcrever.log 2>&1
```
Gera `edicao/transcricao/transcricao.txt`, com tempos absolutos no `rawvideo.mp4`. O Whisper inventa frases em trechos só com música (por exemplo "A CIDADE NO BRASIL" ou "E aí"): ignore essas frases.

Em paralelo, a posição lida na tela (OCR das tabelas Race e Relative, ~10 a 15 min por hora de live, em background; usa o `/usr/bin/python3` com `ocrmac`):
```
$PY scripts/02_posicao.py <pasta> >| <pasta>/edicao/logs/02_posicao.log 2>&1
```
Gera `edicao/posicao/mudancas.txt` (cada ganho ou perda de posição na classe, com o tempo em que **aparece na tela**, em janelas de 10 s) e `edicao/posicao/posicao.tsv`. Só ~30% dos frames têm leitura,; uma mudança só vale quando o valor novo aparece em 2 de 3 leituras seguidas. Na dúvida, veja `edicao/posicao/leituras.tsv` (bruto, frame a frame). Uma ida e volta rápida (20º → 22º → 21º) costuma ser erro de leitura; uma queda de várias posições perto de um pit é o pit.

## 4. Escolher os momentos (seu julgamento, ~15 min)
Leia a transcrição inteira e escreva `<pasta>/edicao/cortes/momentos.tsv`, com cabeçalho igual ao de `exemplo_momentos.tsv` (colunas separadas por TAB, tempos em `mm:ss` ou `h:mm:ss` do vídeo original):

`fala_inicio  fala_fim  categoria  nota  essencial  pre  descricao  top  abertura_offset  pos`

- **categoria:** largada, ultrapassagem, disputa, batida, contato, rodada, saida, erro, pit ou bandeirada.
- **nota:** de 1 a 5. Lances do piloto do usuário (Felipe) valem mais que lances de terceiros.
- **essencial = 1:** a largada, as voltas 1 a 3, a última volta e a bandeirada. Esses momentos nunca são removidos.
- **pre:** segundos antes da fala, só para sobrescrever o padrão. Na largada, comece antes da verde. No momento que abre a última volta, use um `pre` grande (por exemplo 55) para a última volta ficar contínua até a bandeirada.
- **pos:** segundos depois da fala, só para sobrescrever o padrão de 5 s.
- **top / abertura_offset:** marque os 5 melhores lances com top de 1 a 5, para a abertura de 30 s.
- **Use o `mudancas.txt`:** cada ganho de posição é uma ultrapassagem confirmada, no tempo em que acontece na tela. Cruze com a transcrição (o narrador fala dela 10 a 20 s depois) para achar lances que ele não narrou e para não marcar como ultrapassagem o que não mudou a posição.
- **Atraso do narrador:** o lance aparece na tela **10 a 20 s ANTES** da fala. Quando o lance tem uma mudança de posição no `mudancas.txt`, use esse tempo para o `abertura_offset` (o tempo da janela de 10 s menos a `fala_inicio`, com uns -2 s de folga) em vez de procurar nos frames. Para cada top, extraia frames (contact sheet a cada 2 s, de fala-24 a fala+2) e ajuste `abertura_offset` (padrão -12) para o lance ficar dentro da janela de 6,4 s. Troque um top se o lance quase não aparece na tela.
- **Pergunta da abertura:** grave em `corrida.json` a chave `"pergunta"`: uma pergunta curta (até ~28 caracteres, sem spoiler do resultado) que aparece no fim da abertura de 30 s, no tom do título recomendado. Exemplo: "ATÉ ONDE DÁ PRA VOLTAR?". Vazia = sem pergunta.
- Junte fatos para o youtube.md: posição final, número de ultrapassagens, voltas, melhor volta e pit stops. O narrador costuma resumir isso na bandeirada. Confira a posição (largada, pior momento e final) pelo `posicao.tsv`: o placar vale mais que a fala do narrador.

## 5. Calcular os cortes (1 s)
```
$PY scripts/03_calcular_cortes.py <pasta>
$PY scripts/05_capitulos.py <pasta>
```
Leia `cortes/resumo.txt`: precisa dar entre 20 e 25 min. Veja também quais momentos ficaram de fora.

## 6. Render (~35 a 55 min, os dois em paralelo e em background)
```
$PY scripts/04_render_final.py <pasta> >| <pasta>/edicao/logs/04_render_final.log 2>&1
$PY scripts/06_abertura.py <pasta> >| <pasta>/edicao/logs/06_abertura.log 2>&1
```
Gera `saida/corrida_final.mp4`, `saida/timeline_final.fcpxml` (para o DaVinci Resolve) e `saida/abertura_30s.mp4`. Os dois renderizam antes um overlay animado com o HyperFrames (`overlays/`, ~2,5 min cada; precisa de `node`). O 06 também gera a trilha de rock da abertura com o ACE-Step (~3 min); não rode outro modelo pesado em paralelo, porque o Mac tem 16 GB. Os scripts nunca sobrescrevem: se o arquivo já existir, criam `_v2`, `_v3` e assim por diante.

## 7. youtube.md (~5 min, enquanto o render roda)
Escreva `<pasta>/edicao/saida/youtube.md` seguindo `exemplo_youtube.md`:
- **Título:** 1 recomendado e 4 alternativas, com no máximo ~70 caracteres. Chamativo e com curiosidade, mas sem mentir (não diga que venceu se não venceu).
- **Descrição:** gancho nas 2 primeiras linhas, pista, carro e classe; capítulos a partir de `cortes/capitulos.txt` (reescreva os textos curtos; o primeiro capítulo é 0:00); resultado; chamada para curtir e comentar; 3 hashtags.
- **Tags:** no máximo 500 caracteres (confira com Python). Inclua pista e carro.
- **Contexto para a capa:** a corrida em uma frase, arco da história, números, elementos visuais, tom da capa, sugestões de texto e uma lista "Não usar" com o que não foi confirmado.
- **Usar o prompt da capa:** diga para colar o `prompt_capa.md` trocando `[NOME DA PISTA]`, `[MARCA DO CARRO]` e `[CLASSE]`.
- **Testes (recurso "Testes" do editor do YouTube):** de 0 a 2 testes, só se fizerem sentido para a corrida. Para cada um: tempo no vídeo final (calcule pelos capítulos ou pelo `cortes.json`; diga que é aproximado), pergunta curta, 2 a 4 respostas com a certa marcada com ✅ e uma explicação de 1 frase.
  - O YouTube mostra a resposta certa assim que a pessoa responde. **Nunca** pergunte o resultado (posição final, vitória, número de ultrapassagens) antes da bandeirada: isso estraga o suspense.
  - Um teste no meio do vídeo deve ser sem spoiler (regra, estratégia ou algo que já aconteceu na tela). Um teste de resultado vai logo depois da bandeirada, antes da vinheta.
  - Use só fatos confirmados na transcrição ou nos frames. Se nenhum teste fizer sentido, escreva "Sem testes para este vídeo" e o motivo.

## 8. Conferir (e PARAR para revisão só com `revisar=true`)
- Veja a duração com `ffprobe` e confira frames (início, meio e fim da corrida; overlay da abertura: pista e carro aos ~1,5 s, contador de lances, pergunta aos ~27 s; card final animado `FINAL_TITULO` nos últimos ~6 s da corrida).
- Com `revisar=false`: se a conferência passou, siga direto para o passo 9 sem perguntar. As informações abaixo (lances da abertura, momentos de fora, tempos) vão no relatório final.
- Com `revisar=true`, mande ao usuário: os links da abertura e da corrida (arquivos separados), a duração, os 5 lances da abertura, os momentos que ficaram de fora e a tabela de tempos.
- Diga exatamente o que acontece no OK: "Ao responder OK eu junto abertura + corrida + vinheta e deixo em `<pasta>` **só** `video_completo.mp4` e `youtube.md`. **Todo o resto é apagado (N GB, incluindo o vídeo bruto, a transcrição, os cortes e o cache).**" Meça N com `du -sh`.
- Com `revisar=true`: **espere a resposta.** Não junte nada antes do OK.

### Ajustes que o usuário pode pedir (os tempos que ele der são do vídeo final)
Converta o tempo do vídeo final para o original somando a duração dos trechos de `cortes.json` (cada transição tira 0,5 s).
- **"Não corte em X, deixe rolar mais N min":** no `momentos.tsv`, coloque `pos` = 5 + N×60 e `essencial` = 1 no momento que fecha aquele trecho. Rode o 03 de novo: ele compensa removendo momentos de nota baixa.
- **"Tira o lance X":** apague a linha ou baixe a nota (sem essencial).
- **"Começa antes/depois":** ajuste `pre`.
- **Abertura:** mude `top` ou `abertura_offset` e rode só o 06.
- Depois do ajuste: 03, 05 e então 04 e/ou 06. A nova versão sai como `_v2`. Atualize os capítulos no youtube.md.

## 9. Juntar, entregar e limpar (direto com `revisar=false`; depois do OK com `revisar=true`)
1. `$PY scripts/07_juntar.py <pasta>` (~30 s). Ele usa a versão mais recente da abertura e da corrida.
2. Confira o resultado: `ffprobe` (duração = 30 s + corrida + vinheta; áudio e vídeo com a mesma duração) e decodifique 3 s em cada emenda sem erro. Confira um frame da vinheta: 3840x2160 com o texto final.
3. Mova o vídeo completo mais recente para `<pasta>/video_completo.mp4` e `saida/youtube.md` para `<pasta>/youtube.md`. No youtube.md, a linha "Arquivo para upload" passa a dizer `video_completo.mp4`.
4. Confira os dois arquivos na raiz de `<pasta>`: tamanho e `ffprobe`. **Só então** apague o resto: `rawvideo.mp4`, `corrida.json` e `edicao/` (incluindo o cache), e qualquer outro item da raiz que não seja esses dois arquivos. Liste antes com `find <pasta> -mindepth 1 -maxdepth 1 ! -name video_completo.mp4 ! -name youtube.md` e apague exatamente essa lista com `/bin/rm -rf` (no shell do usuário `rm` é um alias de `trash`, que não aceita `-rf` e só mandaria para a Lixeira, sem liberar espaço). Com `revisar=false`, a chamada da skill sem `revisar=true` é a confirmação. Com `revisar=true`, o OK do usuário ao aviso do passo 8 é a confirmação. Se o OK veio junto com algum pedido de ajuste, ou se algo falhou, não apague nada e pergunte.
5. Relatório final: `<pasta>` com os 2 arquivos (e seus tamanhos), a tabela de tempos por etapa e o espaço liberado. Com `revisar=false`, inclua também os 5 lances da abertura, os momentos que ficaram de fora e os capítulos, e lembre que ajustes agora exigem baixar de novo (o bruto foi apagado).
