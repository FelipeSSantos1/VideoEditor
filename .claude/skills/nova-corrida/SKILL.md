---
name: nova-corrida
description: Edita uma live de corrida do Le Mans Ultimate (YouTube) em vídeo de melhores momentos com abertura de 30 s, vinheta e youtube.md, e faz a pesquisa de SEO (palavras-chave e concorrência). Use quando o usuário colar a URL de uma live nova, digitar /nova-corrida ou pedir só o SEO de um youtube.md ou vídeo publicado (--seo-only).
argument-hint: URL inicio=h:mm:ss pista=<nome> carro=<nome> [classe=GT3] [revisar=false] [--no-vidiq] | --seo-only <youtube.md | URL ou ID do vídeo> [--idiomas pt,en] [--no-vidiq]
---

# /nova-corrida: roteiro completo

Entrada: `$ARGUMENTS`. **Se começar com `--seo-only`, pule direto para o passo 10** (modo só SEO: não baixa, não transcreve, não renderiza nada; o alvo é um `youtube.md` ou a URL/ID de um vídeo já publicado). No fluxo completo, são obrigatórios **URL**, **inicio** (momento da largada no vídeo do YouTube), **pista** e **carro**; **classe** é opcional (GT3, Hypercar, LMP2…). **revisar** é opcional, `true` ou `false`, e o padrão é `false`:
- `revisar=false` (ou sem a flag): faz tudo de ponta a ponta sem parar. No passo 8 confere e segue direto para o passo 9 (juntar, entregar e limpar). Chamar a skill sem `revisar=true` já é a autorização para apagar o resto da pasta no fim.
- `revisar=true`: para no passo 8 e espera o OK, como antes.

Nos dois modos, se algo falhar ou ficar ambíguo (largada fora do lugar no passo 2, resumo fora de 20 a 25 min, render ou conferência com erro), pare e pergunte. Nesse caso não apague nada. Se faltar algum obrigatório, pergunte antes de começar. Nada é baixado antes disso.

Sempre a partir de `~/Documents/Streaming/_editor`, com `PY=python3` (Python global do Mac, com mlx-whisper e Pillow instalados via `pip install --user`). Anote quanto tempo cada etapa levou (use `/usr/bin/time -p` ou `date`). Logs ficam em `<pasta>/edicao/logs/` (crie a pasta). O shell do usuário tem `noclobber` ligado: redirecione sempre com `>|` (nunca `>`), senão o comando falha sem rodar quando o arquivo de log ou de tempo já existe.

Use a lista de tarefas com estes passos e mantenha o usuário informado a cada etapa ("passo 3 de 10…").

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
Gera `edicao/posicao/mudancas.txt` (cada ganho ou perda de posição na classe, com o tempo em que **aparece na tela**) e `edicao/posicao/posicao.tsv`. Só ~30% dos frames têm leitura; uma mudança só vale quando o valor novo aparece em 2 de 3 leituras seguidas. Na dúvida, veja `edicao/posicao/leituras.tsv` (bruto, frame a frame). Uma ida e volta rápida (20º → 22º → 21º) costuma ser erro de leitura; uma queda de várias posições perto de um pit é o pit.

O 02 também gera `edicao/posicao/disputas.tsv`: cada trecho em que o Felipe ficou colado no carro da frente (gap da tabela Race abaixo de `DISPUTA_GAP` = 1 s por pelo menos `DISPUTA_MIN` = 15 s), com o gap mínimo e a posição (`12º → 11º` quando a disputa terminou em ultrapassagem). Uma disputa que coincide com o pit (queda de várias posições, pit lane) não é briga: apague a linha antes do 03. O gap lido frame a frame fica na coluna `gap` do `leituras.tsv`.

## 4. Escolher os momentos (seu julgamento, ~15 min)
Leia a transcrição inteira e escreva `<pasta>/edicao/cortes/momentos.tsv`, com cabeçalho igual ao de `exemplo_momentos.tsv` (colunas separadas por TAB, tempos em `mm:ss` ou `h:mm:ss` do vídeo original):

