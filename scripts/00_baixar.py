"""PASSO 0: cria a pasta da corrida, salva corrida.json e baixa a live em até 4K.
uso: python scripts/00_baixar.py URL --inicio 18:00 --pista Silverstone --carro Corvette [--classe GT3]
A pasta é ~/Documents/Streaming/<AAAAMMDD da live> (com _2, _3… se já existir outra corrida no dia).
Rodar de novo com a mesma URL retoma na mesma pasta (não baixa de novo o que já existe)."""
import argparse, json, subprocess
from config import STREAMING, YTDLP, seg

ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--inicio", required=True, help="momento da largada no vídeo (mm:ss ou h:mm:ss)")
ap.add_argument("--pista", required=True)
ap.add_argument("--carro", required=True)
ap.add_argument("--classe", default="")
ap.add_argument("--numero", default="", help="número do carro (para o OCR da posição; padrão OCR_CARRO)")
a = ap.parse_args()

# pasta: reaproveita a que já tem esta URL; senão cria pela data da live
pasta = next((p.parent for p in STREAMING.glob("*/corrida.json")
              if json.loads(p.read_text()).get("url") == a.url), None)
if pasta is None:
    info = subprocess.check_output([str(YTDLP), "--skip-download", "--no-warnings", "--print",
                                    "%(release_date,upload_date)s\t%(title)s", a.url], text=True)
    data, titulo = info.strip().splitlines()[0].split("\t", 1)
    pasta, n = STREAMING / data, 2
    while pasta.exists():
        pasta, n = STREAMING / f"{data}_{n}", n + 1
    pasta.mkdir()
    (pasta / "corrida.json").write_text(json.dumps(
        {"url": a.url, "titulo_live": titulo, "data": data, "inicio": a.inicio, "inicio_s": seg(a.inicio),
         "pista": a.pista, "carro": a.carro, "classe": a.classe,
         **({"numero": a.numero} if a.numero else {})}, ensure_ascii=False, indent=1))
print(f"PASTA: {pasta}", flush=True)

video = pasta / "rawvideo.mp4"
if video.exists():
    print("rawvideo.mp4 já existe, download pulado")
else:
    subprocess.run([str(YTDLP), "-f", "bestvideo[height<=2160]+bestaudio/best[height<=2160]",
                    "--merge-output-format", "mp4", "--postprocessor-args", "-c:a aac",
                    "--newline", "-o", str(pasta / "rawvideo.%(ext)s"), a.url], check=True)
print(f"pronto: {video}")
