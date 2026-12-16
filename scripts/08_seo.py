"""PASSO 10: pesquisa de palavras-chave e concorrência de um vídeo, sem refazer a edição.
    python3 scripts/08_seo.py ~/Documents/Streaming/20261215/youtube.md
    python3 scripts/08_seo.py https://youtu.be/<ID>   (ou só o ID; acha o youtube.md sozinho, ou use --md)
Opções: --idiomas pt,en · --termos "a;b;c" (termos da busca de outliers) · --pista/--carro/--classe · --sem-trends
        --vidiq-json <arq>: resultado do vidIQ (a skill consulta o MCP e roda de novo; o cache deixa a 2ª vez instantânea)
Fontes grátis: autocomplete do YouTube (suggestqueries, ds=yt), YouTube Data API v3 (YOUTUBE_API_KEY) e
Google Trends com filtro YouTube (pytrends, opcional). Respostas em cache por SEO_CACHE_H horas em .cache/seo/.
Não mexe no .md: grava em .cache/seo/relatorios/ as tabelas (RELATORIO) e o registro da coleta (RODAPE);
a skill acrescenta ao .md: RELATORIO + análise escrita por ela + RODAPE."""
import argparse, datetime as dt, hashlib, json, os, re, subprocess, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from config import (EDITOR, STREAMING, YTDLP, SEO_IDIOMAS, SEO_SEMENTES_FIXAS, SEO_CACHE_H,
                    SEO_TERMOS_OUTLIERS, SEO_TRENDS_MAX, SEO_VIDIQ_MAX_CREDITOS, SEO_NICHO, SEO_DURACAO_MIN,
                    proximo_livre)

CACHE = EDITOR / ".cache" / "seo"
API = "https://www.googleapis.com/youtube/v3/"
AVISOS = []
UNIDADES = {"gastas": 0, "cache": 0}
SEM_CHAVE = """YOUTUBE_API_KEY não definida: outliers pulados.
Como criar a chave (grátis, 10.000 unidades/dia):
  1. https://console.cloud.google.com → crie um projeto
  2. APIs e serviços → Biblioteca → "YouTube Data API v3" → Ativar
  3. Credenciais → Criar credenciais → Chave de API (restrinja à YouTube Data API v3)
  4. echo 'export YOUTUBE_API_KEY=<chave>' >> ~/.zshrc  e reabra o terminal/app"""
CLASSES = r"\b(LMGT3|GT3|GTE|LMP2|LMP3|Hypercar)\b"
STOP = set("""de da do das dos e o a os as em no na nos nas um uma com por para pra que é se ao mais
the an and of in on to for with my is at vs it this you i""".split())
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")


# ---------- cache e rede ----------
def _arq(chave):
    return CACHE / "http" / (hashlib.sha1(chave.encode()).hexdigest() + ".json")


def cache_get(chave):
    arq = _arq(chave)
    if arq.exists() and time.time() - arq.stat().st_mtime < SEO_CACHE_H * 3600:
        return json.loads(arq.read_text())
    return None


def cache_put(chave, dados):
    arq = _arq(chave)
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(dados))


class ErroAPI(Exception):
    pass


def api(recurso, custo, **params):
    """YouTube Data API v3 com cache. A chave fica fora do cache."""
    chave = recurso + json.dumps(params, sort_keys=True)
    if (d := cache_get(chave)) is not None:
        UNIDADES["cache"] += custo
        return d
    try:
        r = requests.get(API + recurso, params={**params, "key": os.environ["YOUTUBE_API_KEY"]}, timeout=15)
    except requests.RequestException as e:
        raise ErroAPI(f"rede ({e.__class__.__name__})")
    if r.status_code != 200:
        try:
            motivo = r.json()["error"]["errors"][0]["reason"]
        except Exception:
            motivo = f"HTTP {r.status_code}"
        raise ErroAPI(motivo)
    UNIDADES["gastas"] += custo
    d = r.json()
    cache_put(chave, d)
    return d