`fala_inicio  fala_fim  categoria  nota  essencial  pre  descricao  top  abertura_offset  pos`

- **categoria:** largada, ultrapassagem, disputa, batida, contato, rodada, saida, erro, pit, box, bandeirada ou outro.
  - `disputa` é só briga de posição com outro carro (de preferência confirmada no `disputas.tsv`). Amarela, melhor volta, mudança de líder, posição atual e recados do narrador são `outro`.
  - `pit` é pit de outro piloto. O pit do Felipe é `box`, descrito abaixo.
- **nota:** de 1 a 5, nesta ordem de prioridade:
  1. Ultrapassagem feita pelo Felipe: sempre 5.
  2. Disputa do Felipe: 4. É o que mais vale depois da ultrapassagem.
  3. Os outros lances do Felipe (ser ultrapassado, batida, rodada, erro, box…): no máximo 4. No empate de nota, o 03 remove antes os outros lances e por último as disputas.
  4. Lances de terceiros valem menos que os do Felipe.
- **box (pit do Felipe):** uma linha só por parada, com `fala_inicio` = entrada no pit lane e `fala_fim` = saída do box (o carro volta a andar). Esses tempos são da **tela**, não da fala. O 03 mostra só a entrada (`BOX_ENTRADA`: 10 s antes a 10 s depois) e a saída (`BOX_SAIDA`: 3 s antes a 25 s depois); o carro parado sendo atendido fica de fora. Para achar os tempos: a transcrição ("vou pro box"), a queda de várias posições no `mudancas.txt` e uma contact sheet a cada 2 s em volta, procurando "Speed Limiter: On", "Pit" no painel, o menu Pitstop aberto e 0 KPH. Não marque momentos com o carro parado no box.
- **essencial = 1:** a largada, as voltas 1 a 3, a última volta e a bandeirada. Esses momentos nunca são removidos.
- **Bandeirada:** use `pos` = 25 ou mais. Os ~18 s finais da corrida ficam embaixo do resumo (12 s) e do card final (~6 s), então a bandeirada precisa acontecer antes disso.
- **pre:** segundos antes da fala, só para sobrescrever o padrão. Na largada, comece antes da verde. No momento que abre a última volta, use um `pre` grande (por exemplo 55) para a última volta ficar contínua até a bandeirada.
- **pos:** segundos depois da fala, só para sobrescrever o padrão de 5 s.
- **top / abertura_offset:** marque os 5 melhores lances com top de 1 a 5, para a abertura de 30 s e para os 5 Shorts. A `descricao` desses 5 vira o título do Short: curta (até ~40 caracteres), com gancho e sem spoiler do resultado (ex.: "Por dentro de um Hyper", "Rodei e fui pro muro").
- **Use o `mudancas.txt`:** cada ganho de posição é uma ultrapassagem confirmada, no tempo em que acontece na tela. Cruze com a transcrição (o narrador fala dela 10 a 20 s depois) para achar lances que ele não narrou e para não marcar como ultrapassagem o que não mudou a posição.
- **Use o `disputas.tsv`:** cada linha é uma briga com o carro da frente, mesmo quando o narrador fala pouco dela. Marque como `disputa` as que tiverem fala, principalmente as longas e as que terminaram em ultrapassagem. Não precisa cobrir a disputa inteira com momentos: o 03 estica o corte que começa ou termina no meio de uma disputa até o começo ou o fim dela.
- **Atraso do narrador:** o lance aparece na tela **10 a 20 s ANTES** da fala. Quando o lance tem uma mudança de posição no `mudancas.txt`, use esse tempo para o `abertura_offset` (o tempo da mudança menos a `fala_inicio`, com uns -2 s de folga) em vez de procurar nos frames. Para cada top, extraia frames (contact sheet a cada 2 s, de fala-24 a fala+2) e ajuste `abertura_offset` (padrão -12) para o lance ficar dentro da janela de 6,4 s. Troque um top se o lance quase não aparece na tela.
- **Pergunta da abertura:** grave em `corrida.json` a chave `"pergunta"`: uma pergunta curta (até ~28 caracteres, sem spoiler do resultado) que aparece no fim da abertura de 30 s, no tom do título recomendado. Exemplo: "ATÉ ONDE DÁ PRA VOLTAR?". Vazia = sem pergunta.
- **Locução da abertura:** grave em `corrida.json` a chave `"locucao"`: o que o vídeo inteiro vai mostrar, falado pelo narrador e pela comentarista da live, com a montagem de 30 s só de fundo. Formato: `[["narrador", "texto"], ["comentarista", "texto"], ...]`. Regras:
  - **Resumo do vídeo, não narração dos lances da abertura:** apresente a corrida (pista, classes, onde o Felipe larga, com que carro) e solte ganchos do que vem pela frente, no futuro ("vai ter briga lado a lado", "fica ligado no pit stop"). Tire a história da transcrição inteira e do `posicao.tsv`.
  - **Sem spoiler:** nunca diga a posição final, quem ganha uma briga ou como termina. Gancho pode dizer que algo acontece, não o resultado.
  - **Chame o piloto de "Felipe"**, mesmo que a live use outro nome.
  - **De 5 a 7 falas, alternando** (o narrador abre, a comentarista fecha), até ~15 palavras cada e **no máximo ~60 palavras no total** (a voz fala ~2,3 palavras/s e tudo tem que caber em ~27 s).
  - **A última fala é da comentarista e é a `pergunta`**, com o mesmo texto do overlay (em caixa normal, com "?"): o 06 alinha essa fala com a pergunta na tela.
  - Para dar emoção, uma marca em inglês entre colchetes no começo da fala: `[excited]`, `[surprised]`, `[curious]`. Ela muda a entonação e não é lida. Use pouco.
  - Nome de pista em inglês que a voz possa ler errado: escreva como se fala.
  Exemplo (Watkins Glen): `[["narrador", "[excited] Hoje é Watkins Glen: uma hora de corrida, com Hypercar, LMP2 e GT3 na mesma pista."], ["comentarista", "E o Felipe larga em terceiro na GT3, de Corvette."], ["narrador", "Vai ter briga lado a lado... e um erro que muda a liderança."], ["comentarista", "Fica ligado no pit stop: ali a corrida vira de cabeça pra baixo."], ["narrador", "[excited] E no fim, uma caçada de tirar o fôlego."], ["comentarista", "[curious] Dá pra caçar o líder?"]]`. Sem `"locucao"`, a abertura sai sem locução.
