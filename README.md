<p align="center"><strong>English</strong> · <a href="README.fr.md" lang="fr">Français</a></p>

<h1 align="center"><img src="images/icon.png" width="56" height="56" align="absmiddle" alt=""> GK600 Panel</h1>

<p align="center">
  <strong>Control your MSI Forge GK600 TKL Wireless without MSI software.</strong><br>
  Free, portable and local on Windows. No account, cloud sync or telemetry.
</p>

<p align="center">
  <a href="https://github.com/Iroamstaff/gk600-tft-gif-usb/releases"><img src="images/badge-version.svg" alt="v2.0.0"></a>
  <img src="images/badge-windows.svg" alt="Windows 10/11">
  <a href="LICENSE"><img src="images/badge-mit.svg" alt="Code under MIT"></a>
  <a href="LICENSE-docs.md"><img src="images/badge-cc-by.svg" alt="Documentation and images under CC BY 4.0"></a>
</p>

<p align="center">
  <strong><a href="https://github.com/Iroamstaff/gk600-tft-gif-usb/releases/latest/download/GK600-Panel.zip">Download GK600-Panel.zip</a></strong> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#updating">Update</a> ·
  <a href="#supported-keyboards">Supported keyboards</a>
</p>

![GK600 Panel Editor with the Plein large theme, its sailboat on the TFT and the standby clock controls](images/v2-editor.png)

<p align="center"><sub>Open Water (Plein large) in the French interface. V1.17 is the keyboard firmware. The panel is available in English and French.</sub></p>

## A tour of the panel

### 1 · Preview the TFT before you send

Pick a theme, add a home picture and a startup animation, then select **Review draft**. Send all three together with a single keyboard restart. The standby clock joins the same transfer if your keyboard has the required firmware, which is not included. An optional GIF goes first in a separate transfer.

![Three photographs of a GK600 showing the home screen, the settings menu and the standby clock](images/v2-tft.jpg)

<p align="center"><sub>On a real GK600, from left to right — home screen, settings and standby clock.</sub></p>

The [community gallery](community-themes/) opens with 11 creations — **4 themes, 4 GIFs and 3 startup animations**. Open **Community** to fetch the list from GitHub and filter by type. Loading an item keeps a copy on this PC. You decide when to send it.

![Local gallery with six built-in themes and four community themes, with Plein large selected](images/v2-themes.png)

<details>
<summary>See the Community filters and watch a startup preview</summary>

![The Community tab with GIF, Startup and Themes filters and the current draft on the right](images/v2-gallery.png)

**Into Orbit** (Mise en orbite) in the Editor. Excerpt from a screen recording.

![Startup preview with a moving timeline and the TFT showing the Earth from orbit](images/v2-startup.gif)

</details>

