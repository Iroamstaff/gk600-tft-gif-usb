# Atlas · 82 tuiles / 82 tiles

[Planche / Visual guide](ZONES_FR_EN.png) · [Noms et dimensions / Names and sizes](tiles.csv) · [Calque / Overlay](../guides/guide_atlas_zones.png) · [FR](../CREATOR_GUIDE_FR.md) · [EN](../CREATOR_GUIDE_EN.md)

**FR** Un atlas est une seule image de **160 × 5 203 px** par langue. L’origine (0, 0) est en haut à gauche. Dans le tableau, commencez chaque tuile à **x = 0** et à la ligne `y`. `last_y` est inclus. Pour une petite icône, `x_screen` et `y_screen` indiquent sa destination à l’écran. Laissez vide le gris à droite. Les guides individuels sont dans [guides/menus](../guides/menus/).

**EN** Use one **160 × 5,203 px** atlas per language. The origin (0, 0) is at the top left. Start each tile at **x = 0** and the specified `y`. Include `last_y`. For small icons, `x_screen` and `y_screen` show the destination on the display. Leave the grey padding on the right empty. Individual overlays are in [guides/menus](../guides/menus/).

| N° | À dessiner | What to draw |
|---|---|---|
| 00 | Fond complet, dont la bande système sous l’accueil | Full background including the system strip below home |
| 01–07 | Six niveaux de batterie et la charge, par-dessus l’accueil | Six battery levels and charging, over the home picture |
| 08–25 | Connexions, système et témoins sur le fond 00 | Connections, system and indicators over background 00 |
| 26–27 | Une même couleur opaque sur 160 × 1 à y = 547 et 80 × 1 à y = 548 | One solid opaque colour over 160 × 1 at y = 547 and 80 × 1 at y = 548 |
| 28–39 | Luminosité puis vitesse, de 0 à 100 % par pas de 20 % | Brightness then speed, from 0 to 100% in 20% steps |
| 40–46, 64–70 | Effets, couleurs et connexion, séries A et B | Effects, colours and connection, sets A and B |
| 47–56 | Appairage, résultat. Les images de 59 px recouvrent le haut de leur page | Pairing and result. The 59 px frames cover the top of their page |
| 57–63, 71–77 | Réglages, système, volume et langue, séries A et B | Settings, system, volume and language, sets A and B |
| 78–81 | Touches + puis −, au repos puis actives | Plus then minus keys, idle then active |

**FR** L’alpha est utile pour 01–25. Le panneau les compose sur leur fond et le clavier affiche ensuite un rectangle opaque. Gardez les autres tuiles opaques sur toute leur surface utile. Dessinez les deux séries dans chaque atlas. Dans les deux pages Langue, conservez chinois à gauche et anglais à droite. Les numéros 26 et 27 sont placés juste au-dessus des deux rangées d’un pixel.

**EN** Use alpha on 01–25. The panel combines them with their backgrounds and the keyboard displays opaque rectangles. Make the active area of all other tiles opaque. Draw both sets in each atlas. Both Language pages must keep Chinese on the left and English on the right. Numbers 26 and 27 sit just above the two single-pixel strips.

## Jauges / Gauges

[Calque 160 × 96 / 160 × 96 overlay](../guides/guide_jauges_160x96.png)

| Tuiles / Tiles | Lignes fixes dans la tuile / Fixed rows within a tile | Partie rafraîchie / Redrawn area | Zone de dessin conseillée / Recommended bounds |
|---|---|---|---|
| 28–33 · Luminosité / Brightness | 0–39 | 40–95 | x 4–155, y 42–91 |
| 34–39 · Vitesse / Speed | 0–39 | 40–95 | x 4–155, y 42–91 |

**FR** Les coordonnées sont locales à la tuile, à partir de zéro. Dans l’atlas, ajoutez la valeur de la colonne `y` du [tableau](tiles.csv). La ligne 40 de la tuile 28 correspond ainsi à la ligne 589. Les titres des deux groupes peuvent différer.

**EN** Coordinates start at zero within each tile. To locate the row in the atlas, add the tile’s `y` from the [table](tiles.csv). Row 40 of tile 28 is atlas row 589. Each group can have its own heading.

## Emplacements exacts / Exact positions

Rectangles `[x, y, largeur, hauteur]` dans la tuile. Ajoutez son `y` pour retrouver la ligne dans l’atlas. / Rectangles are `[x, y, width, height]` within a tile. Add its `y` to find the corresponding atlas row.

| Tuile / Tile | Guide | Rectangle(s) |
|---|---|---|
| 40–44, 64–68 · Effets / Effects | [effects.png](../guides/menus/effects.png) | `[36,46,20,3]` · `[108,46,20,3]` · `[36,80,20,3]` · `[108,80,20,3]` |
| 60 · Volume seul / Volume only | [config_one.png](../guides/menus/config_one.png) | `[55,79,49,2]` · y atlas 3 478–3 479 |
| 74 · Volume à gauche / Volume left | [config.png](../guides/menus/config.png) | `[23,79,49,2]` · y atlas 4 822–4 823 |
| 74 · Langue à droite / Language right | [config.png](../guides/menus/config.png) | `[90,79,49,2]` · y atlas 4 822–4 823 |
| 62, 76 · Touche − / Minus key | [volume.png](../guides/menus/volume.png) | `[8,43,27,16]` · 80 / 81 |
| 62, 76 · Touche + / Plus key | [volume.png](../guides/menus/volume.png) | `[113,40,39,22]` · 78 / 79 |

**FR** Rouge = trait de sélection. Placez les items au centre, 1 à 4 px au-dessus, avec 2 px comme repère orange. Les pages Volume 62 et 76 reçoivent uniquement les deux touches en cyan. Vérifiez le raccord de leur fond aux deux états. Exemple pour Effets 64, qui part à y = 3 783, les traits supérieurs occupent les lignes 3 829–3 831. Le premier couvre x = 36 à 55.

**EN** Red marks the selection bar. Centre the item 1–4 px above it. Amber marks a suggested 2 px gap. Volume pages 62 and 76 only receive the two cyan keys. Check both states against the page background. Effects tile 64 starts at y = 3,783, so its upper bars occupy rows 3,829–3,831. The first spans x = 36 through 55.

[Coordonnées de tous les menus / Coordinates for all menus](zones.json) · [Fiche format 1 / Format 1 reference](../FORMAT_1.md)
