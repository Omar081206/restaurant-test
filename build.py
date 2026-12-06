#!/usr/bin/env python3
"""Construit le site dans _site/ à partir de data/carte.json et data/site.json.

- Vérifie les données : s'il y a une erreur, affiche un message clair en français
  et s'arrête (code 1) sans rien produire. L'Action GitHub n'envoie alors rien.
- Réduit les photos de media/ en WebP (largeurs 400, 800 et 1600 px au plus),
  remet les photos de téléphone à l'endroit et retire leurs métadonnées (GPS…).
- Produit une page par langue active : index.html (fr), en.html, hy.html.

Variables d'environnement (facultatives) :
  SITE_URL  adresse publique, ex. https://www.domaine.fr (canonical, sitemap,
            redirection https dans .htaccess). Vide = pas de redirection.
  INDEXER   « oui » pour autoriser les moteurs de recherche. Par défaut : non.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from PIL import Image, ImageOps

try:  # photos HEIC des iPhone
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:  # pragma: no cover
    pass

from i18n import JOURS, LANGUES, UI, format_prix

RACINE = Path(__file__).resolve().parent
DONNEES = RACINE / "data"
MEDIA = RACINE / "media"
SORTIE = RACINE / "_site"
LARGEURS = (400, 800, 1600)
QUALITE_WEBP = 80
EXTENSIONS_PHOTO = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
RE_HORAIRE = re.compile(r"^\d{1,2}h(\d{2})?\s*[–-]\s*\d{1,2}h(\d{2})?$")
RE_TEL = re.compile(r"^\+?[\d .]{10,20}$")
RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
Image.MAX_IMAGE_PIXELS = 120_000_000


class Erreurs(list):
    def ajouter(self, ou: str, message: str) -> None:
        self.append(f"{ou} : {message}")


def texte(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def lire_json(nom: str, erreurs: Erreurs):
    chemin = DONNEES / nom
    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except FileNotFoundError:
        erreurs.ajouter(nom, "fichier absent.")
    except json.JSONDecodeError as e:
        erreurs.ajouter(nom, f"fichier illisible (ligne {e.lineno}, colonne {e.colno}). "
                             "Annulez la dernière modification dans Pages CMS.")
    return None


# ---------- Vérification des données ----------

def lire_prix(v):
    """Accepte 12, 12.5, "12,50". Renvoie None si invalide."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        p = float(v)
    elif isinstance(v, str) and re.fullmatch(r"\s*\d{1,4}([.,]\d{1,2})?\s*", v):
        p = float(v.strip().replace(",", "."))
    else:
        return None
    return p if 0 <= p < 10000 else None


def chemin_photo(v: str, ou: str, erreurs: Erreurs):
    """« /media/x.jpg » → Path dans media/, ou None (erreur notée)."""
    rel = v.lstrip("/")
    chemin = (RACINE / rel).resolve()
    if not rel.startswith("media/") or MEDIA.resolve() not in chemin.parents:
        erreurs.ajouter(ou, f"la photo « {v} » n'est pas dans la médiathèque.")
        return None
    if chemin.suffix.lower() not in EXTENSIONS_PHOTO:
        erreurs.ajouter(ou, f"« {chemin.name} » n'est pas une photo acceptée (JPG, PNG, WebP, HEIC).")
        return None
    if not chemin.is_file():
        erreurs.ajouter(ou, f"la photo « {chemin.name} » est introuvable (supprimée de la médiathèque ?).")
        return None
    return chemin


