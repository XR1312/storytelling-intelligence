; BP_SI_Player — the character the audience plays: third-person camera, movement, interaction focus.
; Raises dispatchers only; BP_SI_Director decides what an input means at each beat.

(event `self.ReceiveBeginPlay`
  (`parent.ReceiveBeginPlay`)
  (`self.SetupInput`)
  (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `ScanInteract`) 0.12 true false 0.0 0.0))

(event `self.ReceivePossessed`
  (params (NewController))
  (`self.SetupInput`))

(event `SetupInput`
  (bind _pc (cast `PlayerController` (`self.GetController`)))
  (bind _sub (pcsubsystem `EnhancedInputLocalPlayerSubsystem` _pc))
  (`EnhancedInputSubsystemInterface.AddMappingContext` (`self.MoveMapping`) 0 :`self` _sub)
  (`EnhancedInputSubsystemInterface.AddMappingContext` (`self.LookMapping`) 0 :`self` _sub)
  (`EnhancedInputSubsystemInterface.AddMappingContext` (`self.StoryMapping`) 1 :`self` _sub))

(event `EnhancedInput|/Game/Input/Actions/IA_Move`
  (:`Triggered`
    (bind (_mx _my) (`KismetMathLibrary.BreakVector2D` ActionValue))
    (if (`self.bControlEnabled`)
      (`self.DoMove` _mx _my))))

(event `EnhancedInput|/Game/Input/Actions/IA_Look`
  (:`Triggered`
    (bind (_lx _ly) (`KismetMathLibrary.BreakVector2D` ActionValue))
    (`self.AddControllerYawInput` (* _lx (`self.LookSensitivity`)))
    (`self.AddControllerPitchInput` (* _ly (`self.LookSensitivity`)))))

(event `EnhancedInput|/Game/Input/Actions/IA_MouseLook`
  (:`Triggered`
    (bind (_px _py) (`KismetMathLibrary.BreakVector2D` ActionValue))
    (`self.AddControllerYawInput` (* _px (`self.LookSensitivity`)))
    (`self.AddControllerPitchInput` (* _py (`self.LookSensitivity`)))))

(event `EnhancedInput|/Game/SI/Input/IA_SI_Run`
  (:`Started`
    (if (not (`self.bAutoMoving`))
      (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (`self.RunSpeed`))))
  (:`Completed`
    (if (not (`self.bAutoMoving`))
      (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (`self.WalkSpeed`)))))

(event `EnhancedInput|/Game/SI/Input/IA_SI_Interact`
  (:`Started`
    (`self.TryInteract`)))

(event `EnhancedInput|/Game/SI/Input/IA_SI_Advance`
  (:`Started`
    (`self.OnAdvancePressed`)))

(event `EnhancedInput|/Game/SI/Input/IA_SI_Pause`
  (:`Started`
    (`self.OnPausePressed`)))

(event `Key|One` (:`Pressed` (`self.OnNumberPressed` 0)))
(event `Key|Two` (:`Pressed` (`self.OnNumberPressed` 1)))
(event `Key|Three` (:`Pressed` (`self.OnNumberPressed` 2)))
(event `Key|Four` (:`Pressed` (`self.OnNumberPressed` 3)))

(event `TryInteract`
  (if (and (`self.bControlEnabled`) (`KismetSystemLibrary.IsValid` (`self.Focus`)))
    (`/Game/SI/Core/BP_SI_InteractComp.Interact` self :`self` (`self.Focus`))))

(fn `DoMove`
  (params (X :type Float) (Y :type Float))
  (bind _yaw (.yaw (`self.GetControlRotation`)))
  (`self.AddMovementInput` (`KismetMathLibrary.GetRightVector` (`KismetMathLibrary.MakeRotator` 0.0 0.0 _yaw)) X false)
  (`self.AddMovementInput` (`KismetMathLibrary.GetForwardVector` (`KismetMathLibrary.MakeRotator` 0.0 0.0 _yaw)) Y false))

(event `SI_SetControl`
  (params (bEnabled :type Boolean))
  (set `self.bControlEnabled` bEnabled)
  (if (not bEnabled)
    (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (`self.WalkSpeed`))))

; nearest enabled interactable in range becomes the focus (prompt shown by the HUD)
(event `ScanInteract`
  (set `self.ScanBest` null)
  (set `self.ScanBestDist` 1000000.0)
  (if (`self.bControlEnabled`)
    (bind _actors (`GameplayStatics.GetAllActorsWithTag` "SI_Interact"))
    (for _a _actors
      (bind _c (cast `/Game/SI/Core/BP_SI_InteractComp` (`Actor.GetComponentByClass` "/Game/SI/Core/BP_SI_InteractComp.BP_SI_InteractComp_C" :`self` _a)))
      (bind _d (`KismetMathLibrary.Vector_Distance` (`Actor.K2_GetActorLocation` _a) (`self.K2_GetActorLocation`)))
      (if (and (`/Game/SI/Core/BP_SI_InteractComp.bEnabled` _c) (!= _a self) (< _d (`/Game/SI/Core/BP_SI_InteractComp.Radius` _c)) (< _d (`self.ScanBestDist`)))
        (set `self.ScanBest` _c)
        (set `self.ScanBestDist` _d))))
  (if (!= (`self.ScanBest`) (`self.Focus`))
    (set `self.Focus` (`self.ScanBest`))
    (`self.OnFocusChanged` (`self.Focus`)))
  ; a wall behind the player pushes the follow camera in: rather than fill the screen with the back of a head
  ; (or a big hat), the player's own body is not drawn while the camera is that close
  (bind _cm (`GameplayStatics.GetPlayerCameraManager` 0))
  (bind _near (and (== (`Controller.GetViewTarget` :`self` (`GameplayStatics.GetPlayerController` 0)) self)
                   (< (`KismetMathLibrary.Vector_Distance` (`PlayerCameraManager.GetCameraLocation` _cm) (`self.K2_GetActorLocation`))
                      (+ 62.0 (`self.HeadSize`)))))
  (if (!= _near (`self.bBodyHidden`))
    (set `self.bBodyHidden` _near)
    (`SceneComponent.SetVisibility` (not _near) true :`self` (`self.Mesh`))))
