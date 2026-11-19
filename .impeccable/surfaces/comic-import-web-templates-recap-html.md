---
version: 1
slug: "comic-import-web-templates-recap-html"
primary_target: "comic_import/web/templates/recap.html"
related_targets: ["comic_import/web/templates/base.html","comic_import/web/templates/series.html","comic_import/web/templates/folders.html","comic_import/web/templates/review.html","comic_import/web/templates/issues.html","comic_import/web/templates/progress.html","comic_import/web/templates/task.html","comic_import/web/templates/_task.html"]
---

# Interface web comic-import

Scope : toutes les pages de l'interface web (`comic_import/web/templates/`), mode **Operate**.
Visiteur : l'administrateur seul, au téléphone via VPN, le jour (vite, en passant) comme le soir (au calme).
Tâche : choisir un dossier, cocher les séries, vérifier les correspondances Comic Vine (pochettes côte à côte),
importer, lire le bilan. À éviter (réponses de l'utilisateur) : trop gadget, trop administratif, moins lisible.
Équilibre voulu entre pochettes et informations.

## Direction contract

THESIS: L'écran est une long box : chaque série est rangée derrière un intercalaire à sa lettre, l'index A–Z
est la navigation, l'état se lit en pastilles autocollantes comme les prix des bacs d'occasion. Refuse la
grille de cartes arrondies bleues d'un admin générique.

OWN-WORLD: Carton blanc froid (jamais beige), intercalaires gris clair, encre noire ; le soir, une long box
noire en plastique. Pastilles : vert prête, jaune à choisir, rouge erreur, gris tags du fichier. Lettres
d'intercalaire écrites au marqueur ; tout le reste en étroite d'étiquette lisible, chiffres tabulaires.
Filets nets, pas d'ombres décoratives, coins presque droits comme du carton découpé.

STORY: Il ouvre le pack, saute à une lettre par l'onglet, voit d'un coup d'œil les pastilles jaunes, les
choisit en comparant ses pochettes à Comic Vine, puis importe et lit le bilan pastille par pastille.

FIRST VIEWPORT: Barre du haut (comic-import · dossier), sous elle la bande d'onglets A–Z collante, puis la
liste groupée par lettre : en-tête d'intercalaire au marqueur (collant au défilement), lignes avec pastille,
pochette du fichier | couverture Comic Vine légendées, nom, édition, tomes, action. Bouton principal collé
en bas (« Importer N tomes » / « Chercher sur Comic Vine »).

FORM: Intercalaires de long box ; position 1 de ma liste classée (choix d'impeccable) ; seed:0405e6ea21f770ad.
Interaction signature : l'index A–Z à onglets (saut à la lettre, onglet actif suivi au défilement) et les
en-têtes d'intercalaire collants. Mouvement : aucun en dehors du changement d'onglet actif.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
