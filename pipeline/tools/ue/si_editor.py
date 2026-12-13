"""Helpers that run INSIDE the Unreal Editor's Python (imported by scripts sent through the editor MCP).

Everything here is editor-time tooling: creating assets, Blueprint components, widget trees, level actors.
Runtime logic lives in Blueprints (see the storytelling template), never here.
"""
import json
import unreal

EAL = unreal.EditorAssetLibrary


# ----------------------------------------------------------------------------- assets
def exists(path):
    return EAL.does_asset_exist(path)


def load(path):
    a = unreal.load_asset(path)
    if a is None:
        raise RuntimeError("asset not found: %s" % path)
    return a


def save(asset_or_path):
    if isinstance(asset_or_path, str):
        return EAL.save_asset(asset_or_path, only_if_is_dirty=False)
    return EAL.save_loaded_asset(asset_or_path, only_if_is_dirty=False)


def save_dir(path):
    return EAL.save_directory(path, only_if_is_dirty=True, recursive=True)


def ensure_dir(path):
    if not EAL.does_directory_exist(path):
        EAL.make_directory(path)


def bp_class(path):
    return load(path).generated_class()


def cdo(path):
    return unreal.get_default_object(bp_class(path))


def cls(name_or_path):
    """Resolve a class from a short native name ('StaticMeshComponent'), a /Script path or a Blueprint asset path."""
    if isinstance(name_or_path, unreal.Class):
        return name_or_path
    s = name_or_path
    if s.startswith("/Game/") or s.startswith("/Engine/"):
        return bp_class(s)
    if s.startswith("/Script/"):
        c = unreal.load_class(None, s)
        if c:
            return c
    c = getattr(unreal, s, None)
    if c is None:
        raise RuntimeError("unknown class: %s" % s)
    return c.static_class()


def set_props(obj, props):
    """Set editor properties from a dict; values pass through conv()."""
    for k, v in (props or {}).items():
        obj.set_editor_property(k, conv(v))


def conv(v):
    """Tiny literal language so specs can stay JSON-like:
    {"$asset": "/Game/.."} {"$class": "..."} {"$vec": [x,y,z]} {"$rot": [p,y,r]} {"$color": [r,g,b,a]}
    {"$text": "..."} {"$name": "..."} {"$enum": "EnumClass.VALUE"} {"$slate": [r,g,b,a]} {"$margin": [l,t,r,b]}
    {"$v2": [x,y]}
    """
    if isinstance(v, dict) and len(v) == 1:
        (k, x), = v.items()
        if k == "$asset":
            return load(x) if x else None
        if k == "$class":
            return cls(x)
        if k == "$vec":
            return unreal.Vector(*x)
        if k == "$rot":
            return unreal.Rotator(pitch=x[0], yaw=x[1], roll=x[2])
        if k == "$color":
            return unreal.LinearColor(*x)
        if k == "$slate":
            return unreal.SlateColor(unreal.LinearColor(*x))
        if k == "$text":
            return unreal.Text(x)
        if k == "$name":
            return unreal.Name(x)
        if k == "$margin":
            return unreal.Margin(*x)
        if k == "$v2":
            return unreal.Vector2D(*x)
        if k == "$enum":
            e, val = x.split(".")
            return getattr(getattr(unreal, e), val)
    if isinstance(v, list):
        return [conv(i) for i in v]
    return v


# ----------------------------------------------------------------------------- blueprint components
def _sds():
    return unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)


def _handles(bp):
    return _sds().k2_gather_subobject_data_for_blueprint(bp)


def _data(handle):
    return _sds().k2_find_subobject_data_from_handle(handle)


def _lib():
    return unreal.SubobjectDataBlueprintFunctionLibrary


def find_component(bp, name):
    """Return (handle, template_object) of the component variable `name` (own or inherited), or (None, None)."""
    for h in _handles(bp):
        d = _data(h)
        if str(_lib().get_variable_name(d)) == name:
            return h, _lib().get_object_for_blueprint(d, bp)
    return None, None


