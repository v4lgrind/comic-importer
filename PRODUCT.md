# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Un seul utilisateur : l'administrateur d'un serveur maison. Il lance des imports surtout depuis son **téléphone**,
connecté au réseau local par VPN, via l'interface web. Il vient
de télécharger un pack de comics (torrent de quelques séries à plusieurs centaines, ex. « DC New 52 »,
3 131 fichiers) et veut le voir rangé et nommé correctement dans sa bibliothèque Kavita.

Les autres lecteurs de la bibliothèque Kavita n'utilisent jamais comic-import.

## Product Purpose

Importer des comics téléchargés dans la bibliothèque de comics lue par Kavita, sans
manipulation à la main : regrouper les fichiers d'un pack par série, trouver l'édition Comic Vine de
chaque série (Comic Vine pour la VO, Grand Comics Database pour la VF), convertir (RAR/7z/PDF → CBZ), écrire les métadonnées (`ComicInfo.xml`), ranger et nommer
`Série/Série - T01 - Titre.cbz`, puis lancer un scan Kavita.

Succès : un pack entier importé avec les bonnes éditions, chaque série regroupée correctement dans
Kavita, en ne choisissant à la main que les séries vraiment ambiguës.

## Positioning

Outil maison pour serveur personnel, là où les applis existantes (Kapowarr, Mylar3, Comicarr) en font
chacune une partie : il copie sans jamais toucher au seed, réutilise les tags Comic Vine déjà présents
dans les fichiers (aucune requête pour eux), écrit le `ComicInfo.xml` dont Kavita a besoin pour regrouper
les séries, et gère les packs mal nommés (préfixes d'ordre de lecture, RAR déguisés en `.cbz`).

## Operating Context

- Parcours web : dossier de téléchargement → séries (cocher, regrouper) → recherche des correspondances
  Comic Vine (tâche de fond) → « Vérifier avant l'import » (choix à la main des séries douteuses, avec
  pochette du fichier et couverture Comic Vine côte à côte) → import (tâche de fond, continue navigateur
  fermé) → bilan.
- Les imports de gros packs durent des heures (limite Comic Vine) : l'utilisateur lance, ferme, revient.
- Environnement : conteneur Docker sur le serveur, port 8095 sur le réseau local, un seul utilisateur à la
  fois (état en mémoire).
- Comic Vine : API à quota (~200 requêtes/heure par type de requête, clé partagée avec ComicTagger).

## Capabilities and Constraints

- Les sources (dossier des téléchargements) sont montées en lecture seule : on copie, on ne déplace ni ne
  modifie jamais un fichier téléchargé (règle permanente).
- Accessible uniquement sur le réseau local / VPN, sans authentification, jamais exposé sur Internet
  (règle permanente, choix de l'utilisateur).
- Comportement actuel (pas une règle confirmée) : un tome déjà présent dans la bibliothèque est ignoré,
  jamais écrasé.
- Vocabulaire de l'interface (français) : « Chercher les correspondances », « Langue du pack » (VO / VF),
  « Vérifier avant l'import », « à choisir à la main », « Correspondance Comic Vine », « Ton fichier » /
  « Comic Vine », « déjà identifiée (tags du fichier) ». Interface bilingue anglais/français (langue du
  navigateur, bascule manuelle dans la barre du haut), tutoiement en français.

## Evidence on Hand

- Pack réel de test : « DC New 52 » (3 131 fichiers, ~300 séries, 1 626 déjà tagués).
- Essais réels réussis : 10 séries New 52, Grayson Annual, Constantine: The Hellblazer (13 tomes).
- Aucun logo, aucune charte : ne pas en inventer.

## Product Principles

1. **L'exactitude d'abord** : mieux vaut une série à choisir à la main qu'une mauvaise édition importée
   en silence. Le choix automatique n'est fait que s'il est sûr.
2. **Toujours un récapitulatif avant d'écrire** : l'utilisateur voit les correspondances retenues avant
   tout import (règle permanente).
3. **Les fichiers sources sont intouchables** : lecture seule, copie uniquement.
4. **Économiser Comic Vine** : tags existants et cache avant toute requête, mais jamais au prix de
   l'exactitude.
5. **Pensé pour le téléphone et l'absence** : actions claires au pouce, tâches longues qui continuent
   sans le navigateur.
