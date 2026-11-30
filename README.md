# ReActor Face Cards

Browse your [ReActor](https://github.com/Gourieff/sd-webui-reactor-sfw) face models as **cards**, the same way you browse checkpoints and LoRAs.

If you keep a lot of face models (and maybe blend them so they don't look like real people), the "Choose Face Model" dropdown quickly turns into a list of names you no longer recognise. This extension adds a **Models Reactor** tab to Extra Networks with a picture of every face.

![Models Reactor tab](assets/screenshot_tab.png)

## Features

- **Models Reactor tab** next to Checkpoints / Lora. It only shows up when ReActor is installed.
- **Click a card** to select that face model in the ReActor panel of the same tab (txt2img or img2img). The source switches to "Face Model" and ReActor is enabled (this can be turned off in Settings). Your prompt is not touched.
- **Everything the checkpoint cards have:** folder tree, search, sorting, and the card editor with description, notes, star rating and **Replace preview** (use the image selected in the gallery).
- **Rename from the card editor:** the face model, its preview and its notes are renamed together, inside the same folder.
- **Previews made for you:** a face model stores no image. Press 🖼️ in the tab's toolbar and every face model without a preview gets one: the face is swapped onto a base portrait (with CodeFormer) and saved as `name.preview.png` next to the model.
- **New face models get their preview right away** when you build them in ReActor › Tools (Single or Blend).
- **Subfolders** inside `models/reactor/faces` are listed too.

ReActor itself is **not modified**. The extension hooks into ReActor's panel from the outside and reuses ReActor's own swap code to make the previews, so it works with the version you already have.

## Installation

1. In the WebUI, go to **Extensions › Install from URL**.
2. Paste the URL of this repository and press **Install**.
3. Restart the WebUI.

It needs [ReActor](https://github.com/Gourieff/sd-webui-reactor-sfw) installed, with its `inswapper_128.onnx` model. Tested with ReActor 0.7.1-b3 on a Forge Classic based WebUI (Gradio 4). Not tested on AUTOMATIC1111 yet.

## Usage

1. Open **Models Reactor** in the Extra Networks tabs.
2. The first time, press **🖼️** to make the missing previews. It takes a second or two per face.
3. Click a card: ReActor now uses that face.

Your own pictures always win over the generated ones: put a `name.png` / `.jpg` / `.webp` next to `name.safetensors`, or use **Replace preview** in the card editor.

## Renaming

Open the card editor (the tools icon on the card), type the new name and press **Rename**. If ReActor's dropdown still shows the old name, pick the face again from the cards.

![Card editor](assets/screenshot_editor.png)

## Settings

**Settings › ReActor Face Cards**

| Setting | Default | What it does |
|---|---|---|
| Base portrait for previews | bundled portrait | Path to the image the faces are swapped onto. Use one face looking at the camera. |
| Make a preview automatically… | on | Previews for face models built in ReActor › Tools. |
| Clicking a card also enables ReActor | on | Ticks ReActor's checkbox when you pick a face. |

## Notes

- **Subfolders and ReActor's 🔄 button:** stock ReActor only lists the top level of `faces/`. A face picked from a subfolder works, but if you press ReActor's own refresh button it drops out of the dropdown until you pick it again from the cards.
- **No face models yet?** With an empty `faces/` folder the tab shows "Nothing here" and has no refresh button (that is how every Extra Networks tab behaves). After building your first face model, press **Reload UI** at the bottom of the page.
- Previews show the face only. Hair, body and clothes always come from the base portrait, which is exactly what a face model changes.
- The bundled base portrait is an AI-generated image of a person who does not exist.

## Credits

Created by [**Diodonea**](https://github.com/Diodonea): the idea, the design and every decision about how it should work.

The code was written together with [Claude](https://claude.com/claude-code) (Anthropic), and the commits say so openly through their `Co-Authored-By` line.

Face swapping is done by [ReActor](https://github.com/Gourieff/sd-webui-reactor-sfw), which this extension builds on.

## License

[AGPL-3.0](LICENSE), the same license as ReActor, whose code this extension uses to make the previews.
