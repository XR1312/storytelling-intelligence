"""Runs INSIDE the Unreal Editor: turns scene layouts (from Blender model scripts or any other source) into a story level.

    import_scene(layout, src_dir, root)      meshes -> StaticMesh assets, materials -> instances of M_SI_Prop
    build_level(spec)                        new level with sky, ground, far scenery, scenes, cast, puzzles, Director

Used by the storytelling template (showcase map) and by pipeline step 7 (搭建关卡).
"""
import re
import unreal
import si_editor as E

SI = "/Game/SI"
PROP = SI + "/World/BP_SI_Prop"
SCENE = SI + "/World/BP_SI_Scene"
SKY = SI + "/World/BP_SI_Sky"
DIRECTOR = SI + "/Core/BP_SI_Director"
RIG = SI + "/Core/BP_SI_CameraRig"
GAMEMODE = SI + "/Core/BP_SI_GameMode"
PLAYER = SI + "/Characters/BP_SI_Player"
NPC = SI + "/Characters/BP_SI_NPC"
INTERACT = SI + "/Core/BP_SI_InteractComp"
MAT = SI + "/World/Materials"
FONTS = {"title": SI + "/UI/Fonts/F_SI_Title", "body": SI + "/UI/Fonts/F_SI_Body", "fun": SI + "/UI/Fonts/F_SI_Fun", "display": SI + "/UI/Fonts/F_SI_Display"}
PUZZLES = {"Sequence": SI + "/World/BP_SI_Puzzle_Sequence", "Toggle": SI + "/World/BP_SI_Puzzle_Toggle",
           "Code": SI + "/World/BP_SI_Puzzle_Code", "Order": SI + "/World/BP_SI_Puzzle_Order"}
TEXT_EM = 1.215          # cm of one CJK character per Text3D font-size unit (measured)


def _safe(name):
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


# ----------------------------------------------------------------------------- assets
def make_materials(mats, folder):
    """layout["materials"] -> material instances. Returns {material name: asset path}."""
    out = {}
    for name, p in (mats or {}).items():
        alpha = float(p.get("alpha", 1.0))
        parent = MAT + ("/M_SI_Prop_Glass" if alpha < 0.99 else ("/M_SI_Prop_TwoSided" if p.get("two_sided") else "/M_SI_Prop"))
        scalars = {"Roughness": p.get("rough", 0.85), "Metallic": p.get("metal", 0.0), "Noise": p.get("noise", 0.12),
                   "EmissiveStrength": p.get("emit_strength", 0.0) if p.get("emit") else 0.0}
        if alpha < 0.99:
            scalars["Opacity"] = alpha
        vectors = {"Color": list(p.get("color", (0.6, 0.6, 0.6)))[:3] + [1.0]}
        if p.get("emit"):
            vectors["Emissive"] = list(p["emit"])[:3] + [1.0]
        out[name] = E.build_material_instance("%s/MI_%s" % (folder, _safe(name)), parent, scalars, vectors)
    return out


