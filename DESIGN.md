---
name: comic-import
description: Importer un pack de comics dans Kavita, rangé comme une long box.
colors:
  ink: "#141414"
  board: "#ffffff"
  box: "#e9ebe7"
  divider: "#dcdfd9"
  line: "#d0d3cc"
  muted: "#565953"
  dot-ready: "#2e9e4f"
  dot-pick: "#e8b400"
  dot-error: "#d64534"
  dot-tags: "#8d9089"
  ok: "#1f7a3d"
  warn: "#7f5a00"
  err: "#b33224"
  focus: "#2f6fdb"
  ink-night: "#efefea"
  board-night: "#181818"
  box-night: "#0c0c0c"
  divider-night: "#262626"
  line-night: "#2f2f2f"
  muted-night: "#a6a8a2"
typography:
  headline:
    fontFamily: "Archivo Narrow, Arial Narrow, system-ui, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 700
    lineHeight: 1.15
  title:
    fontFamily: "Archivo Narrow, Arial Narrow, system-ui, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 600
    lineHeight: 1.2
  body:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Archivo Narrow, Arial Narrow, system-ui, sans-serif"
    fontSize: "0.8rem"
    fontWeight: 600
    letterSpacing: "0.08em"
  divider-letter:
    fontFamily: "Permanent Marker, Archivo Narrow, sans-serif"
    fontSize: "1.7rem"
    fontWeight: 400
    lineHeight: 1.2
rounded:
  cut: "2px"
  card: "4px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.board}"
    rounded: "{rounded.card}"
    padding: "10px 18px"
    height: "48px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "10px 18px"
    height: "48px"
  index-tab:
    backgroundColor: "{colors.divider}"
    textColor: "{colors.ink}"
    typography: "{typography.divider-letter}"
    height: "38px"
  index-tab-active:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.board}"
  divider:
    backgroundColor: "{colors.divider}"
    textColor: "{colors.ink}"
    padding: "2px 14px"
  input:
    backgroundColor: "{colors.board}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    height: "48px"
---

# Design System: comic-import

## Overview

**Creative North Star: "La long box"**

L'écran est le carton où l'on range ses comics. Chaque série est rangée derrière un intercalaire à sa
lettre ; l'index A–Z en onglets est la navigation ; l'état de chaque série se lit en pastilles
autocollantes, comme les prix des bacs d'occasion. C'est un outil de travail (mode Operate) : le monde
ne prête que la typographie, la palette, la densité et un geste signature, jamais l'organisation des
écrans ni des contrôles, qui restent des composants web standard.

Le jour, un carton blanc froid sur un fond gris-vert pâle ; le soir, une long box noire en plastique.
Encre noire, filets nets, coins presque droits. Les pochettes (ton fichier à gauche, Comic Vine à droite,
toujours à taille égale) sont la seule couleur riche de l'écran ; tout le reste se tient en retrait.

**Key Characteristics:**
- Index A–Z collant, en onglets écrits au marqueur ; l'onglet de la lettre visible s'allume au défilement.
- En-têtes d'intercalaire collants sous l'index, lettre au marqueur et compteur en étiquette.
- Quatre pastilles d'état, et seulement quatre : prête, à choisir, erreur, tags du fichier.
- Un seul bouton plein encre par écran : l'action principale.
- Aucune ombre décorative, aucun dégradé.

## Colors

Un système retenu : neutres froids teintés carton, une encre, quatre couleurs d'état qui ne servent qu'aux pastilles.

### Primary
- **Encre** (ink) : texte, bouton principal, onglet actif, trait sous l'index et au-dessus de la barre d'actions. Le soir, **Encre de nuit** (ink-night).

### Neutral
- **Carton** (board) : le fond des lignes de comics, des panneaux et des champs. Le soir, **Carton de nuit**.
- **Fond de boîte** (box) : le fond de page, gris-vert froid. Le soir, **Boîte noire** (box-night).
- **Intercalaire** (divider) : en-têtes de lettre et onglets inactifs.
- **Filet** (line) : séparations d'une ligne à l'autre, bordures.
- **Gris étiquette** (muted) : compteurs, légendes, textes secondaires.

### Tertiary
- **Pastille verte** (dot-ready) : série prête / tome importé.
- **Pastille jaune** (dot-pick) : série à choisir à la main. Le jaune ne veut dire que ça.
- **Pastille rouge** (dot-error) : erreur.
- **Pastille grise** (dot-tags) : identifiée par les tags du fichier, ou déjà présente dans la bibliothèque.
- **Bleu focus** (focus) : uniquement le contour de focus clavier et la sélection de texte.

### Named Rules
**The Sticker Rule.** La couleur d'état vit sur une pastille, jamais sur un fond de bloc, une bordure latérale ou un bouton.
**The Cold Board Rule.** Le carton est blanc froid ou noir ; jamais beige, crème ou papier chaud.

