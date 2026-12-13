"""Step 3a: interaction interface, interact component, generic prop actor."""
from tb import TB, BT

CORE = "/Game/SI/Core"
WORLD = "/Game/SI/World"
BPI = CORE + "/BPI_SI_Actor"
COMP = CORE + "/BP_SI_InteractComp"
PROP = WORLD + "/BP_SI_Prop"

COMP_DSL = r'''
(event `self.ReceiveBeginPlay`
  (`KismetArrayLibrary.Array_AddUnique` (`Actor.Tags` (`self.GetOwner`)) "SI_Interact")
  (`self.ApplyHighlight`))

(event `SetEnabled`
  (params (bNewEnabled :type Boolean))
  (set `self.bEnabled` bNewEnabled)
  (`self.ApplyHighlight`))

(event `ApplyHighlight`
  (for _mesh (`Actor.K2_GetComponentsByClass` "/Script/Engine.MeshComponent" :`self` (`self.GetOwner`))
    (bind _mc (cast `MeshComponent` _mesh))
    (if (and (`self.bEnabled`) (`self.bHighlight`))
      (`MeshComponent.SetOverlayMaterial` (`self.HighlightMaterial`) :`self` _mc)
      (else (`MeshComponent.SetOverlayMaterial` null :`self` _mc)))))

(event `Interact`
  (params (Interactor :type "Actor Object Reference"))
  (if (`self.bEnabled`)
    (`self.OnInteract` (`self.GetOwner`) Interactor)))
'''

