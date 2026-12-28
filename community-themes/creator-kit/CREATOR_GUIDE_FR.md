# Créer et partager un thème GK600

[English](CREATOR_GUIDE_EN.md) · [Planche des repères](reference/ZONES_FR_EN.png) · [Mémo format 1](FORMAT_1.md)

**Un GIF ou un démarrage sans thème** · Un fichier `.gif` de 160 × 96 suffit, sans l’atelier. Limites, essai et envoi sont dans [Proposer une création](THEME_SUBMISSION.md).

**Premier essai** · Dans le dossier du kit, ouvrez [ATELIER.html](ATELIER.html) dans Edge ou Chrome récent et cliquez sur **Essayer l’exemple complet → Télécharger le thème**. Testez le ZIP à l’étape 4. Cherchez « Mon premier thème ». Cliquez sur **Tout effacer** dans l’atelier avant de créer le vôtre.

## 1. Dessiner l’accueil et les menus

Dupliquez [starter](starter/). Posez le guide au-dessus du dessin à (0, 0), verrouillez-le et dessinez dessous. Gardez une copie avec calques. Masquez le guide avant l’export en PNG RVB ou RVBA, 8 bits par canal, à 1×, sans entrelacement.

| Logiciel | Placer le guide |
|---|---|
| GIMP | **Fichier → Ouvrir en tant que calques** |
| Aseprite | Ouvrez le PNG, sélectionnez tout, copiez et collez sur un nouveau calque. |
| Krita | Glissez le PNG dans le document et insérez-le comme nouveau calque. |
| Photoshop | Dupliquez le calque du PNG dans votre document et vérifiez sa taille en pixels. |

- **`home.png`** · 160 × 65, opaque. Gardez un fond calme sous la batterie rouge et sa marge orange sur le [guide d’accueil](guides/guide_home_160x65.png). La flèche ↓31 désigne la bande en dessous, dessinée dans la tuile 00.
- **`atlas_en.png`** · 160 × 5 203. Posez le [calque de l’atlas](guides/guide_atlas_zones.png). Remplacez les dessins et les numéros d’exercice selon le [tableau des 82 tuiles](reference/tiles.csv). Dessinez les deux séries A et B. Remplissez 26 et 27 de la même couleur unie contrastée.
- **`atlas_fr.png`** · facultatif. Dupliquez l’atlas anglais et traduisez les libellés, sans déplacer les tuiles.

Centrez chaque choix 2 px au-dessus du trait rouge. Le clavier ajoute ce trait. Vérifiez [Effets et Volume](reference/ATLAS.md).

**Jauges** · Ouvrez le [calque 160 × 96](guides/guide_jauges_160x96.png). Dupliquez le même haut de page sur les six niveaux de luminosité (28 à 33), puis sur les six niveaux de vitesse (34 à 39) avec leur propre titre. Les lignes orange 0 à 39 restent affichées quand la molette tourne. Placez les chiffres, ombres et barres dans le cadre vert, entre les lignes 42 et 91. Si l’atelier affiche un avertissement, corrigez le pixel indiqué dans la tuile concernée et rechargez l’atlas.

## 2. Choisir les options

| Fichier | Format |
|---|---|
| `boot.gif` | Démarrage, 160 × 96, 72 emplacements maximum |
| `screen.gif` | Boucle, 160 × 96, 255 emplacements maximum |
| `clock_day.png` et `clock_night.png` | Deux fonds opaques de 160 × 96. Gardez les [zones bleues](guides/guide_clock_160x96.png) libres. Assombrissez le fond de nuit et limitez-le à 16 couleurs après conversion. |

Utilisez le [guide plein écran](guides/guide_full_160x96.png) et commencez à 60 ms par image. Une pause longue peut occuper plusieurs emplacements. L’atelier les compte et ajoute l’heure et la date en Inter. [Voir les exemples](options/).

## 3. Assembler le ZIP

Cliquez sur **Choisir les dessins** et chargez les fichiers nommés ci-dessus. Saisissez un identifiant libre, votre pseudo public, la version, le nom et la description en anglais, puis en français si vous avez ajouté l’atlas FR. Inspectez la batterie, les menus et l’horloge éventuelle. Réglez ses couleurs dans **Horloge de veille**.

Cliquez sur **Télécharger le thème**. L’atelier ajoute `theme.json`, `map.json` intact, les aperçus et les éventuels fichiers d’horloge. Conservez vos sources. Fermer l’onglet efface la session.

**À la main** · Pour essayer la base bilingue sans options, compressez **les sept fichiers** de `starter` ensemble en ZIP. Nommez-le `mon-atelier.gk600theme.zip`. Vérifiez que `theme.json` apparaît directement à l’ouverture. Pour vos dessins, actualisez [le manifeste](theme.example.json) et les deux aperçus selon le [mémo](FORMAT_1.md).

## 4. Tester avec « Importer un thème »

1. Dans l’éditeur du panneau, **Écran TFT → Thèmes → Voir les thèmes** ouvre la **Galerie**. Cliquez sur **Importer un thème**, puis sur **Choisir une archive**. Dans l’ancienne interface, utilisez **Thèmes → Importer un thème…**
2. Sélectionnez votre `.gk600theme.zip`. Vérifiez le nom et les options. Si le thème risque d’en remplacer un autre, annulez et changez l’identifiant ou sauvegardez la version précédente.
3. Cliquez sur **Installer sur ce PC**. Retrouvez le thème dans **Sur ce PC** et vérifiez ses aperçus. L’horloge exige un firmware compatible. Le test local suffit, sans envoi au clavier.

## 5. Proposer le thème

- [ ] J’ai vérifié les deux jauges de 0 à 100 % et en sens inverse. Les titres restent fixes.
- [ ] Mes 82 tuiles par langue sont terminées, sans calques guides ni numéros d’exercice. Les petits textes se lisent à 100 %.
- [ ] Le ZIP définitif passe l’import local. Si j’ai utilisé **Exporter le thème** (**Exporter pour partager** dans l’ancienne interface), j’ai réimporté le fichier obtenu.
- [ ] Création 100 % originale, polices libres créditées, aucun logo, marque, personnage, dessin protégé ni fichier du constructeur.
- [ ] Je partage mes créations sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) avec mon pseudo.

En bas de la Galerie, cliquez sur **Proposer à la galerie**. Choisissez le type **Theme / Thème**, joignez le ZIP testé et suivez [le formulaire champ par champ](THEME_SUBMISSION.md). La publication en galerie intervient après relecture.