def setup_mesh(path, slots=None, collide=True, nanite=False):
    """Finish an imported static mesh: materials by slot name, per-triangle collision, Nanite off unless asked."""
    sm = E.load(path)
    ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    ns = ses.get_nanite_settings(sm)
    if bool(ns.get_editor_property("enabled")) != bool(nanite):
        ns.set_editor_property("enabled", bool(nanite))
        ses.set_nanite_settings(sm, ns, True)
    ses.set_collision_complexity(sm, unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if collide else unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    names = []
    for i, m in enumerate(sm.get_editor_property("static_materials")):
        n = str(m.get_editor_property("material_slot_name"))
        names.append(n)
        if slots and n in slots:
            sm.set_material(i, E.load(slots[n]))
    E.save(sm)
    b = sm.get_bounding_box()
    return {"path": path, "slots": names, "tris": sm.get_num_triangles(0),
            "size": [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]}


def finish_scene(layout, root, nanite=False):
    """After the meshes of a layout were imported into <root>/Meshes: create its materials and wire everything up."""
    mats = make_materials(layout.get("materials"), root + "/Materials")
    out = []
    for m in layout.get("meshes", []):
        out.append(setup_mesh("%s/Meshes/%s" % (root, m["name"]), mats, m.get("collide", True), nanite))
    return {"materials": len(mats), "meshes": out}


# ----------------------------------------------------------------------------- level
def _clear_level():
    sub = E.actor_sub()
    for a in list(sub.get_all_level_actors()):
        try:
            sub.destroy_actor(a)
        except Exception:
            pass


def _tags(*names):
    return [unreal.Name(n) for n in names if n]


def _mesh_actor(label, mesh, loc, yaw=0.0, scale=(1, 1, 1), tags=(), folder=None, collide=True, shadow=True, material=None):
    a = E.spawn("StaticMeshActor", label, loc, (0, yaw, 0), scale, folder=folder)
    c = a.static_mesh_component
    c.set_static_mesh(E.load(mesh) if isinstance(mesh, str) else mesh)
    c.set_mobility(unreal.ComponentMobility.STATIC)
    if material:
        c.set_material(0, E.load(material))
    if not collide:
        c.set_collision_profile_name("NoCollision")
    c.set_editor_property("cast_shadow", bool(shadow))
    if shadow:
        # rooms are modelled with inward-looking faces only (sibl.room): from the sun's side those are back faces
        c.set_editor_property("cast_shadow_as_two_sided", True)
    a.tags = _tags(*tags)
    return a


def _ignore_channels(comp, channels):
    """Blocks everything except `channels`. The profile is switched to Custom first: a static mesh component that still
    "uses the mesh's default collision" re-reads that profile whenever the level is loaded and would forget the change."""
    comp.set_collision_profile_name("Custom")
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_STATIC)
    comp.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_BLOCK)
    for ch in channels:
        comp.set_collision_response_to_channel(ch, unreal.CollisionResponseType.ECR_IGNORE)


def _interact(actor):
    return actor.get_component_by_class(E.bp_class(INTERACT))


def _spawn_prop(p, origin, scene_tag, root, folder):
    loc = [origin[i] + p["loc"][i] for i in range(3)]
    props = {"si_id": {"$name": p["id"]}, "collide": bool(p.get("collide", True)), "start_hidden": bool(p.get("hidden", False))}
    if p.get("mesh"):
        props["static_mesh"] = {"$asset": "%s/Meshes/%s" % (root, p["mesh"])}
    if "open_angle" in p:
        props["open_angle"] = float(p["open_angle"])
    if "anim_time" in p:
        props["anim_time"] = float(p["anim_time"])
    snd = p.get("sound")
    if snd:
        snd = snd if snd.startswith("/") else "%s/Audio/SFX/S_SI_%s" % (SI, snd)
        if E.exists(snd):
            props["event_sound"] = {"$asset": snd}
    light = p.get("light")
    if light:
        props.update({"light_color": {"$color": list(light[:3]) + [1.0]}, "light_intensity": float(light[3]), "light_radius": float(light[4]) * 100.0,
                      "light_on": bool(light[5]) if len(light) > 5 else True, "light_z": float(p.get("light_z", 0.6)) * 100.0})
    a = E.spawn(PROP, p["id"], loc, (0, p.get("yaw", 0.0), 0), tags=[p["id"], scene_tag], folder=folder, props=props)
    ic = _interact(a)
    if ic:
        if p.get("prompt"):
            ic.set_editor_property("prompt", p["prompt"])
        if p.get("examine"):
            ic.set_editor_property("examine_text", p["examine"])
            ic.set_editor_property("enabled", True)
        if p.get("radius"):
            ic.set_editor_property("radius", float(p["radius"]) * 100.0)
        if p.get("interact") is False:
            ic.set_editor_property("highlight", False)
    return a


