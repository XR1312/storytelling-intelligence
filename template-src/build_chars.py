"""Step 3b: character base, player, NPC (standard skeleton = UE5 mannequin SK_Mannequin)."""
import os
from tb import TB, BT, AT, HERE, ROOT

CH = "/Game/SI/Characters"
CHAR = CH + "/BP_SI_Character"
PLAYER = CH + "/BP_SI_Player"
NPC = CH + "/BP_SI_NPC"
EMOTE = "/Game/SI/UI/WBP_SI_Emote"
EMOTE_DIR = "/Game/SI/UI/Emotes"
EMOTES = ["exclaim", "question", "dots", "heart", "anger", "sweat", "music", "idea", "sleep", "star", "cry", "laugh", "gloom", "shock"]
# 表情 -> 气泡：模型没有对应的面部变形目标 (exp_<表情>) 时，用气泡把情绪演出来
EXPR_EMOTES = {"happy": "music", "laugh": "laugh", "angry": "anger", "sad": "gloom", "cry": "cry", "surprised": "exclaim",
               "confused": "question", "think": "dots", "shy": "heart", "awkward": "sweat", "tired": "sleep", "proud": "star",
               "idea": "idea", "shock": "shock", "love": "heart", "speechless": "dots"}
EMOTE_TREE = {"class": "SizeBox", "name": "Box", "size_box": {"w": 104, "h": 104}, "children": [
    {"class": "Image", "name": "Icon", "var": True, "visibility": "HIT_TEST_INVISIBLE",
     "props": {"render_transform_pivot": {"$v2": [0.5, 1.0]}}},
]}
COMP_C = "/Game/SI/Core/BP_SI_InteractComp.BP_SI_InteractComp_C"
BPI_C = "/Game/SI/Core/BPI_SI_Actor.BPI_SI_Actor_C"
I = "SI|Internal"


def build_emotes(t):
    gen = os.path.join(ROOT, ".cache", "gen")
    if not os.path.exists(os.path.join(gen, "T_SI_Emote_%s.png" % EMOTES[0])):
        import gen_textures
        gen_textures.main(gen)
    t.py(r'''
for n in %(names)r:
    name = "T_SI_Emote_" + n
    E.import_file(%(gen)r + "/" + name + ".png", %(dir)r, name)
    tex = E.load(%(dir)r + "/" + name)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    E.save(tex)
"ok"
''' % {"names": EMOTES, "gen": gen.replace("\\", "/"), "dir": EMOTE_DIR})
    t.py("E.j(E.build_widget(%r, 'WBP_SI_Emote', %r))" % ("/Game/SI/UI", EMOTE_TREE))
    t.add_vars(EMOTE, [
        {"name": "T", "type": "Float", "category": I},
        {"name": "Dur", "type": "Float", "default": "2.2", "category": I},
        {"name": "bPlaying", "type": "Boolean", "category": I},
    ])
    t.write(EMOTE, os.path.join(HERE, "dsl", "emote.dsl"))
    t.compile(EMOTE)


