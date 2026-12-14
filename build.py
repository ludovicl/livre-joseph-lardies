"""Build the companion site of the book "L'homme qui écoutait vibrer le monde".

Outputs a static site in ./dist:
  - index.html : the book itself, adapted for screens (no JavaScript)
  - quiz/index.html : every game of the book, answered with radio buttons,
    scored with CSS counters only (no JavaScript)
  - assets/ : images extracted from the book

Usage: python3 -I build.py
"""

import base64
import hashlib
import html
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# The print master (with private photos) stays outside this repository.
if "BOOK_HTML" not in os.environ:
    raise SystemExit("set BOOK_HTML to the path of the print master (livre-joseph-lardies.html)")
BOOK = Path(os.environ["BOOK_HTML"]).expanduser().resolve()
DIST = ROOT / "dist"
SITE = "https://joseph.lardies.fr"

# Private pictures kept out of the public site, matched by their caption.
PRIVATE_CAPTIONS = ["Août 2024", "En famille"]


def extract_images(doc: str, assets: Path) -> str:
    """Move base64 images to files so the page stays light on phones."""

    def repl(m: re.Match) -> str:
        mime, data = m.group(1), m.group(2)
        raw = base64.b64decode(data)
        ext = "jpg" if "jpeg" in mime else mime.split("/")[-1]
        name = hashlib.sha1(raw).hexdigest()[:12] + "." + ext
        (assets / name).write_bytes(raw)
        # screens never need more than 1600 px
        subprocess.run(["sips", "-Z", "1600", str(assets / name)], check=True, capture_output=True)
        return f'src="/assets/{name}" loading="lazy"'

    return re.sub(r'src="data:(image/[a-z]+);base64,([A-Za-z0-9+/=]+)"', repl, doc)


def drop_private_photos(doc: str) -> str:
    """Remove the photo blocks of Ella and of the family."""
    for cap in PRIVATE_CAPTIONS:
        i = doc.find(cap)
        if i < 0:
            raise SystemExit(f"caption not found: {cap}")
        start = doc.rfind('<div class="photo-img', 0, i)
        # the photo block ends right after its caption span
        end = doc.find("</span></div>", i) + len("</span></div>")
        doc = doc[:start] + doc[end:]
    return doc


SCREEN_CSS = """
/* Screen version of the book: one readable column, no fixed A4 sheets. */
@media screen{
  html{background:var(--bg)}
  body{padding:0;font-size:16px}
  .site-nav{position:sticky;top:0;z-index:5;display:flex;justify-content:space-between;align-items:center;gap:12px;
    padding:12px 20px;background:rgba(247,246,242,.94);backdrop-filter:blur(6px);border-bottom:1px solid var(--line);
    font:600 13px/1.2 var(--display)}
  .site-nav a{color:var(--ink);text-decoration:none}
  .site-nav .go{background:var(--accent);color:#fff;padding:9px 14px;border-radius:999px}
  .sheet{width:auto;max-width:860px;height:auto;overflow:visible;box-shadow:none;margin:0 auto;padding:56px 24px 48px;
    border-bottom:1px solid var(--line)}
  .run{left:24px;right:24px;top:22px}
  .folio{display:none}
  .online{display:none}
  .photo-img{flex:none;aspect-ratio:4/3}
  .cover .photo-img{aspect-ratio:4/5}
  .ws{width:100%!important;max-width:560px}
  .eq{overflow-x:auto}
  .play-link{display:inline-block;margin-top:12px;font:600 14px var(--display);color:var(--accent)}
}
@media screen and (max-width:700px){
  body{font-size:15px}
  .sheet{padding:48px 16px 36px;gap:16px}
  .run{left:16px;right:16px;top:18px}
  .grid2,.grid3,.places{grid-template-columns:1fr}
  .stats{grid-template-columns:1fr 1fr}
  .cover h1{font-size:34pt}
  h1{font-size:28pt}
  .question{font-size:22pt}
  .chap-num{font-size:48pt}
  .tl-item{grid-template-columns:18mm 1fr}
  .ws{font-size:11pt!important}
  .words{columns:2}
  .ella{flex-direction:column;align-items:flex-start}
  .tint[style*="display:flex"]{display:block!important}
}
"""


