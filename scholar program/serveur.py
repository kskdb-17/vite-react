import os, sqlite3, sys, time
from collections import deque
from html import escape
from urllib.parse import urlparse
import anthropic
from flask import Flask, Response, abort, jsonify, redirect, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

ICI = os.path.dirname(os.path.abspath(__file__))
PUBLIC, DB = os.path.join(ICI, "public"), os.path.join(ICI, "stats.db")
SITE = os.getenv("SITE_URL", "http://localhost:8000").rstrip("/")
DEV = os.getenv("DEV") == "1"
PAGES = {"/": "index.html", "/confidentialite": "confidentialite.html", "/conditions": "conditions.html"}
VALEURS = {"__SITE__": SITE, "__EDITEUR__": os.getenv("EDITEUR", "[nom de l'éditeur]"),
           "__CONTACT__": os.getenv("CONTACT", "[adresse e-mail]")}
CONSIGNES = (
    "Tu es l'assistante de recherche d'une application pour élèves et étudiants. "
    "L'utilisateur peut être mineur : reste adaptée à son âge. Réponds en français, "
    "simplement et brièvement, sans Markdown. Aide à comprendre plutôt que de faire le devoir. "
    "Dis-le quand tu n'es pas sûre. Ne demande pas d'informations personnelles. "
    "Si l'utilisateur semble en danger, invite-le à parler tout de suite à un adulte "
    "de confiance ou à appeler les secours.")

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 4096
if os.getenv("PROXY", "1") == "1":
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
client = anthropic.Anthropic(timeout=45, max_retries=0)
appels = deque()


@app.before_request
def forcer_https():
    if not DEV and not request.is_secure:
        return redirect("https://" + request.url.split("://", 1)[1], 301)


@app.after_request
def entetes(r):
    if request.is_secure:
        r.headers["Strict-Transport-Security"] = "max-age=31536000"
    r.headers["X-Content-Type-Options"] = "nosniff"
    return r


def page(nom, code=200):
    with open(os.path.join(PUBLIC, nom), encoding="utf-8") as f:
        h = f.read()
    for cle, valeur in VALEURS.items():
        h = h.replace(cle, escape(valeur))
    return Response(h, code, mimetype="text/html")


for chemin, fichier in PAGES.items():
    app.add_url_rule(chemin, fichier, lambda f=fichier: page(f))


@app.get("/<any('style.css','consent.js','favicon.svg','apercu.png'):nom>")
def statique(nom):
    return send_from_directory(PUBLIC, nom, max_age=86400)


@app.errorhandler(404)
def introuvable(erreur):
    return page("404.html", 404)


@app.get("/robots.txt")
def robots():
    return Response(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", mimetype="text/plain")


@app.get("/sitemap.xml")
def sitemap():
    urls = "".join(f"<url><loc>{escape(SITE + p)}</loc></url>" for p in PAGES)
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    + urls + "</urlset>", mimetype="application/xml")


def base():
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS vues(jour TEXT, page TEXT, n INT, PRIMARY KEY(jour, page))")
    return db


def corps():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


@app.post("/mesure")
def mesure():
    chemin = str(corps().get("page"))
    if chemin in PAGES:
        with base() as db:
            db.execute("INSERT INTO vues VALUES(date('now'), ?, 1) "
                       "ON CONFLICT(jour, page) DO UPDATE SET n = n + 1", (chemin,))
    return "", 204


def limite_atteinte(ip):
    """10 questions par minute et par adresse, 20 par minute et 300 par jour au total."""
    t = time.time()
    while appels and appels[0][0] < t - 86400:
        appels.popleft()
    recents = [a for h, a in appels if h > t - 60]
    if len(appels) >= 300 or len(recents) >= 20 or recents.count(ip) >= 10:
        return True
    appels.append((t, ip))
    return False


@app.post("/assistante")
def assistante():
    d = corps()
    origine = request.headers.get("Origin")
    if d.get("site") or (origine and urlparse(origine).netloc != request.host):
        abort(403)
    question = str(d.get("question", "")).strip()
    if not 3 <= len(question) <= 500:
        return jsonify(reponse="Écris une question de 3 à 500 caractères.")
    if limite_atteinte(request.remote_addr):
        return jsonify(reponse="Trop de questions pour le moment. Réessaie plus tard.")
    try:
        message = client.messages.create(
            model="claude-haiku-5-5", max_tokens=1500, system=CONSIGNES,
            tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 2}],
            messages=[{"role": "user", "content": question}])
    except anthropic.APIError as erreur:
        app.logger.error("Erreur API : %s", erreur)
        return jsonify(reponse="L'assistante est indisponible pour le moment.")
    texte, sources = "", []
    for bloc in message.content:
        if bloc.type != "text":
            continue
        texte += bloc.text
        for c in bloc.citations or []:
            url = getattr(c, "url", None)
            if url and url not in sources:
                sources.append(url)
    if sources:
        texte += "\n\nSources :\n" + "\n".join(sources)
    return jsonify(reponse=texte or "Je n'ai pas trouvé de réponse.")


if __name__ == "__main__":
    if sys.argv[1:] == ["stats"]:
        with base() as db:
            print(*db.execute("SELECT * FROM vues ORDER BY jour, page"), sep="\n")
    else:
        app.run(host="127.0.0.1", port=8000)