def sugestoes(q, hl, gl):
    """Sugestões de busca do YouTube para q (None se falhar)."""
    chave = f"ac|{hl}|{gl}|{q}"
    if (d := cache_get(chave)) is not None:
        return d
    for tentativa in range(2):
        try:
            r = requests.get("https://suggestqueries.google.com/complete/search", timeout=10,
                             params={"client": "firefox", "ds": "yt", "hl": hl, "gl": gl, "q": q},
                             headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200:
                d = [s.strip().lower() for s in json.loads(r.content.decode("utf-8", "replace"))[1]]
                cache_put(chave, d)
                return d
        except (requests.RequestException, ValueError, IndexError):
            pass
        time.sleep(1 + 2 * tentativa)
    return None


# ---------- entrada ----------
def ler_md(md):
    t = md.read_text()
    info = {"md": str(md)}
    if m := re.search(r"^# YouTube: (.+?) em (.+?)(?: ·|$)", t, re.M):
        info["carro"], info["pista"] = m.group(1).strip(), m.group(2).strip()
    if m := re.search(r"\*\*Recomendado.*?\n+> (.+)", t):
        info["titulo"] = m.group(1).strip()
    if m := re.search(r"## Descrição\s*\n+```\n(.*?)```", t, re.S):
        info["descricao"] = m.group(1).strip()
    if m := re.search(r"## Tags\s*\n+```\n(.*?)```", t, re.S):
        info["tags"] = [x.strip() for x in m.group(1).split(",") if x.strip()]
    if (js := md.parent / "corrida.json").exists():
        corrida = json.loads(js.read_text())
        info.update({k: corrida[k] for k in ("pista", "carro", "classe") if corrida.get(k)})
    return info


def video_id(s):
    if m := re.search(r"(?:v=|youtu\.be/|/live/|/shorts/|/embed/)([\w-]{11})", s):
        return m.group(1)
    return s if re.fullmatch(r"[\w-]{11}", s) else None


def ler_publicado(vid):
    """Título, descrição e tags atuais: pela API (1 unidade) ou, sem chave, pelo yt-dlp."""
    if os.environ.get("YOUTUBE_API_KEY"):
        try:
            itens = api("videos", 1, part="snippet,statistics", id=vid)["items"]
            if itens:
                sn = itens[0]["snippet"]
                return {"id": vid, "titulo": sn["title"], "descricao": sn.get("description", ""),
                        "tags": sn.get("tags", []), "publicado": sn["publishedAt"][:10],
                        "views": int(itens[0]["statistics"].get("viewCount", 0))}
            AVISOS.append(f"vídeo {vid} não encontrado na API")
        except ErroAPI as e:
            AVISOS.append(f"API (videos.list do vídeo publicado): {e}; tentei o yt-dlp")
    try:
        out = subprocess.run([str(YTDLP), "-J", "--skip-download", "--no-warnings",
                              f"https://www.youtube.com/watch?v={vid}"], capture_output=True, text=True, timeout=180)
        j = json.loads(out.stdout)
        d = j.get("upload_date") or ""
        return {"id": vid, "titulo": j["title"], "descricao": j.get("description") or "", "tags": j.get("tags") or [],
                "publicado": f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else "", "views": j.get("view_count")}
    except Exception as e:
        AVISOS.append(f"não consegui ler o vídeo publicado {vid} ({e.__class__.__name__})")
        return None


def achar_md(pub):
    for md in sorted(STREAMING.glob("*/youtube.md"), reverse=True):
        t = md.read_text()
        if pub["id"] in t or pub["titulo"] in t:
            return md
    return None


def detectar_idioma(texto):
    t = f" {texto.lower()} "
    pt = sum(t.count(w) for w in (" de ", " que ", " não ", " na ", " com ", "ção", " uma "))
    en = sum(t.count(w) for w in (" the ", " and ", " with ", " of ", " my ", " is "))
    return "en" if en > pt else "pt"


def montar_sementes(pista, carro, classe, idioma):
    s = list(SEO_SEMENTES_FIXAS)
    if pista:
        s += [f"le mans ultimate {pista}", f"{pista} {classe or 'sim racing'}"]
    if carro:
        s.append(carro)
    if classe:
        s.append(f"le mans ultimate {classe}")
    s.append((f"corrida {classe}" if classe else "corrida virtual") if idioma == "pt"
             else (f"{classe} race" if classe else "sim racing"))
    vistos = []
    for x in s:
        x = re.sub(r"\s+", " ", x.lower()).strip()
        if x and x not in vistos:
            vistos.append(x)
    return vistos[:10]


# ---------- fontes ----------
def autocomplete(sementes_por_idioma):
    consultas = [(s + suf, idioma) for idioma, sementes in sementes_por_idioma.items() for s in sementes
                 for suf in [""] + [f" {c}" for c in "abcdefghijklmnopqrstuvwxyz"]]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda c: sugestoes(c[0], *SEO_IDIOMAS[c[1]]), consultas))
    freq, idiomas_de, falhas = Counter(), {}, 0
    for (_, idioma), lista in zip(consultas, res):
        if lista is None:
            falhas += 1
            continue
        for s in set(lista):
            freq[s] += 1
            idiomas_de.setdefault(s, set()).add(idioma)
    if falhas:
        AVISOS.append(f"autocomplete: {falhas} de {len(consultas)} consultas falharam (rede ou bloqueio)")
    return freq, idiomas_de, len(consultas)