def build_book() -> None:
    doc = BOOK.read_text(encoding="utf-8")
    assets = DIST / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    doc = drop_private_photos(doc)
    doc = extract_images(doc, assets)
    # QR code blocks make no sense on screen: drop the one pointing to the site itself,
    # replace the others with a link to the games
    doc = re.sub(
        r'<div class="online"[^>]*>(?:(?!<div class="online").)*?Le livre existe aussi en ligne.*?</div></div>',
        "",
        doc,
        count=1,
        flags=re.S,
    )
    doc = re.sub(
        r'<div class="online">.*?</svg><div>.*?</div></div>',
        '<a class="play-link" href="/quiz/">Jouer à ce jeu en ligne →</a>',
        doc,
        flags=re.S,
    )
    # the word search QR sits in its own box
    doc = re.sub(
        r'<div style="flex:none;width:44mm[^>]*><svg class="qr".*?</svg><span>.*?</span></div>',
        '<a class="play-link" href="/quiz/#mots-meles">Jouer à la grille en ligne →</a>',
        doc,
        flags=re.S,
    )
    head_extra = (
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<meta name="description" content="Trente-cinq ans de recherche en vibrations et en acoustique racontés pour tous : antennes, ponts à haubans, turbines, micro-machines et bruit urbain.">\n'
    )
    doc = doc.replace("<head>", "<head>\n" + head_extra, 1)
    doc = doc.replace("</style>", SCREEN_CSS + "</style>", 1)
    nav = (
        '<nav class="site-nav"><a href="/">L\'homme qui écoutait vibrer le monde</a>'
        '<a class="go" href="/quiz/">Les jeux</a></nav>\n'
    )
    doc = re.sub(r"(<body[^>]*>)", r"\1\n" + nav, doc, count=1)
    if "<script" in doc:
        raise SystemExit("unexpected script in the book")
    (DIST / "index.html").write_text(doc, encoding="utf-8")


