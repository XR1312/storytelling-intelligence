; BP_SI_Director — plays a story script (台本). The script is a DataTable of beats (S_SI_Beat): one row = one beat.
; Beats run in order until one of them waits (a line of dialogue, a walk, an interaction, a puzzle ...).
; Actors are found by actor Tag (= the id used in the script); markers are TargetPoints with a tag.
; The Director is the only class that knows the others; characters, props, HUD and puzzles just raise dispatchers.

(event `self.ReceiveBeginPlay`
  (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `Boot`) 0.25 false false 0.0 0.0))

; find everybody, listen to everybody, then show the title menu or start the story
(event `Boot`
  (set `self.Player` (cast `/Game/SI/Characters/BP_SI_Player` (`GameplayStatics.GetPlayerPawn` 0) :!pure true))
  (bind _rig (`GameplayStatics.GetActorOfClass` "/Game/SI/Core/BP_SI_CameraRig.BP_SI_CameraRig_C"))
  (set `self.Rig` (cast `/Game/SI/Core/BP_SI_CameraRig` _rig :!pure true))
  (if (not (`KismetSystemLibrary.IsValid` (`self.Rig`)))
    (bind _newrig (`|SpawnActorFromClass` "/Game/SI/Core/BP_SI_CameraRig.BP_SI_CameraRig_C" (`KismetMathLibrary.MakeTransform` (`KismetMathLibrary.MakeVector` 0.0 0.0 0.0) (`KismetMathLibrary.MakeRotator` 0.0 0.0 0.0) (`KismetMathLibrary.MakeVector` 1.0 1.0 1.0))))
    (set `self.Rig` (cast `/Game/SI/Core/BP_SI_CameraRig` _newrig :!pure true)))
  (bind _skies (`GameplayStatics.GetAllActorsWithTag` "SI_Sky"))
  (if (> (`KismetArrayLibrary.Array_Length` _skies) 0)
    (set `self.Sky` (`|GetArrayItem` _skies 0)))
  (set `self.HUD` (cast `/Game/SI/UI/WBP_SI_HUD` (`|CreateWidget` "/Game/SI/UI/WBP_SI_HUD.WBP_SI_HUD_C" (`GameplayStatics.GetPlayerController` 0)) :!pure true))
  (`UserWidget.AddToViewport` 0 :`self` (`self.HUD`))
  (`/Game/SI/UI/WBP_SI_HUD.SetTitleFont` (`self.TitleFont`) :`self` (`self.HUD`))
  ; ---- listen to everybody
  (add `/Game/SI/Characters/BP_SI_Player.OnAdvancePressed` (`self.Player`) (`|CreateDelegate` :!event `HandleAdvance`))
  (add `/Game/SI/Characters/BP_SI_Player.OnNumberPressed` (`self.Player`) (`|CreateDelegate` :!event `HandleChoice`))
  (add `/Game/SI/Characters/BP_SI_Player.OnFocusChanged` (`self.Player`) (`|CreateDelegate` :!event `HandleFocus`))
  (add `/Game/SI/Characters/BP_SI_Player.OnPausePressed` (`self.Player`) (`|CreateDelegate` :!event `HandlePause`))
  (add `/Game/SI/UI/WBP_SI_HUD.OnChoice` (`self.HUD`) (`|CreateDelegate` :!event `HandleChoice`))
  (bind _chars (`GameplayStatics.GetAllActorsOfClass` "/Game/SI/Characters/BP_SI_Character.BP_SI_Character_C"))
  (for _c _chars
    (bind (_cc _cok) (cast `/Game/SI/Characters/BP_SI_Character` _c :!pure true))
    (if _cok
      (add `/Game/SI/Characters/BP_SI_Character.OnMoveFinished` _cc (`|CreateDelegate` :!event `HandleMoveFinished`))))
  (bind _inter (`GameplayStatics.GetAllActorsWithTag` "SI_Interact"))
  (for _ia _inter
    (bind _ic (cast `/Game/SI/Core/BP_SI_InteractComp` (`Actor.GetComponentByClass` "/Game/SI/Core/BP_SI_InteractComp.BP_SI_InteractComp_C" :`self` _ia) :!pure true))
    (if (`KismetSystemLibrary.IsValid` _ic)
      (add `/Game/SI/Core/BP_SI_InteractComp.OnInteract` _ic (`|CreateDelegate` :!event `HandleInteract`))))
  (bind _puzzles (`GameplayStatics.GetAllActorsOfClass` "/Game/SI/World/BP_SI_Puzzle_Base.BP_SI_Puzzle_Base_C"))
  (for _p _puzzles
    (bind (_pp _pok) (cast `/Game/SI/World/BP_SI_Puzzle_Base` _p :!pure true))
    (if _pok
      (add `/Game/SI/World/BP_SI_Puzzle_Base.OnSolved` _pp (`|CreateDelegate` :!event `HandleSolved`))
      (add `/Game/SI/World/BP_SI_Puzzle_Base.OnHint` _pp (`|CreateDelegate` :!event `HandlePuzzleHint`))
      (add `/Game/SI/World/BP_SI_Puzzle_Base.OnWrong` _pp (`|CreateDelegate` :!event `HandlePuzzleWrong`))))
  ; ---- options: command line (-siauto plays by itself, -siqa = self-test of a packaged game: plays by itself, saves a
  ;      screenshot per beat, quits at the end; -simenu = the other half of that self-test: start like a player would,
  ;      save a picture of the title menu, quit) and level URL (?attract=1 booth loop, ?start=1 skip the title menu)
  (bind _cmd (`KismetSystemLibrary.GetCommandLine`))
  (if (`KismetStringLibrary.Contains` _cmd "-siauto" false false)
    (set `self.bAutoPilot` true))
  (if (`KismetStringLibrary.Contains` _cmd "-siqa" false false)
    (set `self.bAutoPilot` true)
    (set `self.bQAShots` true)
    (set `self.bQAGame` true))
  (if (`KismetStringLibrary.Contains` _cmd "-simenu" false false)
    (set `self.bQAMenu` true))
  (bind _opts (`GameModeBase.OptionsString` (`GameplayStatics.GetGameMode`)))
  (if (`GameplayStatics.HasOption` _opts "attract")
    (set `self.AttractDelay` (`KismetMathLibrary.FMin` (`self.AttractDelay`) 12.0)))
  (`/Game/SI/Characters/BP_SI_Player.SI_SetControl` false :`self` (`self.Player`))
  (if (and (`self.bShowMenu`) (not (`self.bAutoPilot`)) (not (`GameplayStatics.HasOption` _opts "start")))
    (`self.ShowMenu` "Title")
    (if (`self.bQAMenu`)
      (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `QAFinalShot`) 5.0 false false 0.0 0.0)
      (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `QAQuit`) 7.0 false false 0.0 0.0))
    (else
      ; asked for the title menu but the level starts without one (menu off, or saved with the autopilot on):
      ; leave at once without a picture - that is what the self-test reports
      (if (`self.bQAMenu`)
        (`self.QAQuit`)
        (else (`self.RunStory`))))))