PROP_DSL = r'''
(fn `UserConstructionScript`
  (if (`KismetSystemLibrary.IsValid` (`self.StaticMesh`))
    (`StaticMeshComponent.SetStaticMesh` (`self.StaticMesh`) :`self` (`self.Mesh`)))
  (if (`self.bCollide`)
    (`PrimitiveComponent.SetCollisionProfileName` "BlockAll" :`self` (`self.Mesh`))
    (else (`PrimitiveComponent.SetCollisionProfileName` "NoCollision" :`self` (`self.Mesh`))))
  (`SceneComponent.K2_SetRelativeLocation` (`KismetMathLibrary.MakeVector` 0.0 0.0 (`self.LightZ`)) false false :`self` (`self.Light`))
  (`LightComponent.SetCastShadows` (`self.bLightShadows`) :`self` (`self.Light`))
  (`self.ApplyLight`))

(event `self.ReceiveBeginPlay`
  (if (`self.bStartHidden`)
    (`self.SetActorHiddenInGame` true)
    (`self.SetActorEnableCollision` false))
  ; every material slot gets a dynamic instance: the "Glow" parameter switches emissive parts with the light
  (`KismetArrayLibrary.Array_Clear` (`self.GlowMIDs`))
  (for _i (range (`PrimitiveComponent.GetNumMaterials` (`self.Mesh`)))
    (`KismetArrayLibrary.Array_Add` (`self.GlowMIDs`) (`PrimitiveComponent.CreateDynamicMaterialInstance` _i :`self` (`self.Mesh`))))
  (`self.ApplyLight`))

(fn `ApplyLight`
  (`SceneComponent.SetVisibility` (and (`self.bLightOn`) (> (`self.LightIntensity`) 0.0)) :`self` (`self.Light`))
  (`LightComponent.SetIntensity` (`self.LightIntensity`) :`self` (`self.Light`))
  (`LightComponent.SetLightColor` (`self.LightColor`) :`self` (`self.Light`))
  (`PointLightComponent.SetAttenuationRadius` (`self.LightRadius`) :`self` (`self.Light`))
  (for _m (`self.GlowMIDs`)
    (if (`KismetSystemLibrary.IsValid` _m)
      (`MaterialInstanceDynamic.SetScalarParameterValue` "Glow" (select `bool` (`self.bLightOn`) :`true` 1.0 :`false` 0.0) :`self` _m))))

(event `/Game/SI/Core/BPI_SI_Actor.SI_Event`
  (params (EventName) (Param))
  (switch `name` EventName
    (:`show` (`self.SetActorHiddenInGame` false) (`self.SetActorEnableCollision` (`self.bCollide`)))
    (:`hide` (`self.SetActorHiddenInGame` true) (`self.SetActorEnableCollision` false))
    (:`on` (set `self.bLightOn` true) (`self.ApplyLight`))
    (:`off` (set `self.bLightOn` false) (`self.ApplyLight`))
    (:`toggle` (set `self.bLightOn` (not (`self.bLightOn`))) (`self.ApplyLight`))
    (:`open` (`self.AnimateBy` (0 0 0) (`self.OpenAngle`) (`self.AnimTime`)))
    (:`close` (`self.AnimateBy` (0 0 0) (- (`self.OpenAngle`)) (`self.AnimTime`)))
    (:`rotate` (`self.AnimateBy` (0 0 0) (`KismetStringLibrary.Conv_StringToDouble` Param) (`self.AnimTime`)))
    (:`raise` (`self.AnimateBy` (`KismetMathLibrary.MakeVector` 0.0 0.0 (`KismetStringLibrary.Conv_StringToDouble` Param)) 0.0 (`self.AnimTime`)))
    (:`slide` (`self.AnimateBy` (* (`self.GetActorForwardVector`) (`KismetStringLibrary.Conv_StringToDouble` Param)) 0.0 (`self.AnimTime`)))
    (:`shake` (`self.Shake` (`KismetStringLibrary.Conv_StringToDouble` Param)))
    (:`sound` (`self.PlayEventSound`))
    (:`destroy` (`self.K2_DestroyActor`)))
  ; one sound per prop (a bell rings, a door creaks, a lamp catches fire ...) on every visible reaction
  (if (or (== EventName "shake") (== EventName "open") (== EventName "close") (== EventName "on") (== EventName "toggle"))
    (`self.PlayEventSound`)))

(event `PlayEventSound`
  (if (`KismetSystemLibrary.IsValid` (`self.EventSound`))
    (`GameplayStatics.PlaySoundAtLocation` (`self.EventSound`) (`self.K2_GetActorLocation`) (`KismetMathLibrary.MakeRotator` 0.0 0.0 0.0) (`self.SoundVolume`))))

; a short damped wobble: "this thing reacted" (bells, bushes, locked chests ...). Param = amplitude in degrees (default 5)
(event `Shake`
  (params (Amp :type Float))
  (if (not (`self.bAnimating`))
    (if (not (`self.bShaking`))
      (set `self.ShakeBase` (`self.K2_GetActorRotation`)))
    (set `self.ShakeAmp` (select `bool` (> Amp 0.0) :`true` Amp :`false` 5.0))
    (set `self.ShakeT` 0.0)
    (set `self.bShaking` true)))

(event `AnimateBy`
  (params (Offset :type "Vector Structure") (Yaw :type Float) (Time :type Float))
  (if (`self.bShaking`)
    (set `self.bShaking` false)
    (`self.K2_SetActorRotation` (`self.ShakeBase`) false))
  (set `self.AnimFromLoc` (`self.K2_GetActorLocation`))
  (set `self.AnimFromRot` (`self.K2_GetActorRotation`))
  (set `self.AnimToLoc` (+ (`self.K2_GetActorLocation`) Offset))
  (set `self.AnimToRot` (`KismetMathLibrary.ComposeRotators` (`self.K2_GetActorRotation`) (`KismetMathLibrary.MakeRotator` 0.0 0.0 Yaw)))
  (set `self.AnimDur` (`KismetMathLibrary.FMax` Time 0.01))
  (set `self.AnimT` 0.0)
  (set `self.bAnimating` true))

(event `self.ReceiveTick`
  (params (DeltaSeconds))
  (if (`self.bAnimating`)
    (set `self.AnimT` (`KismetMathLibrary.FMin` (+ (`self.AnimT`) (/ DeltaSeconds (`self.AnimDur`))) 1.0))
    (bind _a (`KismetMathLibrary.FInterpEaseInOut` 0.0 1.0 (`self.AnimT`) 2.0))
    (`self.K2_SetActorLocationAndRotation` (`KismetMathLibrary.VLerp` (`self.AnimFromLoc`) (`self.AnimToLoc`) _a) (`KismetMathLibrary.RLerp` (`self.AnimFromRot`) (`self.AnimToRot`) _a true) false true)
    (if (>= (`self.AnimT`) 1.0) (set `self.bAnimating` false)))
  (if (`self.bShaking`)
    (set `self.ShakeT` (+ (`self.ShakeT`) DeltaSeconds))
    (if (>= (`self.ShakeT`) 0.9)
      (set `self.bShaking` false)
      (`self.K2_SetActorRotation` (`self.ShakeBase`) false)
      (else
        (bind _w (* (* (`self.ShakeAmp`) (`KismetMathLibrary.Exp` (* -4.5 (`self.ShakeT`)))) (`KismetMathLibrary.Sin` (* 22.0 (`self.ShakeT`)))))
        (`self.K2_SetActorRotation` (`KismetMathLibrary.ComposeRotators` (`KismetMathLibrary.MakeRotator` _w (* 0.35 _w) 0.0) (`self.ShakeBase`)) false)))))
'''


