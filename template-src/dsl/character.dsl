; BP_SI_Character — shared behaviour of every story character on the standard skeleton.
; Scripted movement, facing, gestures, expressions, head look-at. Driven by BP_SI_Director.

(fn `UserConstructionScript`
  (if (`KismetSystemLibrary.IsValid` (`self.CharacterMesh`))
    (`SkeletalMeshComponent.SetSkeletalMeshAsset` (`self.CharacterMesh`) :`self` (`self.Mesh`)))
  (if (`KismetSystemLibrary.IsValidClass` (`self.AnimClass`))
    (`SkeletalMeshComponent.SetAnimInstanceClass` (`self.AnimClass`) :`self` (`self.Mesh`)))
  (`CapsuleComponent.SetCapsuleSize` (`self.CapsuleRadius`) (`self.CapsuleHalfHeight`) true :`self` (`self.CapsuleComponent`))
  (`SceneComponent.K2_SetRelativeLocationAndRotation` (`KismetMathLibrary.MakeVector` 0.0 0.0 (- (`self.CapsuleHalfHeight`))) (`KismetMathLibrary.MakeRotator` 0.0 0.0 -90.0) false false :`self` (`self.Mesh`))
  (`SceneComponent.SetRelativeScale3D` (`KismetMathLibrary.MakeVector` (`self.MeshScale`) (`self.MeshScale`) (`self.MeshScale`)) :`self` (`self.Mesh`))
  ; emote bubble above the head (EmoteZ = height above the feet, 0 = just above the capsule)
  (`SceneComponent.K2_SetRelativeLocation` (`KismetMathLibrary.MakeVector` 0.0 0.0 (select `bool` (> (`self.EmoteZ`) 0.0) :`true` (- (`self.EmoteZ`) (`self.CapsuleHalfHeight`)) :`false` (+ (`self.CapsuleHalfHeight`) 14.0))) false false :`self` (`self.EmoteWidget`)))

(event `self.ReceiveBeginPlay`
  ; cameras (player boom and story rig) never collide with characters
  (`PrimitiveComponent.SetCollisionResponseToChannel` "ECC_Camera" "ECR_Ignore" :`self` (`self.CapsuleComponent`))
  (`PrimitiveComponent.SetCollisionResponseToChannel` "ECC_Camera" "ECR_Ignore" :`self` (`self.Mesh`))
  (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (`self.WalkSpeed`))
  (if (`self.bStartHidden`)
    (`self.SI_SetHidden` true))
  (if (`KismetSystemLibrary.IsValid` (`SkeletalMeshComponent.GetSkeletalMeshAsset` (`self.Mesh`)))
    (set `self.MorphNames` (`SkeletalMesh.K2_GetAllMorphTargetNames` (`SkeletalMeshComponent.GetSkeletalMeshAsset` (`self.Mesh`)))))
  (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `Blink`) 3.7 true false (`KismetMathLibrary.RandomFloatInRange` 0.5 3.5) 0.0))

(event `Blink`
  (set `self.BlinkT` 0.16))

(event `self.ReceiveTick`
  (params (DeltaSeconds))
  (if (`self.bAutoMoving`) (`self.TickMove` DeltaSeconds))
  (if (`self.bTurning`) (`self.TickTurn` DeltaSeconds))
  (`self.TickFace` DeltaSeconds))

