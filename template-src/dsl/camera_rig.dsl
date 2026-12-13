; BP_SI_CameraRig — the story camera. Framings are rows of DT_SI_Shots (景别表), so a script only names a shot
; ("CU", "OTS", "TWO" ...) and a move ("PushIn", "PanL" ...). BP_SI_Director calls SI_Shot / SI_Adjust / SI_Move / SI_Release.
;
; Modes:  Orbit  camera on a sphere around the subject (azimuth measured from the subject's facing, or from the
;                line towards `Other` when there is a dialogue partner)
;         OTS    over the shoulder of `Other`, looking at the subject
;         Two    both characters in frame, camera square to the line between them
;         POV    from the subject's eyes
;         Marker camera stands at a marker actor (looks at the subject when one is given)
; The 180-degree rule is kept automatically: a new shot stays on the side of the action line the camera was on.

(event `self.ReceiveBeginPlay`
  (`CineCameraComponent.SetCurrentAperture` (`self.Aperture`) :`self` (`self.Camera`)))

(event `self.ReceiveTick`
  (params (DeltaSeconds))
  (if (`self.bActive`) (`self.UpdateCamera` DeltaSeconds)))

; the point of an actor a shot aims at. H = how many cm of a standard adult the shot shows from bottom to top:
; characters translate bone, offset and shot size to their own proportions (BP_SI_Character.GetFramePoint)
(fn `AimOf`
  (params (A :type "Actor Object Reference") (Bone :type Name) (Z :type Float) (H :type Float))
  (returns (P :type "Vector Structure"))
  (bind (_ch _ok) (cast `/Game/SI/Characters/BP_SI_Character` A :!pure true))
  (if _ok
    (return (`/Game/SI/Characters/BP_SI_Character.GetFramePoint` Bone Z H :`self` _ch)))
  (if (`KismetSystemLibrary.IsValid` A)
    (bind (_origin _extent) (`Actor.GetActorBounds` false false :`self` A))
    (return (+ _origin (`KismetMathLibrary.MakeVector` 0.0 0.0 Z))))
  (return (`self.K2_GetActorLocation`)))

; smallest azimuth (from Az0 up to 58 degrees) at which a partner standing Sep away on the action line is outside
; a lens of HalfFov at distance D; when the two stand too close for that, the widest angle tried: the partner then
; only cuts into the edge of the picture instead of standing in front of the speaker
(fn `CleanAz`
  (params (Sep :type Float) (D :type Float) (HalfFov :type Float) (Az0 :type Float) (Body :type Float))
  (returns (Az :type Float))
  (locals (A :type Float))
  (set `local.A` Az0)
  (while (and (< (`local.A`) 58.0)
              (<= (- (* Sep (`KismetMathLibrary.DegSin` (`local.A`))) Body)
                  (* (* (`KismetMathLibrary.DegTan` HalfFov) 1.08) (- D (* Sep (`KismetMathLibrary.DegCos` (`local.A`)))))))
    (set `local.A` (+ (`local.A`) 3.0)))
  (return (`local.A`)))