**Garbled menus?** In **Settings → Maintenance → Repair screen**, preview the standard GK600 backup before restoring the menus, icons, home picture and startup animation. Your GIF stays in place. Check [your model](#supported-keyboards) first.

### 2 · Paint the keys

Choose one of [**20 RGB effects**](images/v2-effects.png) or drag the brush across several keys. One `Ctrl + Z` undoes the whole stroke. Each square shows the LED colour. The orange outline and underline mark the selected key.

![Per-key RGB painting with a purple-to-blue gradient and an orange brush on J](images/v2-rgb.png)

### 3 · Give a key a second action

Remap a key on the main layer or the [Fn layer](images/v2-keys-fn.png). In **Macros**, record a sequence, adjust the delays and choose **Simulate** to check the timing without pressing any keys.

All **100 slots** share **3,008 bytes / 48 packets**. Before deletion, the panel checks both layers and warns you about keys that still use the macro, including assignments in drafts.

![Macro editor with the three capacity meters and the six events of a recorded shortcut](images/v2-macros.png)

### 4 · Keep profiles on this PC

Press `Ctrl + S` to save a **format 1 JSON profile**. This shortcut is unavailable while recording keystrokes. Profiles and automatic backups appear together. Choose **Open as draft** to review changes before applying them. A backup can be partial. TFT media stay separate.

![Profiles with automatic backups, six keyboard settings groups and the Open as draft button](images/v2-profiles.png)

## Quick start

1. Open [Releases](https://github.com/Iroamstaff/gk600-tft-gif-usb/releases) and download **GK600-Panel.zip** under **Assets**. Right-click the ZIP, choose **Extract All** and keep the extracted folder.
2. Connect the keyboard by **USB cable** and select wired mode. In the extracted folder, open `panneau` and double-click `GK600-Panel.bat`.
3. Stay online for the first launch. The launcher downloads portable Python, its libraries and the reference screen backup, then checks their SHA-256 hashes. Nothing is installed in Windows.

The panel opens in its own window with the GK600 icon on the taskbar. It uses Edge, or Chrome if Edge is unavailable and Chrome is the default. Otherwise it opens in a browser tab.

For quicker access, choose **Settings → About → Create a desktop shortcut**. When you use the shortcut, the black console window stays minimised and closes with the panel on a normal exit.

> **Windows asks every time?** Downloaded files can keep an Internet mark. After checking the ZIP, right-click `panneau/GK600-Panel.bat` → **Properties → Unblock → OK** once, if the option appears.

**Windows Defender** flagged a development ZIP during testing. The release ZIP contains plain-text scripts and no `.exe` files. Compare the ZIP’s SHA-256 with `SHA256SUMS.txt` on the same release. If Defender blocks it, leave protection on and stop.

<details>
<summary>How to check the ZIP’s SHA-256</summary>

Open PowerShell in the folder containing the download. Run the following command and compare the entire hash with the line for `GK600-Panel.zip` in `SHA256SUMS.txt`. If they differ, do not run the file.

```powershell
(Get-FileHash -Algorithm SHA256 -LiteralPath .\GK600-Panel.zip).Hash
```

</details>

## Updating

**Keep your existing folder.** The ZIP has no enclosing folder and contains no `panneau/state/`. Copying its contents into the existing folder preserves your profiles, macro names, themes and gallery GIFs. Themes and profiles still use format 1.

**From v1.1.3** — Close the panel and download the new `GK600-Panel.zip` from [Releases](https://github.com/Iroamstaff/gk600-tft-gif-usb/releases). Open the ZIP, select everything (`Ctrl + A`) and copy (`Ctrl + C`). Paste (`Ctrl + V`) **directly into `GK600-Panel-v1.1.3/`**, where you already see `panneau`. Choose **Replace the files in the destination**. The folder can keep its old name.

**From v2.x** — When a new release is available, choose **Settings → About → Update**. The update wizard guides you through three steps.

1. Choose **Download the update**. Your browser downloads `GK600-Panel.zip`.
2. Choose **Open the destination folder**. Leave that folder open.
3. Once the download finishes, choose **Close the panel before extracting**. Follow the remaining instructions in the window. Copy everything inside the ZIP into the open folder and choose **Replace the files in the destination**.

Relaunch with your shortcut or `panneau/GK600-Panel.bat`. Check the panel version under **Settings → About**. The panel never replaces its own files. Updating it leaves the keyboard firmware unchanged. You can turn off release notices in **About**.

## Supported keyboards

Use **wired USB**. Use the word shown in your interface language. Typing a word only unlocks the action. Sending requires a separate click.

| Keyboard | What the panel allows |
| --- | --- |
| GK600 TKL Wireless · `V1.04`, `V1.20`, `V1.22` | Standard keyboard and screen controls. No unlock word required. |
| GK600 TKL Wireless · other firmware | Full screen writes are unverified. Read the warning and type `RISK` (`RISQUE` in French) to unlock them. |
| GK600 Frieren Edition | GIFs, lighting and keys. Full screen writes require `REPLACE` (`REMPLACER` in French). |
| Womier SK80 / SK80 PRO | GIFs, lighting and keys. Full screen writes require `REPLACE` (`REMPLACER` in French). |
| AJAZZ AK820 / AK820 PRO | Refused. The display and commands differ. |

> On the **Frieren Edition and Womier keyboards**, a full screen write replaces the original menus and icons with standard GK600 artwork. The reference backup cannot restore the originals.

## Community and documentation

Join [GitHub Discussions](https://github.com/Iroamstaff/gk600-tft-gif-usb/discussions) for **Thèmes & GIFs** (screen creations), **Profils clavier** (keyboard profiles) and **Aide & firmwares** (help and firmware). Use the [Creator Kit](community-themes/creator-kit/) to make your own theme.

[Panel guide](panneau/README.md) · [Technical reference](TECHNICAL.md) · [Changelog](CHANGELOG.md)

Independent community project by [Iroamstaff](https://github.com/Iroamstaff/gk600-tft-gif-usb), unaffiliated with MSI. [MIT code](LICENSE) · [CC BY 4.0 documentation and images](LICENSE-docs.md).
