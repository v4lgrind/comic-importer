"""Traductions de l'interface et des messages affichés, en français et en anglais.

La langue suit le navigateur (en-tête Accept-Language) ; la bascule manuelle de l'interface
est gardée dans un cookie. Les tâches de fond héritent de la langue de la requête qui les lance.
"""
import contextvars
import math
from contextlib import contextmanager

LANGUAGES = ("fr", "en")
DEFAULT = "fr"

# clés -> textes. Les pluriels ont deux clés « ...one » et « ...other » (voir plural_form).
FR = {
    # --- barre du haut, navigation ---
    "nav.language": "Langue",
    "nav.switch_language": "Passer en {language}",
    "index.aria": "Index alphabétique",
    "index.tab_aria": "Séries commençant par {letter}",

    # --- page de la clé Comic Vine ---
    "setup.title": "Clé Comic Vine",
    "setup.lead": "Il faut une clé Comic Vine pour trouver les éditions et écrire les métadonnées. Elle est gratuite : "
                  "crée un compte sur Comic Vine, puis copie la clé affichée sur",
    "setup.label": "Ta clé Comic Vine",
    "setup.submit": "Enregistrer la clé",
    "setup.note_before": "La clé est vérifiée auprès de Comic Vine, puis gardée dans le dossier",
    "setup.note_after": "du serveur.",
    "setup.blank_key": "Colle ta clé Comic Vine.",

    # --- choix du dossier ---
    "folders.title": "Choisir un dossier",
    "folders.lead": "Les dossiers de téléchargement, du plus récent au plus ancien. Rien n'y est jamais modifié : "
                    "les fichiers sont copiés.",
    "folders.busy": "Une tâche est en cours :",
    "folders.busy_link": "voir l'avancement",
    "folders.root": "Fichiers à la racine",
    "folders.choose": "Choisir ce dossier",
    "folders.empty": "Aucun dossier dans les téléchargements.",

    # --- séries du pack ---
    "series.heading.one": "{n} série à importer",
    "series.heading.other": "{n} séries à importer",
    "series.lead": "Coche les séries puis « Chercher les correspondances ». Une série coupée en plusieurs lignes "
                   "(faute de frappe, hors-série…) : coche les morceaux puis « Regrouper en une seule série ».",
    "series.check_all": "Tout cocher",
    "series.count.one": "{n} série",
    "series.count.other": "{n} séries",
    "series.files_count.one": "{n} fichier",
    "series.files_count.other": "{n} fichiers",
    "series.imported_summary.one": "{n} série déjà importée",
    "series.imported_summary.other": "{n} séries déjà importées",
    "series.pack_language": "Langue du pack",
    "series.vo": "VO",
    "series.vo_desc": "— éditions américaines, Comic Vine",
    "series.vf": "VF",
    "series.vf_desc": "— Urban, Panini…, Grand Comics Database",
    "series.merge": "Regrouper en une seule série",
    "series.prepare": "Chercher les correspondances",

    # --- tâches de fond ---
    "task.scan": "Analyse du dossier",
    "task.prepare_cv": "Recherche des correspondances Comic Vine",
    "task.prepare_gcd": "Recherche des correspondances GCD (VF)",
    "task.import": "Import dans la bibliothèque",
    "task.resume": "Reprise",
    "task.error": "Erreur : {error}",
    "task.can_close": "Tu peux fermer cette page : la tâche continue sur le serveur.",
    "task.back_folders": "Retour aux dossiers",
    "scan.analyzing": "Analyse de {name}…",
    "scan.files.one": "{n} fichier",
    "scan.files.other": "{n} fichiers",
    "scan.series_to_import.one": "{n} série à importer",
    "scan.series_to_import.other": "{n} séries à importer",
    "resume.after_restart": "Reprise après un redémarrage du serveur.",

    # --- import et progression ---
    "status.imported": "Importé",
    "status.skipped": "Ignoré",
    "status.error": "Erreur",
    "import.log": "{status} : {name} — {message}",
    "progress.finished": "Import terminé",
    "progress.imported.one": "{n} importé",
    "progress.imported.other": "{n} importés",
    "progress.skipped.one": "{n} déjà dans la bibliothèque",
    "progress.skipped.other": "{n} déjà dans la bibliothèque",
    "progress.error.one": "{n} erreur",
    "progress.error.other": "{n} erreurs",
    "progress.result_line": "{status} : {message}",
    "progress.another": "Importer un autre dossier",
    "progress.details": "Journal détaillé",
    "progress.none": "Aucun import en cours",
    "progress.choose_folder": "Choisir un dossier",

    # --- récapitulatif avant import ---
    "recap.title": "Vérifier avant l'import",
    "recap.legend_ready": "prête",
    "recap.legend_tags": "identifiée par les tags du fichier",
    "recap.legend_pick": "à choisir",
    "recap.review_heading.one": "{n} série à choisir à la main",
    "recap.review_heading.other": "{n} séries à choisir à la main",
    "recap.review_source_gcd": "La GCD",
    "recap.review_source_cv": "Comic Vine",
    "recap.review_lead.one": "{source} n'a pas trouvé de correspondance sûre. Pas importée tant que tu ne l'as pas choisie.",
    "recap.review_lead.other": "{source} n'a pas trouvé de correspondance sûre. Pas importées tant que tu ne les as pas choisies.",
    "recap.choose": "Choisir",
    "recap.ready_series.one": "{n} série prête",
    "recap.ready_series.other": "{n} séries prêtes",
    "recap.issue_count.one": "{n} tome",
    "recap.issue_count.other": "{n} tomes",
    "recap.tags_kept.one": "— dont {n} identifié par leurs tags.",
    "recap.tags_kept.other": "— dont {n} identifiés par leurs tags.",
    "recap.cover_alt": "Pochette de ton fichier",
    "recap.your_file": "Ton fichier",
    "recap.cv_cover_alt": "Couverture Comic Vine",
    "recap.nocv_tags": "dans les tags",
    "recap.nocv_none": "aucune",
    "recap.nocv_no_cover": "pas de couverture",
    "recap.edition": "édition",
    "recap.change": "Changer",
    "recap.skipped.one": "Pas importée (ton choix) :",
    "recap.skipped.other": "Pas importées (ton choix) :",
    "recap.back": "Retour",
    "recap.import.one": "Importer {n} tome",
    "recap.import.other": "Importer {n} tomes",

    # --- choix manuel d'une série ---
    "review.files_count.one": "{n} fichier",
    "review.files_count.other": "{n} fichiers",
    "review.kept_tags.one": ", dont {n} déjà identifié par leurs tags (gardé tel quel)",
    "review.kept_tags.other": ", dont {n} déjà identifiés par leurs tags (gardés tels quels)",
    "review.pending.one": "encore {n} série à choisir",
    "review.pending.other": "encore {n} séries à choisir",
    "review.cover_alt": "Pochette de ton fichier",
    "review.your_file": "Ton fichier",
    "review.cv_cover_alt": "Couverture Comic Vine de {name}",
    "review.nocv_gcd": "pas de couverture dans la GCD",
    "review.nocv": "pas de couverture",
    "review.issue_count.one": "{n} tome",
    "review.issue_count.other": "{n} tomes",
    "review.choose": "Choisir",
    "review.find_edition": "Trouver l'édition",
    "review.search_aria": "Nom de la série à chercher",
    "review.search_placeholder": "Nom de la série",
    "review.search": "Chercher",
    "review.french_editions": "Éditions françaises",
    "review.gcd_name": "Grand Comics Database",
    "review.gcd_note": "Pas de couvertures dans cette base : vérifie le nom, l'année, l'éditeur et le nombre de tomes.",
    "review.gcd_empty": "Aucune édition française à ce nom. Essaie un nom plus court "
                        "(« Death Metal » plutôt que « Batman Death Metal T1 »).",
    "review.comicvine": "Comic Vine",
    "review.compare_lead": "Compare les couvertures avec ton fichier, puis choisis l'édition.",
    "review.cv_empty": "Aucun résultat. Essaie un autre nom (sans le numéro, sans « Annual »…).",
    "review.not_listed": "Pas dans la liste ?",
    "review.volume_aria": "Adresse de l'édition sur Comic Vine",
    "review.volume_placeholder": "adresse ou n° 4050-xxxxx",
    "review.use": "Utiliser",
    "review.paste_lead": "Colle l'adresse de l'édition trouvée sur le site Comic Vine.",
    "review.not_found": "Introuvable ?",
    "review.no_metadata": "Importer sans métadonnées",
    "review.skip": "Ne pas importer cette série",
    "review.no_db_lead": "Sans base, tu indiques toi-même le numéro de chaque tome ; seuls la série, le numéro "
                         "et le titre sont enregistrés.",

    # --- tomes d'une édition ---
    "issues.edition": "Édition :",
    "issues.issue_count.one": "{n} tome",
    "issues.issue_count.other": "{n} tomes",
    "issues.verify_gcd": "Vérifie que chaque fichier correspond au bon tome (numéro et titre) : "
                         "la GCD n'a pas les couvertures.",
    "issues.verify_cv": "Vérifie que chaque fichier correspond au bon tome : ton fichier à gauche, Comic Vine à droite.",
    "issues.no_db": "Sans base : indique le numéro de chaque tome.",
    "issues.kept_tags.one": "{n} fichier déjà identifié par leurs tags est gardé tel quel.",
    "issues.kept_tags.other": "{n} fichiers déjà identifiés par leurs tags sont gardés tels quels.",
    "issues.series_name": "Nom de la série (dossier et fichiers)",
    "issues.your_file": "Ton fichier",
    "issues.cv_cover_alt": "Couverture Comic Vine du tome choisi",
    "issues.nocv": "pas de couverture",
    "issues.cv_chosen": "tome choisi ci-dessous",
    "issues.select_aria": "Tome {db} pour {name}",
    "issues.no_metadata_option": "Sans métadonnées (ne pas associer)",
    "issues.issue_prefix": "n°",
    "issues.number_label": "Numéro du tome (vide = one-shot)",
    "issues.linked_to": "Lié à",
    "issues.cancel": "Annuler",
    "issues.linked_number": "Numéro dans cette série (vide = sans numéro)",
    "issues.find_elsewhere": "Chercher ce tome ailleurs",
    "issues.find_elsewhere_lead": "Pour un tome publié dans une autre série (Free Comic Book Day, Annual…).",
    "issues.find_aria": "Série où chercher ce tome",
    "issues.find_placeholder": "ex. Free Comic Book Day 2015",
    "issues.search": "Chercher",
    "issues.change_edition": "Changer d'édition",
    "issues.validate": "Valider cette série",
    "issues.js_searching": "Recherche…",
    "issues.js_server_error": "Erreur du serveur (HTTP {status}).",
    "issues.js_unreachable": "Serveur injoignable.",

    # --- résultats de la recherche « ailleurs » ---
    "find.choose_issue": "{name} : choisis le tome.",
    "find.no_issues": "Aucun tome dans cette édition.",
    "find.no_volumes": "Aucune édition à ce nom. Essaie un nom plus court.",

    # --- erreurs et messages serveur ---
    "err.task_running": "Une tâche est déjà en cours.",
    "err.unknown_folder": "Dossier inconnu.",
    "err.unknown_series": "Série inconnue.",
    "err.gcd_missing": "Base GCD absente.",
    "err.gcd_unknown_series": "Série GCD inconnue.",
    "err.empty_series_name": "Nom de série vide.",
    "err.bad_linked_issue": "Tome lié invalide.",
    "err.duplicate_number": "Le numéro {number} est déjà pris dans la série : change le numéro du tome lié.",
    "edition.no_cv": "sans Comic Vine",
    "edition.tagged": "déjà identifiée (tags du fichier)",
    "edition.from_tags": "{name} (d'après les tags du fichier)",
    "cv.unreachable": "Comic Vine injoignable (délai dépassé ou réseau)",
    "cv.key_refused": "Clé Comic Vine refusée",
    "cv.rate_limited": "Limite de requêtes Comic Vine atteinte, réessayez dans une heure",
    "cv.unavailable": "Comic Vine indisponible (HTTP {status})",
    "cv.bad_response": "Réponse Comic Vine illisible",
    "cv.error": "Erreur Comic Vine : {error}",
    "cv.unknown_error": "inconnue",
    "batch.error": "{label} : {error}",
    "batch.rate_pause": "{error} : pause de {minutes} min…",
    "batch.plan": "{label} : {edition}",
    "batch.manual": "{label} : à choisir à la main",
    "pipeline.exists": "existe déjà",
    "pipeline.imported": "importé",
    "pipeline.rate_wait": "Limite Comic Vine atteinte : pause de {minutes} min, puis nouvel essai ({name})",
    "scan.started": "{name} : scan lancé",
    "scan.failed_http": "{name} : scan impossible (HTTP {status})",
    "scan.failed": "{name} : scan impossible ({error})",
    "convert.failed": "échec {what}",
    "convert.read_archive": "lecture de l'archive",
    "convert.extract_archive": "extraction de l'archive",
    "convert.read_pdf": "lecture du PDF",
    "convert.extract_pdf": "extraction des images du PDF",
    "convert.bad_cbz": "archive .cbz invalide",
    "convert.corrupt_cbz": "archive .cbz corrompue ({bad})",
    "convert.page_count": "nombre de pages incohérent ({got} au lieu de {expected})",
    "convert.unreadable_cbz": "archive .cbz illisible",
    "convert.unsupported_format": "format non géré : {ext}",
    "tagging.not_found": "ComicTagger introuvable (lancer l'outil dans son conteneur)",
    "tagging.cannot_start": "ComicTagger n'a pas pu être lancé",
    "tagging.failed": "ComicTagger a échoué : {last}",
    "naming.empty_series": "nom de série vide",
    "gcd.series_not_found": "série GCD {id} introuvable",
}