def build(t):
    build_emotes(t)
    # ------------------------------------------------------------------ base character
    t.ensure_bp(CH, "BP_SI_Character", "/Script/Engine.Character")
    t.py('E.add_component(%r, %r, "Interact")\n"ok"' % (CHAR, COMP_C[:-len(".BP_SI_InteractComp_C")]))
    t.py(r'''
w = E.add_component(%(bp)r, "WidgetComponent", "EmoteWidget", None, {
    "space": {"$enum": "WidgetSpace.SCREEN"}, "widget_class": {"$class": %(emote)r}, "draw_at_desired_size": True,
    "pivot": {"$v2": [0.5, 1.0]}, "relative_location": {"$vec": [0, 0, 120]}})
w.set_collision_profile_name("NoCollision")
"ok"
''' % {"bp": CHAR, "emote": EMOTE})
    t.add_interface(CHAR, BPI_C)
    t.add_vars(CHAR, [
        {"name": "SI_Id", "type": "Name", "editable": True},
        {"name": "DisplayName", "type": "String", "editable": True},
        {"name": "CharacterMesh", "type": "obj:/Script/Engine.SkeletalMesh", "editable": True, "category": "SI|Look"},
        {"name": "AnimClass", "type": "AnimInstance Class Reference", "editable": True, "category": "SI|Look"},
        {"name": "MeshScale", "type": "Float", "default": "1.0", "editable": True, "category": "SI|Look"},
        {"name": "CapsuleRadius", "type": "Float", "default": "34.0", "editable": True, "category": "SI|Look"},
        {"name": "CapsuleHalfHeight", "type": "Float", "default": "90.0", "editable": True, "category": "SI|Look"},
        {"name": "WalkSpeed", "type": "Float", "default": "150.0", "editable": True, "category": "SI|Move"},
        {"name": "RunSpeed", "type": "Float", "default": "420.0", "editable": True, "category": "SI|Move"},
        {"name": "TurnSpeed", "type": "Float", "default": "300.0", "editable": True, "category": "SI|Move"},
        {"name": "Stride", "type": "Float", "default": "1.0", "editable": True, "category": "SI|Move",
         "tooltip": "腿长 ÷ 标准人偶腿长（重绑定工具给出）。步幅按它缩放，脚不打滑"},
        {"name": "HeadOffset", "type": "Float", "default": "0.0", "editable": True, "category": "SI|Look",
         "tooltip": "脸部中心比 head 骨骼高出多少厘米（大头角色用；镜头与视线对准这里）"},
        {"name": "BodyTop", "type": "Float", "default": "0.0", "editable": True, "category": "SI|Look",
         "tooltip": "脚底到最高处（含帽子、发髻）的厘米数。全身镜头按它取景"},
        {"name": "ChinZ", "type": "Float", "default": "0.0", "editable": True, "category": "SI|Look",
         "tooltip": "下巴离脚底的厘米数；0 = 标准人偶比例（镜头直接跟骨骼）。非标准比例的角色由重绑定工具给出"},
        {"name": "HeadSize", "type": "Float", "default": "0.0", "editable": True, "category": "SI|Look",
         "tooltip": "头的高度（下巴到头顶，不含帽子），厘米。特写镜头按它取景：头越大，镜头退得越远"},
        {"name": "bStartHidden", "type": "Boolean", "default": "false", "editable": True},
        {"name": "Emotes", "type": "Map of Name to Texture2D Object Reference", "editable": True, "category": "SI|Face"},
        {"name": "ExprEmotes", "type": "Map of Name to Name", "editable": True, "category": "SI|Face"},
        {"name": "bEmoteFallback", "type": "Boolean", "default": "true", "editable": True, "category": "SI|Face",
         "tooltip": "模型没有 exp_<表情> 变形目标时，用头顶气泡表现表情"},
        {"name": "EmoteZ", "type": "Float", "default": "0.0", "editable": True, "category": "SI|Face",
         "tooltip": "气泡离脚底的高度；0 = 自动（胶囊体顶端上方）"},
        {"name": "MorphNames", "type": "String", "container": "Array", "category": I},
        {"name": "Gestures", "type": "obj:/Script/Engine.DataTable", "editable": True},
        {"name": "bAutoMoving", "type": "Boolean", "category": I},
        {"name": "MoveGoal", "type": "Vector", "category": I},
        {"name": "PathPoints", "type": "Vector", "container": "Array", "category": I},
        {"name": "PathIndex", "type": "Integer", "category": I},
        {"name": "AcceptRadius", "type": "Float", "default": "40.0", "category": I},
        {"name": "MoveTimeLeft", "type": "Float", "category": I},
        {"name": "StuckT", "type": "Float", "category": I},
        {"name": "bTurning", "type": "Boolean", "category": I},
        {"name": "bArriveFace", "type": "Boolean", "category": I},
        {"name": "ArriveYaw", "type": "Float", "category": I},
        {"name": "TurnTargetYaw", "type": "Float", "category": I},
        {"name": "LookAtActor", "type": "obj:/Script/Engine.Actor", "category": I},
        {"name": "LookAtLocation", "type": "Vector", "category": I},
        {"name": "LookAtAlpha", "type": "Float", "category": I},
        {"name": "bLookAt", "type": "Boolean", "category": I},
        {"name": "bTalking", "type": "Boolean", "category": I},
        {"name": "TalkAlpha", "type": "Float", "category": I},
        {"name": "BlinkT", "type": "Float", "category": I},
        {"name": "Expression", "type": "Name", "category": I},
        {"name": "ExprMorph", "type": "Name", "category": I},
        {"name": "ExprPrev", "type": "Name", "category": I},
        {"name": "ExprAlpha", "type": "Float", "default": "1.0", "category": I},
    ])
    t.add_dispatchers(CHAR, [
        ("OnMoveFinished", [("Who", "obj:/Script/Engine.Actor")]),
        ("OnExpression", [("Who", "obj:/Script/Engine.Actor"), ("Expr", "Name")]),
    ])
    t.add_fns(CHAR, ["TickMove", "TickTurn", "TickFace", "SI_PlayGesture", "GetAimPoint", "StdBoneZ", "GetFrameScale", "GetFramePoint"])
    t.write(CHAR, os.path.join(HERE, "dsl", "character.dsl"))
    t.remove_vars(CHAR, ["HeadFrame"])          # replaced by ChinZ / HeadSize
    t.compile(CHAR)
    t.py(r'''
c = E.cdo(%(bp)r)
c.set_editor_property("use_controller_rotation_yaw", False)
c.set_editor_property("character_mesh", E.load("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"))
c.set_editor_property("anim_class", E.bp_class(%(abp)r))
if E.exists("/Game/SI/Data/DT_SI_Gestures"):
    c.set_editor_property("gestures", E.load("/Game/SI/Data/DT_SI_Gestures"))
c.set_editor_property("emotes", {unreal.Name(n): E.load(%(edir)r + "/T_SI_Emote_" + n) for n in %(emotes)r})
c.set_editor_property("expr_emotes", {unreal.Name(k): unreal.Name(v) for k, v in %(expr)r.items()})
mv = c.get_editor_property("character_movement")
mv.set_editor_property("orient_rotation_to_movement", True)
mv.set_editor_property("rotation_rate", unreal.Rotator(pitch=0.0, yaw=480.0, roll=0.0))
mv.set_editor_property("max_walk_speed", 150.0)
mv.set_editor_property("max_acceleration", 1400.0)
mv.set_editor_property("braking_deceleration_walking", 1600.0)
mesh = c.get_editor_property("mesh")
mesh.set_editor_property("relative_location", unreal.Vector(0, 0, -90))
mesh.set_editor_property("relative_rotation", unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0))
mesh.set_skeletal_mesh_asset(E.load("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"))
mesh.set_editor_property("anim_class", E.bp_class(%(abp)r))
cap = c.get_editor_property("capsule_component")
cap.set_capsule_size(34.0, 90.0)
cap.set_collision_profile_name("Pawn")            # the Camera channel is switched off at BeginPlay (see character.dsl)
mesh.set_collision_profile_name("CharacterMesh")
# channel 1 is the character fill light of BP_SI_Sky (see sky.dsl)
mesh.set_editor_property("lighting_channels", unreal.LightingChannels(channel0=True, channel1=True, channel2=False))
E.compile_bp(%(bp)r); E.save(%(bp)r)
"ok"
''' % {"bp": CHAR, "abp": abp_path(t), "edir": EMOTE_DIR, "emotes": EMOTES, "expr": EXPR_EMOTES})

    # ------------------------------------------------------------------ player
    t.ensure_bp(CH, "BP_SI_Player", CHAR + ".BP_SI_Character_C")
    t.py(r'''
E.add_component(%(bp)r, "SpringArmComponent", "CameraBoom", None, {"target_arm_length": 380.0, "use_pawn_control_rotation": True, "enable_camera_lag": True,
    "camera_lag_speed": 9.0, "relative_location": {"$vec": [0, 0, 55]}, "socket_offset": {"$vec": [0, 35, 10]}})
E.add_component(%(bp)r, "CameraComponent", "FollowCamera", "CameraBoom", {"field_of_view": 70.0})
"ok"
''' % {"bp": PLAYER})
    t.add_vars(PLAYER, [
        {"name": "bControlEnabled", "type": "Boolean", "default": "true", "category": "SI|Player"},
        {"name": "bBodyHidden", "type": "Boolean", "default": "false", "category": "SI|Player"},
        {"name": "LookSensitivity", "type": "Float", "default": "1.0", "editable": True, "category": "SI|Player"},
        {"name": "MoveMapping", "type": "obj:/Script/EnhancedInput.InputMappingContext", "editable": True, "category": "SI|Player"},
        {"name": "LookMapping", "type": "obj:/Script/EnhancedInput.InputMappingContext", "editable": True, "category": "SI|Player"},
        {"name": "StoryMapping", "type": "obj:/Script/EnhancedInput.InputMappingContext", "editable": True, "category": "SI|Player"},
        {"name": "Focus", "type": "obj:" + COMP_C, "category": I},
        {"name": "ScanBest", "type": "obj:" + COMP_C, "category": I},
        {"name": "ScanBestDist", "type": "Float", "category": I},
    ])
    t.add_dispatchers(PLAYER, [
        ("OnAdvancePressed", []), ("OnPausePressed", []),
        ("OnNumberPressed", [("Index", "Integer")]),
        ("OnFocusChanged", [("Comp", "obj:" + COMP_C)]),
    ])
    t.add_fns(PLAYER, ["DoMove"])
    t.write(PLAYER, os.path.join(HERE, "dsl", "player.dsl"))
    t.compile(PLAYER)
    t.py(r'''
c = E.cdo(%(bp)r)
E.set_props(c, {"move_mapping": {"$asset": "/Game/Input/IMC_Default"}, "look_mapping": {"$asset": "/Game/Input/IMC_MouseLook"},
                "story_mapping": {"$asset": "/Game/SI/Input/IMC_SI"}, "walk_speed": 300.0, "run_speed": 520.0, "si_id": {"$name": "player"}})
c.set_editor_property("auto_possess_player", unreal.AutoReceiveInput.PLAYER0)
E.compile_bp(%(bp)r); E.save(%(bp)r)
"ok"
''' % {"bp": PLAYER})

    # ------------------------------------------------------------------ npc
    t.ensure_bp(CH, "BP_SI_NPC", CHAR + ".BP_SI_Character_C")
    t.compile(NPC)
    t.py(r'''
c = E.cdo(%(bp)r)
c.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
E.compile_bp(%(bp)r); E.save(%(bp)r)
"ok"
''' % {"bp": NPC})


def abp_path(t):
    p = CH + "/ABP_SI_Character"
    return p if t.exists(p) else "/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"


if __name__ == "__main__":
    build(TB())