# Quiz content. Each question: (prompt, [choices], index of the right choice, explanation).
QUIZZES = [
    {
        "id": "antenne",
        "chapter": "Chapitre 1 · Les antennes",
        "title": "Le quiz de l'antenne",
        "questions": [
            ("Pourquoi utiliser plusieurs micros plutôt qu'un seul ?",
             ["Pour enregistrer plus fort", "Pour savoir d'où vient le son", "Pour économiser les piles"], 1,
             "Des micros alignés reçoivent le même son avec de minuscules décalages : c'est ce qui révèle sa direction."),
            ("Avec une antenne classique, quand le son devient plus aigu, le faisceau d'écoute…",
             ["s'élargit", "se resserre", "ne change pas"], 1,
             "Il se resserre. Toute la thèse de Joseph consistait à le garder constant."),
            ("Comment appelle-t-on les « oreilles parasites » d'une antenne, qui captent les sons venus de côté ?",
             ["Les lobes secondaires", "Les antennes paraboliques", "Les échos"], 0,
             "Les lobes secondaires. En 1988, Joseph publie une antenne à faisceau constant qui n'en a pas."),
            ("Combien de micros compte à peu près l'antenne de détection de drones citée dans le livre ?",
             ["2", "24", "2 000"], 1,
             "24 micros, associés à un réseau de neurones."),
        ],
    },
    {
        "id": "grave-aigu",
        "chapter": "Chapitre 2 · La voix des structures",
        "title": "Du plus grave au plus aigu",
        "intro": "Pour chaque vibration, choisis sa place, de 1 (la plus grave) à 6 (la plus aiguë).",
        "ranking": [
            ("Le chant d'un verre en cristal", 4, "Environ 1 000 Hz."),
            ("Le premier mode de la tour de Nankin", 1, "0,234 Hz : un aller-retour toutes les quatre secondes."),
            ("Une sonde d'échographie", 6, "Plusieurs millions de Hz."),
            ("Le La du diapason", 3, "440 Hz."),
            ("Le hauban le plus court du pont de Jinma", 2, "2,7 Hz."),
            ("Le son le plus aigu qu'une oreille jeune peut entendre", 5, "Environ 20 000 Hz."),
        ],
    },
    {
        "id": "hauban",
        "chapter": "Chapitre 3 · Les ponts à haubans",
        "title": "Calcule la tension d'un hauban",
        "intro": "Un hauban mesure 100 mètres, pèse 67 kg par mètre et vibre à 1 Hz. Formule de Joseph : T = 4 × ρ × L² × f².",
        "questions": [
            ("Combien vaut T ?",
             ["26 800 newtons", "268 000 newtons", "2 680 000 newtons"], 2,
             "T = 4 × 67 × 100² × 1² = 2 680 000 N."),
            ("En divisant par 9,81, à combien de tonnes cela correspond-il ?",
             ["Environ 27 tonnes", "Environ 273 tonnes", "Environ 2 730 tonnes"], 1,
             "Environ 273 000 kg, soit 273 tonnes."),
            ("Le même câble vibre maintenant à 2 Hz. Sa tension est…",
             ["multipliée par 2", "multipliée par 4", "multipliée par 8"], 1,
             "Par 4, car la fréquence est au carré dans la formule."),
        ],
    },
    {
        "id": "aube",
        "chapter": "Chapitre 4 · Les turbines",
        "title": "Le mystère de l'aube immobile",
        "intro": "Un disque tourne à 6 000 tours par minute, soit 100 tours par seconde. Un seul capteur voit passer une aube donnée une fois par tour.",
        "questions": [
            ("Combien de fois par seconde le capteur voit-il cette aube ?",
             ["1 fois", "100 fois", "6 000 fois"], 1,
             "100 fois par seconde, une fois par tour."),
            ("L'aube vibre exactement 100 fois par seconde. Que croit voir le capteur ?",
             ["Une vibration à 100 Hz", "Une aube immobile", "Une vibration à 200 Hz"], 1,
             "Une aube immobile : elle est toujours au même point de sa vibration quand elle passe."),
            ("Elle vibre maintenant 101 fois par seconde. À quelle fréquence semble-t-elle vibrer ?",
             ["1 Hz", "100 Hz", "101 Hz"], 0,
             "1 Hz : c'est le repliement."),
        ],
    },
    {
        "id": "vrai-faux",
        "chapter": "Chapitre 5 · Les micro-machines",
        "title": "Vrai ou faux ?",
        "questions": [
            ("Une membrane de CMUT est plus fine qu'un cheveu.", ["Vrai", "Faux"], 0,
             "Vrai : de l'ordre du micromètre, contre environ 70 pour un cheveu."),
            ("Si on augmente trop la tension, la membrane se colle à l'électrode.", ["Vrai", "Faux"], 0,
             "Vrai, c'est le pull-in."),
            ("Pour détecter une masse avec deux poutres couplées, on regarde seulement si la fréquence change.",
             ["Vrai", "Faux"], 1, "Faux : on regarde surtout le rapport des amplitudes."),
            ("Deux micro-poutres sortent toujours parfaitement identiques de la fabrication.", ["Vrai", "Faux"], 1,
             "Faux, d'où l'astuce de la tension d'équilibrage."),
            ("On peut déjà faire une échographie avec une sonde branchée sur un smartphone.", ["Vrai", "Faux"], 0,
             "Vrai."),
        ],
    },
    {
        "id": "decibels",
        "chapter": "Chapitre 6 · Le bruit et les écoliers",
        "title": "Devine les décibels",
        "intro": "Associe chaque son à son niveau approximatif.",
        "questions": [
            ("Un chuchotement", ["30 dB", "52 dB", "60 dB", "70 dB", "80 dB"], 0, "Environ 30 dB."),
            ("Une conversation normale", ["30 dB", "52 dB", "60 dB", "70 dB", "80 dB"], 2, "Environ 60 dB."),
            ("Un aspirateur", ["30 dB", "52 dB", "60 dB", "70 dB", "80 dB"], 3, "Environ 70 dB."),
            ("Une rue à fort trafic", ["30 dB", "52 dB", "60 dB", "70 dB", "80 dB"], 4, "Environ 80 dB."),
            ("Le bruit moyen devant les écoles de Besançon", ["30 dB", "52 dB", "60 dB", "70 dB", "80 dB"], 1,
             "Environ 52 dB (51,5 dB en moyenne)."),
        ],
    },
]


def esc(t: str) -> str:
    return html.escape(t, quote=True)


def render_quiz() -> str:
    parts = []
    total = 0
    qn = 0
    for quiz in QUIZZES:
        parts.append(f'<section class="quiz" id="{quiz["id"]}">')
        parts.append(f'<span class="label">{esc(quiz["chapter"])}</span><h2>{esc(quiz["title"])}</h2>')
        if quiz.get("intro"):
            parts.append(f'<p class="intro">{esc(quiz["intro"])}</p>')
        if "ranking" in quiz:
            for label, rank, why in quiz["ranking"]:
                qn += 1
                total += 1
                opts = "".join(
                    f'<label><input type="radio" required name="q{qn}" value="{"ok" if n == rank else "ko"}"><span>{n}</span></label>'
                    for n in range(1, 7)
                )
                parts.append(
                    f'<fieldset class="q rank"><legend>{esc(label)}</legend><div class="opts">{opts}</div>'
                    f'<p class="why">Réponse : place {rank}. {esc(why)}</p></fieldset>'
                )
        for prompt, choices, right, why in quiz.get("questions", []):
            qn += 1
            total += 1
            opts = "".join(
                f'<label><input type="radio" required name="q{qn}" value="{"ok" if i == right else "ko"}"><span>{esc(c)}</span></label>'
                for i, c in enumerate(choices)
            )
            parts.append(
                f'<fieldset class="q"><legend>{esc(prompt)}</legend><div class="opts">{opts}</div>'
                f'<p class="why">{esc(why)}</p></fieldset>'
            )
        parts.append("</section>")
    return "\n".join(parts), total


