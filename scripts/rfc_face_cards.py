# Copyright (C) 2026 Diodonea. Licensed under AGPL-3.0 (see LICENSE).
"""ReActor Face Cards: browse ReActor face models as cards, like checkpoints.

Adds a "Models Reactor" tab to Extra Networks (next to Checkpoints / Lora) when the ReActor extension is installed.
Clicking a card selects that face model in the ReActor panel of the same tab (txt2img / img2img).
ReActor itself is never modified: this extension hooks into its components and reuses its swap code.
"""
import html
import importlib
import inspect
import json
import os

import gradio as gr

from modules import paths, script_callbacks, shared, ui_extra_networks, ui_extra_networks_user_metadata

EXT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLED_BASE = os.path.join(EXT_DIR, "assets", "base_portrait.png")
PAGE_TITLE = "Models Reactor"
RATING_CHOICES = [("Not rated", 0), ("★", 1), ("★★", 2), ("★★★", 3), ("★★★★", 4), ("★★★★★", 5)]
PREVIEW_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".preview.png", ".preview.jpg", ".preview.jpeg", ".preview.webp")
LOG = "[ReActor Face Cards]"
# files that travel with a face model when it is renamed
COMPANION_EXTS = (".json", ".txt", ".description.txt", ".png", ".jpg", ".jpeg", ".webp",
                  ".preview.png", ".preview.jpg", ".preview.jpeg", ".preview.webp")
BAD_CHARS = "<>:\"/\\|?*"


# ---------------------------------------------------------------- ReActor access

def reactor_module(name: str):
    """ReActor's own module (scripts.reactor_*), or None if ReActor is not installed."""
    try:
        return importlib.import_module(f"scripts.{name}")
    except Exception:  # noqa: BLE001
        return None


def reactor_installed() -> bool:
    return reactor_module("reactor_globals") is not None


def faces_dir() -> str:
    g = reactor_module("reactor_globals")
    if g is not None and getattr(g, "FACE_MODELS_PATH", None):
        return g.FACE_MODELS_PATH
    return os.path.join(paths.models_path, "reactor", "faces")


def list_face_models() -> list[str]:
    """Every .safetensors under faces/ (subfolders included), sorted."""
    root = faces_dir()
    found = []
    for dirpath, _, files in os.walk(root):
        for f in files:
            if f.lower().endswith(".safetensors"):
                found.append(os.path.join(dirpath, f))
    return sorted(found, key=str.lower)


def rel_name(path: str) -> str:
    """Value for ReActor's "Choose Face Model" dropdown: path relative to faces/, with forward slashes."""
    return os.path.relpath(path, faces_dir()).replace(os.sep, "/")


def dropdown_choices() -> list[str]:
    return ["None"] + [rel_name(p) for p in list_face_models()]


def stem(rel: str) -> str:
    return rel[: -len(".safetensors")] if rel.lower().endswith(".safetensors") else rel


def find_preview_file(rel: str):
    base = os.path.join(faces_dir(), stem(rel))
    for ext in PREVIEW_EXTS:
        if os.path.isfile(base + ext):
            return base + ext
    return None


# ---------------------------------------------------------------- previews

def base_portrait() -> str:
    custom = (getattr(shared.opts, "rfc_base_portrait", "") or "").strip().strip('"')
    return custom if custom and os.path.isfile(custom) else BUNDLED_BASE


def _crop_face(img, analyze_faces):
    """2:3 crop around the biggest face so it fills the card."""
    try:
        import numpy as np

        faces = analyze_faces(np.ascontiguousarray(np.array(img)[:, :, ::-1]))  # insightface wants BGR
        if not faces:
            return img
        x1, y1, x2, y2 = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])).bbox
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        h = min((y2 - y1) * 2.2, img.height)
        w = min(h * 2 / 3, img.width)
        h = w * 3 / 2
        left = min(max(cx - w / 2, 0), img.width - w)
        top = min(max(cy - h * 0.45, 0), img.height - h)
        return img.crop((int(left), int(top), int(left + w), int(top + h)))
    except Exception as e:  # noqa: BLE001
        print(f"{LOG} crop failed: {e}")
        return img


