"""Step 6b: the story Director (the beat interpreter) — run build_puzzles.py first (it binds to the puzzle base)."""
import os
from tb import TB, HERE

CORE = "/Game/SI/Core"
WORLD = "/Game/SI/World"
DIRECTOR = CORE + "/BP_SI_Director"
PUZZLE = WORLD + "/BP_SI_Puzzle_Base"
BPI_C = "/Game/SI/Core/BPI_SI_Actor.BPI_SI_Actor_C"
I = "SI|Internal"
# variable, sound of the audio library, what it is for, python name of the variable
UI_SOUND_TABLE = [
    ("SndAdvance", "UI_Tick", "the player advances a line", "snd_advance"),
    ("SndSelect", "UI_Select", "a choice / menu button", "snd_select"),
    ("SndBack", "UI_Back", "pause", "snd_back"),
    ("SndObjective", "Objective", "a new objective appears", "snd_objective"),
    ("SndSolved", "Solved", "a puzzle is solved", "snd_solved"),
    ("SndFail", "Fail", "a wrong attempt in a puzzle", "snd_fail"),
    ("SndPickup", "Pickup", "Give: the player receives an item", "snd_pickup"),
    ("SndToast", "Toast", "a toast message", "snd_toast"),
]
UI_SOUNDS = [(v, a, tip) for v, a, tip, _ in UI_SOUND_TABLE]