def _spawn_light(l, origin, scene_tag, folder):
    loc = [origin[i] + l["loc"][i] for i in range(3)]
    if l.get("kind") == "spot":
        a = E.spawn("SpotLight", l["id"], loc, (l.get("pitch", -60.0), l.get("yaw", 0.0), 0), tags=[l["id"], scene_tag], folder=folder)
        c = a.light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        c.set_intensity(float(l.get("intensity", 8.0)))
        c.set_light_color(unreal.LinearColor(*(list(l.get("color", (1, 1, 1)))[:3] + [1.0])))
        c.set_attenuation_radius(float(l.get("radius", 800)))
        c.set_outer_cone_angle(float(l.get("cone", 45.0)))
        c.set_inner_cone_angle(float(l.get("cone", 45.0)) * 0.6)
        c.set_cast_shadows(bool(l.get("shadows", True)))
        return a
    # point lights are light-only props so the script can switch them (SI_Event on / off / toggle)
    props = {"si_id": {"$name": l["id"]}, "collide": False, "light_color": {"$color": list(l.get("color", (1, 0.8, 0.55)))[:3] + [1.0]},
             "light_intensity": float(l.get("intensity", 8.0)), "light_radius": float(l.get("radius", 800)), "light_on": bool(l.get("on", True)),
             "light_z": 0.0, "light_shadows": bool(l.get("shadows", True))}
    a = E.spawn(PROP, l["id"], loc, tags=[l["id"], scene_tag], folder=folder, props=props)
    ic = _interact(a)
    if ic:
        ic.set_editor_property("highlight", False)
    return a


def _spawn_text(t, origin, scene_tag, root, folder):
    loc = [origin[i] + t["loc"][i] for i in range(3)]
    # Text 3D reads from its -X side: turn it so that side looks at the reader
    a = E.spawn("Text3DActor", t["id"], loc, (0, t.get("yaw", 0.0) + 180.0, 0), tags=[t["id"], scene_tag], folder=folder)
    c = a.text3d_component
    font = FONTS.get(t.get("font", "title"), t.get("font"))
    if font and E.exists(font):
        c.set_editor_property("font", E.load(font))
    text = t["text"]
    if t.get("vertical"):
        text = "\n".join(list(text.replace("\n", "")))
    c.set_editor_property("text", unreal.Text(text))
    c.set_font_size(float(t.get("size", 40.0)) / TEXT_EM)
    c.set_extrude(float(t.get("depth", 3.0)))
    c.set_bevel(0.0)
    c.set_horizontal_alignment(unreal.Text3DHorizontalTextAlignment.CENTER)
    c.set_vertical_alignment(unreal.Text3DVerticalTextAlignment.CENTER)
    try:
        c.set_cast_shadow(False)
    except Exception:
        pass
    col = list(t.get("color", (0.9, 0.8, 0.5)))[:3]
    me = c.get_material_extension(unreal.Text3DDefaultMaterialExtension)
    if t.get("material"):
        m = E.load(t["material"])
    else:
        # lit material with a small glow (signs stay readable at night); emit=True makes the text a light source of its own
        glow = float(t["glow"]) if t.get("glow") is not None else (2.5 if t.get("emit") else 0.12)
        # lettering is read from its front: seen from behind (through a one-sided wall, from outside a room) it is not drawn,
        # unless the layout says back=True (a free-standing sign that may be seen from both sides)
        m = E.load(E.build_material_instance("%s/Materials/MI_Text_%s" % (root, _safe(t["id"])), MAT + "/M_SI_Text",
                                             {"Glow": glow, "Roughness": float(t.get("rough", 0.6)), "Metallic": float(t.get("metal", 0.0)),
                                              "FrontOnly": 0.0 if t.get("back") else 1.0},
                                             {"Color": col + [1.0]}))
    me.set_style(unreal.Text3DMaterialStyle.CUSTOM)
    me.set_use_single_material(True)
    me.set_front_material(m)
    return a


