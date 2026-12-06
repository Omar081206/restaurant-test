"""Tests de build.py : données valides, données cassées, reproductibilité.

Lancer : python -m unittest discover -s tests -v
Chaque test travaille sur une copie du dépôt dans un dossier temporaire.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DEPOT = Path(__file__).resolve().parent.parent
A_COPIER = ("build.py", "i18n.py", "data", "media", "gabarit", "socle")


def copie():
    d = Path(tempfile.mkdtemp())
    for n in A_COPIER:
        (shutil.copytree if (DEPOT / n).is_dir() else shutil.copy2)(DEPOT / n, d / n)
    return d


def construire(d, **env):
    import os
    e = {**os.environ, **env}
    e.pop("GITHUB_ACTIONS", None)
    return subprocess.run([sys.executable, "build.py"], cwd=d, env=e, capture_output=True, text=True)


def modifier(d, fichier, fn):
    p = d / "data" / fichier
    data = json.loads(p.read_text(encoding="utf-8"))
    fn(data)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def empreintes(dossier):
    return {str(f.relative_to(dossier)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(dossier.rglob("*")) if f.is_file()}


class Cas(unittest.TestCase):
    def setUp(self):
        self.d = copie()

    def tearDown(self):
        shutil.rmtree(self.d)

    def echoue(self, message, fichier=None, fn=None, raw=None):
        if raw is not None:
            (self.d / "data" / fichier).write_text(raw, encoding="utf-8")
        elif fn:
            modifier(self.d, fichier, fn)
        r = construire(self.d)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(message, r.stderr)
        self.assertFalse((self.d / "_site").exists(), "rien ne doit être produit")

    # --- valide ---
    def test_valide(self):
        r = construire(self.d)
        self.assertEqual(r.returncode, 0, r.stderr)
        for f in ("index.html", "en.html", "404.html", "mentions-legales.html", ".htaccess", "robots.txt"):
            self.assertTrue((self.d / "_site" / f).is_file(), f)
        self.assertIn("noindex", (self.d / "_site/index.html").read_text())
        self.assertIn("Disallow: /", (self.d / "_site/robots.txt").read_text())

    def test_reproductible(self):
        construire(self.d)
        a = empreintes(self.d / "_site")
        construire(self.d)
        self.assertEqual(a, empreintes(self.d / "_site"), "2 builds identiques = l'envoi FTP ne renvoie rien")

    def test_un_prix_change_un_seul_fichier(self):
        construire(self.d)
        a = empreintes(self.d / "_site")
        modifier(self.d, "carte.json", lambda c: c["sections"][0]["plats"][0].update(prix=8))
        construire(self.d)
        b = empreintes(self.d / "_site")
        self.assertEqual({k for k in a if a[k] != b.get(k)}, {"index.html", "en.html"})

    def test_prix_texte_virgule_accepte(self):
        modifier(self.d, "carte.json", lambda c: c["sections"][0]["plats"][0].update(prix="9,90"))
        r = construire(self.d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("9,90 €", (self.d / "_site/index.html").read_text())

    def test_avec_armenien_et_url(self):
        modifier(self.d, "site.json", lambda s: s.update(langues=["fr", "en", "hy"]))
        r = construire(self.d, SITE_URL="https://www.exemple-test.fr", INDEXER="oui")
        self.assertEqual(r.returncode, 0, r.stderr)
        s = self.d / "_site"
        self.assertTrue((s / "hy.html").is_file())
        self.assertIn('hreflang="hy"', (s / "index.html").read_text())
        self.assertNotIn("noindex", (s / "index.html").read_text())
        self.assertIn("Sitemap:", (s / "robots.txt").read_text())
        self.assertIn("https://www.exemple-test.fr/$1", (s / ".htaccess").read_text())

    # --- cassé ---
    def test_prix_vide(self):
        self.echoue("le prix est vide", "carte.json",
                    lambda c: c["sections"][1]["plats"][0].update(prix=None))

    def test_prix_absent(self):
        self.echoue("le prix est vide", "carte.json",
                    lambda c: c["sections"][1]["plats"][0].pop("prix"))

    def test_prix_invalide(self):
        self.echoue("n'est pas valide", "carte.json",
                    lambda c: c["sections"][0]["plats"][0].update(prix="douze"))

    def test_plat_sans_nom(self):
        self.echoue("rubrique 2 « Plats » › plat 1 : le nom du plat est vide", "carte.json",
                    lambda c: c["sections"][1]["plats"][0].update(nom="  "))

    def test_rubrique_vide(self):
        self.echoue("aucun plat", "carte.json", lambda c: c["sections"][2].update(plats=[]))

    def test_photo_supprimee(self):
        (self.d / "media" / "risotto.jpg").unlink()
        self.echoue("est introuvable", "carte.json", lambda c: None)

    def test_photo_hors_mediatheque(self):
        self.echoue("pas dans la médiathèque", "carte.json",
                    lambda c: c["sections"][0]["plats"][0].update(photo="/../build.py"))

    def test_json_casse(self):
        self.echoue("fichier illisible", "carte.json", raw='{"sections": [')

    def test_horaire_mal_ecrit(self):
        self.echoue("format « 12h00 – 14h30 »", "site.json",
                    lambda s: s["horaires"][1].update(midi="midi à deux"))

    def test_telephone_vide(self):
        self.echoue("le téléphone est vide", "site.json", lambda s: s.update(telephone=""))

    def test_description_photo_vide(self):
        self.echoue("description de la photo est vide", "site.json",
                    lambda s: s["photos_heros"][0].update(description=""))

    def test_lien_reservation_http(self):
        self.echoue("doit commencer par https://", "site.json",
                    lambda s: s.update(lien_reservation="http://example.com"))

    def test_plusieurs_erreurs_listees(self):
        def casse(c):
            c["sections"][0]["plats"][0]["prix"] = ""
            c["sections"][1]["plats"][1]["nom"] = ""
        modifier(self.d, "carte.json", casse)
        r = construire(self.d)
        self.assertIn("2 problème(s)", r.stderr)


if __name__ == "__main__":
    unittest.main()
