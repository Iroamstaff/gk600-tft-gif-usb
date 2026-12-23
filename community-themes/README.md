# Thèmes de la communauté / Community themes

← [Panneau / panel](../panneau/README.md) · [Format d'un thème / theme format](../panneau/themes/README.md)

Des thèmes d'écran faits par d'autres utilisateurs, à installer depuis l'onglet **Thèmes** du
panneau. *Screen themes made by other users, installed from the panel's **Themes** tab.*

## 🇫🇷 Installer un thème

- **Depuis la galerie** : onglet Thèmes → **Thèmes de la communauté** → **Installer**. La liste n'est
  téléchargée que quand vous ouvrez la galerie.
- **Depuis un fichier** `.gk600theme.zip` reçu ou téléchargé : onglet Thèmes → **Importer un thème…**

Le thème rejoint les autres. Rien n'est écrit sur le clavier avant **Appliquer le thème**. Un thème
partagé ne contient aucun programme : seulement des images, son horloge et leurs noms. Le panneau
contrôle tout avant de l'installer (tailles, formats, nombre d'images, et les adresses, qui doivent être
celles des thèmes intégrés) ; un fichier qui ne passe pas est refusé, et le panneau dit pourquoi.

## 🇫🇷 Faire le vôtre

1. Dans le panneau, choisissez le thème le plus proche de votre idée → **Exporter pour partager**.
2. Décompressez le fichier et remplacez les images, **mêmes noms et mêmes tailles** :
   - `home.png` : image d'accueil, 160 × 65 ;
   - `screen.gif`, `boot.gif` : GIF et animation de démarrage, 160 × 96, 255 images au plus ;
   - `atlas_fr.png`, `atlas_en.png` : tous les écrans et icônes, empilés ; `map.json` dit à quelle
     ligne commence chacun et ce qu'il montre (ne changez pas `map.json`) ;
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

**Proposer mon thème** (onglet Thèmes) ouvre un formulaire GitHub : joignez-y le fichier. Les images
doivent être **de vous** : pas de personnage, logo ou dessin de jeu, film ou marque. Elles sont publiées
sous [CC BY 4.0](../LICENSE-docs.md).

---

## 🇬🇧 Install a theme

- **From the gallery**: Themes tab → **Community themes** → **Install**. The list is only downloaded
  when you open the gallery.
- **From a file** (`.gk600theme.zip`) you received or downloaded: Themes tab → **Import a theme…**

The theme joins the others. Nothing is written to the keyboard before **Apply the theme**. A shared theme
holds no program: only pictures, its clock and their names. The panel checks everything before
installing it (sizes, formats, number of frames, and the addresses, which must be the built-in themes'
own); a file that fails is refused, and the panel says why.

## 🇬🇧 Make your own

1. In the panel, pick the theme closest to your idea → **Export to share**.
2. Unzip the file and replace the pictures, **same names and same sizes**:
   - `home.png`: home picture, 160 × 65;
   - `screen.gif`, `boot.gif`: GIF and boot animation, 160 × 96, 255 frames at most;
   - `atlas_fr.png`, `atlas_en.png`: every screen and icon, stacked; `map.json` says on which row each
     one starts and what it shows (leave `map.json` as it is);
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

**Share my theme** (Themes tab) opens a GitHub form: attach the file to it. The pictures must be **your
own work**: no characters, logos or artwork from games, films or brands. They are published under
[CC BY 4.0](../LICENSE-docs.md).

---

## Pour le mainteneur / for the maintainer

```
python community-themes/add_theme.py mytheme.gk600theme.zip      # check, add or update
python community-themes/add_theme.py --remove mytheme
```

Le fichier passe exactement les contrôles du panneau, puis il est copié tel quel dans
`community-themes/<id>/` avec ses aperçus, et `index.json` reçoit sa taille et son SHA-256. Regardez
les images avant de publier : aucun contrôle ne dit à qui elles appartiennent. Le panneau lit la
galerie sur la branche `main` ; un fichier différent du précédent est proposé en mise à jour. *The file
goes through exactly the panel's checks, then it is copied unchanged into `community-themes/<id>/` with
its previews, and `index.json` gets its size and SHA-256. Look at the pictures before publishing: no
check can tell who owns them. The panel reads the gallery from the `main` branch; a file that differs
from the previous one is offered as an update.*