def list_components(bp_path):
    bp = load(bp_path)
    out = []
    for h in _handles(bp):
        d = _data(h)
        o = _lib().get_object_for_blueprint(d, bp)
        out.append((str(_lib().get_variable_name(d)), o.get_class().get_name() if o else None))
    return out


def add_component(bp_path, comp_class, name, parent=None, props=None):
    """Add (or update) a component on a Blueprint. `parent` is the variable name of the attach parent."""
    bp = load(bp_path)
    h, obj = find_component(bp, name)
    if h is None:
        handles = _handles(bp)
        parent_handle = handles[0]
        if parent:
            ph, _ = find_component(bp, parent)
            if ph is None:
                raise RuntimeError("parent component not found: %s" % parent)
            parent_handle = ph
        else:
            # default parent: the scene root (first scene component), else the actor itself
            for hh in handles:
                d = _data(hh)
                if _lib().is_root_component(d):
                    parent_handle = hh
                    break
        params = unreal.AddNewSubobjectParams(parent_handle=parent_handle, new_class=cls(comp_class), blueprint_context=bp)
        h, fail = _sds().add_new_subobject(params)
        if not _lib().is_handle_valid(h):
            raise RuntimeError("add_component failed for %s: %s" % (name, fail))
        _sds().rename_subobject(h, unreal.Text(name))
        obj = _lib().get_object_for_blueprint(_data(h), bp)
    set_props(obj, props)
    return obj


def remove_component(bp_path, name):
    bp = load(bp_path)
    h, _ = find_component(bp, name)
    if h is None:
        return False
    _sds().delete_subobject(_handles(bp)[0], h, bp)
    return True


def component_template(bp_path, name):
    bp = load(bp_path)
    _, obj = find_component(bp, name)
    if obj is None:
        raise RuntimeError("component %s not found on %s" % (name, bp_path))
    return obj


def compile_bp(bp_path):
    bp = load(bp_path)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    return True


def set_cdo(bp_path, props):
    """Set class-default values on a Blueprint (compile first so the variables exist)."""
    o = cdo(bp_path)
    set_props(o, props)
    load(bp_path).modify()
    return True


# ----------------------------------------------------------------------------- widgets
def _wss():
    return unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem)


def _apply_slot(slot, spec):
    if not spec or slot is None:
        return
    c = slot.get_class().get_name()
    if c == "CanvasPanelSlot":
        if "anchors" in spec:
            a = spec["anchors"]
            slot.set_anchors(unreal.Anchors(unreal.Vector2D(a[0], a[1]), unreal.Vector2D(a[2], a[3])))
        if "offsets" in spec:
            slot.set_offsets(unreal.Margin(*spec["offsets"]))
        if "pos" in spec:
            slot.set_position(unreal.Vector2D(*spec["pos"]))
        if "size" in spec:
            slot.set_size(unreal.Vector2D(*spec["size"]))
        if "align" in spec:
            slot.set_alignment(unreal.Vector2D(*spec["align"]))
        if "auto" in spec:
            slot.set_auto_size(bool(spec["auto"]))
        if "z" in spec:
            slot.set_z_order(int(spec["z"]))
        return
    # box / overlay / border / size-box style slots
    if "pad" in spec and hasattr(slot, "set_padding"):
        slot.set_padding(unreal.Margin(*spec["pad"]))
    if "h" in spec and hasattr(slot, "set_horizontal_alignment"):
        slot.set_horizontal_alignment(getattr(unreal.HorizontalAlignment, "H_ALIGN_" + spec["h"].upper()))
    if "v" in spec and hasattr(slot, "set_vertical_alignment"):
        slot.set_vertical_alignment(getattr(unreal.VerticalAlignment, "V_ALIGN_" + spec["v"].upper()))
    if "fill" in spec and hasattr(slot, "set_size"):
        s = unreal.SlateChildSize()
        s.set_editor_property("size_rule", unreal.SlateSizeRule.FILL)
        s.set_editor_property("value", float(spec["fill"]))
        slot.set_size(s)