(event `RunStory`
  (bind _names (`DataTableFunctionLibrary.GetDataTableRowNames` (`self.Beats`)))
  (set `self.RowNames` _names)
  (set `self.Index` 0)
  (if (!= (`self.StartLabel`) "None")
    (`self.JumpTo` (`self.StartLabel`)))
  (if (`KismetSystemLibrary.IsValid` (`self.BgmComp`))
    (`AudioComponent.FadeOut` 1.2 0.0 "Linear" :`self` (`self.BgmComp`))
    (set `self.BgmComp` null))
  (if (`KismetSystemLibrary.IsValid` (`self.Rig`))
    (`/Game/SI/Core/BP_SI_CameraRig.SI_Release` 0.0 :`self` (`self.Rig`)))
  (`/Game/SI/UI/WBP_SI_HUD.SetDemo` (`self.bAttract`) :`self` (`self.HUD`))
  (set `self.bCutscene` false)
  (`self.EnterCutscene`)
  (set `self.bRunning` true)
  (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` "SI_STORY_START beats=" (`KismetStringLibrary.Conv_IntToString` (`KismetArrayLibrary.Array_Length` (`self.RowNames`)))) false true)
  (`self.Step`))

; ---------------------------------------------------------------- title menu / pause / ending (one widget, three modes)
(event `ShowMenu`
  (params (Mode :type Name))
  (set `self.MenuMode` Mode)
  (set `self.IdleT` 0.0)
  (if (not (`KismetSystemLibrary.IsValid` (`self.Menu`)))
    (set `self.Menu` (cast `/Game/SI/UI/WBP_SI_Menu` (`|CreateWidget` "/Game/SI/UI/WBP_SI_Menu.WBP_SI_Menu_C" (`GameplayStatics.GetPlayerController` 0)) :!pure true))
    (add `/Game/SI/UI/WBP_SI_Menu.OnButton` (`self.Menu`) (`|CreateDelegate` :!event `HandleMenu`))
    (`/Game/SI/UI/WBP_SI_Menu.SetTitleFont` (`self.TitleFont`) :`self` (`self.Menu`)))
  (if (== Mode "Title")
    (`/Game/SI/UI/WBP_SI_Menu.Setup` (`self.StoryTitle`) (`self.StorySubtitle`) (`self.StoryIntro`) "开始游戏" "自动演示" "退出游戏" 0.3 true :`self` (`self.Menu`))
    (elif (== Mode "Pause")
      (`/Game/SI/UI/WBP_SI_Menu.Setup` "暂停" (`self.StoryTitle`) "" "继续游戏" "返回标题" "退出游戏" 0.72 true :`self` (`self.Menu`))
      (else
        (`/Game/SI/UI/WBP_SI_Menu.Setup` (`self.StoryTitle`) "—  完  —" (`self.StoryCredits`) "再玩一次" "返回标题" "退出游戏" 0.62 false :`self` (`self.Menu`)))))
  (if (not (`Widget.IsInViewport` (`self.Menu`)))
    (`UserWidget.AddToViewport` 60 :`self` (`self.Menu`)))
  (bind _pc (`GameplayStatics.GetPlayerController` 0))
  (set `PlayerController.bShowMouseCursor` _pc true)
  (`WidgetBlueprintLibrary.SetInputMode_GameAndUIEx` _pc null "DoNotLock" false false)
  (if (== Mode "Title")
    ; a slow scenic shot behind the title: marker "cam_menu" when the level has one, else an orbit around the player
    (bind _cam (`GameplayStatics.GetAllActorsWithTag` "cam_menu"))
    (if (`KismetSystemLibrary.IsValid` (`self.Rig`))
      (if (> (`KismetArrayLibrary.Array_Length` _cam) 0)
        (`/Game/SI/Core/BP_SI_CameraRig.SI_Shot` "CAM" null null (`|GetArrayItem` _cam 0) 0.0 :`self` (`self.Rig`))
        ; the lens and focus chosen where the marker was placed (the level builder copies them from the scene layout)
        (`/Game/SI/Core/BP_SI_CameraRig.SI_Focus` (`self.MenuFocus`) :`self` (`self.Rig`))
        (`/Game/SI/Core/BP_SI_CameraRig.SI_Adjust` 0.0 0.0 0.0 (`self.MenuFOV`) false :`self` (`self.Rig`))
        (else
          (`/Game/SI/Core/BP_SI_CameraRig.SI_Shot` "EST" (`self.Player`) null null 0.0 :`self` (`self.Rig`))
          (`/Game/SI/Core/BP_SI_CameraRig.SI_Move` "OrbitL" 6.0 240.0 :`self` (`self.Rig`)))))
    (if (and (`KismetSystemLibrary.IsValid` (`self.MenuBGM`)) (not (`KismetSystemLibrary.IsValid` (`self.BgmComp`))))
      (set `self.BgmComp` (`GameplayStatics.CreateSound2D` (`self.MenuBGM`) 1.0 1.0 0.0 null false true))
      (`AudioComponent.FadeIn` 2.0 0.5 0.0 "Linear" :`self` (`self.BgmComp`)))))

(event `CloseMenu`
  (set `self.MenuMode` "None")
  (if (`KismetSystemLibrary.IsValid` (`self.Menu`))
    (`Widget.RemoveFromParent` :`self` (`self.Menu`)))
  (if (not (`self.bCursorBefore`))
    (bind _pc (`GameplayStatics.GetPlayerController` 0))
    (set `PlayerController.bShowMouseCursor` _pc false)
    (`WidgetBlueprintLibrary.SetInputMode_GameOnly` _pc false))
  (set `self.bCursorBefore` false))

(event `HandleMenu`
  (params (Index :type Integer))
  (`self.UISound` (`self.SndSelect`))
  (if (== (`self.MenuMode`) "Title")
    (`self.MenuTitle` Index)
    (elif (== (`self.MenuMode`) "Pause")
      (`self.MenuPause` Index)
      (elif (== (`self.MenuMode`) "Ending")
        (`self.MenuEnding` Index)))))

(event `MenuTitle`
  (params (Index :type Integer))
  (if (== Index 0)
    (`self.CloseMenu`)
    (`self.RunStory`)
    (elif (== Index 1)
      (set `self.bAutoPilot` true)
      (set `self.bAttract` true)
      (`self.CloseMenu`)
      (`self.RunStory`)
      (else (`KismetSystemLibrary.QuitGame` null "Quit" false)))))

(event `MenuPause`
  (params (Index :type Integer))
  (if (== Index 0)
    (`GameplayStatics.SetGamePaused` false)
    (`self.CloseMenu`)
    (elif (== Index 1)
      (`self.Restart` "")
      (else (`KismetSystemLibrary.QuitGame` null "Quit" false)))))

(event `MenuEnding`
  (params (Index :type Integer))
  (if (== Index 0)
    (`self.Restart` "start=1")
    (elif (== Index 1)
      (`self.Restart` "")
      (else (`KismetSystemLibrary.QuitGame` null "Quit" false)))))

(event `Restart`
  (params (Options :type String))
  (`GameplayStatics.SetGamePaused` false)
  (bind _level (`GameplayStatics.GetCurrentLevelName` true))
  (`GameplayStatics.OpenLevel` (`KismetStringLibrary.Conv_StringToName` _level) true Options))

(event `HandlePause`
  (if (== (`self.MenuMode`) "None")
    (if (`self.bAttract`)
      ; a visitor wants to play: leave the self-playing demo and go back to the title
      (`self.Restart` "")
      (elif (`self.bRunning`)
        (set `self.bCursorBefore` (`PlayerController.bShowMouseCursor` (`GameplayStatics.GetPlayerController` 0)))
        (`self.UISound` (`self.SndBack`))
        (`GameplayStatics.SetGamePaused` true)
        (`self.ShowMenu` "Pause")))
    (elif (== (`self.MenuMode`) "Pause")
      (`self.MenuPause` 0))))

(event `AttractRestart`
  (`self.Restart` "attract=1"))

; ---------------------------------------------------------------- the beat loop
(fn `Step`
  (if (not (`self.bStepping`))
    (set `self.bStepping` true)
    (while (and (`self.bRunning`) (not (`self.bWaiting`)) (< (`self.Index`) (`KismetArrayLibrary.Array_Length` (`self.RowNames`))))
      ; the row name is latched in a variable first: a pure "get" would be re-read after Index changes
      (set `self.CRow` (`|GetArrayItem` (`self.RowNames`) (`self.Index`)))
      (set `self.Index` (+ (`self.Index`) 1))
      (`self.ExecBeat` (`self.CRow`)))
    (set `self.bStepping` false)
    (if (and (`self.bRunning`) (not (`self.bWaiting`)) (>= (`self.Index`) (`KismetArrayLibrary.Array_Length` (`self.RowNames`))))
      (`self.FinishStory`))))

(fn `ExecBeat`
  (params (RowName :type Name))
  (`|GetDataTableRow` (`self.Beats`) RowName
    (:`then`
      (bind (_type _actor _target _text _sound _wait _dur _params) (break `/Game/SI/Data/S_SI_Beat` _returnvalue))
      (set `self.CType` _type)
      (set `self.CActor` _actor)
      (set `self.CTarget` _target)
      (set `self.CText` _text)
      (set `self.CSound` _sound)
      (set `self.CWait` _wait)
      (set `self.CDuration` _dur)
      (set `self.CParams` _params)
      (if (`self.bLogBeats`)
        (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` (`KismetStringLibrary.Concat_StrStr` "SI_BEAT " (`KismetStringLibrary.Conv_NameToString` RowName)) (`KismetStringLibrary.Concat_StrStr` " " (`KismetStringLibrary.Conv_NameToString` _type))) false true))
      (`self.Dispatch`)
      (if (`self.bQAShots`)
        (`self.QueueShot` RowName _type _text)))
    (:`RowNotFound`
      (`self.Warn` "row not found"))))

