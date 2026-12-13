"""Step 8: animation blueprint of story characters (standard skeleton = UE5 mannequin).

ABP_SI_Character = the stock locomotion blueprint (idle / walk / run / jump) plus what a story needs:
  - DefaultSlot : full-body gestures (bow, cheer ...)
  - UpperBody   : gestures layered on top of locomotion from spine_01 up (wave, shrug, point ... while walking or standing)
  - head look-at: the head turns to whoever the character talks to
"""
from tb import TB, BT, AT, ADSL

CH = "/Game/SI/Characters"
ABP = CH + "/ABP_SI_Character"
SRC = "/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"

EVENT_DSL = r'''
(event `self.BlueprintInitializeAnimation`
  ; the owner can be a dying instance while its Blueprint is being recompiled in the editor: guard every access
  (if (`KismetSystemLibrary.IsValid` (`self.GetOwningActor`))
    (bind (_ch _ok) (cast `Character` (`self.GetOwningActor`) :!pure true))
    (if _ok
      (set `self.Character` _ch)
      (set `self.MovementComponent` (`Character.CharacterMovement` _ch))
      (set `self.SIChar` (cast `/Game/SI/Characters/BP_SI_Character` (`self.GetOwningActor`) :!pure true)))))

; Characters with other proportions than the mannequin (re-bound with the proportional fit) take shorter steps: the
; locomotion blend space is driven by speed / Stride, so a short-legged character jogs where the mannequin would walk,
; and beyond the fastest sample the cycle simply plays faster. Feet keep up with the ground for any leg length.
(event `self.BlueprintUpdateAnimation`
  (params (DeltaTimeX :type "Float (single-precision)"))
  (if (`KismetSystemLibrary.IsValid` (`self.Character`))
    (set `self.Velocity` (`MovementComponent.Velocity` (`self.MovementComponent`)))
    (set `self.StrideScale` 1.0)
    (if (`KismetSystemLibrary.IsValid` (`self.SIChar`))
      (set `self.StrideScale` (`KismetMathLibrary.FClamp` (`/Game/SI/Characters/BP_SI_Character.Stride` (`self.SIChar`)) 0.1 4.0)))
    (set `self.GroundSpeed` (/ (`KismetMathLibrary.VSizeXY` (`self.Velocity`)) (`self.StrideScale`)))
    (set `self.LocoRate` (`KismetMathLibrary.FClamp` (/ (`self.GroundSpeed`) 600.0) 1.0 1.8))
    (bind _dir (`self.CalculateDirection` (`self.Velocity`) (`Actor.K2_GetActorRotation` (`self.Character`))))
    (set `self.Direction` (select `bool` (`CharacterMovementComponent.bOrientRotationToMovement` (`self.MovementComponent`)) :`false` _dir :`true` (`KismetMathLibrary.FClamp` _dir -45.0 45.0) :!type "Float (double-precision)"))
    (set `self.ShouldMove` (and (> (`self.GroundSpeed`) 3.0) (!= (`CharacterMovementComponent.GetCurrentAcceleration` (`self.MovementComponent`)) _)))
    (set `self.IsFalling` (`NavMovementComponent.IsFalling` (`self.MovementComponent`)))))
'''