def duracao_s(iso):
    """'PT1H2M3S' -> 3723 (0 se vazio, como em lives sem duração)."""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def outliers(termos):
    """termos: [(termo, idioma)]. Vídeos do topo dos últimos 12 meses, com views/dia e views ÷ inscritos."""
    if not os.environ.get("YOUTUBE_API_KEY"):
        AVISOS.append(SEM_CHAVE)
        return None
    desde = (dt.date.today() - dt.timedelta(days=365)).isoformat() + "T00:00:00Z"
    ids, termo_de = [], {}
    for termo, idioma in termos:
        hl, gl = SEO_IDIOMAS[idioma]
        try:
            d = api("search", 100, part="snippet", q=termo, type="video", order="viewCount", maxResults=50,
                    publishedAfter=desde, regionCode=gl, relevanceLanguage=hl)
        except ErroAPI as e:
            AVISOS.append(f"API search.list ('{termo}'): {e}")
            if re.search(r"quota|key|forbidden|HTTP 403", str(e), re.I):
                break
            continue
        for it in d.get("items", []):
            if (v := it["id"].get("videoId")) and v not in termo_de:
                ids.append(v)
                termo_de[v] = termo
    videos, inscritos = [], {}
    for i in range(0, len(ids), 50):
        try:
            videos += api("videos", 1, part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))["items"]
        except ErroAPI as e:
            AVISOS.append(f"API videos.list: {e}")
    antes = len(videos)
    videos = [v for v in videos if duracao_s(v.get("contentDetails", {}).get("duration", "")) >= SEO_DURACAO_MIN]
    if antes - len(videos):
        print(f"outliers: {antes - len(videos)} de {antes} vídeos descartados por ter menos de {SEO_DURACAO_MIN} s (Shorts)")
    canais = sorted({v["snippet"]["channelId"] for v in videos})
    for i in range(0, len(canais), 50):
        try:
            for c in api("channels", 1, part="statistics", id=",".join(canais[i:i + 50]))["items"]:
                st = c["statistics"]
                inscritos[c["id"]] = None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0))
        except ErroAPI as e:
            AVISOS.append(f"API channels.list: {e}")
    agora = dt.datetime.now(dt.timezone.utc)
    lista = []
    for v in videos:
        sn = v["snippet"]
        views = int(v.get("statistics", {}).get("viewCount", 0))
        dias = max(1, (agora - dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))).days)
        insc = inscritos.get(sn["channelId"])
        lista.append({"id": v["id"], "titulo": sn["title"], "canal": sn["channelTitle"], "views": views,
                      "dias": dias, "views_dia": views / dias, "inscritos": insc,
                      "razao": views / insc if insc else None, "termo": termo_de[v["id"]]})
    lista.sort(key=lambda x: (x["razao"] is not None, x["razao"] or 0, x["views_dia"]), reverse=True)
    return lista


def classificar(serie):
    if not serie or sum(serie) == 0:
        return "sem dados"
    if sum(1 for x in serie if x) < 8:      # poucas semanas com busca: picos isolados, sem tendência
        return "pouco volume"
    rec, ant = serie[-13:], serie[:-13] or [0]
    a, r = sum(ant) / len(ant), sum(rec) / len(rec)
    if a == 0:
        return "subindo"
    return "subindo" if r / a > 1.2 else "caindo" if r / a < 0.8 else "estável"