; ---------------------------------------------------------------- movement
(event `SI_MoveTo`
  (params (Goal :type "Vector Structure") (bRun :type Boolean) (Radius :type Float))
  (set `self.MoveGoal` Goal)
  (set `self.AcceptRadius` (`KismetMathLibrary.FMax` Radius 20.0))
  (bind _speed (select `bool` bRun :`true` (`self.RunSpeed`) :`false` (`self.WalkSpeed`)))
  (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) _speed)
  (`KismetArrayLibrary.Array_Clear` (`self.PathPoints`))
  (bind _path (`NavigationSystemV1.FindPathToLocationSynchronously` (`self.K2_GetActorLocation`) Goal self null))
  (if (`KismetSystemLibrary.IsValid` _path)
    (if (>= (`KismetArrayLibrary.Array_Length` (`NavigationPath.PathPoints` _path)) 2)
      (set `self.PathPoints` (`NavigationPath.PathPoints` _path))))
  (if (< (`KismetArrayLibrary.Array_Length` (`self.PathPoints`)) 1)
    (`KismetArrayLibrary.Array_Add` (`self.PathPoints`) Goal)
    ; a partial path ends short of the mark: walk the rest in a straight line
    (else
      (if (> (`KismetMathLibrary.VSizeXY` (- Goal (`|GetArrayItem` (`self.PathPoints`) (- (`KismetArrayLibrary.Array_Length` (`self.PathPoints`)) 1)))) 30.0)
        (`KismetArrayLibrary.Array_Add` (`self.PathPoints`) Goal))))
  (set `self.PathIndex` 0)
  (set `self.MoveTimeLeft` (+ (* (/ (`KismetMathLibrary.Vector_Distance` (`self.K2_GetActorLocation`) Goal) (`KismetMathLibrary.FMax` _speed 50.0)) 1.8) 4.0))
  (set `self.bTurning` false)
  (set `self.bArriveFace` false)
  (set `self.StuckT` 0.0)
  (set `self.bAutoMoving` true))

; optional: turn to this yaw once the current scripted move arrives (call right after SI_MoveTo)
(event `SI_SetArriveYaw`
  (params (Yaw :type Float))
  (set `self.ArriveYaw` Yaw)
  (set `self.bArriveFace` true))

(fn `TickMove`
  (params (Dt :type Float))
  (bind _loc (`self.K2_GetActorLocation`))
  (bind _pt (`|GetArrayItem` (`self.PathPoints`) (`self.PathIndex`)))
  (bind _d (`KismetMathLibrary.MakeVector` (- (.x _pt) (.x _loc)) (- (.y _pt) (.y _loc)) 0.0))
  (bind _last (>= (`self.PathIndex`) (- (`KismetArrayLibrary.Array_Length` (`self.PathPoints`)) 1)))
  (set `self.MoveTimeLeft` (- (`self.MoveTimeLeft`) Dt))
  ; standing still while trying to walk = something is in the way (usually another character on the goal)
  (set `self.StuckT` (select `bool` (< (`KismetMathLibrary.VSizeXY` (`self.GetVelocity`)) 12.0) :`true` (+ (`self.StuckT`) Dt) :`false` 0.0))
  (if (< (`KismetMathLibrary.VSize` _d) (select `bool` _last :`true` (`self.AcceptRadius`) :`false` 45.0))
    (if _last
      (`self.FinishMove` false)
      (else (set `self.PathIndex` (+ (`self.PathIndex`) 1))))
    (elif (<= (`self.MoveTimeLeft`) 0.0)
      (`self.FinishMove` true)
      (elif (> (`self.StuckT`) 0.9)
        ; close enough: stop politely next to whoever stands there; far away: snap to the mark so the story can go on
        (`self.FinishMove` (> (`KismetMathLibrary.VSizeXY` (- (`self.MoveGoal`) _loc)) 170.0))
        (else
          (`self.AddMovementInput` (`KismetMathLibrary.Normal` _d 0.0001) 1.0 true))))))

