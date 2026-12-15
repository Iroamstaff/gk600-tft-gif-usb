# Thèmes de l'écran / Screen themes

← [Panneau / panel](../README.md)

Chaque dossier est un thème, appliqué depuis l'onglet **Thèmes** du panneau : icônes de l'écran
d'accueil, tous les menus (en français ou en anglais), image d'accueil, animation de démarrage et
GIF, dans le même style. *Each folder is a theme, applied from the panel's **Themes** tab: home-screen
icons, every menu (in French or English), home picture, boot animation and GIF, in one style.*

| Thème / theme | Style |
|---|---|
| `neon` — Néon / Neon | synthwave : soleil couchant, grille rose, lignes cyan / *synthwave: sunset, pink grid, cyan lines* |
| `grimoire` — Grimoire | nuit de conte : lune, aurore, tour de mage, fleurs lumineuses, or fin / *a fairy-tale night: moon, aurora, a mage's tower, glowing flowers, fine gold* |

Les deux thèmes sont des dessins originaux faits pour ce projet, générés par du code, sous la même
licence que le dépôt. *Both themes are original artwork made for this project, drawn by code, under
the repository's license.*

## Ce qui est écrit / what gets written

1. le GIF du thème, dans l'emplacement du GIF (04 72), sans redémarrage ; *the theme's GIF, in the
   GIF slot (04 72), no restart;*
2. un redémarrage du clavier, puis **une seule écriture 04 38** : `[0x000000, 0x180000)` (icônes,
   menus, image d'accueil, 384 pages), et l'animation de démarrage après `0x1A0000` si elle est
   cochée. *one keyboard restart, then **a single 04 38 write**: `[0x000000, 0x180000)` (icons,
   menus, home picture, 384 pages), plus the boot animation after `0x1A0000` when ticked.*

Tout le reste de `[0, 0x1A0000)` (la police du firmware, les images inutilisées) est recopié de la
sauvegarde de référence, octet pour octet. L'onglet Réparation remet l'écran MSI d'origine.
*Everything else in `[0, 0x1A0000)` (the firmware's font, unused pictures) is copied byte for byte
from the reference backup. The Repair tab brings the original MSI screen back.*

Ensuite, l'image d'accueil et l'animation de démarrage du panneau **gardent le thème** : ses icônes
et ses menus restent, et la batterie est redessinée sur la nouvelle image. *Afterwards, the panel's
home picture and boot animation writes **keep the theme**: its icons and menus stay, and the battery
is redrawn over the new picture.*

## Format

| Fichier / file | Contenu / content |
|---|---|
| `theme.json` | `id`, `name` et `description` (`fr`, `en`), noms des fichiers ci-dessous / *file names below* |
| `map.json` | où va chaque image dans la mémoire de l'écran / *where each picture goes in the screen's flash* |
| `atlas_fr.png`, `atlas_en.png` | toutes les images, empilées (160 px de large), menus en français / en anglais / *every picture, stacked (160 px wide), menus in French / English* |
| `home.png` | image d'accueil, 160 × 65 / *home picture, 160 × 65* |
| `screen.gif` | GIF de l'écran / *screen GIF* |
| `boot.gif` | animation de démarrage / *boot animation* |
| `preview_fr.png`, `preview_en.png` | aperçu de la galerie (488 × 96) / *gallery preview (488 × 96)* |

`map.json` :

```json
{"format": 1,
 "home_picture": {"addr": "0x17A1CE", "w": 160, "h": 65},
 "resources": [
  {"addr": "0x000000", "w": 160, "h": 96, "y": 0,  "on": null,    "pos": null,      "what": "home_bg"},
  {"addr": "0x007800", "w": 25,  "h": 13, "y": 96, "on": "scene", "pos": [131, 10], "what": "battery"}]}
```

- `addr` : adresse dans la mémoire de l'écran (RGB565, petit-boutiste) ; `y` : ligne de l'image dans
  l'atlas. *`addr`: address in the screen's flash (RGB565, little-endian); `y`: row of the picture
  in the atlas.*
- `on` : le firmware dessine les icônes **opaques**, à une place fixe (`pos`). Le panneau les pose
  d'abord sur ce qui est dessous : `"home_bg"` = le fond (barre du bas), `"scene"` = le fond et
  l'image d'accueil (batterie). `null` = écran entier ou partie de menu, écrit tel quel (opaque).
  *`on`: the firmware draws icons **opaque**, at a fixed place (`pos`). The panel first lays them on
  what is under them: `"home_bg"` = the background (bottom bar), `"scene"` = background plus home
  picture (battery). `null` = a full screen or part of a menu, written as is (opaque).*
- Vérifié au chargement : pas de chevauchement, tout avant `0x180000`, fond 160 × 96 en
  `0x000000`, icônes dans l'écran. Un thème qui ne passe pas n'apparaît pas. *Checked on loading:
  no overlap, everything before `0x180000`, a 160 × 96 background at `0x000000`, icons inside the
  screen. A theme that fails does not show up.*

Les 80 images (et leurs places) viennent des appels de dessin du firmware et de la sauvegarde de
référence ; `../tests/test_themes.py` vérifie avec le vrai code du firmware (émulé) que chaque
icône de l'écran d'accueil est dessinée là où le thème la pose. *The 80 pictures (and their places)
come from the firmware's draw calls and the reference backup; `../tests/test_themes.py` checks with
the real firmware code (emulated) that every home-screen icon is drawn where the theme puts it.*
