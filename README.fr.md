<p align="center"><a href="README.md" lang="en">English</a> · <strong>Français</strong></p>

<h1 align="center"><img src="images/icon.png" width="56" height="56" align="absmiddle" alt=""> GK600 Panel</h1>

<p align="center">
  <strong>Pilotez votre MSI Forge GK600 TKL Wireless sans le logiciel MSI.</strong><br>
  Gratuit et portable sous Windows, le panneau fonctionne en local, sans compte, sans cloud et sans télémétrie.
</p>

<p align="center">
  <a href="https://github.com/Iroamstaff/gk600-tft-gif-usb/releases"><img src="images/badge-version.svg" alt="v2.0.0"></a>
  <img src="images/badge-windows.svg" alt="Windows 10/11">
  <a href="LICENSE"><img src="images/badge-mit.svg" alt="Code sous licence MIT"></a>
  <a href="LICENSE-docs.md"><img src="images/badge-cc-by.svg" alt="Documentation et images sous licence CC BY 4.0"></a>
</p>

<p align="center">
  <strong><a href="https://github.com/Iroamstaff/gk600-tft-gif-usb/releases/latest/download/GK600-Panel.zip">Télécharger GK600-Panel.zip</a></strong> ·
  <a href="#démarrage-rapide">Démarrage rapide</a> ·
  <a href="#mise-à-jour">Mise à jour</a> ·
  <a href="#claviers-pris-en-charge">Claviers pris en charge</a>
</p>

![Éditeur du panneau GK600 avec le thème Plein large, son voilier sur l’écran TFT et les commandes de l’horloge de veille](images/v2-editor.png)

<p align="center"><sub>Thème Plein large dans l’Éditeur. V1.17 désigne le firmware du clavier. Le panneau existe en français et en anglais.</sub></p>

## Le panneau en quatre vues

### 1 · Préparer tout l’écran TFT

Choisissez un thème, une image d’accueil et une animation de démarrage, puis cliquez sur **Vérifier le brouillon**. Un seul envoi et un seul redémarrage du clavier suffisent, horloge de veille comprise si le firmware la prend en charge. Le firmware spécial de l’horloge n’est pas fourni. Si vous ajoutez un GIF, il part séparément, en premier.

![Trois photos du GK600 montrant l’accueil, le menu des réglages et l’horloge de veille](images/v2-tft.jpg)

<p align="center"><sub>Sur un vrai GK600, de gauche à droite — accueil, réglages et horloge de veille.</sub></p>

La [galerie communautaire](community-themes/) propose déjà 11 créations — **4 thèmes, 4 GIF et 3 animations de démarrage**. Ouvrez **Communauté** pour charger la liste depuis GitHub et la filtrer par type. Chaque création chargée reste sur ce PC. Vous choisissez quand l’envoyer au clavier.

![Galerie locale avec les six thèmes intégrés et quatre thèmes communautaires, dont Plein large sélectionné](images/v2-themes.png)

<details>
<summary>Voir les filtres de la galerie et l’animation de démarrage</summary>

![Onglet Communauté avec les filtres GIF, Démarrage et Thèmes, et le brouillon à droite](images/v2-gallery.png)

Extrait de l’enregistrement de **Mise en orbite** dans l’Éditeur.

![Aperçu animé du démarrage avec la Terre vue de l’espace et le défilement dans la bande d’images](images/v2-startup.gif)

</details>