EN = {
    # --- top bar, navigation ---
    "nav.language": "Language",
    "nav.switch_language": "Switch to {language}",
    "index.aria": "Alphabetical index",
    "index.tab_aria": "Series starting with {letter}",

    # --- Comic Vine key page ---
    "setup.title": "Comic Vine key",
    "setup.lead": "You need a Comic Vine key to find editions and write metadata. It is free: "
                  "create an account on Comic Vine, then copy the key shown on",
    "setup.label": "Your Comic Vine key",
    "setup.submit": "Save key",
    "setup.note_before": "The key is checked with Comic Vine, then kept in the server's",
    "setup.note_after": "folder.",
    "setup.blank_key": "Paste your Comic Vine key.",

    # --- folder picker ---
    "folders.title": "Choose a folder",
    "folders.lead": "Your download folders, newest first. Nothing here is ever modified: files are copied.",
    "folders.busy": "A task is running:",
    "folders.busy_link": "view progress",
    "folders.root": "Files at the root",
    "folders.choose": "Choose this folder",
    "folders.empty": "No folders in your downloads.",

    # --- pack series ---
    "series.heading.one": "{n} series to import",
    "series.heading.other": "{n} series to import",
    "series.lead": "Tick the series, then “Find matches”. If a series is split across several lines "
                   "(typo, special issue…): tick the pieces, then “Merge into a single series”.",
    "series.check_all": "Check all",
    "series.count.one": "{n} series",
    "series.count.other": "{n} series",
    "series.files_count.one": "{n} file",
    "series.files_count.other": "{n} files",
    "series.imported_summary.one": "{n} series already imported",
    "series.imported_summary.other": "{n} series already imported",
    "series.pack_language": "Pack language",
    "series.vo": "VO",
    "series.vo_desc": "— English editions, Comic Vine",
    "series.vf": "VF",
    "series.vf_desc": "— French editions (Urban, Panini…), Grand Comics Database",
    "series.merge": "Merge into a single series",
    "series.prepare": "Find matches",

    # --- background tasks ---
    "task.scan": "Scanning folder",
    "task.prepare_cv": "Finding Comic Vine matches",
    "task.prepare_gcd": "Finding GCD matches (VF)",
    "task.import": "Importing into the library",
    "task.resume": "Resume",
    "task.error": "Error: {error}",
    "task.can_close": "You can close this page: the task keeps running on the server.",
    "task.back_folders": "Back to folders",
    "scan.analyzing": "Scanning {name}…",
    "scan.files.one": "{n} file",
    "scan.files.other": "{n} files",
    "scan.series_to_import.one": "{n} series to import",
    "scan.series_to_import.other": "{n} series to import",
    "resume.after_restart": "Resumed after a server restart.",

    # --- import and progress ---
    "status.imported": "Imported",
    "status.skipped": "Skipped",
    "status.error": "Error",
    "import.log": "{status}: {name} — {message}",
    "progress.finished": "Import finished",
    "progress.imported.one": "{n} imported",
    "progress.imported.other": "{n} imported",
    "progress.skipped.one": "{n} already in the library",
    "progress.skipped.other": "{n} already in the library",
    "progress.error.one": "{n} error",
    "progress.error.other": "{n} errors",
    "progress.result_line": "{status}: {message}",
    "progress.another": "Import another folder",
    "progress.details": "Detailed log",
    "progress.none": "No import running",
    "progress.choose_folder": "Choose a folder",

    # --- review before import ---
    "recap.title": "Review before importing",
    "recap.legend_ready": "ready",
    "recap.legend_tags": "identified from the file's tags",
    "recap.legend_pick": "to choose",
    "recap.review_heading.one": "{n} series to choose manually",
    "recap.review_heading.other": "{n} series to choose manually",
    "recap.review_source_gcd": "The GCD",
    "recap.review_source_cv": "Comic Vine",
    "recap.review_lead.one": "{source} couldn't find a sure match. Not imported until you choose it.",
    "recap.review_lead.other": "{source} couldn't find a sure match. Not imported until you choose them.",
    "recap.choose": "Choose",
    "recap.ready_series.one": "{n} series ready",
    "recap.ready_series.other": "{n} series ready",
    "recap.issue_count.one": "{n} issue",
    "recap.issue_count.other": "{n} issues",
    "recap.tags_kept.one": "— {n} identified from their tags.",
    "recap.tags_kept.other": "— {n} identified from their tags.",
    "recap.cover_alt": "Your file's cover",
    "recap.your_file": "Your file",
    "recap.cv_cover_alt": "Comic Vine cover",
    "recap.nocv_tags": "in the tags",
    "recap.nocv_none": "none",
    "recap.nocv_no_cover": "no cover",
    "recap.edition": "edition",
    "recap.change": "Change",
    "recap.skipped.one": "Not imported (your choice):",
    "recap.skipped.other": "Not imported (your choice):",
    "recap.back": "Back",
    "recap.import.one": "Import {n} issue",
    "recap.import.other": "Import {n} issues",

    # --- manual choice of a series ---
    "review.files_count.one": "{n} file",
    "review.files_count.other": "{n} files",
    "review.kept_tags.one": ", {n} of which already identified from their tags (kept as is)",
    "review.kept_tags.other": ", {n} of which already identified from their tags (kept as is)",
    "review.pending.one": "{n} series left to choose",
    "review.pending.other": "{n} series left to choose",
    "review.cover_alt": "Your file's cover",
    "review.your_file": "Your file",
    "review.cv_cover_alt": "Comic Vine cover for {name}",
    "review.nocv_gcd": "no cover in the GCD",
    "review.nocv": "no cover",
    "review.issue_count.one": "{n} issue",
    "review.issue_count.other": "{n} issues",
    "review.choose": "Choose",
    "review.find_edition": "Find the edition",
    "review.search_aria": "Series name to search for",
    "review.search_placeholder": "Series name",
    "review.search": "Search",
    "review.french_editions": "French editions",
    "review.gcd_name": "Grand Comics Database",
    "review.gcd_note": "No covers in this database: check the name, year, publisher and issue count.",
    "review.gcd_empty": "No French edition with that name. Try a shorter name "
                        "(“Death Metal” rather than “Batman Death Metal T1”).",
    "review.comicvine": "Comic Vine",
    "review.compare_lead": "Compare the covers with your file, then choose the edition.",
    "review.cv_empty": "No results. Try another name (without the number, without “Annual”…).",
    "review.not_listed": "Not in the list?",
    "review.volume_aria": "Comic Vine edition address",
    "review.volume_placeholder": "address or no. 4050-xxxxx",
    "review.use": "Use",
    "review.paste_lead": "Paste the address of the edition found on the Comic Vine website.",
    "review.not_found": "Can't find it?",
    "review.no_metadata": "Import without metadata",
    "review.skip": "Don't import this series",
    "review.no_db_lead": "Without a database, you enter each issue number yourself; only the series, number "
                         "and title are saved.",

    # --- issues of an edition ---
    "issues.edition": "Edition:",
    "issues.issue_count.one": "{n} issue",
    "issues.issue_count.other": "{n} issues",
    "issues.verify_gcd": "Check that each file matches the right issue (number and title): "
                         "the GCD has no covers.",
    "issues.verify_cv": "Check that each file matches the right issue: your file on the left, Comic Vine on the right.",
    "issues.no_db": "No database: enter each issue number.",
    "issues.kept_tags.one": "{n} file already identified from its tags is kept as is.",
    "issues.kept_tags.other": "{n} files already identified from their tags are kept as is.",
    "issues.series_name": "Series name (folder and files)",
    "issues.your_file": "Your file",
    "issues.cv_cover_alt": "Comic Vine cover of the chosen issue",
    "issues.nocv": "no cover",
    "issues.cv_chosen": "issue chosen below",
    "issues.select_aria": "{db} issue for {name}",
    "issues.no_metadata_option": "No metadata (don't link)",
    "issues.issue_prefix": "#",
    "issues.number_label": "Issue number (empty = one-shot)",
    "issues.linked_to": "Linked to",
    "issues.cancel": "Cancel",
    "issues.linked_number": "Number in this series (empty = no number)",
    "issues.find_elsewhere": "Search for this issue elsewhere",
    "issues.find_elsewhere_lead": "For an issue published in another series (Free Comic Book Day, Annual…).",
    "issues.find_aria": "Series to search for this issue",
    "issues.find_placeholder": "e.g. Free Comic Book Day 2015",
    "issues.search": "Search",
    "issues.change_edition": "Change edition",
    "issues.validate": "Validate this series",
    "issues.js_searching": "Searching…",
    "issues.js_server_error": "Server error (HTTP {status}).",
    "issues.js_unreachable": "Server unreachable.",

    # --- results of the “search elsewhere” box ---
    "find.choose_issue": "{name}: choose the issue.",
    "find.no_issues": "No issues in this edition.",
    "find.no_volumes": "No edition with that name. Try a shorter name.",

    # --- errors and server messages ---
    "err.task_running": "A task is already running.",
    "err.unknown_folder": "Unknown folder.",
    "err.unknown_series": "Unknown series.",
    "err.gcd_missing": "GCD database missing.",
    "err.gcd_unknown_series": "Unknown GCD series.",
    "err.empty_series_name": "Series name is empty.",
    "err.bad_linked_issue": "Invalid linked issue.",
    "err.duplicate_number": "Issue {number} is already taken in the series: change the linked issue's number.",
    "edition.no_cv": "without Comic Vine",
    "edition.tagged": "already identified (file tags)",
    "edition.from_tags": "{name} (from the file's tags)",
    "cv.unreachable": "Comic Vine unreachable (timeout or network)",
    "cv.key_refused": "Comic Vine key refused",
    "cv.rate_limited": "Comic Vine rate limit reached, try again in an hour",
    "cv.unavailable": "Comic Vine unavailable (HTTP {status})",
    "cv.bad_response": "Unreadable Comic Vine response",
    "cv.error": "Comic Vine error: {error}",
    "cv.unknown_error": "unknown",
    "batch.error": "{label}: {error}",
    "batch.rate_pause": "{error}: pausing {minutes} min…",
    "batch.plan": "{label}: {edition}",
    "batch.manual": "{label}: choose manually",
    "pipeline.exists": "already exists",
    "pipeline.imported": "imported",
    "pipeline.rate_wait": "Comic Vine rate limit reached: pausing {minutes} min, then retrying ({name})",
    "scan.started": "{name}: scan started",
    "scan.failed_http": "{name}: scan failed (HTTP {status})",
    "scan.failed": "{name}: scan failed ({error})",
    "convert.failed": "failed while {what}",
    "convert.read_archive": "reading archive",
    "convert.extract_archive": "extracting archive",
    "convert.read_pdf": "reading PDF",
    "convert.extract_pdf": "extracting PDF images",
    "convert.bad_cbz": "invalid .cbz archive",
    "convert.corrupt_cbz": "corrupt .cbz archive ({bad})",
    "convert.page_count": "inconsistent page count ({got} instead of {expected})",
    "convert.unreadable_cbz": "unreadable .cbz archive",
    "convert.unsupported_format": "unsupported format: {ext}",
    "tagging.not_found": "ComicTagger not found (run the tool inside its container)",
    "tagging.cannot_start": "ComicTagger could not be started",
    "tagging.failed": "ComicTagger failed: {last}",
    "naming.empty_series": "empty series name",
    "gcd.series_not_found": "GCD series {id} not found",
}