def _char_height_scale(height_cm):
    return float(height_cm) / 180.0 if height_cm else 1.0


def _spawn_char(c, markers, folder):
    m = markers.get(c.get("at") or "")
    hidden = bool(c.get("hidden", False)) or m is None
    scale = float(c.get("scale", 1.0))
    half = float(c.get("capsule_half", 90.0 * scale))
    radius = float(c.get("capsule_radius", 34.0 * max(scale, 0.6)))
    if m is None:
        # backstage: characters that enter later wait hidden far below the stage (movement is frozen while hidden)
        loc, yaw = (0.0, 0.0, -5000.0 - 300.0 * len(markers)), 0.0
    else:
        loc, yaw = (m["abs"][0], m["abs"][1], m["abs"][2] + half + 2.0), m.get("yaw", 0.0)
    props = {"si_id": {"$name": c["id"]}, "display_name": c.get("name", c["id"]), "mesh_scale": scale, "capsule_half_height": half,
             "capsule_radius": radius, "start_hidden": hidden}
    if c.get("mesh") and E.exists(c["mesh"]):
        props["character_mesh"] = {"$asset": c["mesh"]}
    if c.get("anim_class"):
        props["anim_class"] = {"$class": c["anim_class"]}
    for k_src, k_dst in (("walk", "walk_speed"), ("run", "run_speed"), ("emote_z", "emote_z"), ("stride", "stride"),
                         ("head_offset", "head_offset"), ("chin_z", "chin_z"), ("head_size", "head_size"), ("body_top", "body_top")):
        if c.get(k_src) is not None:
            props[k_dst] = float(c[k_src])
    a = E.spawn(PLAYER if c.get("player") else NPC, c["id"], loc, (0, yaw, 0), tags=[c["id"]], folder=folder, props=props)
    return a


def _spawn_puzzle(p, markers, folder):
    m = markers.get(p.get("at") or "")
    loc = m["abs"] if m else (0.0, 0.0, 200.0)
    props = {"si_id": {"$name": p["id"]}}
    for k, v in (p.get("props") or {}).items():
        if isinstance(v, list) and v and isinstance(v[0], str) and k in ("steps", "items") and p["kind"] in ("Sequence", "Toggle"):
            v = [{"$name": x} for x in v]
        elif k in ("step_event", "reset_event", "on_event", "off_event"):
            v = {"$name": v}
        props[k] = v
    return E.spawn(PUZZLES[p["kind"]], p["id"], loc, tags=[p["id"]], folder=folder, props=props)