def rounded_brush(color, radius=12.0, outline=None, outline_width=0.0):
    b = unreal.SlateBrush()
    b.set_editor_property("draw_as", unreal.SlateBrushDrawType.ROUNDED_BOX)
    b.set_editor_property("tint_color", unreal.SlateColor(unreal.LinearColor(*color)))
    o = unreal.SlateBrushOutlineSettings()
    o.set_editor_property("corner_radii", unreal.Vector4(radius, radius, radius, radius))
    o.set_editor_property("rounding_type", unreal.SlateBrushRoundingType.FIXED_RADIUS)
    if outline:
        o.set_editor_property("color", unreal.SlateColor(unreal.LinearColor(*outline)))
        o.set_editor_property("width", float(outline_width or 1.0))
    else:
        o.set_editor_property("width", 0.0)
    b.set_editor_property("outline_settings", o)
    return b


def font(size, font_asset=None, typeface=None, outline=0, outline_color=(0, 0, 0, 1), letter_spacing=0):
    f = unreal.SlateFontInfo()
    if font_asset:
        f.set_editor_property("font_object", load(font_asset))
    if typeface:
        f.set_editor_property("typeface_font_name", unreal.Name(typeface))
    f.set_editor_property("size", float(size))
    if letter_spacing:
        f.set_editor_property("letter_spacing", int(letter_spacing))
    if outline:
        os_ = unreal.FontOutlineSettings()
        os_.set_editor_property("outline_size", int(outline))
        os_.set_editor_property("outline_color", unreal.LinearColor(*outline_color))
        f.set_editor_property("outline_settings", os_)
    return f


def _apply_widget(w, spec, default_font=None):
    c = w.get_class().get_name()
    if "text" in spec and hasattr(w, "set_text"):
        w.set_text(unreal.Text(spec["text"]))
    if "font" in spec:
        fs = dict(spec["font"])
        fs.setdefault("font_asset", default_font)
        w.set_editor_property("font", font(**fs))
    elif default_font and c in ("TextBlock", "RichTextBlock", "EditableTextBox"):
        f = w.get_editor_property("font")
        f.set_editor_property("font_object", load(default_font))
        w.set_editor_property("font", f)
    if "color" in spec:
        if c in ("TextBlock",):
            w.set_editor_property("color_and_opacity", unreal.SlateColor(unreal.LinearColor(*spec["color"])))
        elif c in ("Image", "Border"):
            w.set_editor_property("color_and_opacity" if c == "Image" else "content_color_and_opacity", unreal.LinearColor(*spec["color"]))
    if "wrap" in spec:
        w.set_editor_property("auto_wrap_text", bool(spec["wrap"]))
    if "justify" in spec:
        w.set_editor_property("justification", getattr(unreal.TextJustify, spec["justify"].upper()))
    if "shadow" in spec:
        w.set_editor_property("shadow_offset", unreal.Vector2D(spec["shadow"][0], spec["shadow"][1]))
        w.set_editor_property("shadow_color_and_opacity", unreal.LinearColor(0, 0, 0, spec["shadow"][2] if len(spec["shadow"]) > 2 else 0.6))
    if "brush" in spec:
        bs = spec["brush"]
        b = rounded_brush(bs.get("color", (0, 0, 0, 0.7)), bs.get("radius", 12.0), bs.get("outline"), bs.get("outline_width", 0.0))
        if c == "Border":
            w.set_editor_property("background", b)
        elif c == "Image":
            if "size" in bs:
                b.set_editor_property("image_size", unreal.DeprecateSlateVector2D(bs["size"][0], bs["size"][1]))
            w.set_editor_property("brush", b)
    if "button" in spec and c == "Button":
        st = w.get_editor_property("widget_style")
        for state in ("normal", "hovered", "pressed", "disabled"):
            bs = spec["button"].get(state)
            if bs:
                st.set_editor_property(state, rounded_brush(bs.get("color", (0, 0, 0, 0.7)), bs.get("radius", 12.0), bs.get("outline"), bs.get("outline_width", 0.0)))
        pad = spec["button"].get("padding")
        if pad:
            st.set_editor_property("normal_padding", unreal.Margin(*pad))
            st.set_editor_property("pressed_padding", unreal.Margin(*pad))
        w.set_editor_property("widget_style", st)
    if "padding" in spec and c != "Button":
        w.set_editor_property("padding", unreal.Margin(*spec["padding"]))
    if "visibility" in spec:
        w.set_editor_property("visibility", getattr(unreal.SlateVisibility, spec["visibility"].upper()))
    if "opacity" in spec:
        w.set_editor_property("render_opacity", float(spec["opacity"]))
    if "size_box" in spec and c == "SizeBox":
        sb = spec["size_box"]
        if "w" in sb:
            w.set_editor_property("width_override", float(sb["w"]))
            w.set_editor_property("override_width_override", True)
        if "h" in sb:
            w.set_editor_property("height_override", float(sb["h"]))
            w.set_editor_property("override_height_override", True)
        for key, prop in (("min_w", "min_desired_width"), ("max_w", "max_desired_width"), ("min_h", "min_desired_height"), ("max_h", "max_desired_height")):
            if key in sb:
                w.set_editor_property(prop, float(sb[key]))
                w.set_editor_property("override_" + prop, True)
    if "props" in spec:
        set_props(w, spec["props"])


