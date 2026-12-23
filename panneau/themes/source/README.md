# Source des thèmes / theme source

Le code qui dessine les six thèmes : chaque écran, icône, menu, animation et horloge est
dessiné ici (cairo), rien n'est repris d'une autre image. *The code that draws the six themes: every
screen, icon, menu, animation and clock is drawn here (cairo); nothing is taken from another picture.*

Pour le panneau, seuls les dossiers des thèmes (`../neon`, `../grimoire`…) comptent : ce dossier sert à
les refaire ou à créer un autre style. *The panel only uses the theme folders (`../neon`,
`../grimoire`…): this folder is for rebuilding them or making another style.*

## Refaire les thèmes / rebuild the themes

Python 3.10+, `pip install cairocffi pillow numpy`, et les polices / and the fonts **Poppins**
(Néon), **Lora** et **Caladea** (Grimoire), **JetBrains Mono** (Terminal), **VT323** (Atome), **Space Grotesk** et **IBM Plex Mono** (Studio), **Noto Serif** et **Noto Serif CJK SC** (Sakura), **Noto Sans CJK SC** / **Noto Serif CJK SC** (le
caractère 中 du menu des langues / the 中 of the language menu). La sauvegarde de référence est
lue dans `restauration/` (ou `GK600_DUMP`) pour les aperçus. *The reference backup is read from
`restauration/` (or `GK600_DUMP`) for the previews.*

```
python grimoire_anim.py      # out/grimoire_screen.gif, out/grimoire_boot.gif
python neon_anim.py          # out/neon_boot.gif (Néon's GIF is exemples/gk600-demo.gif)
python terminal_anim.py      # out/terminal_screen.gif, out/terminal_boot.gif
python sakura_anim.py        # out/sakura_screen.gif, out/sakura_boot.gif
python atome_anim.py         # out/atome_screen.gif, out/atome_boot.gif
python studio_anim.py        # out/studio_screen.gif, out/studio_boot.gif
python clock_check.py studio # checks a clock and draws out/studio_clock_preview.png
python package.py            # every theme folder: atlases, map, pictures, clocks, preview
python package.py studio --dest out/themes   # one theme, in another folder
python build.py neon fr      # optional: out/neon_fr.bin and a sheet of every screen
python check_bars.py neon fr # every menu item right above the firmware's selection bar
```

| Fichier / file | Rôle / role |
|---|---|
| `resources.py` | les 82 images de l'écran : adresse, taille, ce qu'elles montrent ; places des icônes / *the screen's 82 pictures: address, size, what they show; icon places* |
| `layout.py` | les barres de sélection du firmware et les places des éléments des menus / *the firmware's selection bars and where the menu items go* |
| `check_bars.py` | vérifie chaque menu d'un style contre ces barres / *checks every menu of a style against those bars* |
| `draw.py`, `glyphs.py` | outils de dessin, pictogrammes / *drawing helpers, pictograms* |
| `labels.py` | textes des menus, français et anglais / *menu texts, French and English* |
| `neon.py`, `grimoire.py`, `terminal.py`, `sakura.py`, `atome.py`, `studio.py` | les styles : fond, image d'accueil, icônes, chaque menu / *the styles: background, home picture, icons, every menu* |
| `neon_anim.py`, `grimoire_anim.py`, `terminal_anim.py`, `sakura_anim.py`, `atome_anim.py`, `studio_anim.py` | animations de démarrage, GIF de Grimoire, Terminal, Sakura, Atome et Studio / *boot animations, Grimoire, Terminal, Sakura, Atomic and Studio GIFs* |
| `neon_clock.py`, `grimoire_clock.py`, `terminal_clock.py`, `sakura_clock.py`, `atome_clock.py`, `studio_clock.py` | l'horloge de veille de chaque thème : fonds de jour et de nuit, chiffres, dates, barre des secondes / *each theme's standby clock: day and night backgrounds, digits, dates, seconds bar* |
| `clock_check.py` | vérifie une horloge (places, 16 couleurs par groupe, contraste, luminosité de nuit, taille) et dessine son aperçu / *checks a clock (places, 16 colours per group, contrast, night brightness, size) and draws its preview* |
| `build.py` | dessine tout un style, compose l'image de la mémoire / *draws a whole style, composes the flash image* |
| `simulate.py` | redessine l'écran d'accueil comme le firmware, depuis l'image / *redraws the home screen like the firmware, from the image* |
| `package.py` | écrit un dossier de thème pour le panneau / *writes a theme folder for the panel* |

Un nouveau style : un module avec les mêmes fonctions que `neon.py` (`background`,
`home_background`, `home_picture`, `scene`, `battery`, `connection`, `indicator`, `gauge`,
`effects`, `colours`, `config_page`, `connect`, `pairing`, `check`, `system`, `language`, `volume`),
une entrée dans `META` de `package.py`, son horloge dans `<module>_clock.py`, puis
`python package.py <module>`. *A new style: a module with the same functions as `neon.py`, an entry in
`package.py`'s `META`, its clock in `<module>_clock.py`, then `python package.py <module>`.*