def build_level(spec):
    """spec: see silib/level.py (host side) for the format. Creates / rebuilds the map and saves it."""
    ls = E.level_sub()
    map_path = spec["map"]
    root = spec["root"]
    if E.exists(map_path):
        ls.load_level(map_path)
        _clear_level()
    else:
        E.ensure_dir(map_path.rsplit("/", 1)[0])
        if not ls.new_level(map_path):
            raise RuntimeError("could not create level " + map_path)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", E.bp_class(GAMEMODE))
    report = {"map": map_path, "scenes": [], "actors": 0, "warnings": []}

    # ---- sky + lighting
    sky = spec.get("sky") or {}
    E.spawn(SKY, "Sky", (0, 0, 0), folder="World", props={"start_mood": {"$name": sky.get("mood", "day_clear")}, "clouds": bool(sky.get("clouds", True))})

    # ---- ground plane (基础地板) and distant mountains (基础远景)
    g = spec.get("ground")
    if g is not None:
        gm = E.build_material_instance(root + "/Materials/MI_Ground", MAT + "/M_SI_Ground", {"Roughness": g.get("rough", 0.95)},
                                       {"Color": list(g.get("color", (0.16, 0.24, 0.10)))[:3] + [1.0],
                                        "Color2": list(g.get("color2", [x * 1.25 for x in g.get("color", (0.16, 0.24, 0.10))]))[:3] + [1.0]})
        size = float(g.get("extent", 24000.0))
        _mesh_actor("Ground", "/Engine/BasicShapes/Plane", (0, 0, float(g.get("z", 0.0)) * 100.0), scale=(size, size, 1), tags=["SI_Ground"], folder="World", material=gm)
    if spec.get("backdrop", "mountains") == "mountains":
        b = _mesh_actor("Backdrop", SI + "/World/Meshes/SM_SI_Mountains", (0, 0, 0), tags=["SI_Backdrop"], folder="World", collide=False, shadow=False)
        b.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)

    # ---- scenes
    markers = {}
    for s in spec.get("scenes", []):
        sid = s["id"]
        lay = s["layout"]
        origin = [float(x) for x in s.get("origin", (0, 0, 0))]
        tag = "scene_" + sid
        folder = "Scene_" + sid
        E.spawn(SCENE, "Scene_" + sid, origin, tags=[sid], folder=folder,
                props={"si_id": {"$name": sid}, "member_tag": {"$name": tag}, "start_hidden": bool(s.get("hidden", False))})
        sroot = s.get("root") or root          # a story keeps the assets of every scene in a folder of its own
        for m in lay.get("meshes", []):
            if m.get("prop"):
                continue
            if m.get("hidden"):
                # invisible walls (空气墙): they block characters, are never drawn and do not disturb camera or traces
                a = _mesh_actor(m["name"], "%s/Meshes/%s" % (sroot, m["name"]), origin, tags=[tag, "SI_Blocker"], folder=folder, collide=True, shadow=False)
                a.set_actor_hidden_in_game(True)
                c = a.static_mesh_component
                c.set_editor_property("affect_distance_field_lighting", False)
                # around thickets the wall also stops cameras ("camera": true) so no shot ends up inside the leaves
                _ignore_channels(c, (unreal.CollisionChannel.ECC_VISIBILITY,) if m.get("camera") else
                                 (unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionChannel.ECC_VISIBILITY))
                continue
            a = _mesh_actor(m["name"], "%s/Meshes/%s" % (sroot, m["name"]), origin, tags=[tag], folder=folder, collide=m.get("collide", True))
            if m.get("camera") is False:
                # the shell of a room: characters collide with it, cameras do not (they look in from outside)
                _ignore_channels(a.static_mesh_component, (unreal.CollisionChannel.ECC_CAMERA,))
        for p in lay.get("props", []):
            _spawn_prop(p, origin, tag, sroot, folder + "/Props")
        for l in lay.get("lights", []):
            _spawn_light(l, origin, tag, folder + "/Lights")
        for t in lay.get("texts", []):
            _spawn_text(t, origin, tag, sroot, folder + "/Texts")
        for m in lay.get("markers", []):
            loc = [origin[i] + m["loc"][i] for i in range(3)]
            if m["id"] in markers:
                report["warnings"].append("duplicate marker id: " + m["id"])
            E.spawn("TargetPoint", m["id"], loc, (m.get("pitch", 0.0), m.get("yaw", 0.0), 0), tags=[m["id"]], folder=folder + "/Markers")
            markers[m["id"]] = dict(m, abs=loc)
        # navigation: one bounds volume per scene (bounds in metres: x0, y0, x1, y1 in Blender axes -> mirrored Y)
        bd = lay.get("bounds")
        if bd:
            cx, cy = (bd[0] + bd[2]) * 50.0, -(bd[1] + bd[3]) * 50.0
            sx, sy = abs(bd[2] - bd[0]) * 100.0, abs(bd[3] - bd[1]) * 100.0
            E.spawn("NavMeshBoundsVolume", "Nav_" + sid, (origin[0] + cx, origin[1] + cy, origin[2] + 300.0), scale=(sx / 200.0, sy / 200.0, 5.0), folder=folder)
        report["scenes"].append({"id": sid, "props": len(lay.get("props", [])), "markers": len(lay.get("markers", []))})

    # ---- cast
    has_player = False
    for c in spec.get("cast", []):
        _spawn_char(c, markers, "Cast")
        has_player = has_player or bool(c.get("player"))
        if c.get("at") and c["at"] not in markers:
            report["warnings"].append("character %s: unknown marker %s" % (c["id"], c["at"]))
    if not has_player:
        report["warnings"].append("no player character in the cast")

    # ---- puzzles
    for p in spec.get("puzzles", []):
        _spawn_puzzle(p, markers, "Puzzles")

    # ---- director + camera rig
    d = spec.get("director") or {}
    props = {"show_menu": bool(d.get("menu", True)), "story_title": d.get("title", ""), "story_subtitle": d.get("subtitle", ""),
             "story_intro": d.get("intro", ""), "story_credits": d.get("credits", "")}
    if d.get("beats") and E.exists(d["beats"]):
        props["beats"] = {"$asset": d["beats"]}
    if d.get("menu_bgm") and E.exists(d["menu_bgm"]):
        props["menu_bgm"] = {"$asset": d["menu_bgm"]}
    if d.get("attract_delay") is not None:
        props["attract_delay"] = float(d["attract_delay"])
    if d.get("title_font"):
        props["title_font"] = {"$name": d["title_font"]}
    cam = markers.get("cam_menu")                 # the title screen's camera keeps the lens and focus of its marker
    if cam:
        props["menu_fov"] = float(cam.get("fov") or 0.0)
        props["menu_focus"] = float(cam.get("focus") or 0.0)
    E.spawn(DIRECTOR, "Director", (0, 0, 400), folder="Story", props=props)
    E.spawn(RIG, "CameraRig", (0, 0, 400), folder="Story")

    # navigation: a bounds volume made by a script goes unnoticed until the navigation system is told about it. Without this
    # no nav mesh is built at all, and every scripted walk silently falls back to a straight line (into the furniture)
    nav = unreal.NavigationSystemV1.get_navigation_system(world)
    if nav:
        for a in E.actor_sub().get_all_level_actors():
            if a.get_class().get_name() == "NavMeshBoundsVolume":
                nav.on_navigation_bounds_updated(a)
    report["actors"] = len(E.actor_sub().get_all_level_actors())
    ls.save_current_level()
    return report


