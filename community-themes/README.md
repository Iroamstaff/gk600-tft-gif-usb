# Galerie de la communauté / Community gallery

← [Panneau / panel](../panneau/README.md) · [Kit Créateur / Creator Kit](creator-kit/README.md) · [Format d'un thème / theme format](../panneau/themes/README.md)

Des GIF, des animations de démarrage et des thèmes d'écran faits par d'autres utilisateurs, à installer
depuis le panneau. *GIFs, startup animations and screen themes made by other users, installed from the
panel.*

## 🇫🇷 Ce qu'on y trouve

| Type | Fichier | Limites | Sur le clavier |
|---|---|---|---|
| GIF | `.gif`, 160 × 96 | 255 emplacements du clavier, 4 Mo | remplace le GIF de l'écran, sans redémarrage |
| Démarrage | `.gif`, 160 × 96 | 72 emplacements du clavier, environ 36 s, 4 Mo | remplace l'animation de démarrage, avec un redémarrage |
| Thème | `.gk600theme.zip` | 8 Mo | change les icônes, les menus, l'accueil et le démarrage, avec un redémarrage |

## 🇫🇷 Installer

- **Depuis la galerie** : dans l'éditeur, **Écran TFT** → **Thèmes** → **Voir les thèmes**, puis
  **Communauté**, avec un filtre : Tout, GIF, Démarrage, Thèmes. La liste n'est téléchargée que quand vous
  l'ouvrez. L'ancienne interface montre seulement les thèmes : onglet Thèmes → **Thèmes de la communauté**.
- **Depuis un fichier** reçu ou téléchargé : un `.gk600theme.zip` s'importe avec les thèmes, un GIF ou
  un démarrage se choisit dans son onglet.

**Installer** télécharge le fichier, compare sa taille et son SHA-256 à ceux de la liste, le contrôle et
le garde sur ce PC. Un GIF ou un démarrage se charge aussi dans le brouillon ; si quelque chose y attend
déjà, le panneau demande avant de le remplacer. Un thème rejoint les autres. Rien n'est écrit sur le
clavier avant votre propre envoi.

Rien de ce qui est partagé ne contient de programme : seulement des images, l'horloge d'un thème et leurs
noms. Le panneau contrôle tout avant de l'installer (tailles, formats, nombre d'images et, pour un thème,
les adresses, qui doivent être celles des thèmes intégrés) ; un fichier qui ne passe pas est refusé, et
le panneau dit pourquoi.

## 🇫🇷 Faire un GIF ou un démarrage

Enregistrez votre animation en `.gif`, 160 × 96, puis choisissez-la dans l'onglet **GIF** ou
**Démarrage** du panneau : vous la voyez jouer comme sur l'écran avant d'écrire quoi que ce soit. Une
image dure entre 32 et 510 ms à l'écran ; une image plus longue prend plusieurs emplacements. L'écran
s'allume une demi-seconde après le clavier : le panneau tient la première image pendant ce temps, ce qui
prend un emplacement de plus.

La galerie refuse une animation qui demande plus de 255 emplacements (GIF) ou de 72 (démarrage) : ce qui
est partagé se joue comme son auteur l'a fait. Pour vos propres fichiers, le panneau l'allège tout seul.

## 🇫🇷 Faire un thème

Le plus simple est le [Kit Créateur](creator-kit/README.md) : des modèles, des repères à poser sur vos
dessins, et un atelier, une page à ouvrir dans Edge ou Chrome, qui contrôle le tout et fabrique le fichier,
aperçus et horloge compris. Rien n'est installé et rien ne quitte votre PC.

Vous pouvez aussi partir d'un thème existant :

1. Dans le panneau, choisissez le thème le plus proche de votre idée et exportez-le.
2. Décompressez le fichier et remplacez les images, **mêmes noms et mêmes tailles** :
   - `home.png` : image d'accueil, 160 × 65 ;
   - `screen.gif`, `boot.gif` : GIF et animation de démarrage, 160 × 96, 255 images au plus ;
   - `atlas_fr.png`, `atlas_en.png` : tous les écrans et icônes, empilés ; `map.json` dit à quelle
     ligne commence chacun et ce qu'il montre (ne changez pas `map.json`). Sur les pages de luminosité et de
     vitesse, gardez les lignes 0 à 39 identiques aux six niveaux : le clavier ne redessine que la suite
     quand la molette tourne ;
   - `preview_fr.png`, `preview_en.png` : l'aperçu, 488 × 96.