def build_widget(folder, name, tree, parent_class=None, default_font=None, rebuild=True):
    """Create/refresh a Widget Blueprint from a nested dict:
    {"class": "CanvasPanel", "name": "Root", "var": True, "slot": {...}, <style keys>, "children": [...]}
    Returns the list of widget names. Existing trees are rebuilt from scratch when rebuild=True (graphs are kept).
    """
    ss = _wss()
    path = folder + "/" + name
    if exists(path):
        wbp = load(path)
        if rebuild:
            info = ss.get_widgets(wbp)
            ws = info.get_editor_property("widgets")
            roots = [w for w in ws if w.get_editor_property("parent") is None and not w.get_editor_property("inherited")]
            for r in roots:
                ss.remove_widget(wbp, r.get_editor_property("widget"))
    else:
        ensure_dir(folder)
        wbp = ss.create_widget_blueprint(folder, name, cls(parent_class) if parent_class else unreal.UserWidget.static_class())
    names = []

    def add(spec, parent):
        wc = cls(spec["class"])
        info = ss.create_and_add_widget(wbp, wc, spec["name"], parent)
        w = info.get_editor_property("widget")
        if w is None:
            raise RuntimeError("could not create widget %s" % spec["name"])
        _apply_slot(info.get_editor_property("slot"), spec.get("slot"))
        _apply_widget(w, spec, default_font)
        if spec.get("var", False) != bool(info.get_editor_property("is_variable")):
            ss.toggle_widget_as_variable(wbp, w, bool(spec.get("var", False)), True)
        names.append(spec["name"])
        for ch in spec.get("children", []):
            add(ch, w)
        return w

    add(tree, None)
    try:
        ok = ss.compile_widget_blueprint(wbp)
    except Exception:
        # a graph written for the previous tree still points at the removed widgets;
        # the caller rewrites the graph right after, which resolves them again
        ok = False
    save(wbp)
    return {"path": path, "compiled": bool(ok), "widgets": names}


def widget_png(path, out_file):
    return _wss().export_widget_preview_to_png(load(path), out_file)


# ----------------------------------------------------------------------------- level helpers
def actor_sub():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def level_sub():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def find_actor(label):
    for a in actor_sub().get_all_level_actors():
        if a.get_actor_label() == label:
            return a
    return None


