"""Step 7: sky box, dynamic lighting and moods (BP_SI_Sky) + its materials and textures."""
import os
from tb import TB, BT, HERE, ROOT
import gen_textures

W = "/Game/SI/World"
SKY = W + "/BP_SI_Sky"
TEX = W + "/Textures"
MAT = W + "/Materials"
BPI_C = "/Game/SI/Core/BPI_SI_Actor.BPI_SI_Actor_C"
I = "SI|Internal"
GEN = os.path.join(ROOT, ".cache", "gen")


def build_textures(t):
    gen_textures.main(GEN)
    t.py(r'''
for n in ("T_SI_Moon", "T_SI_GroundNoise", "T_SI_Glow"):
    E.import_file(%r + "/" + n + ".png", %r, n)
tx = E.load(%r + "/T_SI_GroundNoise")
tx.set_editor_property("srgb", False)
E.save(tx)
"ok"
''' % (GEN.replace("\\", "/"), TEX, TEX))
    t.log("textures", TEX)


def build_materials(t):
    r = t.py(r'''
UNLIT = {"$enum": "MaterialShadingModel.MSM_UNLIT"}
# --- sky dome: the atmosphere's own sky + stars at night + a textured moon with a halo, all in one material
E.build_material(%(mat)r + "/M_SI_Sky", {
    "lum": ("SkyAtmosphereViewLuminance", {}),
    "disk": ("SkyAtmosphereLightDiskLuminance", {"light_index": 0}),
    "uv": ("TextureCoordinate", {"u_tiling": 9.0, "v_tiling": 4.5}),
    "tex": ("TextureSample", {"texture": {"$asset": "/Engine/EngineSky/T_Sky_Stars"}}),
    "stars": ("ScalarParameter", {"parameter_name": "Stars", "default_value": 0.0}),
    "gain": ("ScalarParameter", {"parameter_name": "StarBrightness", "default_value": 0.55}),
    "wp": ("WorldPosition", {}),
    "cp": ("CameraPositionWS", {}),
    "horizon": ("Custom", {"code": "float3 d = normalize(WP - CP); return saturate(d.z * 4.0 + 0.02);", "inputs": ["WP", "CP"], "output_type": "CMOT_FLOAT1"}),
    "m1": ("Multiply", {}), "m2": ("Multiply", {}), "m3": ("Multiply", {}),
    "a1": ("Add", {}), "a2": ("Add", {}), "a3": ("Add", {}),
    "mdir": ("SkyAtmosphereLightDirection", {"light_index": 1}),
    "mtex": ("TextureObject", {"texture": {"$asset": %(tex)r + "/T_SI_Moon"}}),
    "msize": ("ScalarParameter", {"parameter_name": "MoonSize", "default_value": 0.028}),
    "mon": ("ScalarParameter", {"parameter_name": "Moon", "default_value": 0.0}),
    "mglow": ("ScalarParameter", {"parameter_name": "MoonGlow", "default_value": 1.6}),
    "mtint": ("VectorParameter", {"parameter_name": "MoonTint", "default_value": {"$color": [0.82, 0.90, 1.0, 1.0]}}),
    "moon": ("Custom", {"code": """float3 V = normalize(WP - CP);
float3 Ld = normalize(L);
float3 up = abs(Ld.z) < 0.99 ? float3(0, 0, 1) : float3(1, 0, 0);
float3 r = normalize(cross(up, Ld));
float3 u = cross(Ld, r);
float d = dot(V, Ld);
float2 p = float2(dot(V, r), dot(V, u)) / max(Size, 0.0001);
float rr = length(p);
float mask = saturate((1.0 - rr) * 30.0) * step(0.0, d);
float bulge = sqrt(saturate(1.0 - rr * rr));
float2 uv = p * (0.32 + 0.10 * (1.0 - bulge)) + 0.5;
float3 surf = Texture2DSample(Tex, TexSampler, uv).rgb * (0.55 + 0.45 * bulge);
float halo = pow(saturate(d), 900.0) * 0.55 + pow(saturate(d), 90.0) * 0.10 + pow(saturate(d), 12.0) * 0.015;
float above = saturate(Ld.z * 12.0);
return (surf * mask * Glow + halo * (1.0 - mask)) * Tint * On * above;""",
        "inputs": ["WP", "CP", "L", "Size", "Tex", "Glow", "Tint", "On"], "output_type": "CMOT_FLOAT3"}),
}, [
    ("uv", "tex.UVs"), ("wp", "horizon.WP"), ("cp", "horizon.CP"),
    ("tex.RGB", "m1.A"), ("stars", "m1.B"), ("m1", "m2.A"), ("gain", "m2.B"), ("m2", "m3.A"), ("horizon", "m3.B"),
    ("lum", "a1.A"), ("disk", "a1.B"), ("a1", "a2.A"), ("m3", "a2.B"),
    ("wp", "moon.WP"), ("cp", "moon.CP"), ("mdir", "moon.L"), ("msize", "moon.Size"), ("mtex", "moon.Tex"),
    ("mglow", "moon.Glow"), ("mtint", "moon.Tint"), ("mon", "moon.On"),
    ("a2", "a3.A"), ("moon", "a3.B"),
], {"emissive": "a3"}, {"shading_model": UNLIT, "two_sided": True, "is_sky": True})

# --- highlight overlay for things the player can interact with (soft pulsing rim)
E.build_material(%(mat)r + "/M_SI_Highlight", {
    "fres": ("Fresnel", {"exponent": 2.2, "base_reflect_fraction": 0.04}),
    "col": ("VectorParameter", {"parameter_name": "Color", "default_value": {"$color": [1.0, 0.78, 0.32, 1.0]}}),
    "time": ("Time", {}),
    "sp": ("Constant", {"r": 3.2}),
    "tm": ("Multiply", {}),
    "sin": ("Sine", {}),
    "half": ("Constant", {"r": 0.25}),
    "bias": ("Constant", {"r": 0.75}),
    "sm": ("Multiply", {}), "sa": ("Add", {}),
    "em": ("Multiply", {}), "gain": ("ScalarParameter", {"parameter_name": "Glow", "default_value": 4.0}), "em2": ("Multiply", {}),
    "op": ("Multiply", {}), "opk": ("Constant", {"r": 0.85}), "op2": ("Multiply", {}),
}, [
    ("time", "tm.A"), ("sp", "tm.B"), ("tm", "sin"), ("sin", "sm.A"), ("half", "sm.B"), ("sm", "sa.A"), ("bias", "sa.B"),
    ("col", "em.A"), ("fres", "em.B"), ("em", "em2.A"), ("gain", "em2.B"),
    ("fres", "op.A"), ("sa", "op.B"), ("op", "op2.A"), ("opk", "op2.B"),
], {"emissive": "em2", "opacity": "op2"}, {"shading_model": UNLIT, "blend_mode": {"$enum": "BlendMode.BLEND_TRANSLUCENT"}})
"ok"
''' % {"mat": MAT, "tex": TEX})
    t.log("materials", r)