; ---------------------------------------------------------------- automated QA: one screenshot per beat, taken in-game at the telling moment
(event `QueueShot`
  (params (Row :type Name) (Type :type Name) (Text :type String))
  (switch `name` Type
    (:`Say` (`self.PushShot` Row (`KismetMathLibrary.FMin` (+ 0.4 (/ (`KismetMathLibrary.Conv_IntToDouble` (`KismetStringLibrary.Len` Text)) 30.0)) 3.0)))
    (:`Narrate` (`self.PushShot` Row (`KismetMathLibrary.FMin` (+ 0.4 (/ (`KismetMathLibrary.Conv_IntToDouble` (`KismetStringLibrary.Len` Text)) 30.0)) 3.0)))
    (:`Choice` (`self.PushShot` Row 0.7))
    (:`Shot` (`self.PushShot` Row 0.6))
    (:`Gesture` (`self.PushShot` Row 0.75))
    (:`Emote` (`self.PushShot` Row 0.5))
    (:`Expression` (`self.PushShot` Row 0.5))
    (:`Title` (`self.PushShot` Row 1.2))
    (:`Toast` (`self.PushShot` Row 0.5))
    (:`Move` (`self.PushShot` Row 1.0))
    (:`WaitInteract` (`self.PushShot` Row 1.0))
    (:`WaitReach` (`self.PushShot` Row 1.0))
    (:`WaitPuzzle` (`self.PushShot` Row 1.2))
    (:`Mood` (`self.PushShot` Row 1.5))
    (:`CameraRelease` (`self.PushShot` Row 1.0))))

(event `PushShot`
  (params (Row :type Name) (Delay :type Float))
  (`KismetArrayLibrary.Array_Add` (`self.ShotTimes`) (+ (`KismetSystemLibrary.GetGameTimeInSeconds`) Delay))
  (`KismetArrayLibrary.Array_Add` (`self.ShotRows`) Row))

(event `Dispatch`
  (switch `name` (`self.CType`)
    (:`Say` (`self.DoSay`))
    (:`Narrate` (`self.DoNarrate`))
    (:`Choice` (`self.DoChoice`))
    (:`Shot` (`self.DoShot`))
    (:`CameraRelease` (`self.ReleaseCamera` (`self.PF` "blend" 0.9)))
    (:`Move` (`self.DoMove`))
    (:`Face` (`self.DoFace`))
    (:`LookAt` (`self.DoLookAt`))
    (:`Gesture` (`self.DoGesture`))
    (:`Expression` (`self.DoExpression`))
    (:`Emote` (`self.DoEmote`))
    (:`Teleport` (`self.DoTeleport`))
    (:`Show` (`self.DoSimpleEvent` "show"))
    (:`Hide` (`self.DoSimpleEvent` "hide"))
    (:`Event` (`self.DoEvent`))
    (:`Objective` (`self.DoObjective`))
    (:`WaitInteract` (`self.DoWaitInteract`))
    (:`WaitReach` (`self.DoWaitReach`))
    (:`WaitPuzzle` (`self.DoWaitPuzzle`))
    (:`Control` (`self.DoControl`))
    (:`Wait` (`self.BeginWait` "Time" (`self.CDuration`)))
    (:`WaitAdvance` (`self.BeginWait` "Advance" 0.0))
    (:`Goto` (`self.JumpTo` (`self.CTarget`)))
    (:`Branch` (`self.DoBranch`))
    (:`SetFlag` (`self.DoSetFlag`))
    (:`Give` (`self.DoGive`))
    (:`BGM` (`self.DoBGM`))
    (:`SFX` (`self.DoSFX`))
    (:`Mood` (`self.DoMood`))
    (:`Fade` (`self.DoFade`))
    (:`Title` (`self.DoTitle`))
    (:`Toast` (`self.DoToast`))
    (:`Label` _)
    (:`End` (`self.DoEnd`))
    (:`Default` (`self.Warn` "unknown beat type"))))

(event `BeginWait`
  (params (Kind :type Name) (Time :type Float))
  (set `self.bWaiting` true)
  (set `self.WaitKind` Kind)
  (set `self.WaitT` Time))

(event `EndWait`
  (set `self.bWaiting` false)
  (set `self.WaitKind` "None")
  (`self.Step`))

(event `JumpTo`
  (params (Label :type Name))
  (bind _i (`KismetArrayLibrary.Array_Find` (`self.RowNames`) Label))
  (if (>= _i 0)
    (set `self.Index` _i)
    (else (`self.Warn` (`KismetStringLibrary.Concat_StrStr` "unknown label " (`KismetStringLibrary.Conv_NameToString` Label))))))