def make_preview(rel: str) -> bool:
    """Swap the face model onto the base portrait and save `<face>.preview.png`. False if it could not."""
    from PIL import Image

    sw = reactor_module("reactor_swapper")
    g = reactor_module("reactor_globals")
    if sw is None or g is None:
        return False
    swapper = os.path.join(g.SWAPPER_MODELS_PATH, "inswapper_128.onnx")
    if not os.path.isfile(swapper):
        print(f"{LOG} inswapper_128.onnx not found in {g.SWAPPER_MODELS_PATH}")
        return False

    restorer = next((r for r in shared.face_restorers if r.name() == "CodeFormer"), None)
    enh = sw.EnhancementOptions(do_restore_first=True, scale=1, upscaler=None, face_restorer=restorer, restorer_visibility=1.0, codeformer_weight=0.5)
    kwargs = dict(
        model=swapper, source_faces_index=[0], faces_index=[0], enhancement_options=enh,
        source_hash_check=False, target_hash_check=False, device=getattr(g, "DEVICE", "CPU"),
        select_source=1, face_model=rel,
    )
    if hasattr(sw, "DetectionOptions"):
        kwargs["detection_options"] = sw.DetectionOptions(det_thresh=0.5, det_maxnum=0)
    accepted = inspect.signature(sw.swap_face).parameters
    kwargs = {k: v for k, v in kwargs.items() if k in accepted}  # different ReActor versions, different arguments

    base = Image.open(base_portrait()).convert("RGB")
    result = sw.swap_face(None, base, **kwargs)
    img, swapped = (result[0], result[2]) if isinstance(result, tuple) and len(result) >= 3 else (result, 1)
    if not swapped or img is None:
        return False
    img = _crop_face(img, sw.analyze_faces) if hasattr(sw, "analyze_faces") else img
    img.thumbnail((512, 1024))
    img.save(os.path.join(faces_dir(), stem(rel) + ".preview.png"))
    return True


def make_previews(only_missing: bool, names=None) -> dict:
    done, failed = [], []
    for path in list_face_models():
        rel = rel_name(path)
        if names and rel not in names:
            continue
        if only_missing and find_preview_file(rel):
            continue
        try:
            (done if make_preview(rel) else failed).append(rel)
        except Exception as e:  # noqa: BLE001
            print(f"{LOG} preview of {rel} failed: {e}")
            failed.append(rel)
    print(f"{LOG} previews made: {len(done)}, failed: {len(failed)}")
    return {"done": done, "failed": failed}


def patch_save_face_model():
    """New face models built in ReActor > Tools get their preview right away (wraps ReActor's save function)."""
    sw = reactor_module("reactor_swapper")
    if sw is None or not hasattr(sw, "save_face_model") or getattr(sw.save_face_model, "_rfc", False):
        return
    original = sw.save_face_model

    def save_face_model(face, filename, *args, **kwargs):
        result = original(face, filename, *args, **kwargs)
        if getattr(shared.opts, "rfc_auto_preview", True):
            try:
                rel = rel_name(os.path.abspath(filename))
                if not rel.startswith("..") and make_preview(rel):
                    print(f"{LOG} preview made for {rel}")
            except Exception as e:  # noqa: BLE001
                print(f"{LOG} auto preview failed: {e}")
        return result

    save_face_model._rfc = True
    sw.save_face_model = save_face_model


def rename_face_model(filename: str, new_name: str) -> str:
    """Rename `face.safetensors` and its companion files (previews, metadata) inside the same folder."""
    new_name = (new_name or "").strip()
    if new_name.lower().endswith(".safetensors"):
        new_name = new_name[: -len(".safetensors")].strip()
    if not new_name or any(c in BAD_CHARS for c in new_name) or new_name.strip(". ") != new_name:
        return f"Invalid name. Do not use {html.escape(BAD_CHARS)} or leading/trailing dots and spaces."
    folder, old_file = os.path.split(filename)
    old = os.path.splitext(old_file)[0]
    if new_name == old:
        return "That is the same name."
    if os.path.exists(os.path.join(folder, new_name + ".safetensors")):
        return f"“{html.escape(new_name)}” already exists in that folder."
    moves = [(filename, os.path.join(folder, new_name + ".safetensors"))]
    for ext in COMPANION_EXTS:
        src = os.path.join(folder, old + ext)
        if os.path.isfile(src):
            moves.append((src, os.path.join(folder, new_name + ext)))
    done = []
    try:
        for src, dst in moves:
            os.rename(src, dst)
            done.append((src, dst))
    except OSError as e:  # undo, so the face model is never left half renamed
        for src, dst in reversed(done):
            try:
                os.rename(dst, src)
            except OSError:
                pass
        return f"Could not rename: {html.escape(str(e))}"
    print(f"{LOG} renamed {old} -> {new_name} ({len(done)} files)")
    return f"Renamed to “{html.escape(new_name)}”."


