# Format 1 · Référence / Reference

[Modèle / Template](theme.example.json) · [Toutes les options / All options](reference/theme.complete.example.json) · [FR](CREATOR_GUIDE_FR.md) · [EN](CREATOR_GUIDE_EN.md)

## 1 · Manifeste / Manifest

`theme.json` est un objet JSON UTF-8 strict à la racine. Aucune annotation, virgule finale ni clé inventée. Renommez le modèle en `theme.json` pour l’import. / Use a strict UTF-8 JSON object at the ZIP root. Rename the example to `theme.json` for import. Avoid trailing commas and extra keys.

| Clé / Key | FR | EN |
|---|---|---|
| `format` | Entier 1 | Integer 1 |
| `id` | 2 à 32 caractères. Libre, stable lors des mises à jour | 2 to 32 characters. Unique, stable for updates |
| `name`, `description` | Objets de textes non vides. 80 et 300 caractères conservés par langue | Nonempty text objects. Import keeps 80 and 300 characters per language |
| `atlas` | Objet de fichiers PNG, 160 × 5 203 | PNG file object, 160 × 5,203 |
| `map` | Chaîne `"map.json"`. Garder la copie fournie | String `"map.json"`. Keep the supplied file |
| `home_picture` | Une chaîne, PNG opaque de 160 × 65 | One string, opaque 160 × 65 PNG |
| `preview` | Objet de fichiers PNG de 488 × 96 | 488 × 96 PNG file object |
| `gif`, `boot` | Facultatifs et indépendants. Une chaîne par animation, GIF de 160 × 96 | Independently optional. One string per animation, 160 × 96 GIF |
| `clock` | Objet de fichiers `.dat` facultatif. Un fichier par langue contient le jour et la nuit | Optional `.dat` file object. Each language file includes day and night |
| `author` | Conseillé. Objet avec `name` et éventuellement `url`, 120 caractères par champ. Le panneau affiche les 60 premiers caractères du nom | Recommended. Object with `name` and optional `url`, 120 characters each. The panel shows the first 60 characters of the name |
| `version`, `license` | Chaînes conseillées, 20 caractères conservés. Exemples `"1"` et `"CC-BY-4.0"` | Recommended strings, 20 characters retained. Use `"1"` and `"CC-BY-4.0"` |

| Champ / Field | Expression exacte / Exact expression |
|---|---|
| Identifiant / ID | `^[a-z0-9][a-z0-9-]{1,31}$` |
| Fichier / Filename | `^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$` |

**FR** Les champs de `format` à `preview` sont obligatoires. Utilisez `en` et, si vous le souhaitez, `fr` pour chaque objet localisé, y compris les textes. Les objets de fichiers imposent `en`. Le profil du kit applique aussi cette convention aux textes pour garantir le repli anglais. Un thème unilingue conserve `{"en":"atlas_en.png"}` et `{"en":"preview_en.png"}`. Retirez les clés et fichiers FR inutilisés. Réservez `neon`, `grimoire`, `terminal`, `sakura`, `atome` et `studio` aux thèmes intégrés. Vérifiez aussi qu’il n’est pas déjà pris dans la galerie, tous types confondus.

**EN** All fields from `format` through `preview` are required. Use `en` and optionally `fr` in every localized object, including text. File objects require `en`. The kit applies the same rule to text for a reliable fallback. For English only, keep `{"en":"atlas_en.png"}` and `{"en":"preview_en.png"}`. Remove unused French entries and files. The built-in IDs `neon`, `grimoire`, `terminal`, `sakura`, `atome` and `studio` are reserved. Also check that it is not already used in the gallery, whatever the type.

**FR** Le modèle complet décrit le résultat de l’atelier avec toutes les options. Les PNG de l’horloge sont des entrées de création. Seuls les `.dat` produits entrent dans le ZIP. Pour retirer une option, supprimez sa clé et ses fichiers.

**EN** The complete example describes the workshop output with all options. Clock PNGs are working inputs. Only the resulting `.dat` files go into the ZIP. Remove an unused option’s key and files.

## 2 · Archive

| Limite / Limit | Mio / MiB | Octets / Bytes |
|---|---:|---:|
| ZIP complet / Entire ZIP | 8 | 8 388 608 |
| Fichier décompressé / Uncompressed entry | 4 | 4 194 304 |
| Total décompressé / Total uncompressed | 16 | 16 777 216 |
| Nombre d’entrées / Entry count | — | **24** avec / including `theme.json` |