def build(t):
    build_textures(t)
    build_materials(t)

    t.ensure_bp(W, "BP_SI_Sky", "/Script/Engine.Actor")
    t.py(r'''
bp = %(bp)r
M = {"$enum": "ComponentMobility.MOVABLE"}
E.add_component(bp, "DirectionalLightComponent", "Sun", None, {"mobility": M, "intensity": 6.0, "atmosphere_sun_light": True, "atmosphere_sun_light_index": 0,
    "relative_rotation": {"$rot": [-48, 35, 0]}, "dynamic_shadow_distance_movable_light": 12000.0, "light_source_angle": 1.2})
E.add_component(bp, "DirectionalLightComponent", "Moon", None, {"mobility": M, "intensity": 0.0, "atmosphere_sun_light": True, "atmosphere_sun_light_index": 1,
    "relative_rotation": {"$rot": [-42, 215, 0]}, "dynamic_shadow_distance_movable_light": 12000.0, "light_source_angle": 1.6, "forward_shading_priority": -1})
# character fill: no shadows, not part of the sky, lighting channel 1 only (BP_SI_Character meshes are in channels 0 + 1)
E.add_component(bp, "DirectionalLightComponent", "Fill", None, {"mobility": M, "intensity": 0.0, "atmosphere_sun_light": False, "cast_shadows": False,
    "relative_rotation": {"$rot": [-35, 30, 0]}, "affect_translucent_lighting": False, "forward_shading_priority": -2})
E.component_template(bp, "Fill").set_editor_property("lighting_channels", unreal.LightingChannels(channel0=False, channel1=True, channel2=False))
E.add_component(bp, "SkyAtmosphereComponent", "Atmosphere")
E.add_component(bp, "SkyLightComponent", "SkyLight", None, {"mobility": M, "real_time_capture": True, "intensity": 1.0})
E.add_component(bp, "ExponentialHeightFogComponent", "Fog", None, {"fog_density": 0.012, "fog_height_falloff": 0.2})
E.add_component(bp, "VolumetricCloudComponent", "Clouds")
E.add_component(bp, "StaticMeshComponent", "Dome", None, {"static_mesh": {"$asset": "/Engine/EngineSky/SM_SkySphere"},
    "relative_scale3d": {"$vec": [900, 900, 900]}, "cast_shadow": False, "mobility": M})
E.remove_component(bp, "MoonDisc")
pp = E.add_component(bp, "PostProcessComponent", "Post", None, {"unbound": True})
for name in ("Dome",):
    c = E.component_template(bp, name)
    c.set_collision_profile_name("NoCollision")
    c.set_editor_property("affect_distance_field_lighting", False)
    c.set_editor_property("affect_dynamic_indirect_lighting", False)
E.component_template(bp, "Dome").set_material(0, E.load(%(mat)r + "/M_SI_Sky"))
s = pp.get_editor_property("settings")
for k in ("auto_exposure_bias", "color_saturation", "color_contrast", "scene_color_tint", "white_temp", "bloom_intensity", "vignette_intensity",
          "auto_exposure_speed_up", "auto_exposure_speed_down", "auto_exposure_min_brightness", "auto_exposure_max_brightness"):
    s.set_editor_property("override_" + k, True)
s.set_editor_property("auto_exposure_speed_up", 8.0)
s.set_editor_property("auto_exposure_speed_down", 8.0)
s.set_editor_property("auto_exposure_min_brightness", 0.6)
s.set_editor_property("auto_exposure_max_brightness", 0.6)
pp.set_editor_property("settings", s)
"ok"
''' % {"bp": SKY, "mat": MAT})
    t.add_interface(SKY, BPI_C)
    F, B = "Float", "Boolean"
    t.add_vars(SKY, [
        {"name": "Moods", "type": "obj:/Script/Engine.DataTable", "editable": True},
        {"name": "StartMood", "type": "Name", "default": "day_clear", "editable": True},
        {"name": "bClouds", "type": B, "default": "true", "editable": True, "tooltip": "volumetric clouds (turn off for the mobile tier)"},
        {"name": "BaseEV", "type": F, "default": "0.6", "editable": True, "tooltip": "fixed camera exposure (EV100); each mood adds its own Exposure on top"},
        {"name": "CurrentMood", "type": "Name", "category": I},
        {"name": "BlendTime", "type": F, "default": "2.0", "category": I},
        {"name": "bBlending", "type": B, "category": I},
        {"name": "BlendT", "type": F, "category": I}, {"name": "BlendDur", "type": F, "default": "1.0", "category": I},
        {"name": "MoodFrom", "type": "struct:/Game/SI/Data/S_SI_Mood", "category": I},
        {"name": "MoodTo", "type": "struct:/Game/SI/Data/S_SI_Mood", "category": I},
        {"name": "MoodNow", "type": "struct:/Game/SI/Data/S_SI_Mood", "category": I},
        {"name": "DomeMID", "type": "obj:/Script/Engine.MaterialInstanceDynamic", "category": I},
    ])
    t.add_fns(SKY, ["SetMoodNow", "ApplyBlend", "PlaceSky"])
    # the construction script reads the mood table, so the table must be assigned before the graph is written
    t.call(BT, "CompileBlueprint", {"blueprint": t.ref(SKY)}, ok_errors=("failed to compile",))
    t.py('c = E.cdo(%r)\ntry:\n    c.set_editor_property("moods", E.load("/Game/SI/Data/DT_SI_Moods"))\nexcept Exception:\n    pass\n"ok"' % SKY)
    t.write(SKY, os.path.join(HERE, "dsl", "sky.dsl"))
    t.compile(SKY)
    t.py(r'''
c = E.cdo(%(bp)r)
c.set_editor_property("moods", E.load("/Game/SI/Data/DT_SI_Moods"))
c.set_editor_property("tags", [unreal.Name("SI_Sky")])
E.compile_bp(%(bp)r); E.save(%(bp)r)
# interactables glow with the shared highlight material
ic = E.cdo("/Game/SI/Core/BP_SI_InteractComp")
ic.set_editor_property("highlight_material", E.load(%(mat)r + "/M_SI_Highlight"))
E.save("/Game/SI/Core/BP_SI_InteractComp")
"ok"
''' % {"bp": SKY, "mat": MAT})


if __name__ == "__main__":
    build(TB())