; ---------------------------------------------------------------- shot selection
(event `SI_Shot`
  (params (Shot :type Name) (InSubject :type "Actor Object Reference") (InOther :type "Actor Object Reference") (InMarker :type "Actor Object Reference") (Blend :type Float))
  (bind _cm (`GameplayStatics.GetPlayerCameraManager` 0))
  (if (`self.bActive`)
    (set `self.StartLoc` (`self.K2_GetActorLocation`))
    (set `self.StartRot` (`self.K2_GetActorRotation`))
    (set `self.StartFOV` (`self.CurFOV`))
    (else
      (set `self.StartLoc` (`PlayerCameraManager.GetCameraLocation` _cm))
      (set `self.StartRot` (`PlayerCameraManager.GetCameraRotation` _cm))
      (set `self.StartFOV` (`PlayerCameraManager.GetFOVAngle` _cm))))
  (set `self.bMarkerLook` (`KismetSystemLibrary.IsValid` InSubject))
  (set `self.MarkerFocus` 0.0)
  (set `self.Subject` (select `bool` (`KismetSystemLibrary.IsValid` InSubject) :`true` InSubject :`false` (`GameplayStatics.GetPlayerPawn` 0)))
  (set `self.Other` InOther)
  (set `self.Marker` InMarker)
  (`|GetDataTableRow` (`self.Shots`) Shot
    (:`then`
      (bind (_mode _az _el _dist _bone _aimz _fov) (break `/Game/SI/Data/S_SI_Shot` _returnvalue))
      (set `self.Mode` _mode)
      (set `self.Az` _az)
      (set `self.El` _el)
      (set `self.Dist` _dist)
      (set `self.AimBone` _bone)
      (set `self.AimZ` _aimz)
      (set `self.FOV` _fov))
    (:`RowNotFound`
      (set `self.Mode` "None")))
  ; over-the-shoulder needs a shoulder: a big-headed cartoon partner in the foreground would hide the speaker,
  ; so such a pair gets clean singles (shot / reverse shot) instead
  (bind (_pch _ispch) (cast `/Game/SI/Characters/BP_SI_Character` (`self.Other`) :!pure true))
  (if (and _ispch (== (`self.Mode`) "OTS"))
    (if (> (`/Game/SI/Characters/BP_SI_Character.ChinZ` _pch) 1.0)
      (set `self.Mode` "Orbit")
      (set `self.Az` 20.0)
      (set `self.El` 2.0)
      (set `self.Dist` 285.0)
      (set `self.AimBone` "head")
      (set `self.AimZ` -9.0)
      (set `self.FOV` 34.0)))
  (bind _hasother (and (`KismetSystemLibrary.IsValid` (`self.Other`)) (!= (`self.Other`) (`self.Subject`))))
  (bind _needother (or (== (`self.Mode`) "OTS") (== (`self.Mode`) "Two")))
  (bind _badmarker (and (== (`self.Mode`) "Marker") (not (`KismetSystemLibrary.IsValid` (`self.Marker`)))))
  (if (or (== (`self.Mode`) "None") (and _needother (not _hasother)) _badmarker)
    ; unknown shot, or a two-character framing without a partner: fall back to a medium shot
    (set `self.Mode` "Orbit")
    (set `self.Az` 25.0)
    (set `self.El` 5.0)
    (set `self.Dist` 230.0)
    (set `self.AimBone` "spine_04")
    (set `self.AimZ` 0.0)
    (set `self.FOV` 38.0))
  ; shot size in "cm of a standard adult from the bottom to the top of the picture" (16:9)
  (set `self.StdHeight` (* (* (* 2.0 (`self.Dist`)) (`KismetMathLibrary.DegTan` (* (`self.FOV`) 0.5))) 0.5625))
  (if (== (`self.Mode`) "OTS") (set `self.StdHeight` 125.0))
  (if (== (`self.Mode`) "POV") (set `self.StdHeight` 57.0))
  (if (== (`self.Mode`) "Marker") (set `self.StdHeight` 140.0))
  (if (and (== (`self.Mode`) "Two") _hasother)
    (set `self.StdHeight` (* (* (* 2.0 (+ (`self.Dist`) (* 0.8 (`KismetMathLibrary.Vector_Distance` (`Actor.K2_GetActorLocation` (`self.Subject`)) (`Actor.K2_GetActorLocation` (`self.Other`))))))
                                   (`KismetMathLibrary.DegTan` (* (`self.FOV`) 0.5))) 0.5625)))
  (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` (`self.Subject`) :!pure true))
  (set `self.SubjectScale` 1.0)
  (set `self.OtherScale` 1.0)
  (set `self.OtherFrame` 1.0)
  (set `self.BaseYaw` (.yaw (`Actor.K2_GetActorRotation` (`self.Subject`))))
  (set `self.Side` 1.0)
  (if _isch
    (set `self.SubjectScale` (`/Game/SI/Characters/BP_SI_Character.GetFrameScale` (`self.StdHeight`) :`self` _ch))
    (if (`/Game/SI/Characters/BP_SI_Character.bTurning` _ch)
      (set `self.BaseYaw` (`/Game/SI/Characters/BP_SI_Character.TurnTargetYaw` _ch))))
  (bind (_och _isoch) (cast `/Game/SI/Characters/BP_SI_Character` (`self.Other`) :!pure true))
  (if _isoch
    ; OtherScale: size of the partner's HEAD (the foreground of an over-the-shoulder shot); OtherFrame: the partner at this shot size
    (set `self.OtherScale` (`/Game/SI/Characters/BP_SI_Character.GetFrameScale` 57.0 :`self` _och))
    (set `self.OtherFrame` (`/Game/SI/Characters/BP_SI_Character.GetFrameScale` (`self.StdHeight`) :`self` _och)))
  ; two characters in one frame: room for the larger one
  (if (== (`self.Mode`) "Two")
    (set `self.SubjectScale` (`KismetMathLibrary.FMax` (`self.SubjectScale`) (`self.OtherFrame`))))
  (if _hasother
    (bind _s (`Actor.K2_GetActorLocation` (`self.Subject`)))
    (bind _o (`Actor.K2_GetActorLocation` (`self.Other`)))
    (set `self.BaseYaw` (.yaw (`KismetMathLibrary.FindLookAtRotation` _s _o)))
    (bind _cross (- (* (- (.x _o) (.x _s)) (- (.y (`self.StartLoc`)) (.y _s))) (* (- (.y _o) (.y _s)) (- (.x (`self.StartLoc`)) (.x _s)))))
    (set `self.Side` (select `bool` (>= _cross 0.0) :`true` 1.0 :`false` -1.0))
    ; clean single: swing a close shot sideways until the dialogue partner is out of frame
    (if (and (== (`self.Mode`) "Orbit") (< (`KismetMathLibrary.Abs` (`self.Az`)) 60.0) (< (`self.El`) 30.0) (< (`self.Dist`) 500.0))
      (set `self.Az` (`self.CleanAz` (`KismetMathLibrary.VSizeXY` (- _o _s)) (* (`self.Dist`) (`self.SubjectScale`)) (* (`self.FOV`) 0.5) (`self.Az`) (* 28.0 (`self.SubjectScale`))))))
  (set `self.MoveType` "None")
  (set `self.MoveT` 0.0)
  (set `self.MoveDur` 0.0)
  (set `self.MoveAmount` 1.0)
  (set `self.bFollowYaw` false)
  (set `self.bAimInit` false)
  (set `self.BlendDur` Blend)
  (set `self.BlendT` 0.0)
  (set `self.bBlending` (> Blend 0.02))
  (if (not (`self.bActive`))
    (set `self.bActive` true)
    (`PlayerController.SetViewTargetWithBlend` self 0.0 "VTBlend_Linear" 0.0 false :`self` (`GameplayStatics.GetPlayerController` 0)))
  (`self.UpdateCamera` 0.0))

; fine tuning of the current shot: degrees added to azimuth / elevation, distance multiplier, FOV override, side flip
; a fixed marker shot focuses this far along its view (cm; 0 = 8 m). Call between SI_Shot and SI_Adjust.
(event `SI_Focus`
  (params (Dist :type Float))
  (set `self.MarkerFocus` Dist))

(event `SI_Adjust`
  (params (AddAz :type Float) (AddEl :type Float) (DistScale :type Float) (NewFOV :type Float) (bFlipSide :type Boolean))
  (set `self.Az` (+ (`self.Az`) AddAz))
  (set `self.El` (+ (`self.El`) AddEl))
  (if (> DistScale 0.01) (set `self.Dist` (* (`self.Dist`) DistScale)))
  (if (> NewFOV 1.0) (set `self.FOV` NewFOV))
  (if bFlipSide (set `self.Side` (* (`self.Side`) -1.0)))
  (`self.UpdateCamera` 0.0))

(event `SI_Move`
  (params (Move :type Name) (Amount :type Float) (Time :type Float))
  (set `self.MoveType` Move)
  (set `self.MoveAmount` (select `bool` (> (`KismetMathLibrary.Abs` Amount) 0.001) :`true` Amount :`false` 1.0))
  (set `self.MoveDur` (select `bool` (> Time 0.05) :`true` Time :`false` 4.0))
  (set `self.MoveT` 0.0)
  (`self.UpdateCamera` 0.0))

(event `SI_Follow`
  (params (bFollow :type Boolean))
  (set `self.bFollowYaw` bFollow))

(event `SI_Release`
  (params (Blend :type Float))
  (if (`self.bActive`)
    (set `self.bActive` false)
    (`PlayerController.SetViewTargetWithBlend` (`GameplayStatics.GetPlayerPawn` 0) Blend "VTBlend_Cubic" 2.0 false :`self` (`GameplayStatics.GetPlayerController` 0))))

; ---------------------------------------------------------------- camera moves (运镜)
; PushIn / PullOut / OrbitL / OrbitR / CraneUp / CraneDown / TruckL / TruckR start from the named framing and move away from it.
; PanL / PanR / TiltUp / TiltDown start turned away and settle onto the named framing (reveal).
(fn `EvalMove`
  (params (Dt :type Float))
  (set `self.MoveT` (+ (`self.MoveT`) Dt))
  (set `self.MvDist` 1.0)
  (set `self.MvAz` 0.0)
  (set `self.MvEl` 0.0)
  (set `self.MvPan` 0.0)
  (set `self.MvTilt` 0.0)
  (set `self.MvTruck` 0.0)
  (set `self.MvRise` 0.0)
  (bind _m (`KismetMathLibrary.FInterpEaseInOut` 0.0 1.0 (`KismetMathLibrary.FClamp` (/ (`self.MoveT`) (`KismetMathLibrary.FMax` (`self.MoveDur`) 0.01)) 0.0 1.0) 2.0))
  (bind _am (* (`self.MoveAmount`) _m))
  (bind _ar (* (`self.MoveAmount`) (- 1.0 _m)))
  (switch `name` (`self.MoveType`)
    (:`PushIn` (set `self.MvDist` (`KismetMathLibrary.FMax` (- 1.0 (* 0.35 _am)) 0.3)))
    (:`PullOut` (set `self.MvDist` (+ 1.0 (* 0.6 _am))))
    (:`OrbitL` (set `self.MvAz` (* 30.0 _am)))
    (:`OrbitR` (set `self.MvAz` (* -30.0 _am)))
    (:`CraneUp` (set `self.MvEl` (* 22.0 _am)) (set `self.MvRise` (* 120.0 _am)))
    (:`CraneDown` (set `self.MvEl` (* -22.0 _am)) (set `self.MvRise` (* -120.0 _am)))
    (:`PanL` (set `self.MvPan` (* 25.0 _ar)))
    (:`PanR` (set `self.MvPan` (* -25.0 _ar)))
    (:`TiltUp` (set `self.MvTilt` (* -22.0 _ar)))
    (:`TiltDown` (set `self.MvTilt` (* 22.0 _ar)))
    (:`TruckL` (set `self.MvTruck` (* -120.0 _am)))
    (:`TruckR` (set `self.MvTruck` (* 120.0 _am)))))

; ---------------------------------------------------------------- framing
(fn `ComputeGoal`
  (params (Dt :type Float))
  (locals (Dir :type "Vector Structure") (Stop :type Float) (Stop0 :type Float) (Near :type Float) (Tries :type Integer) (bTight :type Boolean))
  (`self.EvalMove` Dt)
  (bind _scale (`self.SubjectScale`))
  (bind _raw (`self.AimOf` (`self.Subject`) (`self.AimBone`) (`self.AimZ`) (`self.StdHeight`)))
  (if (`self.bAimInit`)
    (set `self.AimSmooth` (`KismetMathLibrary.VInterpTo` (`self.AimSmooth`) _raw Dt 7.0))
    (else
      (set `self.AimSmooth` _raw)
      (set `self.bAimInit` true)))
  (if (`self.bFollowYaw`)
    (set `self.BaseYaw` (.yaw (`KismetMathLibrary.RInterpTo` (`KismetMathLibrary.MakeRotator` 0.0 0.0 (`self.BaseYaw`)) (`KismetMathLibrary.MakeRotator` 0.0 0.0 (.yaw (`Actor.K2_GetActorRotation` (`self.Subject`)))) Dt 2.5))))
  (bind _aim (`self.AimSmooth`))
  (bind _el (+ (`self.El`) (`self.MvEl`)))
  (bind _mode (`self.Mode`))
  (set `self.GoalFOV` (`self.FOV`))
  (if (== _mode "OTS")
    (bind _oh (`self.AimOf` (`self.Other`) "head" 0.0 57.0))
    (bind _lrot (`KismetMathLibrary.MakeRotator` 0.0 0.0 (+ (.yaw (`KismetMathLibrary.FindLookAtRotation` _aim _oh)) (`self.MvAz`))))
    ; the camera stands behind the PARTNER: distances follow the partner's size (a big head or hat needs more room)
    (bind _os (`self.OtherScale`))
    (bind _back (* (* (`self.Dist`) _os) (`self.MvDist`)))
    ; partner far away: tighten the lens so the subject stays a chest-up framing ...
    (set `self.GoalFOV` (`KismetMathLibrary.FClamp` (`KismetMathLibrary.FMin` (`self.FOV`)
      (* 2.0 (`KismetMathLibrary.DegAtan` (/ (* 111.0 _scale) (`KismetMathLibrary.FMax` (+ (`KismetMathLibrary.Vector_Distance` _aim _oh) _back) 50.0))))) 14.0 80.0))
    ; ... and keep the foreground head at the same place of the frame whatever the lens (Az = offset in cm at a 34 degree lens)
    (set `self.GoalLoc` (+ _oh
      (* (`KismetMathLibrary.GetForwardVector` _lrot) _back)
      ; characters of different height: the camera comes halfway to the subject's eye level (down past the arm of a
      ; tall partner - then it also steps further out - or up over the hat of a short one) instead of shooting steeply
      (* (`KismetMathLibrary.GetRightVector` _lrot) (* (`self.Side`) (+ (* (* (`self.Az`) _os) (/ (`KismetMathLibrary.DegTan` (* (`self.GoalFOV`) 0.5)) 0.3057))
                                                                       (* -0.5 (`KismetMathLibrary.FMin` (- (.z _aim) (.z _oh)) 0.0)))))
      (`KismetMathLibrary.MakeVector` 0.0 0.0 (+ (* _el _os) (* 0.5 (- (.z _aim) (.z _oh)))))))
    (set `self.GoalRot` (`KismetMathLibrary.FindLookAtRotation` (`self.GoalLoc`) _aim))
    (set `self.FocusPt` _aim)
    (elif (== _mode "Two")
      (bind _oa (`self.AimOf` (`self.Other`) (`self.AimBone`) (`self.AimZ`) (`self.StdHeight`)))
      (bind _mid (`KismetMathLibrary.VLerp` _aim _oa 0.5))
      (bind _tyaw (+ (.yaw (`KismetMathLibrary.FindLookAtRotation` _aim _oa)) (* 90.0 (`self.Side`)) (* (`self.Az`) (`self.Side`)) (`self.MvAz`)))
      ; however far a move pushes in, both characters stay inside the picture: half the gap between them plus
      ; 90 cm (standard adult) on each side - a head with a hat or a hair bun and some air, not just the spine
      (bind _sep (`KismetMathLibrary.Vector_Distance` _aim _oa))
      (set `self.GoalLoc` (+ _mid (* (`KismetMathLibrary.GetForwardVector` (`KismetMathLibrary.MakeRotator` 0.0 _el _tyaw))
        (`KismetMathLibrary.FMax` (* (+ (* (`self.Dist`) _scale) (* _sep 0.8)) (`self.MvDist`))
                                  (/ (+ (* _sep 0.5) (* 90.0 _scale)) (`KismetMathLibrary.DegTan` (* (`self.FOV`) 0.5)))))))
      (set `self.GoalRot` (`KismetMathLibrary.FindLookAtRotation` (`self.GoalLoc`) _mid))
      (set `self.FocusPt` _mid)
      (elif (== _mode "POV")
        (bind _ph (`self.AimOf` (`self.Subject`) "head" 5.0 57.0))
        (bind _pt (select `bool` (`KismetSystemLibrary.IsValid` (`self.Other`))
          :`true` (`self.AimOf` (`self.Other`) (`self.AimBone`) (`self.AimZ`) 100.0)
          :`false` (+ _ph (* (`Actor.GetActorForwardVector` (`self.Subject`)) 500.0))))
        (set `self.GoalLoc` (+ _ph (* (`KismetMathLibrary.Normal` (- _pt _ph) 0.0001) (+ 20.0 (* 150.0 (- 1.0 (`self.MvDist`)))))))
        (set `self.GoalRot` (`KismetMathLibrary.FindLookAtRotation` (`self.GoalLoc`) _pt))
        (set `self.FocusPt` _pt)
        (elif (== _mode "Marker")
          (bind _mloc (`Actor.K2_GetActorLocation` (`self.Marker`)))
          (bind _mrot (select `bool` (`self.bMarkerLook`)
            :`true` (`KismetMathLibrary.FindLookAtRotation` _mloc _aim)
            :`false` (`Actor.K2_GetActorRotation` (`self.Marker`))))
          (set `self.GoalLoc` (+ _mloc
            (* (`KismetMathLibrary.GetForwardVector` _mrot) (* 300.0 (- 1.0 (`self.MvDist`))))
            (`KismetMathLibrary.MakeVector` 0.0 0.0 (`self.MvRise`))))
          (set `self.GoalRot` _mrot)
          (set `self.FocusPt` (select `bool` (`self.bMarkerLook`) :`true` _aim :`false` (+ _mloc (* (`KismetMathLibrary.GetForwardVector` _mrot)
            (select `bool` (> (`self.MarkerFocus`) 1.0) :`true` (`self.MarkerFocus`) :`false` 800.0)))))
          (else
            (bind _oyaw (+ (`self.BaseYaw`) (* (`self.Az`) (`self.Side`)) (`self.MvAz`)))
            (set `self.GoalLoc` (+ _aim (* (`KismetMathLibrary.GetForwardVector` (`KismetMathLibrary.MakeRotator` 0.0 _el _oyaw)) (* (* (`self.Dist`) _scale) (`self.MvDist`)))))
            (set `self.GoalRot` (`KismetMathLibrary.FindLookAtRotation` (`self.GoalLoc`) _aim))
            (set `self.FocusPt` _aim))))))
  ; a low angle on a small character must not dive under the floor: stay a hand above the subject's feet
  (if (and (!= _mode "Marker") (!= _mode "POV"))
    (bind (_so _se) (`Actor.GetActorBounds` true false :`self` (`self.Subject`)))
    (bind _floor (+ (- (.z _so) (.z _se)) 16.0))
    (if (< (.z (`self.GoalLoc`)) _floor)
      (set `self.GoalLoc` (`KismetMathLibrary.MakeVector` (.x (`self.GoalLoc`)) (.y (`self.GoalLoc`)) _floor))
      (set `self.GoalRot` (`KismetMathLibrary.FindLookAtRotation` (`self.GoalLoc`) (`self.FocusPt`)))))
  ; sideways travel keeps the orientation
  (set `self.GoalLoc` (+ (`self.GoalLoc`) (* (`KismetMathLibrary.GetRightVector` (`self.GoalRot`)) (`self.MvTruck`))))
  ; never let a wall or prop hide the subject: the camera stands in front of whatever blocks the view ...
  (if (and (`self.bCollision`) (!= _mode "Marker"))
    (bind (_hit _blocked) (`KismetSystemLibrary.LineTraceSingle` (`self.FocusPt`) (`self.GoalLoc`) "TraceTypeQuery2" false (`|MakeArray` (`self.Subject`) (`self.Other`)) "None" true))
    (if _blocked
      (set `self.WantDist` (`KismetMathLibrary.Vector_Distance` (`self.FocusPt`) (`self.GoalLoc`)))
      (if (== _mode "OTS")
        ; no room behind the partner (wall, pillar): shoot from just in front of the partner instead - a clean single
        (bind _ph2 (`self.AimOf` (`self.Other`) "head" 0.0 57.0))
        (set `self.GoalLoc` (+ _ph2
          (* (`KismetMathLibrary.Normal` (- (`self.FocusPt`) _ph2) 0.0001) (* 48.0 (`self.OtherScale`)))
          (`KismetMathLibrary.MakeVector` 0.0 0.0 (* 8.0 (`self.OtherScale`)))))
        (set `self.GoalRot` (`KismetMathLibrary.FindLookAtRotation` (`self.GoalLoc`) (`self.FocusPt`)))
        (else
          (bind (_h1 _h2 _h3 _h4 _hloc) (`GameplayStatics.BreakHitResult` _hit))
          (set `local.Dir` (`KismetMathLibrary.Normal` (- (`self.GoalLoc`) (`self.FocusPt`)) 0.0001))
          (set `local.Stop` (`KismetMathLibrary.FMax` (- (`KismetMathLibrary.Vector_Distance` (`self.FocusPt`) _hloc) 14.0) 10.0))
          ; ... with elbow room: a line of sight also threads between the boards of a bookshelf or the bars of a
          ; fence, and a camera that follows it ends up INSIDE the furniture. So the spot is tested with a ball of
          ; 20 cm, and while the ball touches something the camera comes a step closer to the subject. When no step
          ; frees the ball (the view skims a table top all the way), the first spot stands: closer would only be worse
          (set `local.Stop0` (`local.Stop`))
          (set `local.Near` (`KismetMathLibrary.FMin` (* 45.0 _scale) (* (`local.Stop`) 0.5)))
          (set `local.Tries` 0)
          (set `local.bTight` true)
          (while (`local.bTight`)
            (bind (_hit2 _blocked2) (`KismetSystemLibrary.SphereTraceSingle` (+ (`self.FocusPt`) (* (`local.Dir`) (`local.Stop`)))
                                      (+ (`self.FocusPt`) (* (`local.Dir`) (- (`local.Stop`) 1.0))) 20.0
                                      "TraceTypeQuery2" false (`|MakeArray` (`self.Subject`) (`self.Other`)) "None" true))
            (if _blocked2
              (if (and (< (`local.Tries`) 30) (> (- (`local.Stop`) 12.0) (`local.Near`)))
                (set `local.Stop` (- (`local.Stop`) 12.0))
                (set `local.Tries` (+ (`local.Tries`) 1))
                (else
                  (set `local.Stop` (`local.Stop0`))
                  (set `local.bTight` false)))
              (else (set `local.bTight` false))))
          (set `self.GoalLoc` (+ (`self.FocusPt`) (* (`local.Dir`) (`local.Stop`))))))
      ; ... and the lens widens by as much as the camera came closer, so the picture still shows what the script
      ; asked for (a medium shot in a small room stays a medium shot instead of becoming a shot of a nose)
      (set `self.GoalFOV` (`KismetMathLibrary.FClamp`
        (* 2.0 (`KismetMathLibrary.DegAtan` (* (`KismetMathLibrary.DegTan` (* (`self.GoalFOV`) 0.5))
                                                (/ (`self.WantDist`) (`KismetMathLibrary.FMax` (`KismetMathLibrary.Vector_Distance` (`self.FocusPt`) (`self.GoalLoc`)) 20.0)))))
        (`self.GoalFOV`) 86.0))))
  ; pan / tilt offsets and a breath of hand-held sway
  (bind _t (`KismetSystemLibrary.GetGameTimeInSeconds`))
  (set `self.GoalRot` (`KismetMathLibrary.ComposeRotators`
    (`KismetMathLibrary.MakeRotator` 0.0
      (+ (`self.MvTilt`) (* (`self.Sway`) (`KismetMathLibrary.Sin` (* _t 0.9))))
      (+ (`self.MvPan`) (* (`self.Sway`) (`KismetMathLibrary.Sin` (+ (* _t 0.63) 1.7)))))
    (`self.GoalRot`))))

(fn `UpdateCamera`
  (params (Dt :type Float))
  (`self.ComputeGoal` Dt)
  (if (`self.bBlending`)
    (set `self.BlendT` (+ (`self.BlendT`) Dt))
    (bind _a (`KismetMathLibrary.FInterpEaseInOut` 0.0 1.0 (`KismetMathLibrary.FClamp` (/ (`self.BlendT`) (`KismetMathLibrary.FMax` (`self.BlendDur`) 0.01)) 0.0 1.0) 2.0))
    (`self.K2_SetActorLocationAndRotation` (`KismetMathLibrary.VLerp` (`self.StartLoc`) (`self.GoalLoc`) _a) (`KismetMathLibrary.RLerp` (`self.StartRot`) (`self.GoalRot`) _a true) false false)
    (set `self.CurFOV` (`KismetMathLibrary.Lerp` (`self.StartFOV`) (`self.GoalFOV`) _a))
    (if (>= (`self.BlendT`) (`self.BlendDur`))
      (set `self.bBlending` false))
    (else
      (`self.K2_SetActorLocationAndRotation` (`self.GoalLoc`) (`self.GoalRot`) false false)
      (set `self.CurFOV` (`self.GoalFOV`))))
  (`CameraComponent.SetFieldOfView` (`self.CurFOV`) :`self` (`self.Camera`))
  (`CineCameraComponent.SetFocusSettings`
    (make `CameraFocusSettings` "Manual" (`KismetMathLibrary.FMax` (`KismetMathLibrary.Vector_Distance` (`self.K2_GetActorLocation`) (`self.FocusPt`)) 30.0) _ false 8.0 0.0)
    :`self` (`self.Camera`)))