(event `Warn`
  (params (Msg :type String))
  (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` (`KismetStringLibrary.Concat_StrStr` "SI_WARN " (`KismetStringLibrary.Conv_NameToString` (`self.CRow`))) (`KismetStringLibrary.Concat_StrStr` ": " Msg)) false true))

(event `FinishStory`
  (if (`self.bRunning`)
    (set `self.bRunning` false)
    (set `self.bWaiting` false)
    (`KismetSystemLibrary.PrintString` "SI_STORY_END" false true)
    (`self.OnStoryEnd`)
    (if (`self.bShowMenu`)
      (`/Game/SI/Characters/BP_SI_Player.SI_SetControl` false :`self` (`self.Player`))
      (`/Game/SI/UI/WBP_SI_HUD.SetDemo` false :`self` (`self.HUD`))
      (`self.ShowMenu` "Ending")
      (if (`self.bAttract`)
        (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `AttractRestart`) 10.0 false false 0.0 0.0)))
    (if (`self.bQAGame`)
      (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `QAFinalShot`) 1.5 false false 0.0 0.0)
      (`KismetSystemLibrary.K2_SetTimerDelegate` (`|CreateDelegate` :!event `QAQuit`) 3.5 false false 0.0 0.0))))

(event `QAFinalShot`
  (`KismetSystemLibrary.ExecuteConsoleCommand` "shot showui" null))

(event `QAQuit`
  (`KismetSystemLibrary.PrintString` "SI_QA_QUIT" false true)
  (`KismetSystemLibrary.QuitGame` null "Quit" false))

; ---------------------------------------------------------------- interface sounds (set on the Director; empty = silent)
(event `UISound`
  (params (Sound :type "SoundBase Object Reference"))
  (if (`KismetSystemLibrary.IsValid` Sound)
    (`GameplayStatics.PlaySound2D` Sound (`self.UIVolume`) 1.0 0.0 null null true)))

; ---------------------------------------------------------------- beat parameters / lookups
(fn `PS`
  (params (Key :type String) (Default :type String))
  (returns (Value :type String))
  (bind (_v _found) (`BlueprintMapLibrary.Map_Find` (`self.CParams`) Key))
  (if _found (return _v))
  (return Default))

(fn `PF`
  (params (Key :type String) (Default :type Float))
  (returns (Value :type Float))
  (bind (_v _found) (`BlueprintMapLibrary.Map_Find` (`self.CParams`) Key))
  (if _found (return (`KismetStringLibrary.Conv_StringToDouble` _v)))
  (return Default))

(fn `PB`
  (params (Key :type String) (Default :type Boolean))
  (returns (Value :type Boolean))
  (bind (_v _found) (`BlueprintMapLibrary.Map_Find` (`self.CParams`) Key))
  (if _found (return (or (== _v "1") (== _v "true") (== _v "yes"))))
  (return Default))

(fn `FindActor`
  (params (Id :type Name))
  (returns (Found :type "Actor Object Reference"))
  (if (== Id "None") (return null))
  (if (== Id "player") (return (`self.Player`)))
  (bind (_cached _hit) (`BlueprintMapLibrary.Map_Find` (`self.ActorCache`) Id))
  (if (and _hit (`KismetSystemLibrary.IsValid` _cached)) (return _cached))
  (bind _tagged (`GameplayStatics.GetAllActorsWithTag` Id))
  (if (> (`KismetArrayLibrary.Array_Length` _tagged) 0)
    (`BlueprintMapLibrary.Map_Add` (`self.ActorCache`) Id (`|GetArrayItem` _tagged 0))
    (return (`|GetArrayItem` _tagged 0)))
  (`self.Warn` (`KismetStringLibrary.Concat_StrStr` "no actor tagged " (`KismetStringLibrary.Conv_NameToString` Id)))
  (return null))

; ---------------------------------------------------------------- control state
(event `EnterCutscene`
  (if (not (`self.bCutscene`))
    (set `self.bCutscene` true)
    ; the autopilot lets go when a player would: a walk towards a Reach mark must not carry on into the cutscene
    ; (the characters would be framed where they stood when the shot began, not where they end up)
    (if (`self.bAutoPilot`)
      (`/Game/SI/Characters/BP_SI_Character.SI_StopMove` :`self` (`self.Player`)))
    (`/Game/SI/Characters/BP_SI_Player.SI_SetControl` false :`self` (`self.Player`))
    (`/Game/SI/UI/WBP_SI_HUD.SetPrompt` "" false :`self` (`self.HUD`))))

(event `EnterGameplay`
  ; coming out of a cutscene the follow camera swings in behind the character (who may have been walked and turned
  ; by the script), looking the way the character looks: the player sees what lies ahead, not a wall behind the camera
  (if (and (`self.bCutscene`) (`KismetSystemLibrary.IsValid` (`self.Player`)))
    (`Controller.SetControlRotation` (`KismetMathLibrary.MakeRotator` 0.0 -12.0 (.yaw (`Actor.K2_GetActorRotation` (`self.Player`)))) :`self` (`GameplayStatics.GetPlayerController` 0)))
  (set `self.bCutscene` false)
  (`/Game/SI/Characters/BP_SI_Player.SI_SetControl` true :`self` (`self.Player`))
  (`self.ReleaseCamera` 0.9)
  (`/Game/SI/UI/WBP_SI_HUD.HideLine` :`self` (`self.HUD`)))

(event `ReleaseCamera`
  (params (Blend :type Float))
  (if (`KismetSystemLibrary.IsValid` (`self.Rig`))
    (`/Game/SI/Core/BP_SI_CameraRig.SI_Release` Blend :`self` (`self.Rig`)))
  (`/Game/SI/UI/WBP_SI_HUD.SetLetterbox` false :`self` (`self.HUD`)))

(event `ApplyShot`
  (params (Shot :type Name) (Subject :type "Actor Object Reference") (Other :type "Actor Object Reference"))
  (if (`KismetSystemLibrary.IsValid` (`self.Rig`))
    ; fixed=true: a camera marker keeps its own direction (a composed view of the set) instead of turning to the speaker
    (if (`self.PB` "fixed" false)
      (`/Game/SI/Core/BP_SI_CameraRig.SI_Shot` Shot null Other (`self.FindActor` (`KismetStringLibrary.Conv_StringToName` (`self.PS` "cam" "None"))) (`self.PF` "blend" 0.0) :`self` (`self.Rig`))
      (else
        (`/Game/SI/Core/BP_SI_CameraRig.SI_Shot` Shot Subject Other (`self.FindActor` (`KismetStringLibrary.Conv_StringToName` (`self.PS` "cam" "None"))) (`self.PF` "blend" 0.0) :`self` (`self.Rig`))))
    (`/Game/SI/Core/BP_SI_CameraRig.SI_Focus` (`self.PF` "focus" 0.0) :`self` (`self.Rig`))
    (`/Game/SI/Core/BP_SI_CameraRig.SI_Adjust` (`self.PF` "az" 0.0) (`self.PF` "el" 0.0) (`self.PF` "dist" 0.0) (`self.PF` "fov" 0.0) (`self.PB` "flip" false) :`self` (`self.Rig`))
    (bind _move (`self.PS` "move" ""))
    (if (not (`KismetStringLibrary.IsEmpty` _move))
      (`/Game/SI/Core/BP_SI_CameraRig.SI_Move` (`KismetStringLibrary.Conv_StringToName` _move) (`self.PF` "amount" 1.0) (`self.PF` "time" 4.0) :`self` (`self.Rig`)))
    (`/Game/SI/Core/BP_SI_CameraRig.SI_Follow` (`self.PB` "follow" false) :`self` (`self.Rig`))
    (`/Game/SI/UI/WBP_SI_HUD.SetLetterbox` true :`self` (`self.HUD`))))

; ---------------------------------------------------------------- dialogue
(event `DoSay`
  (`self.EnterCutscene`)
  (`self.StopTalking`)
  (bind _a (`self.FindActor` (`self.CActor`)))
  (bind _to (`self.FindActor` (`self.CTarget`)))
  (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` _a :!pure true))
  (set `self.TmpName` "")
  (if _isch
    (set `self.Speaker` _ch)
    (set `self.TmpName` (`/Game/SI/Characters/BP_SI_Character.DisplayName` _ch))
    (`/Game/SI/Characters/BP_SI_Character.SI_SetTalking` true :`self` _ch)
    (if (`KismetSystemLibrary.IsValid` _to)
      (`/Game/SI/Characters/BP_SI_Character.SI_LookAt` _to :`self` _ch)
      (if (not (`self.PB` "noface" false))
        (`/Game/SI/Characters/BP_SI_Character.SI_FaceLocation` (`Actor.K2_GetActorLocation` _to) :`self` _ch))
      (bind (_lch _lisch) (cast `/Game/SI/Characters/BP_SI_Character` _to :!pure true))
      (if _lisch
        (`/Game/SI/Characters/BP_SI_Character.SI_LookAt` _a :`self` _lch)
        (if (not (`self.PB` "noface" false))
          (`/Game/SI/Characters/BP_SI_Character.SI_FaceLocation` (`Actor.K2_GetActorLocation` _a) :`self` _lch))))
    (bind _expr (`self.PS` "expr" ""))
    (if (not (`KismetStringLibrary.IsEmpty` _expr))
      (`/Game/SI/Characters/BP_SI_Character.SI_SetExpression` (`KismetStringLibrary.Conv_StringToName` _expr) :`self` _ch))
    (bind _gest (`self.PS` "gesture" ""))
    (if (not (`KismetStringLibrary.IsEmpty` _gest))
      (`/Game/SI/Characters/BP_SI_Character.SI_PlayGesture` (`KismetStringLibrary.Conv_StringToName` _gest) :`self` _ch)))
  (bind _shot (`self.PS` "shot" ""))
  (if (not (`KismetStringLibrary.IsEmpty` _shot))
    (`self.ApplyShot` (`KismetStringLibrary.Conv_StringToName` _shot) _a _to))
  (`/Game/SI/UI/WBP_SI_HUD.ShowLine` (`self.PS` "name" (`self.TmpName`)) (`self.CText`) false :`self` (`self.HUD`))
  (`self.PlayVoice`)
  (if (`self.CWait`)
    (`self.BeginWait` "Line" 0.0)))

