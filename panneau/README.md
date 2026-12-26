# GK600 — panneau / panel

← [Page principale](../README.fr.md) · [Main page](../README.md)

**Nouveau, expérimental / new, experimental.** Une seule fenêtre pour le MSI Forge GK600 TKL
Wireless, en USB, sans le logiciel MSI : l'écran (GIF, thèmes, image d'accueil, animation de
démarrage, réparation) et le clavier (effets RGB, couleurs par touche, touches, macros, réglages, profils).
One window for the MSI Forge GK600 TKL Wireless, over USB, without MSI's software: the screen
(GIF, themes, home picture, boot animation, repair) and the keyboard (RGB effects, per-key colours, keys,
macros, settings, profiles).

État / status:

- **Clavier** (effets RGB, couleurs par touche, touches, macros, réglages, profils) : **testé sur
  un vrai GK600 en V1.20** le 23 novembre 2026. Chaque partie a été relue, chaque envoi vérifié par
  le clavier, une macro jouée depuis une touche, la sauvegarde réappliquée. **Keyboard** (RGB
  effects, per-key colours, keys, macros, settings, profiles): **tested on a real GK600 running
  V1.20** on 23 November 2026. Every part read back, every write checked by the keyboard, a macro
  played from a key, the backup applied back.
- **GIF de l'écran** : envoyé par le panneau sur la même V1.20 (110 images, 826 pages, chacune
  confirmée par le clavier), il s'affiche. **Screen GIF**: sent from the panel to the same V1.20
  (110 frames, 826 pages, each one acknowledged by the keyboard), and it plays.
- **Image d'accueil, animation de démarrage** : envoyées par le panneau sur la même V1.20 le
  23 novembre (384 et 784 pages, chacune confirmée par le clavier) ; elles s'affichent et les menus
  restent intacts (photos et vidéo de la page principale). **Home picture, boot animation**: sent
  from the panel to the same V1.20 on 23 November (384 and 784 pages, each one acknowledged by the
  keyboard); they show and the menus stay intact (photos and video on the main page).
