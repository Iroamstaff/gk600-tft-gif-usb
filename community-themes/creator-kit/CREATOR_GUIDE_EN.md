# Create and share a GK600 theme

[Français](CREATOR_GUIDE_FR.md) · [Visual guide](reference/ZONES_FR_EN.png) · [Format 1 quick reference](FORMAT_1.md)

**A GIF or a startup animation without a theme** · A 160 × 96 `.gif` file is enough, without the workshop. Limits, test and submission are in [Submit your work](THEME_SUBMISSION.md).

**First run** · In the kit folder, open [ATELIER.html](ATELIER.html) in a recent Edge or Chrome and choose **EN → Try the full example → Download theme**. Test the ZIP in step 4. Look for “My first theme”. Select **Clear all** in the workshop before starting your own design.

## 1. Draw the home picture and menus

Duplicate [starter](starter/). Place the guide above the artwork at (0, 0), lock it and draw underneath. Save a layered master. Hide the guide before exporting at 1× as a non-interlaced RGB or RGBA PNG with 8 bits per channel.

| App | Placing a guide |
|---|---|
| GIMP | **File → Open as Layers** |
| Aseprite | Open the PNG, select all, copy and paste onto a new layer. |
| Krita | Drag the PNG into the document and insert it as a new layer. |
| Photoshop | Duplicate the PNG layer into your document and check its pixel dimensions. |

- **`home.png`** · 160 × 65, opaque. Keep detail away from the red battery and its orange margin on the [home guide](guides/guide_home_160x65.png). The ↓31 arrow points to the strip below, drawn in tile 00.
- **`atlas_en.png`** · 160 × 5,203. Place the [atlas overlay](guides/guide_atlas_zones.png). Replace the practice drawings and numbers using the [82-tile list](reference/tiles.csv). Draw both sets A and B. Fill 26 and 27 with the same solid contrasting colour.
- **`atlas_fr.png`** · optional. Duplicate the English atlas and translate the labels, keeping all tiles in place.

Centre each item 2 px above its red bar. The keyboard draws the bar. Check [Effects and Volume](reference/ATLAS.md).

**Gauges** · Open the [160 × 96 overlay](guides/guide_jauges_160x96.png). Copy the same header to all six brightness levels (28–33). Repeat for speed (34–39) with its own heading. Orange rows 0–39 stay on screen as you turn the dial. Keep numbers, shadows and bars inside the green box on rows 42–91. If the workshop shows a warning, fix the indicated pixel in the affected tile and reload the atlas.

## 2. Choose any optional features

| File | Format |
|---|---|
| `boot.gif` | Startup, 160 × 96, up to 72 slots |
| `screen.gif` | Loop, 160 × 96, up to 255 slots |
| `clock_day.png` and `clock_night.png` | Two opaque 160 × 96 backgrounds. Keep the [blue areas](guides/guide_clock_160x96.png) clear. Darken the night background and limit it to 16 colours after conversion. |

Use the [full-screen guide](guides/guide_full_160x96.png) and start with 60 ms per frame. A long pause may take several slots. The workshop counts slots and adds the time and date in Inter. [View sample inputs](options/).

## 3. Build the ZIP

Select **Choose artwork** and load the files named above. Enter an unused ID, public credit, version, English name and description. Add French text if you supplied a French atlas. Inspect the battery, menus and optional clock. Set clock colours under **Standby clock**.

Select **Download theme**. The workshop adds `theme.json`, the unmodified `map.json`, previews and any clock files. Keep your sources. Closing the tab clears the session.

**By hand** · To try the bilingual base with no options, compress the **seven files** inside `starter` into one ZIP. Name it `mon-atelier.gk600theme.zip`. Opening the ZIP should show `theme.json` at its root. For your own artwork, update [the manifest](theme.example.json) and both previews as described in the [quick reference](FORMAT_1.md).

## 4. Test with “Import a theme”

1. In the panel’s editor, **TFT screen → Themes → See the themes** opens the **Gallery**. Select **Import a theme**, then **Choose an archive**. In the older interface, use **Themes → Import a theme…**
2. Select your `.gk600theme.zip`. Check its name and options. If it would replace an existing theme, cancel and change the ID or back up the previous version first.
3. Choose **Install on this PC**. Find your theme under **On this PC** and inspect the previews. The clock requires compatible firmware. Local import is sufficient. No transfer to the keyboard is needed.

## 5. Submit the theme

- [ ] I checked both gauges from 0 to 100% and back. The headings stay fixed.
- [ ] All 82 tiles in each language are finished, with no guides or practice numbers showing. Small text is readable at 100%.
- [ ] The final ZIP passed local import. If I used **Export the theme** (**Export to share** in the older interface), I imported the resulting file again.
- [ ] My artwork is 100% original. I credited free fonts and included no logos, brands, protected characters, third-party artwork or manufacturer files.
- [ ] I share my work under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with my public credit.

At the bottom of the Gallery, select **Submit to the gallery**. Choose the type **Theme / Thème**, attach the tested ZIP and follow [the form field by field](THEME_SUBMISSION.md). Gallery publication follows review.