- **Resumo da corrida:** grave em `corrida.json` a chave `"resumo"`, que vira a tela de resumo antes do card final: `{"largada": 14, "final": 16, "geral": 34, "ultrapassagens": 5, "rodadas": 1, "batidas": 1, "amarelas": "SIM", "pits": 1, "melhor_volta": "1:46.7"}`. Posições na classe; `geral` é a posição no geral (opcional). `ultrapassagens` conta só as que o Felipe fez na pista (ganhos do `mudancas.txt` confirmados na transcrição; posição ganha porque outro foi para o pit ou abandonou não conta). `rodadas`, `batidas` (batidas e toques do Felipe) e `amarelas` (`SIM`/`NÃO` ou o número) vêm da transcrição. Deixe de fora (ou `null`) o que não der para confirmar: o card some. O gráfico e os selos de posição saem do `posicao.tsv`; se ele tiver um erro de leitura óbvio (uma ida e volta que não aconteceu), apague essas linhas antes do 04, senão vira um selo errado no vídeo.
- Junte fatos para o youtube.md: posição final, número de ultrapassagens, voltas, melhor volta e pit stops. O narrador costuma resumir isso na bandeirada. Confira a posição (largada, pior momento e final) pelo `posicao.tsv`: o placar vale mais que a fala do narrador.