def verifier_site(site, erreurs: Erreurs) -> None:
    if not isinstance(site, dict):
        erreurs.ajouter("Infos du restaurant", "contenu illisible.")
        return
    ou = "Infos du restaurant"
    for champ, libelle in (("nom", "le nom"), ("slogan", "la phrase d'accroche"), ("telephone", "le téléphone")):
        if not texte(site.get(champ)):
            erreurs.ajouter(ou, f"{libelle} est vide.")
    tel = texte(site.get("telephone"))
    if tel and not RE_TEL.match(tel):
        erreurs.ajouter(ou, f"le téléphone « {tel} » n'est pas valide (ex. 05 55 12 34 56).")
    email = texte(site.get("email"))
    if email and not RE_EMAIL.match(email):
        erreurs.ajouter(ou, f"l'e-mail « {email} » n'est pas valide.")
    lien = texte(site.get("lien_reservation"))
    if lien and not lien.startswith("https://"):
        erreurs.ajouter(ou, "le lien de réservation doit commencer par https://")

    langues = site.get("langues", ["fr"])
    if not isinstance(langues, list) or "fr" not in langues or any(l not in LANGUES for l in langues):
        erreurs.ajouter(ou, f"langues invalides ({langues}). Le français est obligatoire ; possibles : {', '.join(LANGUES)}.")

    photos = site.get("photos_heros") or []
    if not isinstance(photos, list) or not photos:
        erreurs.ajouter("Photos d'accueil", "il faut au moins une photo.")
        photos = []
    for i, p in enumerate(photos, 1):
        o = f"Photos d'accueil › photo {i}"
        if not isinstance(p, dict) or not texte(p.get("image")):
            erreurs.ajouter(o, "aucune image choisie.")
            continue
        chemin_photo(texte(p["image"]), o, erreurs)
        if not texte(p.get("description")):
            erreurs.ajouter(o, "la description de la photo est vide (elle sert aux personnes malvoyantes).")

    horaires = site.get("horaires") or []
    if not isinstance(horaires, list) or not horaires:
        erreurs.ajouter("Horaires", "aucun jour renseigné.")
        horaires = []
    vus = set()
    for i, h in enumerate(horaires, 1):
        jour = texte(h.get("jour")) if isinstance(h, dict) else ""
        o = f"Horaires › {jour or f'ligne {i}'}"
        if jour not in JOURS:
            erreurs.ajouter(o, "jour non choisi ou inconnu.")
            continue
        if jour in vus:
            erreurs.ajouter(o, "ce jour apparaît deux fois.")
        vus.add(jour)
        if h.get("ferme") is True:
            continue
        creneaux = [texte(h.get(k)) for k in ("midi", "soir")]
        if not any(creneaux):
            erreurs.ajouter(o, "ni « Fermé » coché, ni horaire indiqué.")
        for c in creneaux:
            if c and not RE_HORAIRE.match(c):
                erreurs.ajouter(o, f"« {c} » n'est pas au format « 12h00 – 14h30 ».")


def verifier_carte(carte, erreurs: Erreurs) -> None:
    sections = carte.get("sections") if isinstance(carte, dict) else None
    if not isinstance(sections, list) or not sections:
        erreurs.ajouter("Carte", "aucune rubrique (Entrées, Plats…).")
        return
    for i, s in enumerate(sections, 1):
        titre = texte(s.get("titre")) if isinstance(s, dict) else ""
        o = f"Carte › rubrique {i}" + (f" « {titre} »" if titre else "")
        if not titre:
            erreurs.ajouter(o, "le titre de la rubrique est vide.")
        plats = s.get("plats") if isinstance(s, dict) else None
        if not isinstance(plats, list) or not plats:
            erreurs.ajouter(o, "aucun plat dans cette rubrique.")
            continue
        for j, p in enumerate(plats, 1):
            nom = texte(p.get("nom")) if isinstance(p, dict) else ""
            op = f"{o} › plat {j}" + (f" « {nom} »" if nom else "")
            if not isinstance(p, dict):
                erreurs.ajouter(op, "contenu illisible.")
                continue
            if not nom:
                erreurs.ajouter(op, "le nom du plat est vide.")
            if p.get("prix") in (None, ""):
                erreurs.ajouter(op, "le prix est vide.")
            elif lire_prix(p.get("prix")) is None:
                erreurs.ajouter(op, f"le prix « {p.get('prix')} » n'est pas valide (ex. 12 ou 12,50).")
            if texte(p.get("photo")):
                chemin_photo(texte(p["photo"]), op, erreurs)