def nav_status():
    """building: tiles are still being generated; ready: the level has nav mesh data; volumes: number of bounds volumes."""
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ready, volumes = False, 0
    for a in E.actor_sub().get_all_level_actors():
        cn = a.get_class().get_name()
        if cn == "NavMeshBoundsVolume":
            volumes += 1
        elif cn == "RecastNavMesh":
            ext = a.get_actor_bounds(False)[1]
            ready = ready or (ext.x > 1.0 and ext.y > 1.0)
    return {"building": bool(unreal.NavigationSystemV1.is_navigation_being_built(world)), "ready": ready, "volumes": volumes}


def nav_report(spec):
    """Which marks of each scene cannot be walked to from the scene's first mark (they would need a Teleport)."""
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    out = {"unreachable": [], "checked": 0}
    for s in spec.get("scenes", []):
        origin = [float(x) for x in s.get("origin", (0, 0, 0))]
        marks = [m for m in s["layout"].get("markers", []) if m.get("kind") != "camera"]
        if len(marks) < 2:
            continue
        marks.sort(key=lambda m: 0 if m.get("kind") == "spawn" else 1)
        pos = lambda m: unreal.Vector(origin[0] + m["loc"][0], origin[1] + m["loc"][1], origin[2] + m["loc"][2])
        a = pos(marks[0])
        for m in marks[1:]:
            out["checked"] += 1
            p = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, a, pos(m))
            if not p or len(p.path_points) < 2 or p.is_partial():
                out["unreachable"].append([s["id"], m["id"]])
    return out


def save_level():
    return bool(E.level_sub().save_current_level())