**FR** ZIP standard, sans chiffrement, doublon, répertoire ni chemin. Choisissez des noms simples compatibles Windows. Gardez exactement la casse annoncée. Le ZIP contient 5 fichiers pour une base EN et 7 pour le modèle bilingue. Le plafond de 4 Mio s’applique à chaque fichier extrait du ZIP, avant décodage de l’image.

**EN** Use a standard unencrypted ZIP with unique root files and exact filename case. Choose Windows-safe names. An English base uses 5 files and the bilingual starter uses 7. The 4 MiB limit applies to each file extracted from the ZIP, before image decoding.

## 3 · Pixels et calques / Pixels and layers

Coordonnées depuis le coin supérieur gauche, origine zéro. Rectangles `[x,y,largeur,hauteur]`. / Zero-based coordinates from top left. Rectangles use `[x,y,width,height]`.

| Repère / Guide | Rectangle | Pixels inclus / Included pixels |
|---|---|---|
| Écran / Screen | `[0,0,160,96]` | x 0–159, y 0–95 |
| Zone sûre / Safe area | `[4,4,152,88]` | x 4–155, y 4–91. Limites exclusives / Exclusive ends 156, 92 |
| Cadre bas possible / Possible bezel cover | `[0,94,160,2]` | y 94–95 |
| Accueil / Home picture | `[0,0,160,65]` | x 0–159, y 0–64 |
| Batterie opaque / Opaque battery | `[131,10,25,13]` | x 131–155, y 10–22 |
| Exclusion autour de la batterie / Battery clearance | `[128,7,31,19]` | x 128–158, y 7–25 |
| Bande système / System strip | `[0,65,160,31]` | x 0–159, y 65–95 |

**FR** Le panneau compose les tuiles 01–07 sur l’accueil et 08–25 sur le fond 00. L’alpha est possible pour ces icônes. L’atelier demande un fond opaque pour les autres zones utiles. Le [guide complet](guides/guide_composition_160x96.png) montre les 31 lignes système dans la tuile 00. Conservez `home.png` à 65 lignes, sans batterie intégrée. [Détails des menus](reference/ATLAS.md).

**EN** The panel composites tiles 01–07 over home and 08–25 over background 00. These icons may use alpha. The workshop requires opaque backgrounds elsewhere within the active tiles. The [full overlay](guides/guide_composition_160x96.png) shows the 31 system rows in tile 00. Keep `home.png` at 65 rows with the battery drawn separately. [Menu details](reference/ATLAS.md).

### Mise à jour des jauges / Partial gauge updates

**FR** L’écran conserve les 40 premières lignes quand on change de niveau. Dans chaque groupe de six tuiles, l’atelier compare après conversion RGB565 les lignes 0 à 39 de chaque niveau à celles du niveau 0 %. Une alerte indique la première différence. L’export reste possible. L’import du panneau vérifie le format et peut accepter un dessin dont les chiffres se superposent. [Placement recommandé](reference/ATLAS.md).

**EN** The screen retains the top 40 rows when the level changes. For each six-tile group the workshop compares rows 0–39 with the 0% level after RGB565 conversion. It reports the first mismatch and still allows export. A theme with overlapping digits can pass the panel’s file checks. [Recommended layout](reference/ATLAS.md).

## 4 · Aperçu manuel / Manual preview

[Calque 488 × 96 / 488 × 96 overlay](guides/guide_preview_488x96.png) · [Exemple FR](starter/preview_fr.png) · [EN example](starter/preview_en.png)

| x | Fenêtres 160 × 96 | 160 × 96 windows |
|---|---|---|
| 0 | Tuile 00, accueil, puis icônes 07, 16, 23, 24, 18, 20 à leurs positions écran | Tile 00, home, then icons 07, 16, 23, 24, 18, 20 at their screen positions |
| 164 | Effets, tuile 64 | Effects, tile 64 |
| 328 | Luminosité à 60 %, tuile 31 | Brightness at 60%, tile 31 |

**FR** Laissez deux espaces noirs de 4 px. Recommencez pour chaque langue. Le panneau vérifie la taille. L’atelier calcule ces vues en RGB565 sans surimprimer les traits.

**EN** Leave two black 4 px gaps. Repeat for each language. The panel checks dimensions. The workshop renders these views in RGB565 with selection bars hidden.

## 5 · Couleurs, mouvements et veille / Colour, motion and standby

**FR** Exportez en PNG ou GIF. Le panneau convertit les pixels. Pour vérifier manuellement, le mot RGB565 vaut `((R >> 3) << 11) | ((G >> 2) << 5) | (B >> 3)`. L’octet faible vient en premier. Par exemple, `#FF5939` donne `0xFAC7`, puis `C7 FA`. Comparez les couleurs décodées sur le fond réel. Visez 4,5:1 pour les textes et 3:1 pour les formes utiles. Ce sont des objectifs de dessin. Les couleurs de motif ne servent pas à lire du texte.