(event `FinishMove`
  (params (bSnap :type Boolean))
  (set `self.bAutoMoving` false)
  (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (`self.WalkSpeed`))
  (if bSnap
    (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` "SI_WARN move timed out, snapping: " (`KismetStringLibrary.Conv_NameToString` (`self.SI_Id`))) false true)
    ; TeleportTo nudges the capsule out of whatever already stands on the mark
    (`self.K2_TeleportTo` (`KismetMathLibrary.MakeVector` (.x (`self.MoveGoal`)) (.y (`self.MoveGoal`)) (.z (`self.K2_GetActorLocation`))) (`self.K2_GetActorRotation`)))
  (if (`self.bArriveFace`)
    (set `self.bArriveFace` false)
    (`self.SI_FaceYaw` (`self.ArriveYaw`)))
  (`self.OnMoveFinished` self))

(event `SI_StopMove`
  (set `self.bAutoMoving` false))

(event `SI_Teleport`
  (params (Location :type "Vector Structure") (Yaw :type Float))
  (set `self.bAutoMoving` false)
  (set `self.bTurning` false)
  ; a teleport is a new situation: stop looking at whoever the last line was spoken to (the head would stay twisted that way)
  (set `self.LookAtActor` null)
  (set `self.bLookAt` false)
  (`self.K2_SetActorLocationAndRotation` (+ Location (`KismetMathLibrary.MakeVector` 0.0 0.0 (+ (`self.CapsuleHalfHeight`) 2.0))) (`KismetMathLibrary.MakeRotator` 0.0 0.0 Yaw) false true))

; ---------------------------------------------------------------- facing
(event `SI_FaceLocation`
  (params (Target :type "Vector Structure"))
  (set `self.TurnTargetYaw` (.yaw (`KismetMathLibrary.FindLookAtRotation` (`self.K2_GetActorLocation`) Target)))
  (set `self.bTurning` true))

(event `SI_FaceYaw`
  (params (Yaw :type Float))
  (set `self.TurnTargetYaw` Yaw)
  (set `self.bTurning` true))

(fn `TickTurn`
  (params (Dt :type Float))
  (bind _cur (`self.K2_GetActorRotation`))
  (bind _target (`KismetMathLibrary.MakeRotator` 0.0 0.0 (`self.TurnTargetYaw`)))
  (`self.K2_SetActorRotation` (`KismetMathLibrary.RInterpTo_Constant` _cur _target Dt (`self.TurnSpeed`)) false)
  (if (< (`KismetMathLibrary.Abs` (.yaw (`KismetMathLibrary.NormalizedDeltaRotator` _cur _target))) 1.5)
    (set `self.bTurning` false)))

; ---------------------------------------------------------------- face: look-at, talk, blink, expression
(event `SI_LookAt`
  (params (Target :type "Actor Object Reference"))
  (set `self.LookAtActor` Target)
  (set `self.bLookAt` (`KismetSystemLibrary.IsValid` Target)))

(event `SI_SetTalking`
  (params (bNewTalking :type Boolean))
  (set `self.bTalking` bNewTalking))

(event `SI_SetExpression`
  (params (Expr :type Name))
  (bind _morph (select `bool` (or (== Expr "neutral") (== Expr "None")) :`true` "None" :`false` (`KismetStringLibrary.Conv_StringToName` (`KismetStringLibrary.Concat_StrStr` "exp_" (`KismetStringLibrary.Conv_NameToString` Expr))) :!type "Name"))
  (if (!= _morph (`self.ExprMorph`))
    (`SkeletalMeshComponent.SetMorphTarget` (`self.ExprPrev`) 0.0 true :`self` (`self.Mesh`))
    (set `self.ExprPrev` (`self.ExprMorph`))
    (set `self.ExprMorph` _morph)
    (set `self.ExprAlpha` 0.0))
  (set `self.Expression` Expr)
  ; no facial morph for this expression on this model: act it out with a bubble
  (if (and (`self.bEmoteFallback`) (!= _morph "None") (not (`KismetArrayLibrary.Array_Contains` (`self.MorphNames`) (`KismetStringLibrary.Conv_NameToString` _morph))))
    (bind (_emote _has) (`BlueprintMapLibrary.Map_Find` (`self.ExprEmotes`) Expr))
    (if _has (`self.SI_Emote` _emote)))
  (`self.OnExpression` self Expr))

; comic bubble above the head: exclaim question dots heart anger sweat music idea sleep star cry laugh gloom shock
(event `SI_Emote`
  (params (Emote :type Name))
  (bind (_tex _found) (`BlueprintMapLibrary.Map_Find` (`self.Emotes`) Emote))
  (bind (_w _ok) (cast `/Game/SI/UI/WBP_SI_Emote` (`WidgetComponent.GetUserWidgetObject` (`self.EmoteWidget`)) :!pure true))
  (if (and _found _ok)
    (`/Game/SI/UI/WBP_SI_Emote.Play` _tex 2.4 :`self` _w)))

(fn `TickFace`
  (params (Dt :type Float))
  ; head look-at target, smoothed
  (if (and (`self.bLookAt`) (`KismetSystemLibrary.IsValid` (`self.LookAtActor`)))
    (bind _ch (cast `/Game/SI/Characters/BP_SI_Character` (`self.LookAtActor`) :!pure true))
    (if (`KismetSystemLibrary.IsValid` _ch)
      (set `self.LookAtLocation` (`/Game/SI/Characters/BP_SI_Character.GetAimPoint` "head" 0.0 :`self` _ch))
      (else (set `self.LookAtLocation` (`Actor.K2_GetActorLocation` (`self.LookAtActor`))))))
  ; never twist the neck to look behind: beyond ~100 degrees the head relaxes
  (bind _to (- (`self.LookAtLocation`) (`self.K2_GetActorLocation`)))
  (bind _front (> (`KismetMathLibrary.Dot_VectorVector` (`KismetMathLibrary.Normal` (`KismetMathLibrary.MakeVector` (.x _to) (.y _to) 0.0) 0.0001) (`self.GetActorForwardVector`)) -0.17))
  (set `self.LookAtAlpha` (`KismetMathLibrary.FInterpTo` (`self.LookAtAlpha`) (select `bool` (and (`self.bLookAt`) _front) :`true` 1.0 :`false` 0.0) Dt 4.0))
  ; talking mouth flap (morph target exp_talk, ignored by meshes without it)
  (set `self.TalkAlpha` (`KismetMathLibrary.FInterpTo` (`self.TalkAlpha`) (select `bool` (`self.bTalking`) :`true` 1.0 :`false` 0.0) Dt 10.0))
  (`SkeletalMeshComponent.SetMorphTarget` "exp_talk" (* (`self.TalkAlpha`) (+ 0.45 (* 0.55 (`KismetMathLibrary.Sin` (* (`KismetSystemLibrary.GetGameTimeInSeconds`) 15.0))))) true :`self` (`self.Mesh`))
  ; blink
  (if (> (`self.BlinkT`) 0.0)
    (set `self.BlinkT` (- (`self.BlinkT`) Dt))
    (`SkeletalMeshComponent.SetMorphTarget` "exp_blink" (`KismetMathLibrary.Sin` (* 3.14159 (`KismetMathLibrary.FClamp` (/ (`self.BlinkT`) 0.16) 0.0 1.0))) true :`self` (`self.Mesh`)))
  ; expression cross-fade
  (if (< (`self.ExprAlpha`) 1.0)
    (set `self.ExprAlpha` (`KismetMathLibrary.FMin` (+ (`self.ExprAlpha`) (* Dt 6.0)) 1.0))
    (`SkeletalMeshComponent.SetMorphTarget` (`self.ExprMorph`) (`self.ExprAlpha`) true :`self` (`self.Mesh`))
    (`SkeletalMeshComponent.SetMorphTarget` (`self.ExprPrev`) (- 1.0 (`self.ExprAlpha`)) true :`self` (`self.Mesh`))))

; ---------------------------------------------------------------- gestures
(fn `SI_PlayGesture`
  (params (Gesture :type Name))
  (returns (Duration :type Float))
  (`|GetDataTableRow` (`self.Gestures`) Gesture
    (:`then`
      (bind (_anim _upper _loop _bin _bout _rate) (break `/Game/SI/Data/S_SI_Gesture` _returnvalue))
      (if (`KismetSystemLibrary.IsValid` _anim)
        (`AnimInstance.PlaySlotAnimationAsDynamicMontage` _anim (`KismetMathLibrary.SelectName` "UpperBody" "DefaultSlot" _upper) _bin _bout _rate (select `bool` _loop :`true` 9999 :`false` 1) -1.0 0.0 :`self` (`SkeletalMeshComponent.GetAnimInstance` (`self.Mesh`)))
        (return (/ (`AnimSequenceBase.GetPlayLength` _anim) (`KismetMathLibrary.FMax` _rate 0.05))))
      (return 0.0))
    (:`RowNotFound`
      (return 0.0))))

(event `SI_StopGesture`
  (`AnimInstance.StopSlotAnimation` 0.25 "DefaultSlot" :`self` (`SkeletalMeshComponent.GetAnimInstance` (`self.Mesh`)))
  (`AnimInstance.StopSlotAnimation` 0.25 "UpperBody" :`self` (`SkeletalMeshComponent.GetAnimInstance` (`self.Mesh`))))

; ---------------------------------------------------------------- helpers used by the camera rig
; where somebody who looks at this character should look ("head" = the face, on big-headed characters well above the bone)
(fn `GetAimPoint`
  (params (Bone :type Name) (ZOffset :type Float))
  (returns (Point :type "Vector Structure"))
  (if (`SceneComponent.DoesSocketExist` Bone :`self` (`self.Mesh`))
    (bind _p (`SceneComponent.GetSocketLocation` Bone :`self` (`self.Mesh`)))
    (if (== Bone "head")
      (return (+ _p (`KismetMathLibrary.MakeVector` 0.0 0.0 (+ ZOffset (`self.HeadOffset`))))))
    (return (+ _p (`KismetMathLibrary.MakeVector` 0.0 0.0 ZOffset))))
  (return (+ (`self.K2_GetActorLocation`) (`KismetMathLibrary.MakeVector` 0.0 0.0 (+ (* (`self.CapsuleHalfHeight`) 0.75) ZOffset)))))

; height above the floor (cm) of a bone of the standard 180 cm mannequin - the unit every shot of DT_SI_Shots is written in
(fn `StdBoneZ`
  (params (Bone :type Name))
  (returns (Z :type Float))
  (locals (H :type Float))
  (set `local.H` 95.9)
  (if (== Bone "spine_01") (set `local.H` 99.6))
  (if (== Bone "spine_02") (set `local.H` 106.2))
  (if (== Bone "spine_03") (set `local.H` 113.4))
  (if (== Bone "spine_04") (set `local.H` 121.9))
  (if (== Bone "spine_05") (set `local.H` 141.1))
  (if (== Bone "neck_01") (set `local.H` 152.8))
  (if (== Bone "neck_02") (set `local.H` 157.8))
  (if (== Bone "head") (set `local.H` 162.6))
  (if (== Bone "root") (set `local.H` 0.0))
  (return (`local.H`)))

; The story camera frames every character "like a standard 180 cm adult". `StdHeight` says how many cm of such an
; adult the shot shows from the bottom to the top of the picture (close-up about 57, medium 140, full shot 270).
; Characters with other proportions (ChinZ > 0: chin height, HeadSize: head height, BodyTop: top of the hat) get
;   * a picture height that goes from "the HEAD is as big on screen as usual" (close-up) to "the whole BODY, hat
;     included, is as big as usual" (full shot)  -> GetFrameScale
;   * the same headroom: the top of the head sits at the same place of the picture as it would for the standard
;     adult (shots that do not show the head at all aim at the same part of the body instead)  -> GetFramePoint
; so a big-headed cartoon character is framed sensibly by every shot of the table without per-character tuning.
(fn `GetFrameScale`
  (params (StdHeight :type Float))
  (returns (Scale :type Float))
  (if (<= (`self.ChinZ`) 1.0)
    (return (/ (`self.CapsuleHalfHeight`) 90.0)))
  (bind _rh (/ (`KismetMathLibrary.FMax` (`self.HeadSize`) 1.0) 26.3))
  (bind _rb (/ (`KismetMathLibrary.FMax` (`self.BodyTop`) (+ (`self.ChinZ`) (`self.HeadSize`))) 180.5))
  (bind _h (`KismetMathLibrary.FMax` StdHeight 1.0))
  (if (<= _h 57.0)
    (return _rh))
  (if (>= _h 270.0)
    (return _rb))
  (return (/ (`KismetMathLibrary.Lerp` (* 57.0 _rh) (* 270.0 _rb) (/ (- _h 57.0) 213.0)) _h)))

(fn `GetFramePoint`
  (params (Bone :type Name) (ZOffset :type Float) (StdHeight :type Float))
  (returns (Point :type "Vector Structure"))
  (bind _has (`SceneComponent.DoesSocketExist` Bone :`self` (`self.Mesh`)))
  (bind _loc (`self.K2_GetActorLocation`))
  (bind _h (`KismetMathLibrary.FMax` StdHeight 1.0))
  ; a close-up leaves room for the dialogue box: the face sits above the middle of the picture (9% of its height in a
  ; close-up, nothing from a medium close-up on)
  (bind _lift (* 0.09 (`KismetMathLibrary.FClamp` (- 1.0 (/ (- _h 57.0) 41.0)) 0.0 1.0)))
  (if (<= (`self.ChinZ`) 1.0)
    ; standard proportions (possibly scaled as a whole): follow the bone itself
    (bind _k (/ (`self.CapsuleHalfHeight`) 90.0))
    (if _has
      (return (+ (`SceneComponent.GetSocketLocation` Bone :`self` (`self.Mesh`)) (`KismetMathLibrary.MakeVector` 0.0 0.0 (* (- ZOffset (* _lift _h)) _k)))))
    (return (+ _loc (`KismetMathLibrary.MakeVector` 0.0 0.0 (+ (* (`self.CapsuleHalfHeight`) 0.75) (* (- ZOffset (* _lift _h)) _k))))))
  (bind _zs (+ (`self.StdBoneZ` Bone) ZOffset))
  (bind _rh (/ (`KismetMathLibrary.FMax` (`self.HeadSize`) 1.0) 26.3))
  (bind _t (`KismetMathLibrary.FClamp` (/ (- _h 57.0) 213.0) 0.0 1.0))
  ; height of the picture at this character
  (bind _hc (* _h (`self.GetFrameScale` _h)))
  ; where the top of a standard head sits in the standard picture: 0 = bottom edge, 1 = top edge
  (bind _f (/ (- 180.5 (- _zs (* _h 0.5))) _h))
  ; top of this character's head; a hat counts from medium shots on (close shots crop it rather than push the face
  ; down behind the dialogue box)
  (bind _top (+ (`self.ChinZ`) (`self.HeadSize`)))
  (bind _anchor (+ _top (* (- (`KismetMathLibrary.FMax` (`self.BodyTop`) _top) _top) (`KismetMathLibrary.FClamp` (* (- _t 0.2) 2.5) 0.0 1.0))))
  (bind _z (select `bool` (<= _f 1.15)
    :`true` (- _anchor (* (+ (- _f 0.5) _lift) _hc))
    ; the head is not in the picture: aim at the same part of the body (feet -> feet, chin -> chin)
    :`false` (select `bool` (<= _zs 154.2)
      :`true` (/ (* _zs (`self.ChinZ`)) 154.2)
      :`false` (+ (`self.ChinZ`) (* (- _zs 154.2) _rh)))))
  (bind _xy (select `bool` _has :`true` (`SceneComponent.GetSocketLocation` Bone :`self` (`self.Mesh`)) :`false` _loc))
  (return (`KismetMathLibrary.MakeVector` (.x _xy) (.y _xy) (+ (- (.z _loc) (`self.CapsuleHalfHeight`)) _z))))

; hidden characters have no collision, so their movement is frozen too (otherwise they would fall out of the world)
(event `SI_SetHidden`
  (params (bHide :type Boolean))
  (`self.SetActorHiddenInGame` bHide)
  (`self.SetActorEnableCollision` (not bHide))
  (if bHide
    (set `self.bAutoMoving` false)
    (`CharacterMovementComponent.SetMovementMode` "MOVE_None" 0 :`self` (`self.CharacterMovement`))
    (else (`CharacterMovementComponent.SetMovementMode` "MOVE_Walking" 0 :`self` (`self.CharacterMovement`)))))

; ---------------------------------------------------------------- generic script events
(event `/Game/SI/Core/BPI_SI_Actor.SI_Event`
  (params (EventName) (Param))
  (switch `name` EventName
    (:`show` (`self.SI_SetHidden` false))
    (:`hide` (`self.SI_SetHidden` true))
    (:`stop` (`self.SI_StopMove`) (`self.SI_StopGesture`))
    (:`emote` (`self.SI_Emote` (`KismetStringLibrary.Conv_StringToName` Param)))))