# ---------- Photos ----------

_cache_images: dict[Path, dict] = {}


def slug(s: str) -> str:
    s = s.lower()
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for c in a:
            s = s.replace(c, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "x"


def reduire(source: Path) -> dict:
    """Crée les variantes WebP et renvoie src, srcset, largeur, hauteur."""
    if source in _cache_images:
        return _cache_images[source]
    empreinte = hashlib.sha256(source.read_bytes()).hexdigest()[:8]
    with Image.open(source) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
        largeur_max = min(im.width, LARGEURS[-1])
        largeurs = sorted({w for w in LARGEURS if w < largeur_max} | {largeur_max})
        dossier = SORTIE / "images"
        dossier.mkdir(parents=True, exist_ok=True)
        variantes = []
        for w in largeurs:
            h = round(im.height * w / im.width)
            nom = f"{slug(source.stem)}-{empreinte}-{w}.webp"
            im.resize((w, h), Image.LANCZOS).save(dossier / nom, "WEBP", quality=QUALITE_WEBP, method=6)
            variantes.append((nom, w, h))
    nom, w, h = variantes[-1]
    info = {
        "src": f"images/{nom}",
        "srcset": ", ".join(f"images/{n} {vw}w" for n, vw, _ in variantes),
        "largeur": w,
        "hauteur": h,
    }
    _cache_images[source] = info
    return info


# ---------- Préparation par langue ----------

def trad(obj: dict, champ: str, langue: str) -> dict:
    """Texte dans la langue demandée, sinon le français (marqué lang="fr")."""
    if langue != "fr":
        v = texte((obj.get(langue) or {}).get(champ))
        if v:
            return {"t": v, "lang": None}
        fr = texte(obj.get(champ))
        return {"t": fr, "lang": "fr" if fr else None}
    return {"t": texte(obj.get(champ)), "lang": None}


def lien_tel(tel: str) -> str:
    chiffres = re.sub(r"[^\d+]", "", tel)
    if chiffres.startswith("0") and len(chiffres) == 10:
        chiffres = "+33" + chiffres[1:]
    return "tel:" + chiffres


def fichier_page(langue: str) -> str:
    return "index.html" if langue == "fr" else f"{langue}.html"


def preparer(site: dict, carte: dict, langue: str) -> dict:
    sections = []
    for s in carte["sections"]:
        plats = []
        for p in s["plats"]:
            photo = texte(p.get("photo"))
            plats.append({
                "nom": trad(p, "nom", langue),
                "description": trad(p, "description", langue),
                "prix": format_prix(lire_prix(p["prix"]), langue),
                "vege": p.get("vege") is True,
                "image": reduire(chemin_photo(photo, "", Erreurs())) if photo else None,
            })
        sections.append({"id": slug(texte(s["titre"])), "titre": trad(s, "titre", langue), "plats": plats})
    par_jour = {h["jour"]: h for h in site["horaires"]}
    horaires = []
    for j in JOURS:
        if j in par_jour:
            h = par_jour[j]
            ferme = h.get("ferme") is True
            horaires.append({
                "jour": UI[langue]["jours"][j],
                "ferme": ferme or not (texte(h.get("midi")) or texte(h.get("soir"))),
                "midi": texte(h.get("midi")).replace("-", "–"),
                "soir": texte(h.get("soir")).replace("-", "–"),
            })
    photos = [
        {"image": reduire(chemin_photo(texte(p["image"]), "", Erreurs())), "alt": texte(p["description"])}
        for p in site["photos_heros"]
    ]
    return {
        "nom": texte(site["nom"]),
        "slogan": trad(site, "slogan", langue),
        "confiance": trad(site, "confiance", langue),
        "telephone": texte(site["telephone"]),
        "tel_href": lien_tel(texte(site["telephone"])),
        "email": texte(site.get("email")),
        "reservation": texte(site.get("lien_reservation")),
        "adresse": texte(site.get("adresse")),
        "photos": photos,
        "horaires": horaires,
        "sections": sections,
    }


# ---------- Construction ----------

def construire() -> int:
    erreurs = Erreurs()
    site = lire_json("site.json", erreurs)
    carte = lire_json("carte.json", erreurs)
    if site is not None:
        verifier_site(site, erreurs)
    if carte is not None:
        verifier_carte(carte, erreurs)
    site_url = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if site_url and not re.fullmatch(r"https://[a-z0-9.-]+\.[a-z]{2,}", site_url):
        erreurs.ajouter("Réglage SITE_URL", f"« {site_url} » doit ressembler à https://www.domaine.fr")
    if erreurs:
        enc = "::error::" if os.environ.get("GITHUB_ACTIONS") else ""
        print(f"{enc}Le site n'a PAS été construit : {len(erreurs)} problème(s) dans les données.", file=sys.stderr)
        for e in erreurs:
            print(f"{enc}{e}", file=sys.stderr)
        print("Corrigez dans Pages CMS puis enregistrez : le site se reconstruira tout seul.", file=sys.stderr)
        return 1

    indexer = os.environ.get("INDEXER", "").strip().lower() == "oui"
    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    SORTIE.mkdir()
    _cache_images.clear()

    env = Environment(
        loader=FileSystemLoader(RACINE / "gabarit"),
        autoescape=select_autoescape(["html"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    langues = [l for l in LANGUES if l in site.get("langues", ["fr"])]
    alternatives = [{"langue": l, "fichier": fichier_page(l), "nom": UI[l]["nom_langue"]} for l in langues]
    commun = {"site_url": site_url, "indexer": indexer, "alternatives": alternatives}

    for l in langues:
        page = env.get_template("page.html").render(
            langue=l, ui=UI[l], d=preparer(site, carte, l), fichier=fichier_page(l), **commun)
        (SORTIE / fichier_page(l)).write_text(page, encoding="utf-8")
    d_fr = preparer(site, carte, "fr")
    for gab in ("mentions-legales.html", "404.html"):
        (SORTIE / gab).write_text(
            env.get_template(gab).render(langue="fr", ui=UI["fr"], d=d_fr, fichier=gab,
                                          racine="/" if gab == "404.html" else "", **commun),
            encoding="utf-8")

    for f in ("style.css", "favicon.svg"):
        shutil.copy2(RACINE / "gabarit" / f, SORTIE / f)

    # .htaccess : socle du kit ; redirection https seulement si SITE_URL est connue.
    ht = (RACINE / "socle" / "htaccess.txt").read_text(encoding="utf-8")
    if site_url:
        hote = site_url.removeprefix("https://")
        redir = ("RewriteEngine On\n"
                 "RewriteCond %{SERVER_PORT} ^80$ [OR]\n"
                 f"RewriteCond %{{HTTP_HOST}} !^{re.escape(hote)}$ [NC]\n"
                 f"RewriteRule ^(.*)$ {site_url}/$1 [R=301,L]")
    else:
        redir = "# (désactivée : SITE_URL non renseignée)"
    (SORTIE / ".htaccess").write_text(ht.replace("{{REDIRECTION}}", redir), encoding="utf-8")

    robots = "User-agent: *\n" + ("Allow: /\n" if indexer else "Disallow: /\n")
    if indexer and site_url:
        robots += f"Sitemap: {site_url}/sitemap.xml\n"
        urls = "".join(f"  <url><loc>{site_url}/{'' if l == 'fr' else fichier_page(l)}</loc></url>\n" for l in langues)
        (SORTIE / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n",
            encoding="utf-8")
    (SORTIE / "robots.txt").write_text(robots, encoding="utf-8")

    n_img = len(list((SORTIE / "images").glob("*.webp")))
    poids = sum(f.stat().st_size for f in SORTIE.rglob("*") if f.is_file())
    print(f"Site construit : {len(langues)} langue(s) ({', '.join(langues)}), {n_img} images WebP, "
          f"{poids / 1024:.0f} Ko au total.")
    return 0


if __name__ == "__main__":
    sys.exit(construire())