def word_search() -> str:
    """Reuse the solved grid of the book: cells become toggles, hits feed the solution view."""
    book = BOOK.read_text(encoding="utf-8")
    sol = book.find("Les réponses")
    i = book.find('<div class="ws"', sol)
    j = book.find("</div>", i)
    grid = book[i:j]
    cells = re.findall(r'<span class="(hit)?">([A-Z])</span>', grid)
    if len(cells) != 13 * 13:
        raise SystemExit(f"word search grid: {len(cells)} cells")
    toggles = "".join(
        f'<label><input type="checkbox"><span>{ch}</span></label>' for _, ch in cells
    )
    solution = "".join(f'<span class="{"hit" if hit else ""}">{ch}</span>' for hit, ch in cells)
    words = re.findall(r"<div>([A-Z]+)</div>", book[book.find('<div class="words"'):])[:14]
    word_items = "".join(f'<label><input type="checkbox"><span>{w}</span></label>' for w in words)
    return f"""<section class="quiz" id="mots-meles">
<span class="label">Le grand jeu</span><h2>Les mots mêlés de la carrière</h2>
<p class="intro">Quatorze mots du livre sont cachés dans la grille, de gauche à droite, de haut en bas ou en diagonale descendante. Touche les lettres pour les surligner, puis coche les mots trouvés.</p>
<div class="ws-play">{toggles}</div>
<div class="words-play">{word_items}</div>
<details><summary>Voir la solution</summary><div class="ws-sol">{solution}</div></details>
</section>"""