(event `DoNarrate`
  (`self.EnterCutscene`)
  (`self.StopTalking`)
  (bind _nshot (`self.PS` "shot" ""))
  (if (not (`KismetStringLibrary.IsEmpty` _nshot))
    (`self.ApplyShot` (`KismetStringLibrary.Conv_StringToName` _nshot) (`self.FindActor` (`self.CActor`)) (`self.FindActor` (`self.CTarget`))))
  (`/Game/SI/UI/WBP_SI_HUD.ShowLine` "" (`self.CText`) true :`self` (`self.HUD`))
  (`self.PlayVoice`)
  (if (`self.CWait`)
    (`self.BeginWait` "Line" 0.0)))

(event `PlayVoice`
  (if (`KismetSystemLibrary.IsValid` (`self.VoiceComp`))
    (`AudioComponent.Stop` :`self` (`self.VoiceComp`)))
  (set `self.LineAge` 0.0)
  (if (`KismetSystemLibrary.IsValid` (`self.CSound`))
    (set `self.VoiceComp` (`GameplayStatics.SpawnSound2D` (`self.CSound`) (`self.VoiceVolume`) 1.0 0.0 null false true))
    (set `self.AutoT` (+ (`SoundBase.Duration` (`self.CSound`)) 0.7))
    (if (`KismetSystemLibrary.IsValid` (`self.BgmComp`))
      (`AudioComponent.AdjustVolume` 0.3 (* (`self.BgmVolume`) 0.45) "Linear" :`self` (`self.BgmComp`)))
    (else
      (set `self.AutoT` (+ 1.6 (* (`KismetStringLibrary.Len` (`self.CText`)) 0.17)))))
  (if (> (`self.CDuration`) 0.0)
    (set `self.AutoT` (`self.CDuration`))))

(event `StopTalking`
  (if (`KismetSystemLibrary.IsValid` (`self.Speaker`))
    (`/Game/SI/Characters/BP_SI_Character.SI_SetTalking` false :`self` (`self.Speaker`)))
  (set `self.Speaker` null))

(event `FinishLine`
  (`self.StopTalking`)
  (if (`KismetSystemLibrary.IsValid` (`self.VoiceComp`))
    (`AudioComponent.FadeOut` 0.12 0.0 "Linear" :`self` (`self.VoiceComp`))
    (set `self.VoiceComp` null))
  (if (`KismetSystemLibrary.IsValid` (`self.BgmComp`))
    (`AudioComponent.AdjustVolume` 0.8 (`self.BgmVolume`) "Linear" :`self` (`self.BgmComp`)))
  (`/Game/SI/UI/WBP_SI_HUD.HideLine` :`self` (`self.HUD`))
  (`self.EndWait`))

(event `HandleAdvance`
  (if (`self.bWaiting`)
    (if (== (`self.WaitKind`) "Line")
      (`self.UISound` (`self.SndAdvance`))
      (if (`/Game/SI/UI/WBP_SI_HUD.bTyping` (`self.HUD`))
        (`/Game/SI/UI/WBP_SI_HUD.CompleteLine` :`self` (`self.HUD`))
        (elif (> (`self.LineAge`) 0.2)
          (`self.FinishLine`)))
      (elif (== (`self.WaitKind`) "Advance")
        (`self.EndWait`)))))

(event `DoChoice`
  (`self.EnterCutscene`)
  (`KismetArrayLibrary.Array_Clear` (`self.ChoiceTexts`))
  (`KismetArrayLibrary.Array_Clear` (`self.ChoiceGotos`))
  (for _n (range 1 5)
    (bind _opt (`self.PS` (`KismetStringLibrary.Concat_StrStr` "opt" (`KismetStringLibrary.Conv_IntToString` _n)) ""))
    (if (not (`KismetStringLibrary.IsEmpty` _opt))
      (`KismetArrayLibrary.Array_Add` (`self.ChoiceTexts`) _opt)
      (`KismetArrayLibrary.Array_Add` (`self.ChoiceGotos`) (`KismetStringLibrary.Conv_StringToName` (`self.PS` (`KismetStringLibrary.Concat_StrStr` "goto" (`KismetStringLibrary.Conv_IntToString` _n)) "None")))))
  (if (not (`KismetStringLibrary.IsEmpty` (`self.CText`)))
    (`/Game/SI/UI/WBP_SI_HUD.ShowLine` "" (`self.CText`) true :`self` (`self.HUD`))
    (`/Game/SI/UI/WBP_SI_HUD.CompleteLine` :`self` (`self.HUD`)))
  (`/Game/SI/UI/WBP_SI_HUD.ShowChoices` (`self.ChoiceTexts`) :`self` (`self.HUD`))
  (bind _pc (`GameplayStatics.GetPlayerController` 0))
  (set `PlayerController.bShowMouseCursor` _pc true)
  (`WidgetBlueprintLibrary.SetInputMode_GameAndUIEx` _pc null "DoNotLock" false false)
  (set `self.AutoT` 2.5)
  (`self.BeginWait` "Choice" 0.0))