def build(t):
    # --- interface
    if not t.exists(BPI):
        t.call(BT, "Create", {"folderPath": CORE, "assetName": "BPI_SI_Actor", "assetType": {"refPath": "/Script/CoreUObject.Interface"}})
        g = t.call(BT, "AddFunctionGraph", {"blueprint": t.ref(BPI), "graphName": "SI_Event"})
        t.call(BT, "AddFunctionParam", {"graph": g, "paramName": "EventName", "paramType": "Name", "bInputParam": True})
        t.call(BT, "AddFunctionParam", {"graph": g, "paramName": "Param", "paramType": "String", "bInputParam": True})
    t.compile(BPI)

    # --- interact component
    t.ensure_bp(CORE, "BP_SI_InteractComp", "/Script/Engine.ActorComponent")
    t.add_vars(COMP, [
        {"name": "bEnabled", "type": "Boolean", "default": "false", "editable": True},
        {"name": "Prompt", "type": "String", "default": "查看", "editable": True},
        {"name": "Radius", "type": "Float", "default": "230.0", "editable": True},
        {"name": "ExamineText", "type": "String", "editable": True, "tooltip": "Line shown when the player interacts while the script is not waiting for this object."},
        {"name": "bHighlight", "type": "Boolean", "default": "true", "editable": True},
        {"name": "HighlightMaterial", "type": "obj:/Script/Engine.MaterialInterface", "editable": True},
    ])
    t.add_dispatchers(COMP, [("OnInteract", [("Target", "obj:/Script/Engine.Actor"), ("Interactor", "obj:/Script/Engine.Actor")])])
    t.write(COMP, COMP_DSL)
    t.compile(COMP)

    # --- prop
    t.ensure_bp(WORLD, "BP_SI_Prop", "/Script/Engine.Actor")
    t.py('''
E.add_component(%r, "StaticMeshComponent", "Mesh")
E.add_component(%r, "PointLightComponent", "Light", "Mesh", {"intensity": 0.0, "relative_location": {"$vec": [0, 0, 60]},
    "intensity_units": {"$enum": "LightUnits.CANDELAS"}, "use_inverse_squared_falloff": True, "source_radius": 6.0, "soft_source_radius": 12.0})
E.add_component(%r, %r, "Interact")
"ok"
''' % (PROP, PROP, PROP, COMP))
    t.add_interface(PROP, BPI + ".BPI_SI_Actor_C")
    t.add_vars(PROP, [
        {"name": "SI_Id", "type": "Name", "editable": True},
        {"name": "StaticMesh", "type": "obj:/Script/Engine.StaticMesh", "editable": True},
        {"name": "bCollide", "type": "Boolean", "default": "true", "editable": True},
        {"name": "bStartHidden", "type": "Boolean", "default": "false", "editable": True},
        {"name": "LightIntensity", "type": "Float", "default": "0.0", "editable": True, "category": "SI|Light", "tooltip": "candela (a candle is about 1, a lantern 8, a strong lamp 60)"},
        {"name": "LightColor", "type": "LinearColor", "editable": True, "category": "SI|Light"},
        {"name": "LightRadius", "type": "Float", "default": "600.0", "editable": True, "category": "SI|Light"},
        {"name": "bLightOn", "type": "Boolean", "default": "true", "editable": True, "category": "SI|Light"},
        {"name": "LightZ", "type": "Float", "default": "60.0", "editable": True, "category": "SI|Light", "tooltip": "height of the light above the pivot (cm)"},
        {"name": "bLightShadows", "type": "Boolean", "default": "true", "editable": True, "category": "SI|Light"},
        {"name": "OpenAngle", "type": "Float", "default": "95.0", "editable": True, "category": "SI|Motion"},
        {"name": "AnimTime", "type": "Float", "default": "1.2", "editable": True, "category": "SI|Motion"},
        {"name": "EventSound", "type": "obj:/Script/Engine.SoundBase", "editable": True, "category": "SI|Sound", "tooltip": "played on shake / open / close / on / toggle"},
        {"name": "SoundVolume", "type": "Float", "default": "1.0", "editable": True, "category": "SI|Sound"},
        {"name": "bShaking", "type": "Boolean", "category": "SI|Internal"},
        {"name": "ShakeT", "type": "Float", "category": "SI|Internal"},
        {"name": "ShakeAmp", "type": "Float", "default": "5.0", "category": "SI|Internal"},
        {"name": "ShakeBase", "type": "Rotator", "category": "SI|Internal"},
        {"name": "GlowMIDs", "type": "obj:/Script/Engine.MaterialInstanceDynamic", "container": "Array", "category": "SI|Internal"},
        {"name": "bAnimating", "type": "Boolean", "category": "SI|Internal"},
        {"name": "AnimT", "type": "Float", "category": "SI|Internal"},
        {"name": "AnimDur", "type": "Float", "default": "1.0", "category": "SI|Internal"},
        {"name": "AnimFromLoc", "type": "Vector", "category": "SI|Internal"},
        {"name": "AnimToLoc", "type": "Vector", "category": "SI|Internal"},
        {"name": "AnimFromRot", "type": "Rotator", "category": "SI|Internal"},
        {"name": "AnimToRot", "type": "Rotator", "category": "SI|Internal"},
    ])
    t.add_fns(PROP, ["ApplyLight"])
    t.write(PROP, PROP_DSL)
    t.compile(PROP)
    t.py('E.set_cdo(%r, {"light_color": {"$color": [1.0, 0.72, 0.42, 1.0]}})\nE.save(%r)\n"ok"' % (PROP, PROP))


if __name__ == "__main__":
    build(TB())
