"""Step 5: the story camera rig (data-driven shots and camera moves)."""
import os
from tb import TB, HERE

RIG = "/Game/SI/Core/BP_SI_CameraRig"
I = "SI|Internal"


def build(t):
    t.ensure_bp("/Game/SI/Core", "BP_SI_CameraRig", "/Script/Engine.Actor")
    t.py(r'''
E.add_component(%(bp)r, "CineCameraComponent", "Camera", None, {"constrain_aspect_ratio": False})
"ok"
''' % {"bp": RIG})
    F, V, R, N, B = "Float", "Vector", "Rotator", "Name", "Boolean"
    t.add_vars(RIG, [
        {"name": "Shots", "type": "obj:/Script/Engine.DataTable", "editable": True},
        {"name": "Aperture", "type": F, "default": "4.0", "editable": True, "tooltip": "f-stop of the story camera; larger = less background blur"},
        {"name": "Sway", "type": F, "default": "0.1", "editable": True, "tooltip": "hand-held sway in degrees"},
        {"name": "bCollision", "type": B, "default": "true", "editable": True},
        {"name": "bActive", "type": B, "category": I},
        {"name": "Subject", "type": "obj:/Script/Engine.Actor", "category": I},
        {"name": "Other", "type": "obj:/Script/Engine.Actor", "category": I},
        {"name": "Marker", "type": "obj:/Script/Engine.Actor", "category": I},
        {"name": "bMarkerLook", "type": B, "category": I},
        {"name": "MarkerFocus", "type": F, "category": I},
        {"name": "Mode", "type": N, "category": I},
        {"name": "Az", "type": F, "category": I}, {"name": "El", "type": F, "category": I},
        {"name": "Dist", "type": F, "category": I}, {"name": "AimBone", "type": N, "category": I},
        {"name": "AimZ", "type": F, "category": I}, {"name": "FOV", "type": F, "default": "40.0", "category": I},
        {"name": "CurFOV", "type": F, "default": "40.0", "category": I},
        {"name": "GoalFOV", "type": F, "default": "40.0", "category": I},
        {"name": "BaseYaw", "type": F, "category": I}, {"name": "Side", "type": F, "default": "1.0", "category": I},
        {"name": "SubjectScale", "type": F, "default": "1.0", "category": I},
        {"name": "OtherScale", "type": F, "default": "1.0", "category": I},
        {"name": "OtherFrame", "type": F, "default": "1.0", "category": I},
        {"name": "StdHeight", "type": F, "default": "140.0", "category": I},
        {"name": "WantDist", "type": F, "category": I},
        {"name": "bFollowYaw", "type": B, "category": I},
        {"name": "MoveType", "type": N, "category": I}, {"name": "MoveAmount", "type": F, "default": "1.0", "category": I},
        {"name": "MoveDur", "type": F, "category": I}, {"name": "MoveT", "type": F, "category": I},
        {"name": "MvDist", "type": F, "default": "1.0", "category": I}, {"name": "MvAz", "type": F, "category": I},
        {"name": "MvEl", "type": F, "category": I}, {"name": "MvPan", "type": F, "category": I},
        {"name": "MvTilt", "type": F, "category": I}, {"name": "MvTruck", "type": F, "category": I},
        {"name": "MvRise", "type": F, "category": I},
        {"name": "bBlending", "type": B, "category": I}, {"name": "BlendT", "type": F, "category": I},
        {"name": "BlendDur", "type": F, "category": I},
        {"name": "StartLoc", "type": V, "category": I}, {"name": "StartRot", "type": R, "category": I},
        {"name": "StartFOV", "type": F, "default": "60.0", "category": I},
        {"name": "GoalLoc", "type": V, "category": I}, {"name": "GoalRot", "type": R, "category": I},
        {"name": "FocusPt", "type": V, "category": I},
        {"name": "AimSmooth", "type": V, "category": I}, {"name": "bAimInit", "type": B, "category": I},
    ])
    t.add_fns(RIG, ["AimOf", "EvalMove", "ComputeGoal", "UpdateCamera", "CleanAz"])
    t.write(RIG, os.path.join(HERE, "dsl", "camera_rig.dsl"))
    t.compile(RIG)
    t.py(r'''
c = E.cdo(%(bp)r)
c.set_editor_property("shots", E.load("/Game/SI/Data/DT_SI_Shots"))
tick = c.get_editor_property("primary_actor_tick")
tick.set_editor_property("tick_group", unreal.TickingGroup.TG_POST_PHYSICS)
c.set_editor_property("primary_actor_tick", tick)
E.compile_bp(%(bp)r); E.save(%(bp)r)
"ok"
''' % {"bp": RIG})


if __name__ == "__main__":
    build(TB())