## 5. Calcular os cortes (1 s)
```
$PY scripts/03_calcular_cortes.py <pasta>
$PY scripts/05_capitulos.py <pasta>
```
Leia `cortes/resumo.txt`: precisa dar entre 20 e 25 min. Veja também quais momentos ficaram de fora. Trechos marcados `+disputa` foram esticados pelo `disputas.tsv` (no máximo `DISPUTA_EXTRA_MAX` = 90 s em cada ponta), para a briga não ser cortada no meio. Numa disputa mais longa que isso, se o começo ou o fim dela ainda ficou de fora, o 03 acrescenta um trecho de retomada (`DISPUTA_COMECO`: 10 s antes a 20 s depois do começo; `DISPUTA_FIM`: os últimos 30 s e 10 s depois), marcado `(começo da disputa)` ou `(fim da disputa)`, para quem assiste ver como a briga começou e terminou. Esses trechos não viram capítulo. Se um deles ficou longo demais, apague a linha da disputa no `disputas.tsv` e rode o 03 de novo.

## 6. Render (~35 a 55 min, em background: o 04 em paralelo com o 06 e depois o 09)
```
$PY scripts/04_render_final.py <pasta> >| <pasta>/edicao/logs/04_render_final.log 2>&1
($PY scripts/06_abertura.py <pasta> && $PY scripts/09_shorts.py <pasta>) >| <pasta>/edicao/logs/06_09.log 2>&1
```
Gera `saida/corrida_final.mp4`, `saida/timeline_final.fcpxml` (para o DaVinci Resolve), `saida/abertura_30s.mp4` e `saida/shorts/short_1.mp4` a `short_5.mp4`. O 04 e o 06 renderizam antes os overlays animados com o HyperFrames (`overlays/`, ~2,5 min cada; precisa de `node`); o 04 inclui o resumo da corrida se o `corrida.json` tiver `"resumo"` e um selo de posição (verde quando ganha, vermelho quando perde, ~4,5 s no teto do cockpit) em cada mudança do `posicao.tsv` que cai dentro dos cortes; mudanças a menos de 4,5 s viram um selo só. O 06 gera a locução da abertura no fish.audio se o `corrida.json` tiver `"locucao"` (segundos; para logo no começo se a chave faltar ou se as falas não couberem em 30 s: encurte e rode de novo), gera a trilha de rock com o ACE-Step (~3 min) e começa com fade-in de `FADE_INICIO` s no áudio. O 09 faz um Short vertical (1080x1920) por lance da abertura, com título no topo e outra trilha de rock (~6 a 8 min). O 06 e o 09 rodam um depois do outro porque o ACE-Step usa ~10 GB e o Mac tem 16 GB; não rode outro modelo pesado em paralelo. Os scripts nunca sobrescrevem: se o arquivo já existir, criam `_v2`, `_v3` e assim por diante.