ANIM_DSL = r'''
(animgraph `AnimGraph`
  (bind StateMachine_1 (`StateMachine` :`Machine` `Main States`))
  (bind Slot_0 (`Slot` :`Source` StateMachine_1))
  (bind SaveBase (`SaveCachedPose` :`CacheName` "SI_Base" :`Pose` Slot_0))
  (bind UseBaseA (`UseCachedPose` :`Cache` "SI_Base"))
  (bind UseBaseB (`UseCachedPose` :`Cache` "SI_Base"))
  (bind UpperSlot (`Slot` :`Source` UseBaseB :`SlotName` "UpperBody"))
  (bind Layered (`LayeredBoneBlend` :`BasePose` UseBaseA :`BlendPoses_0` UpperSlot
    :`LayerSetup` [(struct :`BranchFilters` [(struct :`BoneName` "spine_01" :`BlendDepth` 0)])]
    :`BlendWeights` [1.0] :`bMeshSpaceRotationBlend` true))
  (bind ToComp (`LocalToComponentSpace` :`LocalPose` Layered))
  (bind Look (`LookAt` :`ComponentPose` ToComp
    :`BoneToModify` (struct :`BoneName` "head")
    :`LookAtLocation` (`PropertyAccess|SIChar.LookAtLocation`)
    :`LookAt_Axis` (struct :`Axis` (0 1 0))
    :`bUseLookUpAxis` true
    :`LookUp_Axis` (struct :`Axis` (1 0 0))
    :`LookAtClamp` 58.0
    :`Alpha` (`PropertyAccess|SIChar.LookAtAlpha`)))
  ; the foot IK rig pulls the feet to ik_foot_l / ik_foot_r; those are animated for the mannequin's legs, so they are
  ; put on the real feet first (no change for the mannequin, essential for re-bound characters with other proportions)
  (bind IkL (`CopyBone` :`ComponentPose` Look :`SourceBone` (struct :`BoneName` "foot_l") :`TargetBone` (struct :`BoneName` "ik_foot_l")
    :`bCopyTranslation` true :`bCopyRotation` true :`bCopyScale` false :`ControlSpace` BCS_ComponentSpace))
  (bind IkR (`CopyBone` :`ComponentPose` IkL :`SourceBone` (struct :`BoneName` "foot_r") :`TargetBone` (struct :`BoneName` "ik_foot_r")
    :`bCopyTranslation` true :`bCopyRotation` true :`bCopyScale` false :`ControlSpace` BCS_ComponentSpace))
  (bind ToLocal (`ComponentToLocalSpace` :`ComponentPose` IkR))
  (bind ControlRig_0 (`ControlRig` :`Source` ToLocal :`ShouldDoIKTrace` (not (`self.IsFalling`)) :`ControlRigAssetReference` (struct :`BlueprintRigClass` /Game/Characters/Mannequins/Rigs/CR_Mannequin_FootIK.CR_Mannequin_FootIK_C) :`AlphaBoolBlend` (struct :`BlendOption` Linear)))
  (bind Root_0 (`Root` :`Result` ControlRig_0))
  (bind StateMachine_0 (`StateMachine` :`Machine` `Locomotion`))
  (bind SaveCachedPose_0 (`SaveCachedPose` :`CacheName` "Locomotion" :`Pose` StateMachine_0)))
'''


def build(t):
    t.py(r'''
if not E.exists(%(dst)r):
    unreal.EditorAssetLibrary.duplicate_asset(%(src)r, %(dst)r)
    E.save(%(dst)r)
"ok"
''' % {"src": SRC, "dst": ABP})
    t.add_vars(ABP, [
        {"name": "SIChar", "type": "obj:/Game/SI/Characters/BP_SI_Character.BP_SI_Character_C", "category": "SI"},
        {"name": "StrideScale", "type": "Float", "default": "1.0", "category": "SI"},
        {"name": "LocoRate", "type": "Float", "default": "1.0", "category": "SI"},
    ])
    t.write(ABP, EVENT_DSL)
    t.call(BT, "CompileBlueprint", {"blueprint": t.ref(ABP)})
    t.write(ABP, ANIM_DSL, scope="AnimGraph", anim=True)
    # locomotion: the walk / run cycle speeds up when the (stride-scaled) speed is beyond the fastest sample
    r = t.call(ADSL, "Read", {"assetPath": ABP, "scope": ""})
    if ":`PlayRate` (`self.LocoRate`)" not in r["dsl"]:
        old = ":`Y` (`self.GroundSpeed`)"
        if old not in r["dsl"]:
            raise RuntimeError("ABP locomotion state changed: cannot find the blend space player")
        t.call(ADSL, "Edit", {"assetPath": ABP, "revision": r["revision"],
                              "edits": [{"oldString": old, "newString": old + " :`PlayRate` (`self.LocoRate`)"}]})
    t.compile(ABP)


if __name__ == "__main__":
    build(TB())