QUIZ_CSS = """
:root{--bg:#F7F6F2;--paper:#fff;--ink:#14122B;--muted:#5B5970;--faint:#8E8CA3;--line:rgba(20,18,43,.12);
  --tint:#F1EFE9;--accent:#E5501C;--ok:#1E7F4F;--ok-bg:#E3F3EA;--ko:#B3261E;--ko-bg:#FBE7E5;
  --display:"Helvetica Neue",Helvetica,Arial,sans-serif;--serif:"Iowan Old Style","Palatino",Georgia,serif;
  --mono:Menlo,Consolas,"Courier New",monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.5 var(--serif)}
.site-nav{position:sticky;top:0;z-index:5;display:flex;justify-content:space-between;align-items:center;gap:12px;
  padding:12px 20px;background:rgba(247,246,242,.94);border-bottom:1px solid var(--line);font:600 13px/1.2 var(--display)}
.site-nav a{color:var(--ink);text-decoration:none}
main{max-width:720px;margin:0 auto;padding:28px 18px 120px;counter-reset:score answered}
h1,h2{font-family:var(--display);letter-spacing:-.02em;margin:0}
h1{font-size:34px;line-height:1.05}
h2{font-size:23px;line-height:1.15;margin-bottom:8px}
.label{display:block;font:600 11px/1.2 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--accent);margin-bottom:8px}
.lede{font-size:19px;color:var(--muted);margin:10px 0 0}
.quiz{background:var(--paper);border:1px solid var(--line);border-radius:18px;padding:22px 20px;margin-top:22px}
.intro{color:var(--muted);margin:0 0 6px}
fieldset{border:0;margin:0;padding:16px 0 4px;border-top:1px solid var(--line)}
fieldset:first-of-type{border-top:0}
legend{float:left;width:100%;font:600 17px/1.35 var(--display);padding:0;margin-bottom:10px}
.opts{clear:both}
.opts{display:flex;flex-wrap:wrap;gap:8px}
.opts label{position:relative;cursor:pointer}
.opts input{position:absolute;opacity:0;inset:0;margin:0;cursor:pointer}
.opts span{display:block;padding:10px 14px;border:1.5px solid var(--line);border-radius:12px;font:15px/1.3 var(--display);background:#fff}
.rank .opts span{width:44px;text-align:center;padding:10px 0}
.opts input:focus-visible+span{outline:2px solid var(--accent);outline-offset:2px}
/* answered question: lock it, show right and wrong */
fieldset:has(input:checked) .opts{pointer-events:none}
fieldset:has(input:checked) input[value=ok]+span{border-color:var(--ok);background:var(--ok-bg);color:var(--ok);font-weight:700}
input[value=ko]:checked+span{border-color:var(--ko);background:var(--ko-bg);color:var(--ko);text-decoration:line-through}
.why{display:none;margin:10px 0 0;font-size:15px;color:var(--muted)}
fieldset:has(input:checked) .why{display:block}
/* score with CSS counters only */
fieldset input:checked{counter-increment:answered}
fieldset input[value=ok]:checked{counter-increment:score answered}
.bar{position:fixed;left:0;right:0;bottom:0;background:var(--ink);color:#fff;font:600 15px var(--display);
  padding:14px 20px;display:flex;justify-content:center;gap:6px}
.bar::before{content:"Questions répondues : " counter(answered) " / TOTAL"}
.result{display:none;background:var(--ink);color:#fff;border-radius:22px;padding:26px 22px;margin-top:22px;text-align:center}
.result .big{font:700 44px/1 var(--display);letter-spacing:-.03em}
.result .big::before{content:counter(score) " / TOTAL"}
.result p{margin:10px 0 0;color:#C9C7D9}
/* every radio group is required: the form becomes valid once all are answered */
form:valid .result{display:block}
form:valid .bar{display:none}
.restart{display:inline-block;margin-top:16px;color:#FF8A5C;font:600 15px var(--display);background:none;border:1.5px solid #FF8A5C;border-radius:999px;padding:9px 16px;cursor:pointer}
/* word search */
.ws-play,.ws-sol{display:grid;grid-template-columns:repeat(13,1fr);max-width:520px;margin:10px auto 0;font:700 15px/1 var(--display);text-align:center}
.ws-play label{position:relative}
.ws-play input{position:absolute;opacity:0;inset:0;margin:0;cursor:pointer}
.ws-play span,.ws-sol span{display:flex;align-items:center;justify-content:center;aspect-ratio:1;border:1px solid rgba(20,18,43,.06)}
.ws-play input:checked+span{background:var(--accent);color:#fff}
.ws-sol span.hit{background:var(--accent);color:#fff}
.words-play{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px}
.words-play label{display:flex;gap:6px;align-items:center;font:600 12px var(--mono);letter-spacing:.06em;background:var(--tint);padding:6px 10px;border-radius:999px}
.words-play input:checked+span{text-decoration:line-through;color:var(--faint)}
details{margin-top:14px}
summary{cursor:pointer;font:600 15px var(--display);color:var(--accent)}
.foot{margin-top:30px;font:13px/1.5 var(--display);color:var(--faint);text-align:center}
@media (max-width:520px){.ws-play,.ws-sol{font-size:12px}h1{font-size:28px}}
"""


def build_quiz() -> None:
    body, total = render_quiz()
    css = QUIZ_CSS.replace("TOTAL", str(total))
    page = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Les six jeux du livre « L'homme qui écoutait vibrer le monde » : quiz sur les vibrations et l'acoustique, score à la fin, mots mêlés.">
<title>Les jeux du livre · L'homme qui écoutait vibrer le monde</title>
<style>{css}</style>
</head>
<body>
<nav class="site-nav"><a href="/">← Le livre</a><a href="#score">Mon score</a></nav>
<main>
<span class="label">Les jeux du livre</span>
<h1>À toi de jouer</h1>
<p class="lede">Les six jeux du livre, sans rien écrire dedans. Chaque réponse s'affiche dès que tu choisis, et ton score apparaît quand tout est fini.</p>
<form>
{body}
<div class="result" id="score"><span class="label" style="color:#FF8A5C">Ton score</span><div class="big"></div>
<p>Bravo, c'est fini ! Papi José serait fier de toi.</p>
<button class="restart" type="reset">Recommencer</button></div>
{word_search()}
<div class="bar"></div>
</form>
<p class="foot">Compagnon du livre « L'homme qui écoutait vibrer le monde », Noël 2026.</p>
</main>
</body>
</html>
"""
    if "<script" in page:
        raise SystemExit("unexpected script in the quiz")
    out = DIST / "quiz"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    # also answer at /quizz/, the spelling used when the idea came up
    (DIST / "_redirects").write_text("/quizz /quiz/ 301\n/quizz/ /quiz/ 301\n", encoding="utf-8")
    (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    print("quiz questions:", total)


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    build_book()
    build_quiz()
    print("built", sorted(str(p.relative_to(DIST)) for p in DIST.rglob("*") if p.is_file())[:12])


if __name__ == "__main__":
    main()