## 7. youtube.md (~5 min, enquanto o render roda)
Escreva `<pasta>/edicao/saida/youtube.md` seguindo `exemplo_youtube.md`:
- **Título:** 1 recomendado e 4 alternativas, com no máximo ~70 caracteres. Chamativo e com curiosidade, mas sem mentir (não diga que venceu se não venceu). **Gancho primeiro:** o que prende (o lance, a virada, a pergunta) fica nos primeiros ~40 caracteres, porque na TV, no celular e nos sugeridos o fim do título costuma ser cortado. O jogo vai no fim, curto (`| LMU VR` ou `| Le Mans Ultimate VR`); nunca comece com o nome do jogo. A pista pode entrar no meio se couber.
- **Descrição:** gancho nas 2 primeiras linhas, pista, carro e classe; capítulos a partir de `cortes/capitulos.txt` (reescreva os textos curtos; o primeiro capítulo é 0:00); resultado; chamada para curtir e comentar; 3 hashtags.
- **Tags:** no máximo 500 caracteres (confira com Python). Inclua pista e carro.
- **Contexto para a capa:** a corrida em uma frase, arco da história, números, elementos visuais, tom da capa, sugestões de texto e uma lista "Não usar" com o que não foi confirmado. É a seção que o usuário copia inteira para o prompt da capa, então tudo o que o prompt precisa fica dentro dela, sem subseções (`###`). O passo 10 troca as sugestões de texto pelo parágrafo **Teste A/B** com a tabela das 3 capas.
- **Usar o prompt da capa:** última linha do Contexto para a capa: colar o `prompt_capa.md` trocando `[NOME DA PISTA]`, `[MARCA DO CARRO]` e `[CLASSE]`, e colar esta seção inteira no lugar de `[COLE AQUI A SEÇÃO "CONTEXTO PARA A CAPA"]`. O prompt gera as 3 capas do teste A/B a partir da tabela "Teste A/B".
- **Shorts (`## Shorts`, depois das Tags):** para cada `short_N.mp4`, o título (até ~60 caracteres, gancho primeiro, sem spoiler do resultado, terminando em `#Shorts`) e uma linha de descrição com 3 hashtags (`#lemansultimate #simracing #vr`) e a chamada para o vídeo completo.
- **Testes (recurso "Testes" do editor do YouTube):** de 0 a 2 testes, só se fizerem sentido para a corrida. Para cada um: tempo no vídeo final (calcule pelos capítulos ou pelo `cortes.json`; diga que é aproximado), pergunta curta, 2 a 4 respostas com a certa marcada com ✅ e uma explicação de 1 frase.
  - O YouTube mostra a resposta certa assim que a pessoa responde. **Nunca** pergunte o resultado (posição final, vitória, número de ultrapassagens) antes da bandeirada: isso estraga o suspense.
  - Um teste no meio do vídeo deve ser sem spoiler (regra, estratégia ou algo que já aconteceu na tela). Um teste de resultado vai logo depois da bandeirada, antes da vinheta.
  - Use só fatos confirmados na transcrição ou nos frames. Se nenhum teste fizer sentido, escreva "Sem testes para este vídeo" e o motivo.

## 8. Conferir (e PARAR para revisão só com `revisar=true`)
- Veja a duração com `ffprobe` e confira frames (início, meio e fim da corrida; overlay da abertura: pista e carro aos ~1,5 s, contador de lances, pergunta aos ~27 s; no log do 06, a linha `locução: X s, entra em Y s` e nenhuma fala gerada de novo duas vezes; um selo de posição (frame ~1 s depois de uma mudança do `mudancas.txt` que entrou nos cortes); resumo da corrida ~12 s antes do fim, com a bandeirada antes dele; card final animado `FINAL_TITULO` nos últimos ~6 s da corrida). Nos Shorts: um frame de cada (título legível, lance no recorte central) e a duração.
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
3. Mova o vídeo completo mais recente para `<pasta>/video_completo.mp4`, `saida/youtube.md` para `<pasta>/youtube.md` e a versão mais recente de cada Short para `<pasta>/shorts/short_N.mp4`. No youtube.md, a linha "Arquivo para upload" passa a dizer `video_completo.mp4`.
4. Rode o passo 10 (SEO) sobre `<pasta>/youtube.md` **agora, antes de apagar**: a transcrição, o `momentos.tsv` e o `posicao.tsv` ainda existem e são o contexto completo da pesquisa.
5. Confira os dois arquivos e a pasta `shorts/` na raiz de `<pasta>`: tamanho e `ffprobe`. **Só então** apague o resto: `rawvideo.mp4`, `corrida.json` e `edicao/` (incluindo o cache), e qualquer outro item da raiz que não seja esses três. Liste antes com `find <pasta> -mindepth 1 -maxdepth 1 ! -name video_completo.mp4 ! -name youtube.md ! -name shorts` e apague exatamente essa lista com `/bin/rm -rf` (no shell do usuário `rm` é um alias de `trash`, que não aceita `-rf` e só mandaria para a Lixeira, sem liberar espaço). Com `revisar=false`, a chamada da skill sem `revisar=true` é a confirmação. Com `revisar=true`, o OK do usuário ao aviso do passo 8 é a confirmação. Se o OK veio junto com algum pedido de ajuste, ou se algo falhou, não apague nada e pergunte.
6. Relatório final (inclua o resumo do SEO do passo 10): `<pasta>` com os 2 arquivos e os Shorts (e seus tamanhos), a tabela de tempos por etapa e o espaço liberado. Com `revisar=false`, inclua também os 5 lances da abertura, os momentos que ficaram de fora e os capítulos, e lembre que ajustes agora exigem baixar de novo (o bruto foi apagado).