def tendencias(termos, idioma):
    """Google Trends (12 meses, filtro YouTube): últimas 13 semanas vs. as anteriores."""
    try:
        import warnings
        warnings.simplefilter("ignore", FutureWarning)     # aviso do pandas dentro do pytrends
        from pytrends.request import TrendReq
    except ImportError:
        AVISOS.append("Google Trends: pytrends não instalado (pip3 install --user pytrends); tendência vazia")
        return {}
    hl, gl = SEO_IDIOMAS[idioma]
    res = {}
    try:
        tr = TrendReq(hl=f"{hl}-{gl}", tz=180)
        for t in termos:
            chave = f"trends|{gl}|{t}"
            if (serie := cache_get(chave)) is None:
                tr.build_payload([t], timeframe="today 12-m", geo=gl, gprop="youtube")
                df = tr.interest_over_time()
                serie = [] if df.empty else [int(x) for x in df[t].tolist()]
                cache_put(chave, serie)
                time.sleep(1.5)
            res[t] = classificar(serie)
    except Exception as e:
        AVISOS.append(f"Google Trends falhou em {len(termos) - len(res)} termo(s) ({e.__class__.__name__})")
    return res


def padroes(titulos):
    n = len(titulos)
    pct = lambda f: round(100 * sum(1 for t in titulos if f(t)) / n)
    palavras = Counter(w for t in titulos for w in set(re.findall(r"[^\W_]+", t.lower()))
                       if len(w) > 2 and w not in STOP)
    return {"n": n, "tamanho_medio": round(sum(map(len, titulos)) / n),
            "com_numero": pct(lambda t: re.search(r"\d", t)), "com_emoji": pct(EMOJI.search),
            "com_maiusculas": pct(lambda t: re.search(r"\b[A-ZÀ-Ý]{3,}\b", t)),
            "com_separador": pct(lambda t: re.search(r" [|\-–—] |: ", t)),
            "com_pergunta_exclamacao": pct(lambda t: re.search(r"[?!]", t)),
            "palavras": [(w, c) for w, c in palavras.most_common(12) if c > 1]}