(event `HandleChoice`
  (params (Index :type Integer))
  (if (and (`self.bWaiting`) (== (`self.WaitKind`) "Choice") (>= Index 0) (< Index (`KismetArrayLibrary.Array_Length` (`self.ChoiceGotos`))))
    (`self.UISound` (`self.SndSelect`))
    (`/Game/SI/UI/WBP_SI_HUD.HideChoices` :`self` (`self.HUD`))
    (`/Game/SI/UI/WBP_SI_HUD.HideLine` :`self` (`self.HUD`))
    (bind _pc2 (`GameplayStatics.GetPlayerController` 0))
    (set `PlayerController.bShowMouseCursor` _pc2 false)
    (`WidgetBlueprintLibrary.SetInputMode_GameOnly` _pc2 false)
    (`BlueprintMapLibrary.Map_Add` (`self.Flags`) (`KismetStringLibrary.Conv_StringToName` (`self.PS` "flag" "choice")) (`KismetStringLibrary.Conv_IntToString` (+ Index 1)))
    (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` "SI_CHOICE " (`KismetStringLibrary.Conv_IntToString` (+ Index 1))) false true)
    (bind _goto (`|GetArrayItem` (`self.ChoiceGotos`) Index))
    (if (!= _goto "None")
      (`self.JumpTo` _goto))
    (`self.EndWait`)))

; ---------------------------------------------------------------- camera
(event `DoShot`
  (bind _s (`self.PS` "shot" "MS"))
  (if (or (== _s "FREE") (== _s "PLAYER"))
    (`self.ReleaseCamera` (`self.PF` "blend" 0.9))
    (else
      (`self.EnterCutscene`)
      (`self.ApplyShot` (`KismetStringLibrary.Conv_StringToName` _s) (`self.FindActor` (`self.CActor`)) (`self.FindActor` (`self.CTarget`)))))
  (if (and (`self.CWait`) (> (`self.CDuration`) 0.0))
    (`self.BeginWait` "Time" (`self.CDuration`))))

; ---------------------------------------------------------------- staging
(event `DoMove`
  (bind _a (`self.FindActor` (`self.CActor`)))
  (bind _t (`self.FindActor` (`self.CTarget`)))
  (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` _a :!pure true))
  (if (and _isch (`KismetSystemLibrary.IsValid` _t))
    (bind (_tch _tisch) (cast `/Game/SI/Characters/BP_SI_Character` _t :!pure true))
    (`/Game/SI/Characters/BP_SI_Character.SI_MoveTo` (`Actor.K2_GetActorLocation` _t) (`self.PB` "run" false) (`self.PF` "radius" (select `bool` _tisch :`true` 140.0 :`false` 35.0)) :`self` _ch)
    (if (and (not _tisch) (not (`self.PB` "noface" false)))
      (`/Game/SI/Characters/BP_SI_Character.SI_SetArriveYaw` (.yaw (`Actor.K2_GetActorRotation` _t)) :`self` _ch))
    (if (`self.CWait`)
      (set `self.WaitActor` _a)
      (`self.BeginWait` "Move" 45.0))
    (else (`self.Warn` "Move: actor or target not found"))))

(event `HandleMoveFinished`
  (params (Who :type "Actor Object Reference"))
  (if (`self.bWaiting`)
    (if (and (== (`self.WaitKind`) "Move") (== Who (`self.WaitActor`)))
      (`self.EndWait`)
      (elif (and (`self.bAutoPilot`) (== (`self.WaitKind`) "Interact") (== Who (`self.Player`)))
        (`/Game/SI/Core/BP_SI_InteractComp.Interact` (`self.Player`) :`self` (`self.WaitComp`))))))

(event `DoFace`
  (bind _a (`self.FindActor` (`self.CActor`)))
  (bind _t (`self.FindActor` (`self.CTarget`)))
  (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` _a :!pure true))
  (if (and _isch (`KismetSystemLibrary.IsValid` _t))
    (bind _al (`Actor.K2_GetActorLocation` _a))
    (bind _tl (`Actor.K2_GetActorLocation` _t))
    (if (< (`KismetMathLibrary.VSize2D` (`KismetMathLibrary.MakeVector2D` (- (.x _al) (.x _tl)) (- (.y _al) (.y _tl)))) 45.0)
      (`/Game/SI/Characters/BP_SI_Character.SI_FaceYaw` (.yaw (`Actor.K2_GetActorRotation` _t)) :`self` _ch)
      (else (`/Game/SI/Characters/BP_SI_Character.SI_FaceLocation` _tl :`self` _ch)))
    (if (`self.CWait`)
      (`self.BeginWait` "Time" (select `bool` (> (`self.CDuration`) 0.0) :`true` (`self.CDuration`) :`false` 0.6)))
    (else (`self.Warn` "Face: actor or target not found"))))

(event `DoLookAt`
  (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` (`self.FindActor` (`self.CActor`)) :!pure true))
  (if _isch
    (`/Game/SI/Characters/BP_SI_Character.SI_LookAt` (`self.FindActor` (`self.CTarget`)) :`self` _ch)))

(event `DoGesture`
  (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` (`self.FindActor` (`self.CActor`)) :!pure true))
  (if _isch
    (bind _g (`self.PS` "gesture" ""))
    (if (== _g "stop")
      (`/Game/SI/Characters/BP_SI_Character.SI_StopGesture` :`self` _ch)
      (else
        (bind _len (`/Game/SI/Characters/BP_SI_Character.SI_PlayGesture` (`KismetStringLibrary.Conv_StringToName` _g) :`self` _ch))
        (if (and (`self.CWait`) (> _len 0.0))
          (`self.BeginWait` "Time" (`KismetMathLibrary.FMin` _len 8.0)))))))

(event `DoExpression`
  (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` (`self.FindActor` (`self.CActor`)) :!pure true))
  (if _isch
    (`/Game/SI/Characters/BP_SI_Character.SI_SetExpression` (`KismetStringLibrary.Conv_StringToName` (`self.PS` "expr" "neutral")) :`self` _ch)))

(event `DoEmote`
  (bind _a (`self.FindActor` (`self.CActor`)))
  (if (`KismetSystemLibrary.IsValid` _a)
    (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` _a "emote" (`self.PS` "emote" "exclaim"))))

(event `DoTeleport`
  (bind _a (`self.FindActor` (`self.CActor`)))
  (bind _t (`self.FindActor` (`self.CTarget`)))
  (if (and (`KismetSystemLibrary.IsValid` _a) (`KismetSystemLibrary.IsValid` _t))
    (bind _loc (`Actor.K2_GetActorLocation` _t))
    (bind _yaw (.yaw (`Actor.K2_GetActorRotation` _t)))
    (bind (_ch _isch) (cast `/Game/SI/Characters/BP_SI_Character` _a :!pure true))
    (if _isch
      (`/Game/SI/Characters/BP_SI_Character.SI_Teleport` _loc _yaw :`self` _ch)
      (else (`Actor.K2_SetActorLocationAndRotation` _loc (`Actor.K2_GetActorRotation` _t) false true :`self` _a)))
    (if (== _a (`self.Player`))
      (`Controller.SetControlRotation` (`KismetMathLibrary.MakeRotator` 0.0 -12.0 _yaw) :`self` (`GameplayStatics.GetPlayerController` 0)))
    (else (`self.Warn` "Teleport: actor or target not found"))))

(event `DoSimpleEvent`
  (params (EventName :type Name))
  (bind _a (`self.FindActor` (`self.CActor`)))
  (if (`KismetSystemLibrary.IsValid` _a)
    (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` _a EventName "")))