## 10. Pesquisa de SEO (~3 a 6 min; no fluxo completo roda dentro do passo 9, antes da limpeza; ou sozinho com `--seo-only`)
Não refaz nenhuma etapa de edição. Alvo: `<pasta>/youtube.md` no fluxo completo; no `--seo-only`, o .md ou a URL/ID passada. Opções: `--idiomas pt,en` (padrão: o idioma detectado; hl/gl em `SEO_IDIOMAS` no `config.py`), `--no-vidiq`.

**Contexto:** no fluxo completo você tem tudo: a transcrição inteira (`edicao/transcricao/transcricao.txt`; o script mostra `TRANSCRICAO:` quando acha), o `momentos.tsv`, o `posicao.tsv` e o youtube.md. No `--seo-only` de uma corrida já limpa, só o youtube.md (leia-o inteiro: título, descrição, capítulos e "Contexto para a capa"). Use esse contexto para escolher os termos de busca e para escrever a análise: o que aconteceu de marcante (batida, recuperação, briga com um carro, chuva, pit decisivo), a classe e o carro exatos, e o que é o diferencial do vídeo (VR, narração ao vivo em PT-BR).

0. **Escolher os termos de outliers:** rode `$PY scripts/08_seo.py <alvo> --so-autocomplete` (segundos, sem cota) para ver as sementes e o ranking do autocomplete. Escolha 3 a 5 termos que sejam do nicho de simulador (contêm um item de `SEO_NICHO`: le mans ultimate, lmu, sim racing, iracing, vr…) e que combinem com o vídeo (pista, carro/classe, o tipo de lance marcante), dando preferência aos que apareceram no autocomplete. Nunca termos genéricos de carro real ("corvette gt3", "corrida gt3"): eles trazem Shorts virais de fora do nicho. O 1º termo é o mais importante (ele e os 2 seguintes vão para o vidIQ).
1. **Coleta grátis:**
   ```
   $PY scripts/08_seo.py <youtube.md | URL | ID> --termos "<t1>;<t2>;<t3>" [--idiomas pt,en] [--md <youtube.md>] [--pista … --carro … --classe …]
   ```
   Monta 5 a 10 sementes (pista, carro, classe, "le mans ultimate", "lmu", VR, sim racing), consulta o autocomplete do YouTube (semente e semente + a…z) e, com `YOUTUBE_API_KEY`, os outliers dos termos escolhidos (sem `--termos`, ele escolhe sozinho entre os do nicho) e descarta vídeos com menos de `SEO_DURACAO_MIN` (Shorts) (`search.list` dos últimos 12 meses + `videos.list` + `channels.list`, com cache de 24 h em `.cache/seo/`). O Google Trends (pytrends) é opcional. Sem chave, sem rede ou sem cota, ele avisa e segue. Com URL/ID, lê título, descrição e tags atuais pela API (ou pelo yt-dlp, sem chave) e procura o `youtube.md` correspondente em `~/Documents/Streaming/*/` (ou use `--md`); sem .md, passe `--pista/--carro`. A saída traz `MD`, `RELATORIO`, `RODAPE`, `JSON` e `TOP 3 (vidIQ)`.
