# GK600 · Kit Créateur de Thèmes / Theme Creator Kit

← [Galerie de la communauté / Community gallery](../README.md)

**[Guide français](CREATOR_GUIDE_FR.md) · [English guide](CREATOR_GUIDE_EN.md) · [Repères / Visual guide](reference/ZONES_FR_EN.png) · [Proposer / Submit](THEME_SUBMISSION.md)**

![Exemple de galerie / Sample gallery preview](starter/preview_fr.png)

**2.1** · [Gabarit des jauges / Gauge overlay](guides/guide_jauges_160x96.png) · L’atelier signale les variations des lignes 0 à 39. / The workshop flags changes in rows 0–39.

## Démarrer

Pour un GIF ou une animation de démarrage sans thème, un fichier `.gif` de 160 × 96 suffit : allez directement à [la proposition](THEME_SUBMISSION.md).

1. Téléchargez le projet (**Code → Download ZIP** sur GitHub) et extrayez tout. Le kit est dans `community-themes/creator-kit`. Ouvrez [GUIDES.html](GUIDES.html#fr) par double-clic pour consulter les guides hors ligne.
2. Ouvrez [ATELIER.html](ATELIER.html) dans Edge ou Chrome récent. Essayez **l’exemple complet** ou importez vos dessins. Pour la base anglaise, deux PNG suffisent, `home.png` et `atlas_en.png`.
3. Dans le panneau, importez uniquement le **`.gk600theme.zip` produit par l’atelier**.

Les fichiers restent sur votre PC. Ni installation, ni compte, ni Python pour dessiner, assembler et tester. Les cases du guide et les fichiers de l’atelier ne sont pas sauvegardés entre les sessions. Gardez une copie de vos dessins. **Proposer à la galerie**, dans le panneau, ouvre le formulaire GitHub.

## Get started

For a GIF or a startup animation without a theme, a 160 × 96 `.gif` file is enough. Go straight to [the submission](THEME_SUBMISSION.md).

1. Download the project (**Code → Download ZIP** on GitHub) and extract everything. The kit is in `community-themes/creator-kit`. Double-click [GUIDES.html](GUIDES.html#en) and select **English** for offline reading.
2. Open [ATELIER.html](ATELIER.html) in a recent Edge or Chrome. Choose **EN**. Try the full example or load your artwork. An English base needs just `home.png` and `atlas_en.png`.
3. Import only the **`.gk600theme.zip` produced by the workshop** into the panel.

Files stay on your PC. Drawing, packaging and local testing require no account or Python installation. Checklist states and workshop inputs last only for the current session. Keep your artwork separately. **Submit to the gallery**, in the panel, opens the GitHub form.

## Contenu / Contents

| Chemin / Path | FR | EN |
|---|---|---|
| [starter/](starter/) | Base bilingue avec 7 fichiers d’exercice. Laissez `map.json` intact. | Bilingual starter with 7 practice files. Keep `map.json` intact. |
| [options/](options/) | Démarrage, boucle et deux fonds d’horloge d’essai | Sample startup, loop and clock backgrounds |
| [guides/](guides/) | 15 calques PNG transparents à l’échelle 1× | 15 full-size transparent PNG layers |
| [reference/ATLAS.md](reference/ATLAS.md) | [82 tuiles](reference/tiles.csv), menus et positions | [82 tiles](reference/tiles.csv), menus and placements |
| [FORMAT_1.md](FORMAT_1.md) | Règles d’import et [modèle strict](theme.example.json) | Import rules and [strict template](theme.example.json) |
| [THEME_SUBMISSION.md](THEME_SUBMISSION.md) | Proposer un GIF, un démarrage ou un thème avec le formulaire GitHub | Submitting a GIF, a startup animation or a theme with the GitHub form |
| [CREDITS.md](CREDITS.md) | Sources et licences | Sources and licences |

## Régénération facultative / Optional regeneration

**FR** Les PNG sont prêts à l’emploi. Pour les recréer, lancez le [générateur](tools/generate_guides.py) avec Python 3.10+ et Pillow depuis ce dossier. Choisissez un dossier de sortie qui n’existe pas encore. Le script contrôle l’empreinte de `starter/map.json` et lit [les coordonnées](reference/zones.json).

**EN** The PNGs are ready to use. To recreate them, run the [generator](tools/generate_guides.py) with Python 3.10+ and Pillow from this folder. Choose a new output directory. The script checks `starter/map.json` and reads [the coordinates](reference/zones.json).

```sh
python tools/generate_guides.py new-guides
```

Pour une reproduction octet par octet, utilisez Pillow 13.0.0 avec le même encodeur PNG. / For byte-identical output, use Pillow 13.0.0 with the same PNG encoder.