(event `DoEvent`
  (bind _a (`self.FindActor` (`self.CActor`)))
  (if (`KismetSystemLibrary.IsValid` _a)
    (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` _a (`KismetStringLibrary.Conv_StringToName` (`self.PS` "event" "")) (`self.PS` "param" ""))))

; ---------------------------------------------------------------- interaction
(event `DoObjective`
  (if (not (`KismetStringLibrary.IsEmpty` (`self.CText`)))
    (`self.UISound` (`self.SndObjective`)))
  (`/Game/SI/UI/WBP_SI_HUD.SetObjective` (`self.CText`) :`self` (`self.HUD`))
  (bind _t (`self.FindActor` (`self.CTarget`)))
  (`/Game/SI/UI/WBP_SI_HUD.SetWaypoint` _t (`KismetSystemLibrary.IsValid` _t) :`self` (`self.HUD`)))

(event `DoControl`
  (if (`self.PB` "on" true)
    (`self.EnterGameplay`)
    (else (`self.EnterCutscene`))))

(event `DoWaitInteract`
  (bind _t (`self.FindActor` (`self.CTarget`)))
  (if (`KismetSystemLibrary.IsValid` _t)
    (bind _c (cast `/Game/SI/Core/BP_SI_InteractComp` (`Actor.GetComponentByClass` "/Game/SI/Core/BP_SI_InteractComp.BP_SI_InteractComp_C" :`self` _t) :!pure true))
    (if (`KismetSystemLibrary.IsValid` _c)
      (if (not (`KismetStringLibrary.IsEmpty` (`self.CText`)))
        (set `/Game/SI/Core/BP_SI_InteractComp.Prompt` _c (`self.CText`)))
      (`/Game/SI/Core/BP_SI_InteractComp.SetEnabled` true :`self` _c)
      (set `self.WaitComp` _c)
      (set `self.WaitActor` _t)
      (`self.EnterGameplay`)
      (`/Game/SI/UI/WBP_SI_HUD.SetWaypoint` _t (`self.PB` "waypoint" true) :`self` (`self.HUD`))
      (`self.BeginWait` "Interact" 0.0)
      (`self.AutoKick` 150.0)
      (else (`self.Warn` "WaitInteract: target has no interact component")))
    (else (`self.Warn` "WaitInteract: target not found"))))

(event `HandleInteract`
  (params (Target :type "Actor Object Reference") (Interactor :type "Actor Object Reference"))
  (if (and (`self.bWaiting`) (== (`self.WaitKind`) "Interact") (== Target (`self.WaitActor`)))
    (`/Game/SI/UI/WBP_SI_HUD.SetWaypoint` null false :`self` (`self.HUD`))
    (if (not (`self.PB` "keep" false))
      (`/Game/SI/Core/BP_SI_InteractComp.SetEnabled` false :`self` (`self.WaitComp`)))
    (`self.EnterCutscene`)
    (`self.EndWait`)
    (else
      (bind _c (cast `/Game/SI/Core/BP_SI_InteractComp` (`Actor.GetComponentByClass` "/Game/SI/Core/BP_SI_InteractComp.BP_SI_InteractComp_C" :`self` Target) :!pure true))
      (if (`KismetSystemLibrary.IsValid` _c)
        (if (not (`KismetStringLibrary.IsEmpty` (`/Game/SI/Core/BP_SI_InteractComp.ExamineText` _c)))
          (`/Game/SI/UI/WBP_SI_HUD.ShowToast` (`/Game/SI/Core/BP_SI_InteractComp.ExamineText` _c) 3.5 :`self` (`self.HUD`)))))))

(event `HandleFocus`
  (params (Comp :type "/Game/SI/Core/BP_SI_InteractComp Object Reference"))
  (if (`KismetSystemLibrary.IsValid` Comp)
    (`/Game/SI/UI/WBP_SI_HUD.SetPrompt` (`/Game/SI/Core/BP_SI_InteractComp.Prompt` Comp) true :`self` (`self.HUD`))
    (else (`/Game/SI/UI/WBP_SI_HUD.SetPrompt` "" false :`self` (`self.HUD`)))))

(event `DoWaitReach`
  (bind _t (`self.FindActor` (`self.CTarget`)))
  (if (`KismetSystemLibrary.IsValid` _t)
    (set `self.WaitActor` _t)
    (set `self.WaitRadius` (`self.PF` "radius" 160.0))
    (`self.EnterGameplay`)
    (`/Game/SI/UI/WBP_SI_HUD.SetWaypoint` _t (`self.PB` "waypoint" true) :`self` (`self.HUD`))
    (`self.BeginWait` "Reach" 0.0)
    (`self.AutoKick` (* (`self.WaitRadius`) 0.5))
    (else (`self.Warn` "WaitReach: target not found"))))

(event `ReachDone`
  (`/Game/SI/UI/WBP_SI_HUD.SetWaypoint` null false :`self` (`self.HUD`))
  (`self.EnterCutscene`)
  (`self.EndWait`))

(event `DoWaitPuzzle`
  (bind _p (`self.FindActor` (`self.CTarget`)))
  (if (`KismetSystemLibrary.IsValid` _p)
    (set `self.WaitActor` _p)
    (`self.EnterGameplay`)
    (if (not (`KismetStringLibrary.IsEmpty` (`self.CText`)))
      (`/Game/SI/UI/WBP_SI_HUD.SetObjective` (`self.CText`) :`self` (`self.HUD`)))
    (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` _p "activate" "")
    (`/Game/SI/UI/WBP_SI_HUD.SetWaypoint` _p (`self.PB` "waypoint" false) :`self` (`self.HUD`))
    (set `self.AutoT` 3.0)
    (`self.BeginWait` "Puzzle" 0.0)
    (else (`self.Warn` "WaitPuzzle: puzzle not found"))))

(event `HandleSolved`
  (params (Puzzle :type "Actor Object Reference"))
  (`KismetSystemLibrary.PrintString` "SI_PUZZLE_SOLVED" false true)
  (`self.UISound` (`self.SndSolved`))
  (if (and (`self.bWaiting`) (== (`self.WaitKind`) "Puzzle") (== Puzzle (`self.WaitActor`)))
    (`/Game/SI/UI/WBP_SI_HUD.SetWaypoint` null false :`self` (`self.HUD`))
    (`self.EnterCutscene`)
    (`self.EndWait`)))

(event `HandlePuzzleHint`
  (params (Text :type String))
  (`/Game/SI/UI/WBP_SI_HUD.ShowToast` Text 2.6 :`self` (`self.HUD`)))

(event `HandlePuzzleWrong`
  (`self.UISound` (`self.SndFail`)))

; autopilot (attract mode / automated QA): the player character walks to whatever the script is waiting for
(event `AutoKick`
  (params (Radius :type Float))
  (if (and (`self.bAutoPilot`) (`KismetSystemLibrary.IsValid` (`self.WaitActor`)))
    (`/Game/SI/Characters/BP_SI_Character.SI_MoveTo` (`Actor.K2_GetActorLocation` (`self.WaitActor`)) true Radius :`self` (`self.Player`))))

; ---------------------------------------------------------------- flow / state
(event `DoBranch`
  (bind (_fv _fok) (`BlueprintMapLibrary.Map_Find` (`self.Flags`) (`KismetStringLibrary.Conv_StringToName` (`self.PS` "flag" ""))))
  (bind _min (`self.PS` "min" ""))
  (bind _cond (select `bool` (`KismetStringLibrary.IsEmpty` _min)
    :`true` (== _fv (`self.PS` "equals" "1"))
    :`false` (>= (`KismetStringLibrary.Conv_StringToDouble` _fv) (`KismetStringLibrary.Conv_StringToDouble` _min))))
  (if (!= _cond (`self.PB` "not" false))
    (`self.JumpTo` (`self.CTarget`))))

(event `DoSetFlag`
  (bind _flag (`KismetStringLibrary.Conv_StringToName` (`self.PS` "flag" "")))
  (bind _add (`self.PS` "add" ""))
  (if (`KismetStringLibrary.IsEmpty` _add)
    (`BlueprintMapLibrary.Map_Add` (`self.Flags`) _flag (`self.PS` "value" "1"))
    (else
      (bind (_old _had) (`BlueprintMapLibrary.Map_Find` (`self.Flags`) _flag))
      (`BlueprintMapLibrary.Map_Add` (`self.Flags`) _flag (`KismetStringLibrary.Conv_IntToString` (`KismetMathLibrary.Round` (+ (`KismetStringLibrary.Conv_StringToDouble` _old) (`KismetStringLibrary.Conv_StringToDouble` _add))))))))

(event `DoGive`
  (`self.UISound` (`self.SndPickup`))
  (`BlueprintMapLibrary.Map_Add` (`self.Flags`) (`KismetStringLibrary.Conv_StringToName` (`self.PS` "item" "item")) "1")
  (`/Game/SI/UI/WBP_SI_HUD.ShowToast` (`KismetStringLibrary.Concat_StrStr` "获得 · " (`self.CText`)) 3.0 :`self` (`self.HUD`)))