**Menus illisibles ?** Dans **Réglages → Maintenance → Réparer l’écran**, prévisualisez la sauvegarde de référence du GK600 standard avant de restaurer les menus, les icônes, l’accueil et le démarrage. Le GIF reste en place. Vérifiez d’abord [votre modèle](#claviers-pris-en-charge).

### 2 · Peindre les touches

Choisissez l’un des [**20 effets RGB**](images/v2-effects.png) ou faites glisser le pinceau sur plusieurs touches. Un seul `Ctrl + Z` annule tout le geste. Le petit carré indique la couleur de la LED. Le contour orange et le soulignement indiquent la touche sélectionnée.

![Peinture RGB par touche avec un dégradé du violet au bleu et le pinceau orange sur la touche J](images/v2-rgb.png)

### 3 · Donner une seconde fonction à une touche

Réaffectez une touche sur la couche principale ou sur la [couche Fn](images/v2-keys-fn.png). Dans **Macros**, enregistrez vos frappes, ajustez les délais et cliquez sur **Simuler** pour vérifier la séquence sans exécuter les frappes.

Les **100 emplacements** se partagent **3 008 octets / 48 paquets**. Avant une suppression, le panneau vérifie les deux couches et vous signale les touches qui utilisent encore la macro, y compris dans les brouillons.

![Éditeur de macros avec les trois jauges de capacité et les six événements d’un raccourci](images/v2-macros.png)

### 4 · Retrouver ses profils sur ce PC

Appuyez sur `Ctrl + S` pour enregistrer un **profil JSON au format 1**. Le raccourci reste inactif pendant la capture des frappes. Les profils et les sauvegardes automatiques apparaissent ensemble. Choisissez **Ouvrir en brouillon** pour vérifier les changements avant de les appliquer. Une sauvegarde peut être partielle. Les médias TFT restent séparés.

![Profils locaux, sauvegardes automatiques, six blocs de configuration et bouton Ouvrir en brouillon](images/v2-profiles.png)

## Démarrage rapide

1. Dans [Releases](https://github.com/Iroamstaff/gk600-tft-gif-usb/releases), téléchargez **GK600-Panel.zip** sous **Assets**. Faites un clic droit sur le ZIP, choisissez **Extraire tout** et conservez le dossier obtenu.
2. Branchez le clavier par **câble USB**, en mode filaire. Dans le dossier extrait, ouvrez `panneau` et double-cliquez sur `GK600-Panel.bat`.
3. Gardez une connexion Internet au premier lancement. Le lanceur télécharge Python portable, ses bibliothèques et la sauvegarde de référence de l’écran, puis vérifie leurs empreintes SHA-256. Rien ne s’installe dans Windows.

Le panneau s’ouvre dans sa propre fenêtre avec le logo GK600 dans la barre des tâches. Il utilise Edge, ou Chrome si Edge est absent et que Chrome est votre navigateur par défaut. Sinon, il s’ouvre dans un onglet.

Pour un accès plus rapide, choisissez **Réglages → À propos → Créer un raccourci sur le Bureau**. Avec ce raccourci, la fenêtre noire reste réduite et se ferme seule quand vous quittez normalement le panneau.

> **Windows demande confirmation à chaque lancement ?** Les fichiers téléchargés peuvent garder la marque d’Internet. Après vérification du ZIP, faites une seule fois un clic droit sur `panneau/GK600-Panel.bat` → **Propriétés → Débloquer → OK** si la case apparaît.

**Windows Defender** a déjà signalé une archive de développement. Le ZIP de la release contient des scripts lisibles en clair et aucun fichier `.exe`. Comparez son empreinte SHA-256 à celle du fichier `SHA256SUMS.txt` de la même release. Si Defender le bloque, gardez la protection active et arrêtez-vous là.

<details>
<summary>Comment vérifier l’empreinte SHA-256 du ZIP ?</summary>

Ouvrez PowerShell dans le dossier du téléchargement. Exécutez la commande suivante et comparez toute l’empreinte avec la ligne de `GK600-Panel.zip` dans `SHA256SUMS.txt`. Si elles diffèrent, ne lancez pas le fichier.

```powershell
(Get-FileHash -Algorithm SHA256 -LiteralPath .\GK600-Panel.zip).Hash
```

</details>

## Mise à jour

**Gardez votre dossier actuel.** Le ZIP ne contient ni dossier racine ni `panneau/state/`. En collant son contenu dans le dossier existant, vous conservez vos profils, les noms de vos macros, vos thèmes et les GIF de la galerie. Les thèmes et les profils restent au format 1.

**Depuis la v1.1.3** — Fermez le panneau et téléchargez le nouveau `GK600-Panel.zip` dans [Releases](https://github.com/Iroamstaff/gk600-tft-gif-usb/releases). Ouvrez le ZIP, sélectionnez tout (`Ctrl + A`) et copiez (`Ctrl + C`). Collez (`Ctrl + V`) **directement dans `GK600-Panel-v1.1.3/`**, là où vous voyez déjà `panneau`. Choisissez **Remplacer les fichiers dans la destination**. Le dossier peut garder son ancien nom.

**Depuis une v2.x** — Quand une version est disponible, ouvrez **Réglages → À propos → Mettre à jour**. L’assistant vous guide en trois étapes.

1. Cliquez sur **Télécharger la mise à jour**. Votre navigateur récupère `GK600-Panel.zip`.
2. Cliquez sur **Ouvrir le dossier de destination**. Laissez ce dossier ouvert.
3. Une fois le téléchargement terminé, choisissez **Fermer le panneau avant d’extraire**. La fenêtre vous guide jusqu’au bout. Copiez tout le contenu du ZIP dans le dossier ouvert et choisissez **Remplacer les fichiers dans la destination**.

Relancez le panneau avec le raccourci ou `panneau/GK600-Panel.bat`. Vérifiez la version du panneau dans **Réglages → À propos**. Le panneau ne remplace jamais ses propres fichiers. Le firmware du clavier reste inchangé. Vous pouvez désactiver les avis de mise à jour dans **À propos**.

## Claviers pris en charge

Utilisez le **mode filaire USB**. Le mot demandé dépend de la langue du panneau. Sa saisie déverrouille l’action. L’envoi demande un clic supplémentaire.

| Clavier | Ce que le panneau autorise |
| --- | --- |
| GK600 TKL Wireless · `V1.04`, `V1.20`, `V1.22` | Commandes standard du clavier et de l’écran, sans mot de déverrouillage. |
| GK600 TKL Wireless · autre firmware | Écriture complète de l’écran non validée. Lisez l’avertissement et saisissez `RISQUE` (`RISK` en anglais) pour la déverrouiller. |
| GK600 Frieren Edition | GIF, éclairage et touches. Pour l’écran complet, saisissez `REMPLACER` (`REPLACE` en anglais). |
| Womier SK80 / SK80 PRO | GIF, éclairage et touches. Pour l’écran complet, saisissez `REMPLACER` (`REPLACE` en anglais). |
| AJAZZ AK820 / AK820 PRO | Refusés. L’écran et les commandes sont différents. |

> Sur les **GK600 Frieren Edition et Womier**, l’écriture complète remplace les menus et icônes d’origine par ceux du GK600 standard. La sauvegarde de référence ne permet pas de retrouver les visuels d’origine.

## Communauté et documentation

Retrouvez **Thèmes & GIFs**, **Profils clavier** et **Aide & firmwares** dans [GitHub Discussions](https://github.com/Iroamstaff/gk600-tft-gif-usb/discussions). Pour créer votre propre thème, ouvrez le [Kit Créateur](community-themes/creator-kit/).

[Guide du panneau](panneau/README.md) · [Référence technique](TECHNICAL.md) · [Historique](CHANGELOG.md)

Projet communautaire indépendant d’[Iroamstaff](https://github.com/Iroamstaff/gk600-tft-gif-usb), sans affiliation avec MSI. [Code sous MIT](LICENSE) · [Documentation et images sous CC BY 4.0](LICENSE-docs.md).