# ---------- saída ----------
def cel(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def num(x):
    return f"{x:,.0f}".replace(",", ".")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("alvo", help="youtube.md, URL ou ID do vídeo")
    ap.add_argument("--md", help="youtube.md do vídeo publicado (padrão: procura em ~/Documents/Streaming)")
    ap.add_argument("--idiomas", help="ex.: pt,en (padrão: idioma detectado)")
    ap.add_argument("--termos", help="termos da busca de outliers, separados por ';'")
    ap.add_argument("--pista"), ap.add_argument("--carro"), ap.add_argument("--classe")
    ap.add_argument("--sem-trends", action="store_true")
    ap.add_argument("--so-autocomplete", action="store_true",
                    help="só mostra as sementes e o ranking do autocomplete (para escolher --termos) e sai")
    ap.add_argument("--vidiq-json", help='{"usado", "creditos", "saldo", "motivo", "termos": {termo: {volume, concorrencia, score}}}')
    a = ap.parse_args()

    info, pub = {}, None
    if Path(a.alvo).expanduser().is_file():
        info = ler_md(Path(a.alvo).expanduser().resolve())
    elif vid := video_id(a.alvo):
        pub = ler_publicado(vid)
        md = Path(a.md).expanduser().resolve() if a.md else (achar_md(pub) if pub else None)
        if md:
            info = ler_md(md)
        elif not pub:
            raise SystemExit("ERRO: não consegui ler o vídeo e não há youtube.md. Passe --md <youtube.md>.")
    else:
        raise SystemExit(f"ERRO: '{a.alvo}' não é arquivo nem URL/ID do YouTube.")
    for k in ("pista", "carro", "classe"):
        if getattr(a, k):
            info[k] = getattr(a, k)
    if not info.get("classe") and (m := re.search(CLASSES, f"{info.get('carro', '')} {info.get('titulo', '')}", re.I)):
        info["classe"] = m.group(1)
    texto = " ".join(filter(None, [info.get("titulo"), info.get("descricao"), pub and pub["titulo"], pub and pub["descricao"]]))
    detectado = detectar_idioma(texto)
    idiomas = [i.strip() for i in a.idiomas.split(",")] if a.idiomas else [detectado]
    if bad := [i for i in idiomas if i not in SEO_IDIOMAS]:
        raise SystemExit(f"ERRO: idioma {bad} fora de SEO_IDIOMAS no config.py ({list(SEO_IDIOMAS)})")
    if not info.get("pista") and not info.get("carro"):
        AVISOS.append("pista e carro não identificados (use --pista e --carro): sementes só genéricas")

    sementes = {i: montar_sementes(info.get("pista", ""), info.get("carro", ""), info.get("classe", ""), i)
                for i in idiomas}
    todas_sementes = list(dict.fromkeys(s for ss in sementes.values() for s in ss))
    t0 = time.time()
    freq, idiomas_de, n_consultas = autocomplete(sementes)
    ranking = sorted(freq, key=lambda t: (-freq[t], len(t)))
    print(f"autocomplete: {n_consultas} consultas, {len(freq)} sugestões únicas ({time.time() - t0:.0f} s)")
    if a.so_autocomplete:
        print(f"SEMENTES: {' · '.join(todas_sementes)}")
        for t in ranking[:40]:
            print(f"{freq[t]:4d}  {t}")
        return

    # termos da busca de outliers: só os do nicho (SEO_NICHO), primeiro os que citam pista/carro/classe
    if a.termos:
        termos = [(t.strip().lower(), idiomas[0]) for t in a.termos.split(";") if t.strip()]
    else:
        contem = lambda t, ws: any(re.search(rf"\b{re.escape(w)}\b", t) for w in ws)
        chaves = [w for w in re.findall(r"[^\W_]+", f"{info.get('pista', '')} {info.get('carro', '')} {info.get('classe', '')}".lower()) if len(w) > 1]
        nicho = [t for t in ranking if contem(t, SEO_NICHO)]
        escolha = list(dict.fromkeys([t for t in nicho if contem(t, chaves)][:SEO_TERMOS_OUTLIERS - 1] + nicho))[:SEO_TERMOS_OUTLIERS]
        termos = [(t, sorted(idiomas_de[t])[0]) for t in escolha]

    t0 = time.time()
    lista = outliers(termos)
    if lista is not None:
        print(f"outliers: {len(lista)} vídeos ({time.time() - t0:.0f} s), {UNIDADES['gastas']} unidades gastas")

    vq = json.loads(Path(a.vidiq_json).read_text()) if a.vidiq_json else {}
    vq_termos = {k.lower(): v for k, v in (vq.get("termos") or {}).items()}
    tabela = ranking[:25] + [s for s in todas_sementes if s not in ranking[:25]]
    tabela += [t for t in vq_termos if t not in tabela]
    tend = {} if a.sem_trends else tendencias([t for t in tabela if freq[t]][:SEO_TRENDS_MAX], idiomas[0])

    # ----- relatório (markdown pronto para entrar no .md) -----
    hoje = dt.date.today()
    hlgl = ", ".join(f"{i} (hl={SEO_IDIOMAS[i][0]}, gl={SEO_IDIOMAS[i][1]})" for i in idiomas)
    L = [f"## Pesquisa de SEO ({hoje:%d/%m/%Y})", "",
         f"Idioma detectado: **{detectado}** · pesquisado em: {hlgl}",
         f"Sementes ({len(todas_sementes)}): {' · '.join(todas_sementes)}", ""]
    if pub:
        L += [f"Vídeo publicado: https://youtu.be/{pub['id']} ({pub['publicado']}, {num(pub['views'] or 0)} views)",
              f"- Título atual: {pub['titulo']}",
              f"- Tags atuais ({len(pub['tags'])}): {', '.join(pub['tags']) or '(nenhuma)'}", ""]
    L += ["### Palavras-chave", "",
          f"Frequência = em quantas das {n_consultas} consultas de autocomplete (semente e semente + a…z) o termo apareceu.", "",
          "| # | Termo | Fonte | Freq. autocomplete | Tendência (Trends, YouTube) | Volume (vidIQ) | Concorrência (vidIQ) | Score (vidIQ) |",
          "|---|---|---|---|---|---|---|---|"]
    for i, t in enumerate(tabela, 1):
        fonte = (["semente"] if t in todas_sementes else []) + \
                ([f"autocomplete {'+'.join(sorted(idiomas_de[t]))}"] if freq[t] else []) + (["vidIQ"] if t in vq_termos else [])
        v = vq_termos.get(t, {})
        L.append(f"| {i} | {cel(t)} | {' + '.join(fonte)} | {freq[t]} | {tend.get(t, '—')} | "
                 + " | ".join(cel(v.get(k, "—")) for k in ("volume", "concorrencia", "score")) + " |")
    L += ["", "### Outliers do nicho (últimos 12 meses)", ""]
    if lista is None:
        L += ["Sem dados: YOUTUBE_API_KEY não definida.", ""]
    elif not lista:
        L += ["Sem dados: a busca não retornou vídeos (veja os avisos).", ""]
    else:
        L += [f"Termos pesquisados: {' · '.join(t for t, _ in termos)}. "
              "Razão = views ÷ inscritos do canal (alta = o vídeo foi muito além do tamanho do canal).", "",
              "| # | Título | Canal | Views | Views/dia | Views ÷ inscritos |", "|---|---|---|---|---|---|"]
        for i, v in enumerate(lista[:10], 1):
            razao = f"{v['razao']:.1f}" if v["razao"] is not None else "oculto"
            L.append(f"| {i} | [{cel(v['titulo'])}](https://youtu.be/{v['id']}) | {cel(v['canal'])} | "
                     f"{num(v['views'])} | {num(v['views_dia'])} | {razao} |")
        p = padroes([v["titulo"] for v in lista[:10]])
        L += ["", f"Medidas dos títulos dos {p['n']} outliers: {p['tamanho_medio']} caracteres em média · "
              f"{p['com_numero']}% com número · {p['com_maiusculas']}% com palavra em CAIXA ALTA · "
              f"{p['com_emoji']}% com emoji · {p['com_separador']}% com separador (| - :) · "
              f"{p['com_pergunta_exclamacao']}% com ? ou !",
              "Palavras recorrentes: " + (", ".join(f"{w} ({c})" for w, c in p["palavras"]) or "nenhuma"), ""]

    # rodapé: vai no fim do .md, depois da análise
    if not vq:
        vq_txt = "não usado: não consultado nesta execução"
    elif vq.get("usado"):
        vq_txt = f"usado · {vq.get('creditos', '?')} créditos gastos · saldo restante: {vq.get('saldo', '?')}"
    else:
        vq_txt = f"não usado: {vq.get('motivo') or 'motivo não informado'}"
    R = ["### Registro da coleta", "",
         f"- vidIQ: {vq_txt}",
         f"- YouTube Data API: {UNIDADES['gastas'] + UNIDADES['cache']} unidades gastas (limite grátis: 10.000/dia)",
         f"- Google Trends: {'desligado (--sem-trends)' if a.sem_trends else f'{len(tend)} termo(s) consultado(s)' if tend else 'indisponível (veja o aviso)'}",
         *[f"- Aviso: {x.splitlines()[0]}" for x in AVISOS], ""]

    nome = Path(info["md"]).parent.name if info.get("md") else pub["id"]
    rel = proximo_livre(CACHE / "relatorios" / f"{nome}_{hoje:%Y%m%d}.md")
    rel.parent.mkdir(parents=True, exist_ok=True)
    rel.write_text("\n".join(L) + "\n")
    rodape = rel.with_name(rel.stem + "_rodape.md")
    rodape.write_text("\n".join(R) + "\n")
    rel.with_suffix(".json").write_text(json.dumps({
        "md": info.get("md"), "info": {k: v for k, v in info.items() if k != "md"}, "publicado": pub,
        "idiomas": idiomas, "sementes": sementes, "ranking": [(t, freq[t]) for t in ranking[:50]],
        "termos_outliers": [t for t, _ in termos], "vidiq_termos": [t for t, _ in termos][:3],
        "outliers": (lista or [])[:25], "tendencias": tend, "vidiq": vq, "unidades": UNIDADES, "avisos": AVISOS},
        ensure_ascii=False, indent=1))

    print(f"MD: {info.get('md') or '(nenhum)'}")
    if info.get("md"):     # no fluxo completo, a transcrição ainda existe (o SEO roda antes da limpeza)
        for tr in (Path(info["md"]).parent / "edicao" / "transcricao" / "transcricao.txt",
                   Path(info["md"]).parents[1] / "transcricao" / "transcricao.txt"):
            if tr.exists():
                print(f"TRANSCRICAO: {tr}")
                break
    print(f"RELATORIO: {rel}")
    print(f"RODAPE: {rodape}")
    print(f"JSON: {rel.with_suffix('.json')}")
    print(f"TOP 3 (vidIQ): {' · '.join(t for t, _ in termos[:3])}")
    print(f"VIDIQ MAX CREDITOS: {SEO_VIDIQ_MAX_CREDITOS}")
    print(f"UNIDADES API: {UNIDADES['gastas']} gastas, {UNIDADES['cache']} do cache")
    for x in AVISOS:
        print(f"AVISO: {x}")


if __name__ == "__main__":
    main()
