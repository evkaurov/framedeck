# FrameDeck

**A layer timeline for Cinema 4D that feels like the one in After Effects.**

[Русская инструкция](README.ru.md) · [Download](https://github.com/evkaurov/framedeck/releases/latest) · [How it differs from After Effects](docs/after-effects.md)

![FrameDeck docked under the Cinema 4D viewport](docs/images/cinema.png)

FrameDeck is a dockable panel. Every object in the scene is a layer with a colored bar. You drag bars to move animation in time, trim them to hide and show objects, twirl layers open to see their properties and keys, and shape easing in a graph editor. The panel reads and writes native Cinema 4D keys, visibility tracks and markers, so your scenes stay normal scenes.

![Playback, moving and extending a layer, label colors, key types and editing a curve](docs/images/demo.webp)

## What it does

- **Layer bars.** Move an object together with its keys. Trim the start or the end to set when it is visible.
- **Properties.** `P`, `S`, `R`, `T` and `U` open Position, Scale, Rotation, visibility and animated properties, as in After Effects.
- **Easing.** Easy Ease on `F9`, eight one-click presets, a value graph and a speed graph.
- **Markers, work area, solo, lock, shy, search, parenting** and drag-and-drop hierarchy.
- **Two color modes.** Colors from the Cinema 4D Layer Manager, or After Effects style labels.
- **Full undo.** Each action is one step for `Ctrl+Z`.

## Requirements

- Cinema 4D 2027. Tested on version 2027.0.0.
- Windows 11. The plugin is plain Python, so it may work on macOS, but nobody has tested it there.

## Install

1. Download [FrameDeck.zip](https://github.com/evkaurov/framedeck/releases/latest/download/FrameDeck.zip) and unpack it. The link always gives the latest version.
2. In Cinema 4D choose **Edit → Preferences** and click **Open Preferences Folder** at the bottom of the window.
3. Open the `plugins` folder there. Create it if it does not exist.
4. Copy the `FrameDeck` folder from the archive into `plugins`. You should get `plugins/FrameDeck/FrameDeck.pyp`.
5. Restart Cinema 4D and choose **Extensions → FrameDeck**.

**Shortcut for Windows.** Instead of steps 2–4, close Cinema 4D and double-click `install.cmd` from the unpacked archive. Windows may warn about a file from the internet. In that case click **More info → Run anyway**.

**Dock the panel.** Drag it by the three-line handle in its top left corner and drop it under the viewport. To keep it there, choose **Window → Customization → Save as Startup Layout**.

**Update.** Close Cinema 4D and install the new version over the old one.

**Uninstall.** Delete the `plugins/FrameDeck` folder. Keys, visibility and markers stay in your scenes.

## Five-minute tour

Open [FrameDeck-Demo.c4d](examples/FrameDeck-Demo.c4d) to follow along. It is in the archive too.

> Click a layer in the panel first. Shortcuts work only while the panel has focus.

1. Click **Ball** and press `U`. Its animated properties and keys open.
2. Drag the middle of the bar. The object moves in time with all its keys.
3. Drag the end of the bar. Outside the bar the object is hidden in the viewport and in the render.
4. Draw a frame around a few keys and press `F9`. They get Easy Ease.
5. Press `Shift+F3` to open the graph editor, then drag keys and handles. Press it again to go back.
6. Press `Ctrl+Z` to undo any of it.

## The panel

![The panel with numbered parts](docs/images/overview.png)

| | Part | What you can do |
|---|---|---|
| 1 | Current time | Click to type, drag to scrub, `Ctrl`+click to switch between timecode and frames |
| 2 | Search | Filter by object name, object type or property |
| 3 | Buttons | Hide shy layers, snapping, graph editor, panel menu |
| 4 | Markers | Drag to move. Right-click to rename or delete |
| 5 | Visible range | Drag the bar to scroll, drag its ends to zoom |
| 6 | Work area | Drag the ends or the whole bar. This is the Cinema 4D preview range |
| 7 | Video, solo, lock | Hide an object, show it alone, protect it from edits in the panel |
| 8 | Color | Click to change the layer or the label |
| 9 | Keys of a property | Jump to the previous or next key, add or remove a key. The stopwatch turns animation on and off |
| 10 | Layer bar | Drag to move, drag an end to trim |
| 11 | Keys | Drag to move. Right-click for interpolation, time reverse and stretch |
| 12 | Play, add marker | `Space` also starts and stops playback |
| 13 | Time zoom | Drag the ring. The frame button shows the whole range |
| 14 | Easing presets | Select keys and click. Hover to see the name |

On the right of each name there are three more switches: **shy**, **collapse children** and **generator or deformer on/off**.

## Everyday tasks

### Go to a time

Click the time in the top left corner and type a frame number, a timecode such as `0:00:01:00`, or an offset such as `+10`. `Enter` applies, `Esc` cancels. A plain number always means a frame.

`Ctrl`+click on the time switches the panel and the ruler between timecode and frames.

![The same moment as timecode and as frames](docs/images/time.png)

### Show and hide objects in time

The bar shows when an object is visible. Drag its ends, or right-click the name and choose **Hide from Current Frame** or **Show from Current Frame**. An object can appear several times, so its bar can have several parts.

FrameDeck writes ordinary Cinema 4D visibility keys, for the editor and for the renderer.

### Change values

Drag a blue number, or click it and type. `Ctrl` makes dragging slower, `Shift` faster. The chain next to Scale links the axes.

To animate something else, such as a radius or a focal length, right-click the object name and choose **Add Animated Property…**.

### Shape the easing

![The value graph with handles](docs/images/graph.png)

Select two neighboring keys and click a preset at the bottom: Ease In, Ease In Quick, Ease Out, Ease Out Quick, Ease In-Out, Ease Out-In, Linear or Hold.

For fine control press `Shift+F3`. Handles are edited in the value graph. Click the name of the graph in the bottom right corner to see the speed graph.

### Reorder and parent

Drag an object by its name. A white line shows where it will land. Drop it onto another name to make it a child. Hold `Ctrl` before you drag to make a copy. The world position at the current frame is kept.

### Choose the colors

![Both color modes](docs/images/colors.png)

Pick a mode in the panel menu. Switching never changes the scene.

- **Cinema 4D Layers.** The color comes from the layer in the Layer Manager. Click the swatch to assign another existing layer. New layers are created in the Layer Manager.
- **After Effects Labels.** Each object type has its own color, and you can give any object another one. Labels are saved in the scene.

### Switch the language

The panel speaks English. For Russian tooltips and messages choose **Русские подсказки** in the panel menu.

## Shortcuts

| Keys | Action |
|---|---|
| **Properties** | |
| `P` `S` `R` `T` | Position, Scale, Rotation, visibility from the Display Tag |
| `A` | Frozen Position, if it has keys |
| `Shift` + the same letter | Add or remove the property row |
| `Alt+Shift` + the same letter | Add or remove a key at the current frame |
| `U`, `U` `U` | Animated properties, changed properties |
| **Layers** | |
| `I` `O` | Go to the start or the end of the layer |
| `[` `]` | Move the start or the end of the layer to the current frame |
| `Alt+[` `Alt+]` | Trim the start or the end |
| `Alt+Page Up` `Alt+Page Down` | Move the layer by one frame. Add `Shift` for ten |
| `Ctrl+D` | Duplicate |
| `Ctrl+Shift+D` | Split the layer at the current frame |
| `Ctrl+Alt+Shift+Y` | New null |
| `Enter` | Rename |
| `Ctrl+↑` `Ctrl+↓` | Select the layer above or below |
| **Keys** | |
| `F9`, `Shift+F9`, `Ctrl+Shift+F9` | Easy Ease, Ease In, Ease Out |
| `Ctrl+Alt+H` | Hold on and off |
| `Ctrl`+click a key | Linear |
| `Ctrl+Alt`+click a key | Hold |
| `Alt+←` `Alt+→` | Move keys by one frame. Add `Shift` for ten |
| `Ctrl+C` `Ctrl+X` `Ctrl+V` | Copy, cut, paste keys at the current frame |
| `Ctrl+Alt+A` | Select all visible keys |
| `Delete` | Delete the selected keys. If no keys are selected, delete the objects |
| `Shift+F3` | Graph editor |
| **Time** | |
| `Space` | Play and stop |
| `Page Up` `Page Down` | One frame back or forward. Add `Shift` for ten |
| `J` `K` | Previous or next key or marker |
| `Home` `End` | Scene start and end. Add `Shift` for the work area |
| `Alt+Shift+J` | Type a time |
| `B` `N` | Work area start and end |
| `Ctrl+Alt+B` | Work area from the selected layers |
| `Shift+0…9`, `0…9` | Set a numbered marker, go to it |
| **View** | |
| `=` `−`, `Alt`+wheel | Time zoom |
| `Shift`+wheel, middle button | Scroll in time |
| `D` | Center the current frame |
| `Shift+;` | Whole range and back |
| `Ctrl+F` | Search |

The panel menu has a short version: **Keyboard Shortcuts**.

## Good to know

- **Turn solo off before you save.** Solo really hides the other objects. Use **Clear All Solo** in the panel menu.
- **Moving a bar moves the keys of the object and its tags.** Children, simulations, caches, sound and materials stay where they are. Select several objects to move them together.
- **Not tested** with Redshift, third-party renderers, Takes, complex rigs and dynamics. Try a copy of such a project first.
- There is no audio waveform, no track mattes, no blending modes and no expressions. The full list is in [How it differs from After Effects](docs/after-effects.md).

## If something is wrong

| Problem | What to try |
|---|---|
| No FrameDeck in the Extensions menu | Check that the path is `plugins/FrameDeck/FrameDeck.pyp`, without a second `FrameDeck` folder inside. Restart Cinema 4D |
| Shortcuts do nothing | Click a layer in the panel. Check that the search field is closed with `Esc` |
| All bars are gray | The objects have no layer in the Layer Manager. Assign layers or switch to **Colors: After Effects Labels** |
| An object cannot be edited in the panel | Its lock is on. Use **Unlock All Layers** in the panel menu |
| An object is missing from the list | It may be shy, or the search field is not empty |

Found a bug? [Open an issue](https://github.com/evkaurov/framedeck/issues) and add your Cinema 4D version, the steps and a screenshot. Errors are also printed to **Extensions → Console**.

## For developers

The plugin is in [FrameDeck](FrameDeck) and needs no build. To run the tests, open [tests/run_tests.py](tests/run_tests.py) in the Cinema 4D Script Manager and execute it.

## License

[MIT](LICENSE). Made by [Eugene Kaurov](https://kaurov.net).

FrameDeck is an independent project. It is not affiliated with Adobe or Maxon. After Effects is a trademark of Adobe, Cinema 4D is a trademark of Maxon.