2. **vidIQ (padrão; pule só com `--no-vidiq`). Não pergunte nada ao usuário neste passo, sem teto de créditos:**
   - Chame `vidiq_balance` (grátis). Se o MCP do vidIQ não existir ou der erro, pule o vidIQ e anote o motivo. Antes de cada chamada paga, confira se o saldo cobre o custo da descrição da ferramenta (hoje 5 créditos cada); se não cobrir, pare o vidIQ ali e siga sem ele.
   - **Palavras-chave:** para cada termo do `TOP 3 (vidIQ)`, `vidiq_keyword_research` (modo research, `country` = gl do idioma, `limit` 10). 15 créditos.
   - Grave `.cache/seo/relatorios/<nome>_vidiq.json` (use um nome novo se já existir): `{"usado": true/false, "creditos": N, "saldo": N, "motivo": "…", "termos": {"<termo>": {"volume": "<estimatedMonthlySearch>/mês", "concorrencia": <competition>, "score": <overall>}}}`. Inclua os 3 termos e até 6 termos relacionados que sejam do nicho (pista, carro, classe, LMU, sim racing; ignore coisas como "car sound"). Valor nulo vira "—". Com `--no-vidiq`: `{"usado": false, "motivo": "desligado com --no-vidiq"}`. `creditos` e `saldo` são os do fim do passo 3 (some os títulos), então atualize o arquivo depois dele.
   - Rode de novo o passo 1 com os mesmos `--termos` e `--vidiq-json <arquivo>` (o cache deixa a 2ª vez instantânea e sem gastar cota). Use o `RELATORIO` e o `RODAPE` dessa 2ª execução (se os créditos mudarem no passo 3, rode uma 3ª vez, também instantânea, para o `RODAPE` sair com o total).
3. **Análise (seu julgamento):** leia o `RELATORIO`, o `JSON`, o .md e (no fluxo completo) a transcrição, e prepare a versão final de:
   - **Títulos com o vidIQ (sem `--no-vidiq`):** antes de escrever A, B e C, rode `vidiq_generate_titles` (5 créditos) com `language` = idioma do vídeo (`pt-BR`), `regionCode` = gl, `type` `long`, `numTitles` 5. Vídeo publicado: passe `videoId`. Fluxo completo (ainda não publicado): passe `title` (o recomendado do passo 7), `description` (a do .md), `analysisSummary` (até 4000 caracteres: a corrida, o arco da história e os fatos confirmados, tirados da transcrição e do Contexto para a capa) e `competitorTitles` (os títulos dos outliers). Use as sugestões como matéria-prima, não como resposta pronta: aproveite as ideias que respeitam as regras abaixo (gancho primeiro, fatos, "Não usar") e descarte as que exageram ("impossível", "desastre" quando não foi) ou começam com o nome do jogo. Depois de fechar A, B e C, rode `vidiq_score_title` em cada um (`type` `long`, `videoId` se publicado; 15 créditos) e chame `vidiq_balance`. Se um título levar nota bem abaixo dos outros, troque-o e dê nota de novo (5 créditos por título). As notas vão no "Por quê" do `## Título`. Sem vidIQ, escreva A, B e C só com os dados da coleta.
   - **Títulos A, B e C:** 3 títulos de até 70 caracteres (confira com Python), com o gancho nos primeiros ~40 caracteres e as palavras-chave da coleta depois (pista no meio, jogo no fim, como no passo 7), cada um com 1 frase de justificativa. A busca por "le mans ultimate" é disputada por canais grandes; o título vale mais nos sugeridos e na TV, e o SEO fica na descrição e nas tags. A é o recomendado; os 3 vão juntos para o teste A/B. Mesmas regras do passo 7: sem mentir sobre o resultado. Justifique pelos dados da coleta, nunca comparando com uma versão anterior do .md.
   - **Descrição:** as 2 primeiras linhas com as palavras-chave principais, depois os capítulos do .md (ou da descrição publicada) se houver timestamps, e o resto no padrão do passo 7.
   - **Tags:** 10 a 15, separadas por vírgula, até 500 caracteres.
   - **Teste A/B (vai dentro do Contexto para a capa, sem `###`):** um parágrafo em negrito, no mesmo estilo dos outros itens da seção, `**Teste A/B (uma capa para cada título; cada par testa uma ideia diferente: …; o texto da capa completa o título, sem repetir)**`, seguido de uma tabela `| | Título | Momento da capa | Texto da capa | Expressão do piloto |` com as linhas A, B e C. Momento: o trecho do "Arco da história" que a capa mostra. Texto da capa: 3 a 4 palavras, diferente nas 3, que completa o título sem repeti-lo. Expressão: diferente nas 3, uma da lista do `prompt_capa.md` (concentrado e sério; chocado; sorriso de vitória; irritado; surpreso). Cada par testa uma ideia diferente (ex.: o erro, a recuperação, a briga), não 3 versões da mesma. Confira tudo contra o "Não usar" antes de escrever. O que os outliers sugerirem para as capas entra aqui, respeitando as regras do `prompt_capa.md` (sem visão de cockpit, só os 2 selos) e mantendo VR e narração ao vivo como diferenciais. Nada de bloco de código, justificativas ou notas de conferência na seção: ela vai inteira para o prompt.
   - **`### Padrões nos títulos que performam`:** estrutura, números, palavras recorrentes (das medidas dos outliers). Sem outliers, diga isso e use só as palavras-chave.
   Use só termos que apareceram na coleta (autocomplete, vidIQ ou outliers). Ignore sugestões fora do nicho (outros jogos, pilotos de F1 etc.).