# ---------------------------------------------------------------- Extra Networks page

class FaceModelMetadataEditor(ui_extra_networks_user_metadata.UserMetadataEditor):
    def __init__(self, ui, tabname, page):
        super().__init__(ui, tabname, page)
        self.edit_rating = None

    def create_editor(self):
        self.create_default_editor_elems()
        self.edit_notes = gr.TextArea(label="Notes", lines=3, max_lines=8)
        self.edit_rating = gr.Radio(choices=RATING_CHOICES, value=0, label="Rating", interactive=True)
        # rename the face model (with its preview and metadata); then the editor closes and the tab refreshes
        with gr.Row(equal_height=True):
            self.edit_new_name = gr.Textbox(label="New name", placeholder="without .safetensors; stays in its folder", scale=4)
            self.button_rename = gr.Button("Rename", scale=1)
        self.rename_status = gr.HTML()
        self.create_default_buttons()

        viewed = [self.edit_name, self.edit_description, self.html_filedata, self.html_preview, self.edit_notes, self.edit_rating]
        self.button_edit.click(fn=self.put_values_into_components, inputs=[self.edit_name_input], outputs=viewed).then(fn=lambda: gr.update(visible=True), inputs=[], outputs=[self.box])
        self.setup_save_handler(self.button_save, self.save_face, [self.edit_description, self.edit_notes, self.edit_rating])

        refresh_js = (
            "function(msg){ if (msg && msg.startsWith('Renamed')) { closePopup(); "
            f"extraNetworksControlRefreshOnClick(null, {json.dumps(self.tabname)}, {json.dumps(self.page.extra_networks_tabname)}); }} return []; }}"
        )
        self.button_rename.click(fn=self.rename, inputs=[self.edit_name_input, self.edit_new_name], outputs=[self.rename_status]).then(
            fn=None, _js=refresh_js, inputs=[self.rename_status]
        )
        self.button_edit.click(fn=lambda: ("", ""), outputs=[self.edit_new_name, self.rename_status])

    def rename(self, name, new_name):
        filename = self.page.items.get(name, {}).get("filename")
        if not filename or not os.path.isfile(filename):
            return "Face model file not found; refresh the tab."
        return rename_face_model(filename, new_name)

    def put_values_into_components(self, name):
        meta = self.get_user_metadata(name)
        values = super().put_values_into_components(name)
        try:
            rating = max(0, min(5, int(meta.get("rating", 0) or 0)))
        except (TypeError, ValueError):
            rating = 0
        return [*values[0:5], rating]

    def save_face(self, name, desc, notes, rating=0):
        meta = self.get_user_metadata(name)
        meta.update({"description": str(desc), "notes": str(notes), "rating": int(rating or 0)})
        self.write_user_metadata(name, meta)


