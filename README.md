# Restaurant Test – site modifiable par le client (banc d'essai)

Restaurant **fictif** (nom, adresse, téléphone de fiction ARCEP 01 99 00…, photos générées).
Sert à prouver la chaîne **Pages CMS → GitHub → Action → FTP** avant tout achat chez OVH.

## Contenu

| Fichier | Rôle |
|---|---|
| `data/carte.json` | Rubriques → plats (nom, description, prix, végétarien, photo ; traductions `en`/`hy` facultatives) |
| `data/site.json` | Nom, accroche, photos d'accueil, horaires, téléphone, e-mail, réservation, langues actives |
| `.pages.yml` | Formulaires Pages CMS, libellés pour le restaurateur |
| `build.py` | Vérifie les données (message clair + échec si invalide), réduit les photos en WebP, produit `_site/` |
| `i18n.py` | Textes fixes FR / EN / HY (arménien à faire relire) |
| `gabarit/` | Gabarits HTML (Jinja2), CSS, favicon |
| `socle/htaccess.txt` | `.htaccess` du kit OVH ; la redirection https n'est écrite que si `SITE_URL` est définie |
| `tests/test_build.py` | 18 tests : données valides, cassées, build reproductible |
| `.github/workflows/deploy.yml` | build → vnu → FTP (essai à blanc par défaut) |

Langues : le français est obligatoire. Une page `en.html` / `hy.html` n'est produite que si la langue figure
dans `site.json → langues`. Un champ non traduit affiche le français (balisé `lang="fr"`), champ par champ.

## Essai en local

```
pip install -r requirements.txt
python build.py                      # produit _site/
python -m unittest discover -s tests # 18 tests
```

## Mise en route (c'est Omar qui crée les comptes et colle les secrets)

1. Créer le dépôt **privé** `restaurant-test` sur GitHub et y pousser ce dossier (sans `_site/`).
2. Pousser sur `main` **sans secrets** : l'Action construit et valide, puis affiche « Secrets FTP absents ». Rien n'est envoyé.
3. Sur pagescms.org : se connecter avec GitHub, ouvrir le dépôt, inviter le « faux client » par e-mail
   (Settings → Collaborators).
4. Créer le compte d'hébergement de test, puis dans GitHub → Settings → Secrets and variables → Actions :
   - **Secrets** : `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`, `FTP_DIR` (terminé par `/`, ex. `/htdocs/`).
   - **Variables** (facultatives) : `FTP_PROTOCOL` (`ftp` par défaut), `FTP_PORT`, `SITE_URL`, `INDEXER`, `FTP_DRY_RUN`.
5. Premier envoi = **essai à blanc** (comportement par défaut) : l'Action liste les fichiers qu'elle enverrait.
6. Pour envoyer vraiment : Actions → « Construire et publier » → Run workflow → cocher « Envoyer vraiment »,
   ou créer la variable `FTP_DRY_RUN` = `false` pour que chaque enregistrement publie.
7. `SITE_URL` seulement quand le HTTPS fonctionne (sinon la redirection rend le site inaccessible).

## Points de vigilance

- Les photos d'origine restent dans `media/` : surveiller la taille du dépôt (voir la grille de tests).
- `INDEXER` ne doit jamais valoir `oui` pour ce site fictif.
- Le fichier `.ftp-deploy-sync-state.json` est déposé sur le serveur par l'Action ; le `.htaccess` en interdit la lecture.