- **Thèmes de l'écran** (Néon, Grimoire, Terminal, Sakura, Atome, Studio) : **nouveaux** ; Studio
  et Sakura essayés sur un vrai clavier le 23 décembre 2026 (firmware horloge), Terminal et Atome pas
  encore. Premier essai sur un vrai GK600 en V1.20
  (Néon) : le thème s'écrit et s'affiche, mais les menus n'avaient pas de titre et la barre de
  sélection tombait à côté des éléments ; corrigé (les places de la barre sont relevées dans le code
  du firmware), nouvel essai à faire. Ils écrivent les mêmes zones que l'image d'accueil et
  l'animation de démarrage, avec la même commande. **Screen themes** (Neon, Grimoire, Terminal,
  Sakura, Atomic, Studio): **new**; Studio and Sakura tried on a real keyboard on 23 December 2026 (clock firmware),
  Terminal and Atomic not yet.
  First try on a real GK600 running V1.20 (Neon): the theme is written and shows, but the menus had
  no title and the selection bar fell beside the items; fixed (the bar's places are read from the
  firmware's code), to be tried again. They write the same areas as the home picture and the boot
  animation, with the same command.
- **Horloge de veille** (dans chaque thème) : essayée sur un vrai GK600 le 23 décembre 2026 avec le
  thème Studio ; elle vient après une minute sans frappe, puis l'écran s'éteint. Le mode sans fil,
  la version de nuit et les cinq autres horloges restent à essayer. Elle demande le
  **firmware horloge**, une V1.17 modifiée qui n'est pas distribuée ici parce qu'elle contient le
  code de MSI ; avec un firmware MSI, le panneau n'en parle pas et n'envoie rien de plus. **Standby
  clock** (in every theme): tried on a real GK600 on 23 December 2026 with the Studio theme; it comes
  after a minute without a key, then the screen turns off. Wireless mode, the night version and the
  five other clocks still have to be tried. It needs the **clock firmware**, a modified V1.17 that is
  not distributed here because it holds MSI's code; with MSI's own firmware the panel does not
  mention it and sends nothing more.
- **Nouvelle interface** : en construction. Le panneau ouvre toujours l'interface habituelle ; pour voir l'autre,
  laissez-le ouvert et allez à `http://127.0.0.1:47600/?ui=4` dans Edge ou Chrome. Le cadre, les réglages du clavier,
  l'horloge de veille, les thèmes, le GIF, l'image d'accueil et l'animation de démarrage personnelles envoyées avec le thème,
  l'aperçu de la réparation et les onglets Maintenance et À propos ont été essayés sur un vrai GK600 les 25 et 26 décembre 2026.
  L'onglet Éclairage (une couleur par touche, ou un effet) et l'envoi de la réparation n'y ont tourné qu'avec un clavier
  simulé. Le reste renvoie à l'interface habituelle. **New interface**: being built. The panel still opens the usual one; to
  see the other, leave it open and go to `http://127.0.0.1:47600/?ui=4` in Edge or Chrome. The frame, the keyboard's settings,
  the standby clock, the themes, the GIF, your own home picture and boot animation sent with the theme, the preview of the
  repair, and the Maintenance and About tabs were tried on a real GK600 on 25 and 26 December 2026. The Lighting tab (a colour
  for each key, or one effect) and the write of the repair were only tried there with a simulated keyboard. Everything else
  leads back to the usual one.
- **Partage de thèmes** : nouveau. Un thème importé d'un fichier et envoyé avec son GIF a été essayé sur un vrai GK600 le
  26 décembre 2026 ; la galerie de la communauté est encore vide. **Sharing themes**: new. A theme imported from a file and
  sent with its GIF was tried on a real GK600 on 26 December 2026; the community gallery is still empty.
- **Réparation** : testée avec le vrai code du firmware en émulation et dans un navigateur ; elle
  reprend le code de l'outil en ligne de commande, qui a servi sur de vrais claviers, mais l'envoi
  par le panneau reste à essayer. **Repair**: tested against the real firmware code in emulation
  and in a browser; it reuses the code of the command-line tool, used on real keyboards, but
  running it from the panel still has to be tried.
- **Édition Frieren** (USB `0DB0:54EB`) : un utilisateur en firmware V1.16 a réglé ses touches et
  sa couche Fn avec le panneau, ça marche. L'image d'accueil, l'animation de démarrage et la
  réparation y sont bloquées : elles remplaceraient les images Frieren de l'écran par celles du
  GK600. **Frieren Edition** (USB `0DB0:54EB`): a user running firmware V1.16 reports that keys and the
  Fn layer set with the panel work. The home picture, the boot animation and the repair are locked
  on it: they would replace the Frieren pictures of the screen with the GK600 ones.

<p align="center"><img src="../images/panel-perkey.jpg" width="820" alt="Le panneau : onglet Couleurs par touche / the panel: per-key colours tab"></p>

---

## 🇫🇷 Utilisation (Windows)

1. **[Téléchargez le ZIP](https://github.com/Iroamstaff/gk600-tft-gif-usb/releases/latest/download/GK600-Panel.zip)**,
   puis clic droit dessus → **Extraire tout**.
2. **Fermez le logiciel MSI** (aussi dans la zone de notification, près de l'horloge). Branchez le
   clavier avec son **câble USB**, interrupteur sur **filaire**.
3. Ouvrez le dossier `panneau` et **double-cliquez sur `GK600-Panel.bat`**. La première fois, il
   télécharge un Python portable, hidapi, Pillow et la sauvegarde de référence (empreintes
   vérifiées ; rien n'est installé). Le panneau s'ouvre dans sa propre fenêtre. **Gardez la
   fenêtre noire ouverte** tant que vous l'utilisez.

**Écran**

| Onglet | Ce qu'il fait | Écriture |
|---|---|---|
| GIF de l'écran | envoie votre GIF, 255 images au maximum ; une image de plus de 0,5 s est envoyée plusieurs fois pour garder sa durée | l'emplacement du GIF seulement, sans redémarrage |
| Thèmes | change tout l'écran d'un coup, dans un même style : icônes de l'écran d'accueil, tous les menus (en français ou en anglais), image d'accueil, animation de démarrage, GIF ; six thèmes, et ceux que vous importez | le GIF d'abord, puis 384 pages (jusqu'à 747 avec l'animation) après un redémarrage ; 3 minutes au plus en tout |
| Image d'accueil | remplace le dragon | 384 pages, après un redémarrage du clavier |
| Animation de démarrage | remplace l'animation MSI | jusqu'à 957 pages, après un redémarrage |
| Réparation | remet les menus, le dragon et l'animation MSI | 960 pages, après un redémarrage |

<p align="center"><img src="../images/panel-themes.jpg" width="640" alt="Onglet Thèmes, Grimoire choisi / Themes tab, Grimoire chosen"></p>

**Clavier** (réglages gardés par le clavier, même débranché)

| Onglet | Ce qu'il fait |
|---|---|
| Éclairage RGB | 20 effets, couleur ou multicolore, luminosité, vitesse, sens ; ou « couleurs par touche » |
| Couleurs par touche | une couleur par touche : cliquez ou glissez sur le dessin du clavier, palette, groupes en un clic (lettres, ZQSD, F1 à F12, flèches…), clic droit pour reprendre une couleur |
| Touches | couche principale et couche Fn : autre touche ou raccourci (tapé au clavier ou choisi dans une liste), clic ou molette, touche multimédia, macro, ou touche désactivée |
| Macros | 100 macros : enregistrées en tapant (à votre rythme ou 20 ms fixes) ou pas à pas ; touches, clics, pauses ; 3008 octets en tout |
| Réglages | désactiver Windows, Alt + F4, Alt + Tab ; touche Fn en maintien ou en bascule ; mise en veille ; temps de réponse des touches |
| Profils | enregistrer, appliquer, exporter, importer (fichiers `.json`) ; sauvegarde automatique du clavier |

<p align="center"><img src="../images/panel-keys.jpg" width="640" alt="Onglet Touches, couche Fn / Keys tab, Fn layer"></p>

Bon à savoir :

- Chaque fichier donne un **aperçu** de l'écran avant toute écriture. Pour un premier essai :
  [`exemples/gk600-demo.gif`](../exemples/) (GIF ou animation de démarrage) et
  `exemples/gk600-demo-home.png` (image d'accueil).
- Pour l'image d'accueil, l'animation de démarrage et la réparation, le panneau demande de
  **redémarrer le clavier** (débrancher le câble, éteindre 10 secondes, rallumer, rebrancher). Il
  le voit tout seul et commence l'écriture quand le clavier revient. Pendant l'écriture, l'écran du
  clavier affiche « LOADING xx % ».
- Le panneau **se souvient de votre image d'accueil** : quand vous écrivez ensuite une animation de
  démarrage, il la garde (case cochée par défaut).
- **Thèmes** : le GIF part en premier, puis un seul redémarrage pour tout le reste. Une image
  d'accueil ou une animation de démarrage écrite ensuite **garde le thème** (icônes et menus), la
  batterie est redessinée sur la nouvelle image. La réparation remet l'écran MSI. Format d'un
  thème : [themes/](themes/README.md).
- **Partager un thème** : l'onglet Thèmes importe et exporte des fichiers `.gk600theme.zip`, et
  **Thèmes de la communauté** ouvre une galerie (téléchargée seulement à ce moment-là). Installer,
  faire et proposer un thème : [community-themes/](../community-themes/README.md).
- **Horloge de veille** (firmware horloge seulement) : la case « Horloge de veille du thème » l'écrit
  avec le thème, sans redémarrage de plus. Le délai, l'extinction de l'écran en USB et les heures de
  la version sombre se choisissent avant d'appliquer ; les changer demande de réappliquer le thème.
  Le panneau met le clavier à l'heure du PC dès qu'il est branché, puis vérifie l'heure toutes les heures.
- **Firmware non validé** (ni V1.04, ni V1.20, ni V1.22) : le GIF et l'éclairage marchent ; l'image
  d'accueil, l'animation, les thèmes et la réparation sont verrouillés. Lancez d'abord
  `restauration\GK600-Repair.bat`, qui fait un test réversible.
- **Édition Frieren** (USB `0DB0:54EB`) et **Womier SK80** (USB `05AC:024F`, même carte, mêmes
  commandes) : l'image d'accueil, l'animation de démarrage, les thèmes et la réparation sont
  verrouillés, quel que soit le firmware. La seule sauvegarde publique de l'écran vient d'un GK600
  standard : ils remplaceraient les menus et icônes du clavier, sans retour possible. Le GIF,
  l'éclairage et les onglets du clavier restent disponibles.
- **Clavier non testé** : un appareil qui n'est pas dans la liste mais expose les deux mêmes
  interfaces (`FF13` + `FF68`) apparaît avec ses numéros USB ; tout y est verrouillé. Les AJAZZ AK820
  (écran 128 × 128, autres commandes) sont refusés.
- **Passer outre** : chaque verrou se lève depuis le bandeau, en connaissance de cause. Le panneau
  explique ce qui peut mal tourner sur ce clavier et demande de taper `RISQUE` (firmware ou clavier
  pas testé) ou `REMPLACER` (l'écriture remplacerait l'écran d'origine du clavier). Le déverrouillage
  vaut pour ce clavier et ce firmware seulement, jusqu'à la fermeture du panneau ; il est noté dans
  le journal et le bandeau reste rouge. **Signaler sur GitHub** ouvre une issue déjà remplie
  (clavier, numéros USB, firmware, dernière écriture) : vous la complétez et l'envoyez vous-même.
- Onglets du clavier : le panneau **lit d'abord le clavier**. Avant la première modification, il
  enregistre une **sauvegarde automatique** (profil « Sauvegarde du clavier », onglet Profils) :
  l'appliquer remet le clavier comme avant. Chaque clavier a la sienne, même branché après un autre
  sans fermer le panneau.
- L'**éclairage** d'un profil est le dernier envoyé au clavier par un logiciel (ce panneau ou celui
  de MSI). Un effet choisi sur le clavier lui-même, avec son écran ou ses raccourcis Fn, ne se lit
  pas par USB (vu dans le firmware V1.17).
- Chaque envoi est **vérifié** : le clavier renvoie la somme de ce qu'il a relu dans sa mémoire,
  et le panneau n'affiche « envoyé » que si elle est exacte (sinon, il relit ce qu'il a envoyé et le
  compare).
- Un **point orange** sur un onglet : quelque chose y a été changé et pas encore envoyé au clavier. Rouvrir
  la page ne le perd pas, tant que le panneau tourne.
- Comme avec le logiciel MSI, le clavier ne garde **qu'une configuration** : les profils restent
  sur ce PC (dossier `panneau\state\profiles`).
- La touche **Fn** ne peut pas être changée. Une touche laissée « normale » garde aussi ses
  raccourcis Fn d'usine (multimédia, écran…).
- **Macros** : 3008 octets au plus. Le firmware accepte un peu plus, mais le paquet suivant efface
  le début de la couche Fn (vu en émulation) : le panneau s'arrête avant.
- Le dessin est en **AZERTY ISO** (QWERTY : disposition US). La touche < > (numéro 111, pris dans
  le firmware Frieren V1.17) est confirmée sur une V1.20 ; la touche µ * et la touche Début sont
  écrites sous leurs deux numéros possibles.
- Le panneau ne tourne que **sur ce PC** (adresse 127.0.0.1) et seule sa page peut s'en servir
  (jeton aléatoire et vérification de l'origine) : aucun site web ne peut piloter le clavier.
- Fermer la fenêtre du panneau l'arrête au bout de quelques secondes, sauf pendant une écriture.

<p align="center"><img src="../images/panel-restart.jpg" width="640" alt="Le panneau demande de redémarrer le clavier avant d'écrire / the panel asks to restart the keyboard before writing"></p>

## 🇬🇧 How to use (Windows)

1. **[Download the ZIP](https://github.com/Iroamstaff/gk600-tft-gif-usb/releases/latest/download/GK600-Panel.zip)**,
   then right-click it → **Extract All**.
2. **Close MSI's software** (check the system tray too, next to the clock). Plug the keyboard in
   with its **USB cable**, switch set to **wired**.
3. Open the `panneau` folder and **double-click `GK600-Panel.bat`**. The first time, it downloads a
   portable Python, hidapi, Pillow and the reference backup (all hash-checked; nothing gets
   installed). The panel opens in its own window. **Keep the black window open** while you use it.

**Screen**

| Tab | What it does | Write |
|---|---|---|
| Screen GIF | sends your GIF, 255 frames at most; a frame longer than 0.5 s is sent several times to keep its time | the GIF slot only, no restart |
| Themes | changes the whole screen at once, in one style: home-screen icons, every menu (in French or English), home picture, boot animation, GIF; six themes, and the ones you import | the GIF first, then 384 pages (up to 747 with the boot animation) after a restart; 3 minutes at most in all |
| Home picture | replaces the dragon | 384 pages, after a keyboard restart |
| Boot animation | replaces the MSI animation | up to 957 pages, after a restart |
| Repair | puts back the menus, the dragon and the MSI animation | 960 pages, after a restart |

**Keyboard** (settings kept by the keyboard, even unplugged)

| Tab | What it does |
|---|---|
| RGB lighting | 20 effects, colour or multicolour, brightness, speed, direction; or "per-key colours" |
| Per-key colours | one colour per key: click or drag over the keyboard picture, palette, one-click groups (letters, WASD, F1 to F12, arrows…), right-click to pick a key's colour |
| Keys | main layer and Fn layer: another key or shortcut (typed on the keyboard or picked from a list), mouse click or wheel, media key, macro, or key disabled |
| Macros | 100 macros: recorded by typing (your own timing or a fixed 20 ms) or step by step; keys, clicks, pauses; 3008 bytes in all |
| Settings | disable Windows, Alt + F4, Alt + Tab; Fn key held or toggled; sleep delay; key response time |
| Profiles | save, apply, export, import (`.json` files); automatic backup of the keyboard |

<p align="center"><img src="../images/panel-macros.jpg" width="640" alt="Onglet Macros / Macros tab"></p>

Good to know:

- Every file gives a **preview** of the screen before anything is written. For a first try:
  [`exemples/gk600-demo.gif`](../exemples/) (GIF or boot animation) and
  `exemples/gk600-demo-home.png` (home picture).
- For the home picture, the boot animation and the repair, the panel asks you to **restart the
  keyboard** (unplug the cable, switch off for 10 seconds, switch on, plug back). It notices on its
  own and starts writing when the keyboard is back. While writing, the keyboard screen shows
  "LOADING xx %".
- The panel **remembers your home picture**: when you then write a boot animation, it keeps it
  (box ticked by default).
- **Themes**: the GIF goes first, then one restart for everything else. A home picture or a boot
  animation written afterwards **keeps the theme** (icons and menus), and the battery is redrawn
  over the new picture. The repair brings the MSI screen back. Theme format:
  [themes/](themes/README.md).
- **Sharing a theme**: the Themes tab imports and exports `.gk600theme.zip` files, and **Community
  themes** opens a gallery (only downloaded at that moment). Install, make and submit a theme:
  [community-themes/](../community-themes/README.md).
- **Standby clock** (clock firmware only): the "theme's standby clock" box writes it with the theme,
  no extra restart. The delay, the screen turning off on USB and the hours of the dark version are
  chosen before applying; changing them means applying the theme again. The panel sets the keyboard's
  time from the PC as soon as it is plugged in, then checks it every hour.
- **Firmware not validated** (not V1.04, V1.20 or V1.22): the GIF and the lighting work; the home
  picture, the boot animation, the themes and the repair are locked. Run
  `restauration\GK600-Repair.bat` first, it runs a reversible test.
- **Frieren Edition** (USB `0DB0:54EB`) and **Womier SK80** (USB `05AC:024F`, same board, same
  commands): the home picture, the boot animation, the themes and the repair are locked, whatever
  the firmware. The only public backup of the screen comes from a standard GK600: they would
  replace the keyboard's menus and icons, with no way back. The GIF, the lighting and the keyboard
  tabs stay available.
- **Untested keyboard**: a device that is not on the list but exposes the same two interfaces
  (`FF13` + `FF68`) shows up with its USB ids; everything is locked on it. AJAZZ AK820 keyboards
  (128 × 128 screen, other commands) are refused.
- **Go past the lock**: each lock can be lifted from the banner, knowingly. The panel explains what
  can go wrong on that keyboard and asks you to type `RISK` (untested firmware or keyboard) or
  `REPLACE` (the write would replace the keyboard's own screen). The unlock is for that keyboard and
  that firmware only, until the panel closes; it is written in the log and the banner stays red.
  **Report on GitHub** opens a pre-filled issue (keyboard, USB ids, firmware, last write): you
  complete it and send it yourself.
- Keyboard tabs: the panel **reads the keyboard first**. Before the first change, it saves an
  **automatic backup** (profile "Keyboard backup", Profiles tab): applying it puts the keyboard
  back as it was. Each keyboard gets its own, even one plugged in after another while the panel
  stays open.
- The **lighting** in a profile is the last one a program sent to the keyboard (this panel or MSI's
  software). An effect chosen on the keyboard itself, with its screen or its Fn shortcuts, cannot be
  read over USB (seen in the V1.17 firmware).
- Every write is **checked**: the keyboard returns the sum of what it read back from its memory,
  and the panel only says "sent" when it matches (otherwise it reads back what it sent and
  compares).
- An **orange dot** on a tab: something was changed there and not sent to the keyboard yet. Opening the page
  again does not lose it, as long as the panel runs.
- Like with MSI's software, the keyboard holds **one setup**: profiles stay on this PC
  (`panneau\state\profiles` folder).
- The **Fn** key cannot be changed. A key left "normal" also keeps its factory Fn shortcuts
  (media, screen…).
- **Macros**: 3008 bytes at most. The firmware takes a little more, but the next packet erases the
  start of the Fn layer (seen in emulation): the panel stops before.
- The picture is **AZERTY ISO** (QWERTY: US layout). The < > key (number 111, from the Frieren
  V1.17 firmware) is confirmed on a V1.20; the µ * key and the Home key are written under both of
  their possible numbers.
- The panel only runs **on this PC** (address 127.0.0.1) and only its own page can use it (random
  token and origin check): no website can drive the keyboard.
- Closing the panel window stops it after a few seconds, except during a write.

<p align="center"><img src="../images/panel-lighting.jpg" width="640" alt="Onglet éclairage RGB / RGB lighting tab"></p>

---

## Ligne de commande / command line

Python 3.8+, `pip install hidapi pillow`, the reference dump in `../restauration`:

```
python gk600_panel.py                                   # the panel
python gk600_gif.py anim.gif --preview preview.gif      # GIF as the screen will play it
python gk600_gif.py anim.gif --write                    # send it (04 72, GIF slot only)
python gk600_lighting.py list                           # the 20 effects
python gk600_lighting.py static --color 00a0ff --brightness 5
python gk600_lighting.py rolling --multicolour --speed 3
python gk600_config.py read keys                        # main layer (also fnkeys, colours, macros, settings)
python gk600_config.py backup backup.json               # keys, colours, macros, lighting, settings
```

The protocol (blocks, read-back sum, key and macro formats) is in
[TECHNICAL.md](../TECHNICAL.md#keys-macros-colours-and-settings).

These scripts and the ones of `../restauration` need the `../gk600` folder: take the whole ZIP or clone the
repository, a script copied on its own does not start.

## Tests

**Rapides, sans rien à télécharger** : un faux clavier en mémoire (`tests/fake_keyboard.py`), plus
sévère qu'un vrai, et un faux hidapi (`tests/fake_hid.py`) ; à lancer après chaque changement. **Quick,
nothing to download**: a fake keyboard made of memory (`tests/fake_keyboard.py`), stricter than a real one,
and a fake hidapi (`tests/fake_hid.py`); to run after every change.

```
python -I tests/test_hw.py
python -I tests/test_core.py
python -I tests/test_reference.py
python -I ../gk600/features/settings/test_settings.py
python -I ../gk600/features/lighting/test_lighting.py
python -I ../gk600/features/colours/test_colours.py
python -I ../gk600/features/clock/test_clock.py
python -I ../gk600/features/gif/test_gif.py
python -I ../gk600/features/theme/test_theme.py
python -I ../gk600/features/home/test_home.py
python -I ../gk600/features/boot/test_boot.py
python -I tests/test_draft.py
python -I tests/test_repair.py
python -I tests/test_shared_themes.py
python -I tests/test_update.py
python -I tests/test_ui4.py
python -I tests/ui_test_ui4.py shots/
python -I tests/ui_test_light.py shots/
python -I tests/ui_test_gallery.py shots/
python -I tests/ui_test_screen.py shots/
python -I tests/ui_test_media.py shots/
python -I tests/ui_test_maintenance.py shots/
python -I tests/ui_test_features.py shots/
python -I tests/ui_test_clock.py shots/
python -I tests/ui_test_shared_themes.py shots/
python -I tests/ui_test_update.py shots/
```

- `test_hw.py` (57 checks): the hardware layer, [gk600/hw](../gk600/hw/README.md). Its rules (nothing else
  imports hidapi, builds frames or writes down an address of the screen's memory; Python 3.8), its data (the
  map without overlap, the same lists as the `.bat` launcher), its errors (a code each, a sentence each in
  both languages), the names the older scripts keep, and **which keyboard is on the cable**: unplugged,
  swapped for an identical one in the same USB port between two looks, during a GIF, during the restart,
  still shown by Windows after it left, two at once, MSI's software in between. Result: [tests/run_test_hw.log](tests/run_test_hw.log).
- `test_core.py` (101 checks): [gk600/core](../gk600/core/README.md). Its rules (it names no feature; only the
  session opens the keyboard), the settings a `feature.json` describes, the layers of the screen, a folder that is
  not well made left out; **nothing is sent to the keyboard because the page asks for something**, a keyboard that
  arrives is greeted once, never during a long write; what is waiting to be sent, for every part of the panel; a long
  write counted step by step, done only once the keyboard accepted its end, and refused when the keyboard is not the one the
  user agreed to write to any more; what the panel remembers of each keyboard;
  and **two features added to a copy of the panel with one folder each** ([tests/demo](tests/demo)), no other file changed.
  Result: [tests/run_test_core.log](tests/run_test_core.log).
- `test_reference.py` (54 checks): **the panel must keep sending the same bytes.** 20 operations (keys,
  colours, lighting, macros, settings, profile, GIF, home picture, boot animation, themes, repair,
  clock) run twice, straight on the fake keyboard then through the real USB code and the fake hidapi; the
  SHA-256 of everything sent is compared with `tests/reference.json`, and so is
  what each theme writes. A refactoring changes none of them. When other bytes are wanted,
  `--update` records them again and the diff of `reference.json` shows which operations changed.
  Result: [tests/run_test_reference.log](tests/run_test_reference.log).
- `test_settings.py` (23 checks): what the 64 bytes of settings mean, the ones nobody knows left as this keyboard
  has them; a change waiting, sent, refused, still there when the keyboard comes back. Result:
  [tests/run_test_settings.log](tests/run_test_settings.log).
- `test_lighting.py` (28 checks): the 64 bytes of an effect, the same as before for every effect; a block that means nothing is not
  an effect; a keyboard whose effect was chosen with Fn gets it again; what waits, is sent, refused. Result:
  [tests/run_test_lighting.log](tests/run_test_lighting.log).
- `test_colours.py` (49 checks): the 576 bytes of the colours and their second numbers; a black key is not a key without a colour;
  **the colours and the mode that shows them**: read together, sent in MSI's order, an effect that was waiting forgotten at the
  same moment and never after a failure, each of the two refused in turn; a map that was not read never taken for an empty one.
  Result:
  [tests/run_test_colours.log](tests/run_test_colours.log).
- `test_clock.py` (29 checks): the six clocks in both languages, at dates chosen to be the widest;
  400 clocks with random changes, refused cleanly or safe to draw; nothing sent to MSI's own
  firmware; time set when a keyboard arrives with a wrong one; the clock written with its theme, its settings
  read back, its buttons. Result: [tests/run_test_clock.log](tests/run_test_clock.log).
- `test_gif.py` (35 checks): the 65,536 colours of the screen; what a file becomes, 255 pictures at most, its time kept or
  the cut told; prepared again with other options; the one write that puts it on the keyboard, alone. Result:
  [tests/run_test_gif.log](tests/run_test_gif.log).
- `test_theme.py` (46 checks): what is ready to be written and how it was prepared; the pictures the user checks, compared dot
  for dot with what the keyboard holds afterwards; the last click refused when the cable was out since; a shared file checked
  before it is installed; the gallery read only when it is asked for. Result: [tests/run_test_theme.log](tests/run_test_theme.log).
- `test_home.py` (34 checks): what your picture becomes, whole or cut to fill its place, a phone photo the right way up;
  the battery drawn over it in the style of the theme; the write that puts it on the keyboard, under the theme it has.
  Result: [tests/run_test_home.log](tests/run_test_home.log).
- `test_boot.py` (32 checks): what your animation becomes, never more than the 72 slots of the keyboard, its time kept or the
  cut told; what the page plays, read back from the very bytes that are ready; its write, alone or over a theme. Result:
  [tests/run_test_boot.log](tests/run_test_boot.log).
- `test_draft.py` (51 checks): **a theme, your picture, your animation and the clock in one write and one restart**: the same
  bytes as the scripts that make them one by one; where the panel says that each part comes from, against these bytes, for
  140 random choices; everything that was in a write is over, or failed, at the same moment, and nothing else is; the page
  told of each change. Result:
  [tests/run_test_draft.log](tests/run_test_draft.log).
- `test_repair.py` (71 checks): **the repair, looked at before it is sent**: its pictures against the bytes that are written, the same
  bytes as the older page; nothing sent by looking; the locks of four kinds of keyboards asked before the restart; what the panel
  knows of the screen afterwards, and an older theme that never comes back with a draft that was waiting; every change of the
  screen dropped at once. Result: [tests/run_test_repair.log](tests/run_test_repair.log).
- `test_shared_themes.py` (69 checks): what an exported theme holds; an imported one writes the same
  bytes as the original; 33 kinds of bad files refused before anything is installed; the gallery,
  with no network, a list or a file that does not match, updates; the maintainer's tool; the page
  closed while the server answers.
  Result: [tests/run_test_shared_themes.log](tests/run_test_shared_themes.log).
- `test_ui4.py` (37 checks): the new interface (`/?ui=4`, [gk600/app](../gk600/app/README.md)) without a browser: its design in one
  file, its words, what the server gives and to whom. Result: [tests/run_test_ui4.log](tests/run_test_ui4.log).
- `ui_test_ui4.py` (119 checks), `ui_test_light.py` (91 checks), `ui_test_gallery.py` (90 checks), `ui_test_screen.py` (114 checks),
  `ui_test_media.py` (84 checks) and `ui_test_maintenance.py` (145 checks) need Playwright and Chrome: that interface in a real browser.
  The frame, what is waiting, the light of each key, the settings, the clock; a key, a slide or a group painted, one change and one
  Ctrl+Z each time, not a byte sent before the button, a map that is not read yet, the colours and the effect one after the other; the
  themes of this PC, the shared ones without a network, a file refused or that replaces another, the GIF; the draft of the
  screen, the words to type (wrong word, Escape, the keyboard swapped meanwhile), the writes to their real end, a GIF that
  went through and a screen that did not, cancelled or too late, the page loaded again in the middle; your picture and your
  animation from their tab to the keyboard, whose each part is, the marks over the preview that are never sent; the repair dot by dot, a draft in its way, the locks put
  back, the log copied or refused by the browser, a report nobody opens but you, the versions; six widths and
  both languages. Results: [tests/run_ui_test_ui4.log](tests/run_ui_test_ui4.log),
  [tests/run_ui_test_light.log](tests/run_ui_test_light.log),
  [tests/run_ui_test_gallery.log](tests/run_ui_test_gallery.log), [tests/run_ui_test_screen.log](tests/run_ui_test_screen.log),
  [tests/run_ui_test_media.log](tests/run_ui_test_media.log),
  [tests/run_ui_test_maintenance.log](tests/run_ui_test_maintenance.log).
- `ui_test_features.py` (32 checks), `ui_test_clock.py` (12 checks) and `ui_test_shared_themes.py` (16 checks) need
  Playwright and Chrome: the same in the real page (the tab drawn from a folder, the two features of `tests/demo`, the
  dot on the tabs where something is waiting, the page opened again), plus the page itself (no function, value or
  element declared twice, every text in both languages). Results:
  [tests/run_ui_test_features.log](tests/run_ui_test_features.log),
  [tests/run_ui_test_clock.log](tests/run_ui_test_clock.log),
  [tests/run_ui_test_shared_themes.log](tests/run_ui_test_shared_themes.log).

**Complets, avec le vrai code du firmware** Frieren V1.17 en émulation, toujours sans clavier (voir
`../restauration/tests`). **Full, with the real firmware code** (Frieren V1.17) in an emulator, still
without a keyboard (see `../restauration/tests`).

```
python -I tests/test_config.py frieren_v117.bin
python -I tests/test_panel_config.py frieren_v117.bin "Forge gk600 tkl wireless.bin"
python -I tests/test_keyboard_swap.py frieren_v117.bin "Forge gk600 tkl wireless.bin"
python -I tests/test_panel.py frieren_v117.bin "Forge gk600 tkl wireless.bin" anim.gif picture.png
python -I tests/test_gif_playback.py frieren_v117.bin "Forge gk600 tkl wireless.bin" anim.gif
python -I tests/test_themes.py frieren_v117.bin "Forge gk600 tkl wireless.bin" picture.png
python -I tests/ui_test.py frieren_v117.bin "Forge gk600 tkl wireless.bin" anim.gif picture.png shots/
python -I tests/ui_test_keyboard.py frieren_v117.bin "Forge gk600 tkl wireless.bin" shots/
python -I tests/ui_test_profiles.py frieren_v117.bin "Forge gk600 tkl wireless.bin" shots/
python -I tests/ui_test_themes.py frieren_v117.bin "Forge gk600 tkl wireless.bin" shots/
python -I tests/test_risk.py frieren_v117.bin "Forge gk600 tkl wireless.bin" anim.gif picture.png
python -I tests/ui_test_risk.py frieren_v117.bin "Forge gk600 tkl wireless.bin" picture.png shots/
```

- `test_config.py` (76 checks): every block written the way MSI's software writes it, then read
  back; the firmware's flash pages touched, its sum, its refresh, the per-key mode switch; macros
  up to the 48-packet limit with the Fn layer intact; settings applied in RAM; corrupted packets
  caught, with or without the keyboard's sum; the MCU code and the screen flash never touched.
  Result: [tests/run_test_config.log](tests/run_test_config.log).
- `test_panel_config.py` (30 checks, through the real web server): read, automatic backup, keys,
  colours, macros and settings written and read back, Fn refused, oversized macros refused,
  profiles saved, applied, refused when broken, kept in their folder; the backup puts the factory
  setup back. Result: [tests/run_test_panel_config.log](tests/run_test_panel_config.log).
- `test_keyboard_swap.py` (20 checks): several keyboards, one panel left open. Each one backed up
  before its first change, its unknown settings bytes kept, its backup applied back; the same
  keyboard switched off and on without a new backup; a swap nobody saw; MSI's software used in
  between; a factory keyboard whose backup must not turn the lights off; two identical keyboards on
  the cable. Result: [tests/run_test_keyboard_swap.log](tests/run_test_keyboard_swap.log).
- `test_panel.py` (39 checks, through the real web server): lighting acknowledged and stored by
  the firmware; GIF slot written exactly, rest of the chip untouched, animation reloaded; home
  picture, boot animation (home picture kept) and repair with the restart step; cancel; MSI's
  software open; unvalidated firmware; Frieren Edition (screen rewrites refused before any
  restart, GIF and lighting still allowed); Host, Origin and token protections.
  Result: [tests/run_test_panel.log](tests/run_test_panel.log).
- `test_gif_playback.py` (7 checks): GIFs as the panel builds them, played by the firmware's own
  animation code: every frame stays the time announced (your GIF, mixed times, a 3 × 2 s
  slideshow, 20 ms frames), and the header layout MSI's driver uses is shown one frame late.
  Result: [tests/run_test_gif_playback.log](tests/run_test_gif_playback.log).
- `test_themes.py` (66 checks): every theme loads and their maps tile without overlap; the image
  composed for each theme and language equals the reference outside the theme's areas, every
  menu equals its picture, every icon is laid on what the firmware draws under it; the real
  status-screen code (3 switch positions, 2 lock states) draws each icon from the theme, at the
  place the theme laid it; the real display code draws the menus' 26 selection bars at the places
  the themes are laid out for, in the theme's colour; broken themes refused; through the web server, the theme's GIF goes
  first without a restart, then one 04 38 write equal to the expected bytes, nothing else touched;
  home picture and boot animation keep the theme; cancel after the GIF; Frieren Edition and
  unvalidated firmware refused before anything is sent; the repair removes the theme.
  Result: [tests/run_test_themes.log](tests/run_test_themes.log).
- `test_risk.py` (37 checks): the locks and the way past them. Firmware not validated, Frieren
  Edition, Womier SK80, untested keyboard: what is locked on each, wrong word or another keyboard
  refused, the write after the unlock equal to a validated one, the unlock ending by itself when
  the keyboard changes (even during the restart), the stronger word needed where the keyboard's own
  screen would be replaced, the pre-filled GitHub link; with a fake hidapi, which devices are found
  (a real Apple keyboard with the SK80's ids is not, an AK820 is refused by name).
  Result: [tests/run_test_risk.log](tests/run_test_risk.log).
- `test_update.py` (17 checks, no keyboard, no network): the new-version check at most once a day,
  newer / same / older release, no network, an answer that does not point to this repository's
  releases refused, the request itself (GitHub's "latest release" address, nothing sent), "Later",
  turned off (no request at all), "What's new" once after an update and never on a fresh install.
  Result: [tests/run_test_update.log](tests/run_test_update.log).
- `ui_test.py` (13 checks), `ui_test_keyboard.py` (28 checks), `ui_test_profiles.py` (17 checks),
  `ui_test_themes.py` (18 checks), `ui_test_update.py` (9 checks) and `ui_test_risk.py` (16 checks)
  need Playwright and Chrome: the page in a real browser, every tab,
  painting keys, capturing a shortcut, recording a macro from the keyboard, profiles (their lighting
  is the keyboard's; another keyboard plugged in meanwhile), choosing and applying a theme, French and English, AZERTY and QWERTY, the Frieren Edition banner, the locks
  and the "go past the lock" dialog (wrong word, RISQUE, REMPLACER, the report link, locks put
  back, SK80, untested keyboard), a narrow window, no JavaScript error.
  Results: [tests/run_ui_test.log](tests/run_ui_test.log),
  [tests/run_ui_test_keyboard.log](tests/run_ui_test_keyboard.log),
  [tests/run_ui_test_profiles.log](tests/run_ui_test_profiles.log),
  [tests/run_ui_test_themes.log](tests/run_ui_test_themes.log),
  [tests/run_ui_test_risk.log](tests/run_ui_test_risk.log),
  [tests/run_ui_test_update.log](tests/run_ui_test_update.log).

## Fichiers / files

| File | Role |
|---|---|
| `GK600-Panel.bat` | double-click: sets up and starts the panel (through `../restauration/gk600_easy.ps1`) |
| `../gk600/hw/` | the keyboard itself: USB, commands, memory map, models, which one is on the cable ([README](../gk600/hw/README.md)) |
| `../gk600/core/` | what every feature needs once: one exchange at a time, what is waiting, how far a write is, the locks ([README](../gk600/core/README.md)) |
| `../gk600/features/` | one folder for each feature: settings, lighting, colours of the keys, standby clock, GIF, themes, home picture, boot animation. **To add one, start with its [README](../gk600/features/README.md)** |
| `../gk600/app/` | the new interface, `/?ui=4` ([README](../gk600/app/README.md)), and what both share: the views of the features, the form drawn from their settings |
| `gk600_panel.py` | the local web server: previews, writes, profiles, protections |
| `gk600_parts.py` | the parts that have no folder yet, shown to the core as if they had one |
| `gk600_gif.py` | GIF to the screen's GIF slot (04 72): the command line. The code is now in `../gk600/features/gif/` |
| `gk600_lighting.py` | lighting effects (04 13): the command line. The code is now in `../gk600/features/lighting/` |
| `gk600_config.py` | keys, Fn layer, macros: what their bytes mean. The per-key colours, under their older names, are now in `../gk600/features/colours/` |
| `gk600_layout.py` | the keyboard picture (AZERTY ISO, QWERTY ANSI) and what a key can do |
| `gk600_theme.py` | screen themes under their older name: they are now in `../gk600/features/theme/` |
| `gk600_clock.py` | the standby clock under its older name: it is now in `../gk600/features/clock/` |
| `themes/` | the themes (Néon, Grimoire, Terminal, Sakura, Atome, Studio) and their format |
| `../community-themes/` | the gallery of shared themes, and the tool that adds one |
| `web/index.html` | the panel's page (French and English) |
| `tests/` | the fake keyboard and the fake hidapi, the recorded fingerprints, emulated-keyboard tests, browser tests, their logs |
| `THIRD_PARTY_NOTICES.md` | licence of the code this panel builds on |

## Crédits / credits

- Lighting and GIF upload protocol: the open-source panel
  [MSI-Forge-GK600-Software](https://github.com/ahmettahaklc/MSI-Forge-GK600-Software) by
  ahmettahaklc (MIT licence, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
- Keys, macros, per-key colours and settings: read from MSI's own driver (`DeviceDriver.exe`,
  driver 1.0.0.8) and checked on the Frieren V1.17 firmware in an emulator.
- Effect names: MSI's own software (English) and the [French translation](../traduction-fr/).
- Reference backup: [Flonfli](https://github.com/Flonfli/Forge-gk600-tkl-wireless.bin).

*Community tool, not affiliated with MSI. Use at your own risk.*