def spawn(class_or_path, label, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), tags=None, folder=None, props=None, replace=True):
    """Spawn (or replace) a labelled actor in the current level. rot is (pitch, yaw, roll)."""
    old = find_actor(label)
    if old is not None:
        if not replace:
            return old
        actor_sub().destroy_actor(old)
    a = actor_sub().spawn_actor_from_class(cls(class_or_path), unreal.Vector(*loc), unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]))
    a.set_actor_label(label)
    a.set_actor_scale3d(unreal.Vector(*scale))
    if tags:
        a.tags = [unreal.Name(t) for t in tags]
    if folder:
        a.set_folder_path(folder)
    set_props(a, props)
    return a


# ----------------------------------------------------------------------------- import
def import_file(src, folder, name, options=None, replace=True):
    """Import one file (texture, sound, mesh ...) with the automated importer. Returns the list of imported object paths."""
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", src)
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", bool(replace))
    task.set_editor_property("save", True)
    if options is not None:
        task.set_editor_property("options", options)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return [str(x) for x in task.get_editor_property("imported_object_paths")]


# ----------------------------------------------------------------------------- materials
MAT_OUT = {
    "base_color": "MP_BASE_COLOR", "emissive": "MP_EMISSIVE_COLOR", "opacity": "MP_OPACITY", "opacity_mask": "MP_OPACITY_MASK",
    "roughness": "MP_ROUGHNESS", "metallic": "MP_METALLIC", "specular": "MP_SPECULAR", "normal": "MP_NORMAL",
    "wpo": "MP_WORLD_POSITION_OFFSET", "ao": "MP_AMBIENT_OCCLUSION", "subsurface": "MP_SUBSURFACE_COLOR",
}


def build_material(path, nodes, links, outputs, props=None):
    """Create/rebuild a Material from a small graph description.
    nodes:   {key: ("Multiply", {prop: value, ...})}   class short name without the MaterialExpression prefix
             a "Custom" node takes {"code": "...", "inputs": ["A", "B"], "output_type": "CMOT_FLOAT3"}
    links:   [("src" | "src.OutputName", "dst.InputName")]
    outputs: {"emissive": "src" | "src.OutputName", ...}  keys of MAT_OUT
    props:   material properties, e.g. {"shading_model": {"$enum": "MaterialShadingModel.MSM_UNLIT"}, "two_sided": True}
    """
    mel = unreal.MaterialEditingLibrary
    folder, name = path.rsplit("/", 1)
    if exists(path):
        mat = load(path)
        mel.delete_all_material_expressions(mat)
    else:
        ensure_dir(folder)
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    set_props(mat, props)
    made = {}
    for i, (key, spec) in enumerate(nodes.items()):
        cname, nprops = spec[0], dict(spec[1]) if len(spec) > 1 else {}
        ecls = getattr(unreal, "MaterialExpression" + cname)
        e = mel.create_material_expression(mat, ecls, -1400 + 260 * (i % 5), -500 + 190 * (i // 5))
        if cname == "Custom":
            ins = []
            for n in nprops.pop("inputs", []):
                ci = unreal.CustomInput()
                ci.set_editor_property("input_name", unreal.Name(n))
                ins.append(ci)
            e.set_editor_property("inputs", ins)
            e.set_editor_property("code", nprops.pop("code"))
            e.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, nprops.pop("output_type", "CMOT_FLOAT3")))
        set_props(e, nprops)
        made[key] = e

    def split(ref):
        return ref.split(".", 1) if "." in ref else (ref, "")

    for src, dst in links:
        s, so = split(src)
        d, di = split(dst)
        if not mel.connect_material_expressions(made[s], so, made[d], di):
            raise RuntimeError("material %s: cannot connect %s -> %s" % (name, src, dst))
    for prop, src in outputs.items():
        s, so = split(src)
        if not mel.connect_material_property(made[s], so, getattr(unreal.MaterialProperty, MAT_OUT[prop])):
            raise RuntimeError("material %s: cannot connect %s -> %s" % (name, src, prop))
    mel.recompile_material(mat)
    save(mat)
    return path