**EN** Export PNGs or GIFs. The panel converts the pixels. The RGB565 word is `((R >> 3) << 11) | ((G >> 2) << 5) | (B >> 3)`, low byte first. For example, `#FF5939` becomes `0xFAC7`, then `C7 FA`. Compare the decoded colours against the actual background. Aim for 4.5:1 for text and 3:1 for meaningful shapes. These are design goals. Reserve decorative colours for nonessential detail.

**FR** Pour une animation, l’import lit jusqu’à 255 images source par GIF. Le budget réel est de **72 emplacements au démarrage** et **255 en boucle**. Au démarrage, 32 images distinctes de 50 ms exigent 33 emplacements avec l’attente initiale. La dernière reste 1 seconde, une image seule reste 3 secondes. Les durées ordinaires sont de 32 à 510 ms par emplacement, en pas de 2 ms. Une longue pause peut consommer plusieurs emplacements. Exporter à 50, 60 ou 80 ms évite les arrondis du GIF. Le panneau peut réduire une séquence trop longue. L’outil du kit signale le dépassement avant réduction. Un GIF ou un démarrage proposé seul à la galerie est refusé s’il dépasse son budget.

**EN** Import checks up to 255 source frames in either GIF. The actual budgets are **72 startup slots** and **255 loop slots**. At startup, 32 distinct 50 ms frames need 33 slots including the lead-in. The final frame holds for 1 second, a single frame for 3 seconds. Normal slot durations are 32 to 510 ms in 2 ms steps. Long holds may use several slots. Exporting at 50, 60 or 80 ms avoids GIF rounding. The panel can reduce an oversized sequence. The kit flags excess slots before reduction. A GIF or a startup animation submitted on its own is refused by the gallery when it exceeds its budget.

**FR** L’horloge facultative exige un firmware compatible. Un fichier jour et nuit par langue, limité à **102 400 octets**, passe le contrôle dédié de l’importeur. Le fond de nuit dispose de 16 couleurs, chaque groupe de motifs de 15 plus la transparence. Assombrissez les couleurs, car le rétroéclairage est tout ou rien. Les autres écrans n’ont pas de bascule jour/nuit en format 1.

**EN** The optional clock requires compatible firmware. Each language uses one combined day and night resource of at most **102,400 bytes**, checked by the clock importer. Night backgrounds have 16 colours. Each sprite group has 15 plus transparency. Darken the colours because the backlight is on or off. Format 1 has no automatic day/night switch for the other screens.

**FR** Sur la [planche](reference/ZONES_FR_EN.png), les valeurs **17,19:1** de jour et **4,89:1** de nuit correspondent au texte de l’horloge d’exercice. L’atelier compare la couleur pleine des chiffres au fond le moins contrasté du rectangle central `[4,17,152,56]` après conversion. Inspectez aussi les contours, les accents et l’heure à taille réelle.

**EN** The [visual guide](reference/ZONES_FR_EN.png) shows **17.19:1** by day and **4.89:1** at night for the sample clock text. The workshop compares the solid digit colour to the lowest-contrast background pixel in the central rectangle `[4,17,152,56]` after conversion. Also inspect edges, accents and the time at actual size.

## 6 · En cas de refus / Troubleshooting

| Symptôme / Problem | FR | EN |
|---|---|---|
| `theme.json` | Décompressez et vérifiez le nom, les extensions et la racine du ZIP. | Unzip and check the name, visible extensions and root folder. |
| `map.json` | Reprenez [la copie du kit](starter/map.json) sans la modifier. | Use the [original kit copy](starter/map.json) unchanged. |
| PNG | Vérifiez les pixels, le format RVB/RVBA et les calques visibles. Désactivez l’entrelacement à l’export. | Check dimensions, RGB/RGBA mode and visible layers. Turn interlacing off in your export settings. |
| GIF | Réduisez les pauses longues ou le nombre d’images. | Shorten long holds or reduce the number of frames. |
| Horloge / Clock | Fournissez les deux fonds ou aucun. Réduisez la palette de nuit. | Supply both backgrounds or neither. Reduce the night palette. |

**FR** Les noms imposés par l’atelier, le choix de PNG fixes, les repères, l’opacité, les couleurs des barres et le budget avant réduction sont des précautions de création. L’autorité finale est l’import du panneau. L’originalité des dessins et la licence se vérifient à la soumission.

**EN** Workshop input names, still PNGs, alignment, opacity, selection colours and slot counts before reduction are design safeguards. Panel import is the final technical check. Originality and licensing are reviewed at submission.