3. Dans `theme.json`, changez `id` (2 à 32 lettres minuscules, chiffres ou tirets, pas le nom d'un
   thème intégré), `name` et `description` (`fr` et `en`, `en` seul suffit), et ajoutez
   `"author": {"name": "votre nom"}` et `"version": "1"`.
4. L'horloge de veille (`clock_fr.dat`, `clock_en.dat`) est celle du thème de départ. Pour s'en passer,
   retirez ces deux fichiers et la ligne `clock` de `theme.json`. Pour en dessiner une, voir
   [le code source des thèmes](../panneau/themes/source/README.md).
5. Zippez les fichiers eux-mêmes, pas le dossier qui les contient, sous le nom
   `mon-theme.gk600theme.zip` (8 Mo au plus), puis importez-le dans le panneau : vous voyez l'aperçu
   exact avant d'écrire quoi que ce soit.

## 🇫🇷 Le proposer à la galerie

[Le formulaire GitHub](https://github.com/Iroamstaff/gk600-tft-gif-usb/issues/new?template=theme.yml)
s'ouvre aussi depuis le panneau, en bas de la Galerie : choisissez le type et joignez le fichier
([champ par champ](creator-kit/THEME_SUBMISSION.md)). Les images doivent être **de vous** : pas de
personnage, logo ou dessin de jeu, film ou marque. Elles sont publiées sous [CC BY 4.0](../LICENSE-docs.md).

---

## 🇬🇧 What is in it

| Type | File | Limits | On the keyboard |
|---|---|---|---|
| GIF | `.gif`, 160 × 96 | 255 places of the keyboard, 4 MB | replaces the GIF of the screen, without a restart |
| Startup | `.gif`, 160 × 96 | 72 places of the keyboard, about 36 s, 4 MB | replaces the startup animation, with a restart |
| Theme | `.gk600theme.zip` | 8 MB | changes the icons, the menus, the home picture and the startup, with a restart |

## 🇬🇧 Install

- **From the gallery**: in the editor, **TFT screen** → **Themes** → **See the themes**, then **Community**,
  with a filter: All, GIF, Startup, Themes. The list is only downloaded when you open it. The older
  interface only shows the themes: Themes tab → **Community themes**.
- **From a file** you received or downloaded: a `.gk600theme.zip` is imported with the themes, a GIF or a
  startup animation is chosen in its own tab.

**Install** downloads the file, compares its size and its SHA-256 with the ones of the list, checks it and
keeps it on this PC. A GIF or a startup animation is also loaded in the draft; when something is waiting
there already, the panel asks before it replaces it. A theme joins the others. Nothing is written to the
keyboard before you send it yourself.

Nothing that is shared holds a program: only pictures, the clock of a theme and their names. The panel
checks everything before installing it (sizes, formats, number of frames and, for a theme, the addresses,
which must be the built-in themes' own); a file that fails is refused, and the panel says why.

## 🇬🇧 Make a GIF or a startup animation

Save your animation as a `.gif`, 160 × 96, then choose it in the **GIF** or **Startup** tab of the panel:
you see it play as it will on the screen before anything is written. A frame lasts from 32 to 510 ms on
the screen; a longer one takes several places. The screen lights up half a second after the keyboard: the
panel holds the first frame during that time, which takes one place more.

The gallery refuses an animation that needs more than 255 places (GIF) or 72 (startup): what is shared
plays as its author made it. For your own files, the panel makes it lighter by itself.

## 🇬🇧 Make a theme

The [Creator Kit](creator-kit/README.md) is the easiest way: templates, guides to lay over your drawings,
and a workshop, a page to open in Edge or Chrome, that checks everything and makes the file, previews and
clock included. Nothing is installed, and nothing leaves your PC.

You can also start from an existing theme:

1. In the panel, pick the theme closest to your idea and export it.
2. Unzip the file and replace the pictures, **same names and same sizes**:
   - `home.png`: home picture, 160 × 65;
   - `screen.gif`, `boot.gif`: GIF and boot animation, 160 × 96, 255 frames at most;
   - `atlas_fr.png`, `atlas_en.png`: every screen and icon, stacked; `map.json` says on which row each
     one starts and what it shows (leave `map.json` as it is). On the brightness and speed pages, keep rows 0
     to 39 identical at all six levels: the keyboard only draws the rest again when the dial turns;
   - `preview_fr.png`, `preview_en.png`: the preview, 488 × 96.
3. In `theme.json`, change `id` (2 to 32 lowercase letters, digits or dashes, not a built-in theme's
   name), `name` and `description` (`fr` and `en`, `en` alone is enough), and add
   `"author": {"name": "your name"}` and `"version": "1"`.
4. The standby clock (`clock_fr.dat`, `clock_en.dat`) is the one of the theme you started from. To go
   without, remove both files and the `clock` line of `theme.json`. To draw one, see
   [the themes' source code](../panneau/themes/source/README.md).
5. Zip the files themselves, not the folder that holds them, as `my-theme.gk600theme.zip` (8 MB at
   most), then import it in the panel: you see the exact preview before anything is written.

## 🇬🇧 Submit it to the gallery

[The GitHub form](https://github.com/Iroamstaff/gk600-tft-gif-usb/issues/new?template=theme.yml) also
opens from the panel, at the bottom of the Gallery: choose the type and attach the file
([field by field](creator-kit/THEME_SUBMISSION.md)). The pictures must be **your own work**: no characters,
logos or artwork from games, films or brands. They are published under [CC BY 4.0](../LICENSE-docs.md).

---

## Pour le mainteneur / for the maintainer

```
python community-themes/add_theme.py mytheme.gk600theme.zip
python community-themes/add_theme.py rain.gif --type gif --id neon-rain --name "Neon rain" --name-fr "Pluie néon" --author "Camille"
python community-themes/add_theme.py glow.gif --type boot --id glow --name "Glow" --author "Camille"
python community-themes/add_theme.py --remove neon-rain
```

Le fichier passe exactement les contrôles du panneau, puis il est copié tel quel dans
`community-themes/<id>/` avec son aperçu, et `index.json` reçoit son type, sa taille et son SHA-256. Un
`id` sert une seule fois dans toute la galerie, tous types confondus. Regardez les images avant de
publier : aucun contrôle ne dit à qui elles appartiennent. Le panneau lit la galerie sur la branche
`main` ; un fichier différent du précédent est proposé en mise à jour. *The file goes through exactly the
panel's checks, then it is copied unchanged into `community-themes/<id>/` with its preview, and
`index.json` gets its type, its size and its SHA-256. An `id` is used once in the whole gallery, whatever
the type. Look at the pictures before publishing: no check can tell who owns them. The panel reads the
gallery from the `main` branch; a file that differs from the previous one is offered as an update.*

Chaque entrée de `items` a un `type` : `gif`, `boot` ou `theme`. Une entrée sans type, ou d'un type que le
panneau ne connaît pas, est ignorée : un type peut donc être ajouté plus tard sans changer `format`. *Each
entry of `items` has a `type`: `gif`, `boot` or `theme`. An entry without one, or of a type the panel does
not know, is left out: a type can be added later without changing `format`.*

Avant de publier, regardez la galerie de votre copie du dépôt dans le vrai panneau, sous Windows. Rien n'est
lu ni publié sur GitHub : *before publishing, look at the gallery of your copy of the repository in the real
panel, on Windows. Nothing is read from GitHub or published there:*

```
panneau\tests\Essai-galerie.bat --real
python panneau/tests/test_community.py
```

Le second contrôle chaque entrée et le kit. `creator-kit/GUIDES.html`, à lire sans Internet, reprend mot pour
mot cinq pages du kit : une correction se fait aux deux endroits. *The second one checks every entry and the
kit. `creator-kit/GUIDES.html`, to read without the Internet, says word for word what five pages of the kit
say: a correction goes in both places.*