def build(t):
    t.ensure_bp(CORE, "BP_SI_Director", "/Script/Engine.Actor")
    N, S, F, B = "Name", "String", "Float", "Boolean"
    CH = "obj:/Game/SI/Characters/BP_SI_Character.BP_SI_Character_C"
    t.add_vars(DIRECTOR, [
        {"name": "Beats", "type": "obj:/Script/Engine.DataTable", "editable": True, "tooltip": "the story script: DataTable of S_SI_Beat rows"},
        {"name": "StartLabel", "type": N, "editable": True, "tooltip": "start from this row instead of the first (testing)"},
        {"name": "bAutoAdvance", "type": B, "default": "true", "editable": True, "tooltip": "lines advance by themselves when the voice ends"},
        {"name": "bAutoPilot", "type": B, "default": "false", "editable": True, "tooltip": "the story plays itself: attract mode and automated QA (also: -siauto)"},
        {"name": "bLogBeats", "type": B, "default": "true", "editable": True},
        {"name": "VoiceVolume", "type": F, "default": "1.0", "editable": True},
        {"name": "bShowMenu", "type": B, "default": "false", "editable": True, "category": "SI|Menu", "tooltip": "title menu before the story, ending screen after it"},
        {"name": "StoryTitle", "type": S, "default": "故事标题", "editable": True, "category": "SI|Menu"},
        {"name": "MenuFOV", "type": F, "default": "0.0", "editable": True, "category": "SI|Menu", "tooltip": "lens of the title screen camera (marker cam_menu); 0 = the rig's default"},
        {"name": "MenuFocus", "type": F, "default": "0.0", "editable": True, "category": "SI|Menu", "tooltip": "focus distance of the title screen camera in cm; 0 = the rig's default"},
        {"name": "StorySubtitle", "type": S, "editable": True, "category": "SI|Menu"},
        {"name": "StoryIntro", "type": S, "editable": True, "category": "SI|Menu", "tooltip": "one or two lines under the title"},
        {"name": "StoryCredits", "type": S, "editable": True, "category": "SI|Menu", "tooltip": "shown on the ending screen"},
        {"name": "MenuBGM", "type": "obj:/Script/Engine.SoundBase", "editable": True, "category": "SI|Menu"},
        {"name": "TitleFont", "type": N, "default": "title", "editable": True, "category": "SI|Menu",
         "tooltip": "font of the big titles (title screen, title cards): title = brush script, display = modern slanted, fun = rounded playful"},
        {"name": "AttractDelay", "type": F, "default": "45.0", "editable": True, "category": "SI|Menu", "tooltip": "seconds on the title menu before the story starts playing itself (0 = never)"},
        {"name": "bAttract", "type": B, "category": I}, {"name": "bCursorBefore", "type": B, "category": I},
        {"name": "MenuMode", "type": N, "category": I}, {"name": "IdleT", "type": F, "category": I},
        {"name": "Menu", "type": "obj:/Game/SI/UI/WBP_SI_Menu.WBP_SI_Menu_C", "category": I},
        {"name": "bQAShots", "type": B, "default": "false", "editable": True, "tooltip": "automated QA: freeze the game at the telling moment of each beat and log SI_QA_SHOT so the QA tool can take a frame-accurate screenshot"},
        {"name": "bQAHold", "type": B, "editable": True, "category": I, "tooltip": "set while the game is frozen for a QA screenshot; the QA tool clears it"},
        {"name": "bQAFrozen", "type": B, "category": I},
        {"name": "QASpeed", "type": F, "default": "1.0", "category": I},
        {"name": "ShotTimes", "type": F, "container": "Array", "category": I},
        {"name": "ShotRows", "type": N, "container": "Array", "category": I},
        {"name": "RowNames", "type": N, "container": "Array", "category": I},
        {"name": "Index", "type": "Integer", "category": I},
        {"name": "bRunning", "type": B, "category": I}, {"name": "bWaiting", "type": B, "category": I},
        {"name": "bStepping", "type": B, "category": I}, {"name": "bCutscene", "type": B, "category": I},
        {"name": "WaitKind", "type": N, "category": I}, {"name": "WaitT", "type": F, "category": I},
        {"name": "AutoT", "type": F, "category": I}, {"name": "LineAge", "type": F, "category": I},
        {"name": "WaitRadius", "type": F, "default": "160.0", "category": I},
        {"name": "WaitActor", "type": "obj:/Script/Engine.Actor", "category": I},
        {"name": "WaitComp", "type": "obj:/Game/SI/Core/BP_SI_InteractComp.BP_SI_InteractComp_C", "category": I},
        {"name": "Flags", "type": "Map of Name to String", "category": I},
        {"name": "ActorCache", "type": "Map of Name to Actor Object Reference", "category": I},
        {"name": "CRow", "type": N, "category": I}, {"name": "CType", "type": N, "category": I},
        {"name": "CActor", "type": N, "category": I}, {"name": "CTarget", "type": N, "category": I},
        {"name": "CText", "type": S, "category": I},
        {"name": "CSound", "type": "obj:/Script/Engine.SoundBase", "category": I},
        {"name": "CWait", "type": B, "category": I}, {"name": "CDuration", "type": F, "category": I},
        {"name": "CParams", "type": "Map of String to String", "category": I},
        {"name": "TmpName", "type": S, "category": I},
        {"name": "ChoiceTexts", "type": S, "container": "Array", "category": I},
        {"name": "ChoiceGotos", "type": N, "container": "Array", "category": I},
        {"name": "Player", "type": "obj:/Game/SI/Characters/BP_SI_Player.BP_SI_Player_C", "category": I},
        {"name": "HUD", "type": "obj:/Game/SI/UI/WBP_SI_HUD.WBP_SI_HUD_C", "category": I},
        {"name": "Rig", "type": "obj:/Game/SI/Core/BP_SI_CameraRig.BP_SI_CameraRig_C", "category": I},
        {"name": "Sky", "type": "obj:/Script/Engine.Actor", "category": I},
        {"name": "Speaker", "type": CH, "category": I},
        {"name": "VoiceComp", "type": "obj:/Script/Engine.AudioComponent", "category": I},
        {"name": "BgmComp", "type": "obj:/Script/Engine.AudioComponent", "category": I},
        {"name": "AmbComp", "type": "obj:/Script/Engine.AudioComponent", "category": I},
        {"name": "BgmVolume", "type": F, "default": "0.55", "category": I},
        {"name": "bQAGame", "type": B, "category": I}, {"name": "bQAMenu", "type": B, "category": I},
        {"name": "UIVolume", "type": F, "default": "0.7", "editable": True, "category": "SI|Sound"},
    ] + [{"name": n, "type": "obj:/Script/Engine.SoundBase", "editable": True, "category": "SI|Sound", "tooltip": tip} for n, _, tip in UI_SOUNDS])
    t.add_dispatchers(DIRECTOR, [("OnStoryEnd", [])])
    t.add_fns(DIRECTOR, ["Step", "ExecBeat", "TickWait", "FindActor"])
    t.add_fns(DIRECTOR, ["PS", "PF", "PB"], pure=("PS", "PF", "PB"))
    t.write(DIRECTOR, os.path.join(HERE, "dsl", "director.dsl"))
    t.compile(DIRECTOR)
    default_sounds(t)


def default_sounds(t):
    """Interface sounds of the template's audio library become the Director's defaults (build_audio.py makes them)."""
    r = t.py('''
vals = {}
for var, asset in %r:
    path = "/Game/SI/Audio/SFX/S_SI_" + asset
    if E.exists(path):
        vals[var] = {"$asset": path}
if vals:
    E.set_cdo(%r, vals)
    E.save(%r)
E.j(sorted(vals))
''' % ([(x[3], x[1]) for x in UI_SOUND_TABLE], DIRECTOR, DIRECTOR))
    t.log("director sounds", r)


if __name__ == "__main__":
    build(TB())