(event `DoEnd`
  (`self.FinishStory`))

; ---------------------------------------------------------------- audio / look
(event `DoBGM`
  (bind _fade (`self.PF` "fade" 1.5))
  (if (== (`self.PS` "layer" "bgm") "amb")
    (if (`KismetSystemLibrary.IsValid` (`self.AmbComp`))
      (`AudioComponent.FadeOut` _fade 0.0 "Linear" :`self` (`self.AmbComp`))
      (set `self.AmbComp` null))
    (if (`KismetSystemLibrary.IsValid` (`self.CSound`))
      (set `self.AmbComp` (`GameplayStatics.CreateSound2D` (`self.CSound`) 1.0 1.0 0.0 null false true))
      (`AudioComponent.FadeIn` _fade (`self.PF` "volume" 0.5) 0.0 "Linear" :`self` (`self.AmbComp`)))
    (else
      (if (`KismetSystemLibrary.IsValid` (`self.BgmComp`))
        (`AudioComponent.FadeOut` _fade 0.0 "Linear" :`self` (`self.BgmComp`))
        (set `self.BgmComp` null))
      (if (`KismetSystemLibrary.IsValid` (`self.CSound`))
        (set `self.BgmVolume` (`self.PF` "volume" 0.55))
        (set `self.BgmComp` (`GameplayStatics.CreateSound2D` (`self.CSound`) 1.0 1.0 0.0 null false true))
        (`AudioComponent.FadeIn` _fade (`self.BgmVolume`) 0.0 "Linear" :`self` (`self.BgmComp`))))))

(event `DoSFX`
  (bind _a (`self.FindActor` (`self.CActor`)))
  (if (`KismetSystemLibrary.IsValid` (`self.CSound`))
    (if (`KismetSystemLibrary.IsValid` _a)
      (`GameplayStatics.PlaySoundAtLocation` (`self.CSound`) (`Actor.K2_GetActorLocation` _a) (`KismetMathLibrary.MakeRotator` 0.0 0.0 0.0) (`self.PF` "volume" 1.0))
      (else (`GameplayStatics.PlaySound2D` (`self.CSound`) (`self.PF` "volume" 1.0))))))

(event `DoMood`
  (if (`KismetSystemLibrary.IsValid` (`self.Sky`))
    (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` (`self.Sky`) "moodtime" (`self.PS` "time" "2.0"))
    (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` (`self.Sky`) "mood" (`self.PS` "mood" "day_clear"))))

(event `DoFade`
  (bind _fd (select `bool` (> (`self.CDuration`) 0.0) :`true` (`self.CDuration`) :`false` 1.0))
  (`/Game/SI/UI/WBP_SI_HUD.FadeScreen` (`self.PF` "to" 1.0) _fd :`self` (`self.HUD`))
  (if (`self.CWait`)
    (`self.BeginWait` "Time" _fd)))

(event `DoTitle`
  (bind _td (select `bool` (> (`self.CDuration`) 0.0) :`true` (`self.CDuration`) :`false` 3.5))
  (`/Game/SI/UI/WBP_SI_HUD.ShowTitle` (`self.CText`) (`self.PS` "sub" "") _td :`self` (`self.HUD`))
  (if (`self.CWait`)
    (`self.BeginWait` "Time" _td)))

(event `DoToast`
  (`self.UISound` (`self.SndToast`))
  (`/Game/SI/UI/WBP_SI_HUD.ShowToast` (`self.CText`) (select `bool` (> (`self.CDuration`) 0.0) :`true` (`self.CDuration`) :`false` 3.0) :`self` (`self.HUD`)))

; ---------------------------------------------------------------- waiting
(event `self.ReceiveTick`
  (params (DeltaSeconds))
  (if (and (`self.bRunning`) (`self.bWaiting`))
    (`self.TickWait` DeltaSeconds))
  ; booth: nobody touched the title menu for a while -> the story plays itself
  (if (== (`self.MenuMode`) "Title")
    (set `self.IdleT` (+ (`self.IdleT`) DeltaSeconds))
    (if (and (> (`self.AttractDelay`) 0.0) (> (`self.IdleT`) (`self.AttractDelay`)))
      (`self.MenuTitle` 1)))
  ; QA screenshots: freeze time at the telling moment of a beat, tell the QA tool (log), carry on when it has taken the picture
  (if (`self.bQAFrozen`)
    (if (not (`self.bQAHold`))
      (set `self.bQAFrozen` false)
      (`GameplayStatics.SetGlobalTimeDilation` (`self.QASpeed`)))
    (elif (> (`KismetArrayLibrary.Array_Length` (`self.ShotTimes`)) 0)
      (if (>= (`KismetSystemLibrary.GetGameTimeInSeconds`) (`|GetArrayItem` (`self.ShotTimes`) 0))
        (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` "SI_QA_SHOT " (`KismetStringLibrary.Conv_NameToString` (`|GetArrayItem` (`self.ShotRows`) 0))) false true)
        (`KismetArrayLibrary.Array_Remove` (`self.ShotTimes`) 0)
        (`KismetArrayLibrary.Array_Remove` (`self.ShotRows`) 0)
        (if (`self.bQAGame`)
          ; packaged game testing itself: the engine writes the picture (Saved/Screenshots), nobody has to answer
          (`KismetSystemLibrary.ExecuteConsoleCommand` "shot showui" null)
          (else
            (set `self.QASpeed` (`GameplayStatics.GetGlobalTimeDilation`))
            (set `self.bQAHold` true)
            (set `self.bQAFrozen` true)
            (`GameplayStatics.SetGlobalTimeDilation` 0.0001)))))))

(fn `TickWait`
  (params (Dt :type Float))
  (switch `name` (`self.WaitKind`)
    (:`Time`
      (set `self.WaitT` (- (`self.WaitT`) Dt))
      (if (<= (`self.WaitT`) 0.0)
        (`self.EndWait`)))
    (:`Move`
      (set `self.WaitT` (- (`self.WaitT`) Dt))
      (if (<= (`self.WaitT`) 0.0)
        (`self.Warn` "Move timed out")
        (`self.EndWait`)))
    (:`Line`
      (set `self.LineAge` (+ (`self.LineAge`) Dt))
      (set `self.AutoT` (- (`self.AutoT`) Dt))
      (if (and (<= (`self.AutoT`) 0.0) (or (`self.bAutoAdvance`) (`self.bAutoPilot`)) (not (`/Game/SI/UI/WBP_SI_HUD.bTyping` (`self.HUD`))))
        (`self.FinishLine`)))
    (:`Advance`
      (if (`self.bAutoPilot`)
        (`self.EndWait`)))
    (:`Reach`
      (bind _pl (`Actor.K2_GetActorLocation` (`self.Player`)))
      (bind _tl (`Actor.K2_GetActorLocation` (`self.WaitActor`)))
      (if (< (`KismetMathLibrary.VSize2D` (`KismetMathLibrary.MakeVector2D` (- (.x _pl) (.x _tl)) (- (.y _pl) (.y _tl)))) (`self.WaitRadius`))
        (`self.ReachDone`)))
    (:`Choice`
      (if (`self.bAutoPilot`)
        (set `self.AutoT` (- (`self.AutoT`) Dt))
        (if (<= (`self.AutoT`) 0.0)
          (`self.HandleChoice` (- (`KismetMathLibrary.Round` (`self.PF` "auto" 1.0)) 1)))))
    (:`Puzzle`
      (if (`self.bAutoPilot`)
        (set `self.AutoT` (- (`self.AutoT`) Dt))
        (if (<= (`self.AutoT`) 0.0)
          (set `self.AutoT` 99999.0)
          (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` (`self.WaitActor`) "solve" ""))))))