class ExtraNetworksPageFaceModels(ui_extra_networks.ExtraNetworksPage):
    def __init__(self):
        super().__init__(PAGE_TITLE)
        self.allow_prompt = False
        self.files: dict[str, str] = {}

        # "Make missing previews" button in the tab's toolbar, right before the refresh button
        marker = '<div id="{tabname}_{extra_networks_tabname}_extra_refresh"'
        btn = ('<div id="{tabname}_rfc_previews" class="rfc-previews-btn" title="Make missing previews '
               '(face model swapped onto the base portrait)" onclick="rfcMakePreviews(event, \'{tabname}\');">🖼️</div>\n        ')
        if marker in self.pane_tpl:
            self.pane_tpl = self.pane_tpl.replace(marker, btn + marker, 1)

    def scan(self):
        files, seen = {}, set()
        for path in list_face_models():
            name = os.path.splitext(os.path.basename(path))[0]
            if name in seen:  # same name in another folder
                name = f"{name} ({os.path.dirname(rel_name(path))})"
            seen.add(name)
            files[name] = path
        self.files = files

    def refresh(self):
        self.scan()

    def create_item(self, name, index=None, enable_filter=True):
        if name not in self.files:
            self.scan()
        filename = self.files.get(name)
        if filename is None:
            return None
        path = os.path.splitext(filename)[0]
        item = {
            "name": name,
            "filename": filename,
            "shorthash": None,
            "preview": self.find_preview(path),
            "description": self.find_description(path),
            "search_terms": [self.search_terms_from_path(filename)],
            "local_preview": f"{path}.{shared.opts.samples_format}",
            "sort_keys": {"default": index, **self.get_sort_keys(filename)},
            "face_model": rel_name(filename),
        }
        self.read_user_metadata(item)
        return item

    def list_items(self):
        self.scan()
        for index, name in enumerate(list(self.files)):
            item = self.create_item(name, index)
            if item is not None:
                yield item

    def create_item_html(self, tabname, item, template=None):
        item["onclick"] = html.escape(f"return rfcPickFace(event, {json.dumps(tabname)}, {json.dumps(item['face_model'])});")
        return super().create_item_html(tabname, item, template)

    def allowed_directories_for_previews(self):
        return [faces_dir()]

    def create_user_metadata_editor(self, ui, tabname):
        return FaceModelMetadataEditor(ui, tabname, self)


# ---------------------------------------------------------------- hooking into ReActor's panel

_state = {"tab": None, "hooked": set()}


def on_after_component(component, **kwargs):
    elem_id = kwargs.get("elem_id") or ""
    for tab in ("txt2img", "img2img", "extras"):
        if elem_id.startswith(tab + "_"):
            _state["tab"] = tab
    tab = _state["tab"]
    if kwargs.get("label") != "Choose Face Model" or tab not in ("txt2img", "img2img") or tab in _state["hooked"]:
        return
    _state["hooked"].add(tab)

    # Hidden box (kept in the page by CSS) that receives the card clicks; it sits right next to ReActor's dropdown.
    pick = gr.Textbox(elem_id=f"{tab}_rfc_pick", elem_classes=["rfc-hidden"], show_label=False, container=False)

    def on_pick(value):
        rel = (value or "").split("\u0001")[0]
        choices = dropdown_choices()
        if rel not in choices:
            print(f"{LOG} face model not found: {rel}")
            return gr.update()
        return gr.update(choices=choices, value=rel)

    pick.input(on_pick, inputs=[pick], outputs=[component], show_progress="hidden")


def on_before_ui():
    _state["tab"], _state["hooked"] = None, set()
    if not reactor_installed():
        print(f"{LOG} ReActor not found: the {PAGE_TITLE} tab is disabled.")
        return
    patch_save_face_model()
    ui_extra_networks.register_page(ExtraNetworksPageFaceModels())


def on_ui_settings():
    section = ("reactor_face_cards", "ReActor Face Cards")
    shared.opts.add_option("rfc_base_portrait", shared.OptionInfo(
        "", "Base portrait for previews (image path; empty = bundled portrait)", section=section,
    ).info("one face, looking at the camera"))
    shared.opts.add_option("rfc_auto_preview", shared.OptionInfo(
        True, "Make a preview automatically when a face model is built in ReActor > Tools", gr.Checkbox, section=section,
    ))
    shared.opts.add_option("rfc_enable_reactor_on_click", shared.OptionInfo(
        True, "Clicking a card also enables ReActor", gr.Checkbox, section=section,
    ))


def on_app_started(_demo, app):
    from fastapi import Body

    @app.post("/reactor-face-cards/previews")
    def previews(only_missing: bool = Body(True), names: list[str] = Body(None)):
        """Make previews: every face model without one, or only `names` (paths relative to faces/)."""
        if not reactor_installed():
            return {"done": [], "failed": [], "error": "ReActor not found"}
        return make_previews(only_missing, names)


script_callbacks.on_before_ui(on_before_ui)
script_callbacks.on_after_component(on_after_component)
script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_app_started(on_app_started)