MESSAGES = {"fr": FR, "en": EN}

_current = contextvars.ContextVar("comic_import_lang", default=DEFAULT)


def negotiate(header: str | None) -> str:
    """Langue de l'interface d'après Accept-Language : la mieux notée parmi celles gérées."""
    best: tuple[float, int, str] | None = None
    for order, part in enumerate((header or "").split(",")):
        tag, *params = (p.strip() for p in part.split(";"))
        tag = tag.lower().replace("_", "-")
        if not tag:
            continue
        quality = 1.0
        for param in params:
            if param.lower().startswith("q="):
                try:
                    quality = float(param[2:])
                except ValueError:
                    quality = 0.0
        if not math.isfinite(quality) or quality <= 0:
            continue
        language = tag.split("-")[0]
        if language in LANGUAGES and (best is None or (-quality, order) < (-best[0], best[1])):
            best = (quality, order, language)
    return best[2] if best else DEFAULT


def current() -> str:
    return _current.get()


def set_lang(lang: str):
    return _current.set(lang if lang in LANGUAGES else DEFAULT)


def reset_lang(token) -> None:
    _current.reset(token)


@contextmanager
def use_lang(lang: str):
    token = set_lang(lang)
    try:
        yield
    finally:
        reset_lang(token)


def translate(lang: str, key: str, **params) -> str:
    text = MESSAGES[lang].get(key)
    if text is None:
        text = MESSAGES[DEFAULT].get(key)
    if text is None:
        raise KeyError(key)
    return text.format(**params) if params else text


def tr(key: str, **params) -> str:
    return translate(current(), key, **params)


def plural_form(lang: str, n: int) -> str:
    """Français : singulier pour 0 et 1 (« 0 série ») ; anglais : singulier pour 1 seulement."""
    one = n <= 1 if lang == "fr" else n == 1
    return "one" if one else "other"


def trn(key: str, n: int, **params) -> str:
    lang = current()
    return translate(lang, f"{key}.{plural_form(lang, n)}", n=n, **params)