4. **Montar o .md final.** O resultado é o arquivo como ele fica num vídeo novo: **sem histórico, sem seções duplicadas, sem "ajustes" ou "sugeridos"** ao lado da versão antiga. Antes de editar, copie o .md para `.cache/seo/relatorios/<nome>_antes.md` (nome novo se já existir). Depois:
   - `## Título`: substitua a seção inteira: `**Recomendado, A do teste A/B (N caracteres):**`, o título A em citação (`> …`), a linha "B e C do teste A/B (os 3 vão juntos, cada um com a sua capa: veja "Teste A/B" no Contexto para a capa):", B e C com os caracteres, e "Por quê:" com A, B e C (cada um com a nota do vidIQ, ex.: `(vidIQ 92)`, quando houver). Com vídeo já publicado, a 1ª linha da seção é `**Título publicado:** …`, para comparar lado a lado.
   - `## Descrição` e `## Tags`: substitua pelo conteúdo final (nas tags, a linha "(N caracteres; o limite do YouTube é 500)").
   - `## Contexto para a capa` (sem criar `###`): apague a lista "Sugestões de texto na capa" (os textos agora vêm do teste A/B); no "Tom da capa", tire o momento e a expressão únicos e diga que os de cada capa estão no Teste A/B; insira o parágrafo **Teste A/B** com a tabela logo antes do "Não usar"; a última linha, "Usar o prompt da capa", fica como no passo 7 (colar esta seção inteira no lugar de `[COLE AQUI A SEÇÃO "CONTEXTO PARA A CAPA"]`).
   - `## Antes de publicar`: o item da thumbnail vira `- [ ] "Testar e comparar" no YouTube Studio com os 3 pares título + capa (A, B e C do Contexto para a capa).`
   - `## Pesquisa de SEO (data)`, no fim do arquivo: o `RELATORIO` (sementes, palavras-chave, outliers e medidas), depois `### Padrões nos títulos que performam` e por último o `RODAPE` (`### Registro da coleta`, com o vidIQ). Se o .md já tem uma Pesquisa de SEO, ela é substituída, não somada.
   - Não mexa em mais nada (cabeçalho, "Arquivo para upload", resto do Contexto para a capa, Testes).
   - Confira: cada `## ` aparece uma vez só; não sobrou "Títulos sugeridos", "Descrição revisada", "Ajuste no prompt", "Sugestões de texto" nem "título atual"; entre `## Contexto para a capa` e `## Testes` não há nenhum `###`; as tags têm até 500 caracteres; `diff` contra a cópia de antes mostra só as seções acima mudando.
   - Sem .md (vídeo publicado sem youtube.md), não crie arquivo na pasta de corrida: mostre ao usuário o que seria a versão final e diga onde está o relatório.
5. **Informe:** os 3 títulos, as palavras-chave mais fortes, os outliers (ou o motivo de não ter), créditos do vidIQ gastos (palavras-chave e títulos) e saldo, unidades da API gastas e os avisos (chave ausente, Trends indisponível). Se faltar a `YOUTUBE_API_KEY`, repita os 4 passos para criá-la que o script mostra.

