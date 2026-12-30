"""Monta o site a partir dos ZIPs da pasta zines/ (exportados do Zine Simulator)."""
import html, io, json, posixpath, re, shutil, subprocess, sys, unicodedata, zipfile
from pathlib import Path
from PIL import Image, ImageStat

RAIZ = Path(__file__).parent
SAIDA = RAIZ / "_site"
CFG = json.loads((RAIZ / "config.json").read_text("utf-8"))
URL = CFG["endereco"].rstrip("/")
TIPOS = {".html", ".js", ".css", ".json", ".webp", ".jpg", ".jpeg", ".png", ".avif", ".svg", ".txt", ".mp3", ".woff2"}
FORMATOS = {"A6", "A5", "A4", "A3", "A2", "B6", "B5", "B4"}
e = html.escape

def slug(nome):
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "zine"

def data(arq):
    r = subprocess.run(["git", "log", "-1", "--diff-filter=A", "--format=%ct", "--", str(arq.relative_to(RAIZ))],
                       cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    return int(r) if r else 2**40

def cartao(capa, destino):
    """Imagem 1200x630 que aparece quando o link é colado no WhatsApp."""
    im = Image.open(capa).convert("RGB")
    im.thumbnail((1000, 540), Image.LANCZOS)
    f = Image.new("RGB", (1200, 630), "#e9e9e7")
    f.paste(im, ((1200 - im.width) // 2, (630 - im.height) // 2))
    f.save(destino, quality=88)

def metas(titulo, desc, url, img):
    return (f'<meta name="description" content="{e(desc)}">\n<meta property="og:type" content="website">\n'
            f'<meta property="og:title" content="{e(titulo)}">\n<meta property="og:description" content="{e(desc)}">\n'
            f'<meta property="og:url" content="{url}">\n<meta property="og:image" content="{img}">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            + ("" if CFG.get("aparecer_no_google") else '<meta name="robots" content="noindex">\n'))

def montar(arq, usados):
    z = zipfile.ZipFile(arq)
    nomes = [n for n in z.namelist() if not n.startswith("__MACOSX") and not n.endswith("/")]
    base = min((n for n in nomes if posixpath.basename(n) == "zine.json"), key=len, default=None)
    if base is None:
        raise ValueError("não achei zine.json; exporte pela aba Web do Zine Simulator")
    base = base[:-len("zine.json")]
    info = json.loads(z.read(base + "zine.json"))
    # "Título - Subtítulo.zip"; sem subtítulo, vale o título escrito no Zine Simulator
    nome, _, sub = (x.strip() for x in unicodedata.normalize("NFC", arq.stem).partition(" - "))
    titulo = (info.get("title") or "").strip()
    if sub or titulo.lower() in ("", "untitled"):
        titulo = nome
    s = slug(nome)
    if s in usados or s == "site":
        raise ValueError(f"já existe uma zine com o endereço /{s}/; renomeie o ZIP")
    pasta = SAIDA / s
    for n in nomes:
        rel = n[len(base):]
        if not n.startswith(base) or ".." in rel.split("/") or rel.startswith("/") or "\\" in rel:
            continue
        # local-pages.js é a cópia das fotos usada só para abrir sem internet
        if Path(rel).suffix.lower() not in TIPOS or rel in ("viewer/local-pages.js", "README.txt"):
            continue
        d = pasta / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_bytes(z.read(n))
    pg = info["pages"]; total = pg["count"]
    # descobre os nomes reais das páginas (01.webp, 001.webp...)
    ext = Path(pg["path"]).suffix
    fotos = sorted(p for p in (pasta / pg["path"]).parent.iterdir() if p.suffix == ext)
    capa = fotos[0]
    cartao(capa, pasta / "cartao.jpg")
    # miniaturas leves para a galeria: capa primeiro, depois as páginas
    (pasta / "mini").mkdir()
    minis = []
    for i, f in enumerate(fotos):
        m = Image.open(f).convert("RGB"); m.thumbnail((900, 900), Image.LANCZOS)
        m.save(pasta / "mini" / f"{i + 1}.webp", quality=80)
        if i == 0 or max(ImageStat.Stat(m).stddev) > 3:   # página em branco não entra na fila
            minis.append(f"{s}/mini/{i + 1}.webp")
    tam = info.get("trimSize") or {}
    w, h = Image.open(capa).size
    desc = f"{total} páginas" + (f", {tam['name']}" if tam.get("name") in FORMATOS else "")
    desc = sub or desc
    p = pasta / "index.html"
    t = p.read_text("utf-8")
    t = t.replace('<html lang="en">', '<html lang="pt-BR">', 1)
    t = re.sub(r"<title>.*?</title>", lambda _: f"<title>{e(titulo)}</title>", t, count=1, flags=re.S)
    for a, b in {"Previous spread": "Páginas anteriores", "Next spread": "Próximas páginas", ">Loading…<": ">Carregando…<",
                 ">Retry<": ">Tentar de novo<", "Page navigation": "Navegação", "Zine reader": "Zine"}.items():
        t = t.replace(a, b)
    topo = ('<header class="z-topo"><a href="../">' + e(CFG["titulo"]) + f'</a><h1>{e(titulo)}' + (f' <span>{e(sub)}</span>' if sub else "") + '</h1>'
            '<button type="button" data-link="">Compartilhar</button></header>')
    t = t.replace("</head>", metas(titulo, desc, f"{URL}/{s}/", f"{URL}/{s}/cartao.jpg")
                  + '<link rel="stylesheet" href="../site/leitor.css">\n<script src="../site/link.js" defer></script>\n</head>', 1)
    t = re.sub(r"(<body[^>]*>)", lambda m: m[1] + topo, t, count=1)
    p.write_text(t, "utf-8")
    return dict(slug=s, titulo=titulo, desc=desc, w=w, h=h, mm=tam.get("heightMm") or 210,
                minis=minis, data=data(arq))

def item(z):
    alt = max(.72, min(1.3, (z["mm"] / 210) ** .5))
    return f'''<li style="--r:{z['w']}/{z['h']};--k:{alt:.3f}">
<a href="{z['slug']}/"><span class="livro"><img class="miolo" src="{z['minis'][min(2, len(z['minis']) - 1)]}" alt="" loading="lazy" width="{z['w']}" height="{z['h']}"><img class="capa" src="{z['minis'][0]}" alt="" width="{z['w']}" height="{z['h']}"></span>
<strong>{e(z['titulo'])}</strong></a>
<p><span>{e(z['desc'])}</span><button type="button" data-link="{z['slug']}/" data-titulo="{e(z['titulo'])}" aria-label="Copiar link de {e(z['titulo'])}">Copiar link</button></p></li>'''

def fila(zines):
    """Planos da diagonal: uma capa por zine, uma atrás da outra.
    Enquanto só existe uma zine, as páginas dela ocupam a fila."""
    por = None if len(zines) == 1 else 1
    return [dict(u=z["slug"] + "/", t=z["titulo"], d=z["desc"], r=round(z["w"] / z["h"], 4), k=round((z["mm"] / 210) ** .5, 3), c=z["minis"][0], i=m)
            for z in zines for m in z["minis"][:por]]

def main():
    shutil.rmtree(SAIDA, ignore_errors=True); SAIDA.mkdir()
    shutil.copytree(RAIZ / "site", SAIDA / "site")
    zines, falhas = [], 0
    for arq in sorted((RAIZ / "zines").glob("*.[zZ][iI][pP]")):
        try:
            zines.append(montar(arq, {z["slug"] for z in zines}))
            print("ok ", arq.name, "->", f"{URL}/{zines[-1]['slug']}/")
        except Exception as erro:   # um ZIP ruim não derruba as outras zines
            falhas += 1
            print(f"::warning title={arq.name}::{erro}")
    zines.sort(key=lambda z: (-z["data"], z["titulo"]))
    if zines:
        shutil.copy(SAIDA / zines[0]["slug"] / "cartao.jpg", SAIDA / "cartao.jpg")
    t = (RAIZ / "site" / "galeria.html").read_text("utf-8")
    t = (t.replace("{{metas}}", metas(CFG["titulo"], CFG["descricao"], URL + "/", URL + "/cartao.jpg"))
          .replace("{{titulo}}", e(CFG["titulo"])).replace("{{autor}}", e(CFG["autor"])).replace("{{autor_link}}", e(CFG["autor_link"]))
          .replace("{{n}}", "uma" if len(zines) == 1 else "")
          .replace("{{fila}}", json.dumps(fila(zines), ensure_ascii=False).replace("<", "\\u003c"))
          .replace("{{zines}}", "\n".join(map(item, zines)) or "<li>Nenhuma zine por aqui ainda.</li>"))
    (SAIDA / "index.html").write_text(t, "utf-8")
    (SAIDA / "site" / "galeria.html").unlink()
    print(len(zines), "zine(s),", falhas, "com problema")

main()