def build_material_instance(path, parent, scalars=None, vectors=None, textures=None):
    mel = unreal.MaterialEditingLibrary
    folder, name = path.rsplit("/", 1)
    if exists(path):
        mi = load(path)
    else:
        ensure_dir(folder)
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, load(parent))
    for k, v in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    for k, v in (textures or {}).items():
        mel.set_material_instance_texture_parameter_value(mi, k, load(v))
    mel.update_material_instance(mi)
    save(mi)
    return path


def safe_name(s):
    import re
    return re.sub(r"[^A-Za-z0-9_]", "_", str(s))


def finish_character(p):
    """After a re-bound character was imported: one material instance per slot (texture or flat colour), bounds check.
    p = {mesh, name, folder, master, materials: {slot: {color, rough, metal, emit, texture_asset?}}}"""
    mesh = load(p["mesh"])
    made = []
    for slot, m in p["materials"].items():
        mi_path = "%s/Materials/MI_%s_%s" % (p["folder"], p["name"], safe_name(slot))
        tex = m.get("texture_asset")
        col = [float(c) for c in list(m.get("color", [0.8, 0.8, 0.8]))[:3]] + [1.0]
        build_material_instance(mi_path, p["master"],
                                {"UseTexture": 1.0 if tex else 0.0, "Roughness": float(m.get("rough", 0.75)), "Metallic": float(m.get("metal", 0.0)),
                                 "EmissiveStrength": float(m.get("emit", 0.0))},
                                {"Color": col, "Emissive": col}, {"BaseTex": tex} if tex else None)
        made.append((slot, mi_path))
    mats = list(mesh.get_editor_property("materials"))
    names = [str(m.get_editor_property("material_slot_name")) for m in mats]
    done = []
    for slot, mi_path in made:
        # slot names come from Blender materials; the importer may have sanitised them
        i = next((k for k, n in enumerate(names) if n == slot or safe_name(n) == safe_name(slot)), None)
        if i is None:
            continue
        mats[i].set_editor_property("material_interface", load(mi_path))
        done.append(slot)
    mesh.set_editor_property("materials", mats)
    b = mesh.get_bounds()
    save(mesh)
    morphs = []
    try:
        morphs = [str(n) for n in mesh.get_all_morph_target_names()]
    except Exception:
        pass
    return {"slots": names, "assigned": done, "skeleton": mesh.get_editor_property("skeleton").get_path_name(),
            "extent": [b.box_extent.x, b.box_extent.y, b.box_extent.z], "origin": [b.origin.x, b.origin.y, b.origin.z], "morphs": morphs}


def prune_character(p):
    """A character that was built again from another source leaves the materials and textures of its earlier version
    behind. Remove those: assets named MI_<name>_* / T_<name>_* in the character's folders that are not in `keep` and
    that nothing refers to any more.  p = {name, folder, keep: [asset paths]} -> removed paths"""
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    keep = set(p.get("keep", []))
    gone = []
    for sub, prefix in (("Materials", "MI_%s_" % p["name"]), ("Textures", "T_%s_" % p["name"])):
        for a in reg.get_assets_by_path("%s/%s" % (p["folder"], sub), recursive=False):
            path = str(a.package_name)
            if not path.split("/")[-1].startswith(prefix) or path in keep:
                continue
            refs = [str(r) for r in reg.get_referencers(a.package_name, unreal.AssetRegistryDependencyOptions())]
            if all(r in gone for r in refs):
                if unreal.EditorAssetLibrary.delete_asset(path):
                    gone.append(path)
    return gone


def j(obj):
    return json.dumps(obj, ensure_ascii=False)