## Typography

**Display Font:** Permanent Marker (lettres d'intercalaire et onglets seulement)
**Body Font:** Archivo (with system-ui)
**Label/Mono Font:** Archivo Narrow (with Arial Narrow) ; monospace seulement pour le journal d'import.

**Character:** une étroite d'étiquette, dense et lisible, pour tout ce qui s'écrit sur la boîte ; le marqueur n'apparaît que là où l'on écrirait vraiment à la main, sur l'onglet d'un intercalaire.

### Hierarchy
- **Headline** (700, 1.6rem, 1.15, Archivo Narrow) : titre de page.
- **Title** (600–700, 1.05–1.15rem, Archivo Narrow) : nom de série, titres de section.
- **Body** (400, 16px, 1.45, Archivo) : phrases d'aide, éditions, messages.
- **Label** (600, 0.8rem, 0.08em, majuscules, Archivo Narrow) : compteurs d'intercalaire (« 3 SÉRIES »).
- **Divider letter** (400, 1.7rem, Permanent Marker) : lettre de l'intercalaire ; 1.25rem dans les onglets.

### Named Rules
**The Marker Rule.** Le marqueur n'écrit que des lettres d'index. Jamais un titre, un bouton ou une phrase.

## Layout

Une colonne de 760px maximum, gouttière de 16px. Empilement collant : barre du haut (52px), puis index
A–Z (46px), puis en-tête d'intercalaire de la section courante ; les ancres de section compensent ces
hauteurs. La barre d'actions est collée en bas avec un trait d'encre au-dessus. Sur téléphone, l'index et
la barre d'actions débordent jusqu'aux bords ; à partir de 792px ils s'alignent sur la colonne.
Ligne de comic : pastille 14px, deux pochettes de 68px de large (ratio 2/3), puis les informations.
Rythme d'espacement : 4 / 8 / 12 / 16 / 24px.

## Elevation & Depth

Plat. La profondeur vient de l'empilement collant et des tons (fond de boîte, intercalaire, carton), jamais
d'ombres. La seule « élévation » est l'anneau fin des pastilles, qui les décolle du carton comme un
autocollant.

### Named Rules
**The Flat Box Rule.** Aucune box-shadow décorative ; un objet se distingue par son ton et son filet.

## Shapes

Coins presque droits, comme du carton découpé : 4px pour boutons, champs et panneaux, 2px pour les
pochettes, 4px arrondis en haut seulement pour les onglets d'index. Les pastilles sont les seuls cercles.

## Components

### Buttons
- **Shape:** coins presque droits (4px), hauteur 48px (38px en petit).
- **Primary:** fond encre, texte carton, Archivo Narrow 700 ; un seul par écran (Importer, Valider, Chercher les correspondances).
- **Secondary:** contour encre 1.5px, fond transparent (Changer, Choisir une édition, Retour, Regrouper).
- **States:** enfoncement de 1px à l'appui ; désactivé à 40 % d'opacité ; focus : contour bleu 3px décalé de 2px.

### Index A–Z (signature)
Onglets au marqueur, fond intercalaire, ouverts en bas, posés sur un trait d'encre de 2px. Seules les lettres
présentes apparaissent (« # » d'abord pour les titres qui commencent par un chiffre). L'onglet de la section
visible passe en encre ; il reste allumé tant qu'aucune autre section n'est visible.

### Intercalaire de section
Bande fond intercalaire, collée sous l'index : lettre au marqueur, compteur en étiquette majuscule.

### Ligne de comic / Pochettes
Pastille d'état, « Ton fichier » et « Comic Vine » à taille égale avec légende sous chaque image (le numéro
de tome Comic Vine sous la légende), puis nom, édition, nombre de tomes et action secondaire.

### Inputs / Fields
Fond carton, filet 1.5px, coins 4px, 48px de haut ; au focus, le filet passe en encre et le contour bleu apparaît.

## Do's and Don'ts

### Do:
- **Do** ranger toute liste de séries derrière des intercalaires par lettre, avec l'index A–Z.
- **Do** montrer ton fichier et Comic Vine côte à côte, à taille égale, légendés.
- **Do** exprimer l'état par une pastille de la palette d'état, avec un texte qui dit la même chose.
- **Do** garder un seul bouton plein encre par écran.

### Don't:
- **Don't** utiliser le marqueur ailleurs que sur les lettres d'index.
- **Don't** colorer des fonds de blocs ou des bordures latérales avec les couleurs d'état.
- **Don't** ajouter ombres, dégradés ou animations décoratives (l'utilisateur ne veut rien de « gadget »).
- **Don't** passer au beige ou au crème : le carton est froid.
