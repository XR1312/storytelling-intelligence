; WBP_SI_HUD — every on-screen element of a story: dialogue, narration, choices, objective, prompt,
; toast, title card, fade, letterbox and waypoint. Pure presentation: BP_SI_Director calls in, the HUD
; reports clicks through dispatchers.

(event `self.Construct`
  (set `self.ActiveText` (`self.LineText`))
  (`self.HideLine`)
  (`self.SetObjective` "")
  (`self.SetPrompt` "" false)
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.ToastPanel`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.DemoText`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.TitlePanel`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.Waypoint`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.ChoicePanel`))
  (`Widget.SetRenderOpacity` (`self.FadeTo`) :`self` (`self.FadeImage`)))

; ------------------------------------------------------------------ dialogue / narration
(event `ShowLine`
  (params (Speaker :type String) (Line :type String) (bNarration :type Boolean))
  (set `self.FullText` Line)
  (set `self.TypeProgress` 0.0)
  (set `self.bTyping` true)
  (if bNarration
    (set `self.ActiveText` (`self.NarrationText`))
    (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.NarrationPanel`))
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.DialoguePanel`))
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.SpeakerPanel`))
    (else
      (set `self.ActiveText` (`self.LineText`))
      (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.DialoguePanel`))
      (`Widget.SetVisibility` "Collapsed" :`self` (`self.NarrationPanel`))
      (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Speaker) :`self` (`self.SpeakerText`))
      (if (`KismetStringLibrary.IsEmpty` Speaker)
        (`Widget.SetVisibility` "Collapsed" :`self` (`self.SpeakerPanel`))
        (else (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.SpeakerPanel`))))))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` "") :`self` (`self.ActiveText`))
  (`Widget.SetVisibility` "Hidden" :`self` (`self.HintText`)))

(event `CompleteLine`
  (set `self.bTyping` false)
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` (`self.FullText`)) :`self` (`self.ActiveText`))
  (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.HintText`)))

(event `HideLine`
  (set `self.bTyping` false)
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.DialoguePanel`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.SpeakerPanel`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.NarrationPanel`)))

; ------------------------------------------------------------------ choices
(event `ShowChoices`
  (params (Options :type "Array of String"))
  (`PanelWidget.ClearChildren` :`self` (`self.ChoiceBox`))
  (for (_opt _i) Options
    (bind _btn (cast `/Game/SI/UI/WBP_SI_ChoiceButton` (`|CreateWidget` "/Game/SI/UI/WBP_SI_ChoiceButton.WBP_SI_ChoiceButton_C" (`self.GetOwningPlayer`))))
    (`/Game/SI/UI/WBP_SI_ChoiceButton.Setup` _i _opt :`self` _btn)
    (add `/Game/SI/UI/WBP_SI_ChoiceButton.OnChosen` _btn (`|CreateDelegate` :!event `HandleChosen`))
    (`PanelWidget.AddChild` _btn :`self` (`self.ChoiceBox`)))
  (`Widget.SetVisibility` "SelfHitTestInvisible" :`self` (`self.ChoicePanel`)))

(event `HandleChosen`
  (params (Index :type Integer))
  (`self.HideChoices`)
  (`self.OnChoice` Index))

(event `HideChoices`
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.ChoicePanel`))
  (`PanelWidget.ClearChildren` :`self` (`self.ChoiceBox`)))

; ------------------------------------------------------------------ objective / prompt / toast / title
(event `SetObjective`
  (params (Objective :type String))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Objective) :`self` (`self.ObjectiveText`))
  (if (`KismetStringLibrary.IsEmpty` Objective)
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.ObjectivePanel`))
    (else (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.ObjectivePanel`)))))

(event `SetPrompt`
  (params (Prompt :type String) (bShow :type Boolean))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Prompt) :`self` (`self.PromptText`))
  (if bShow
    (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.PromptPanel`))
    (else (`Widget.SetVisibility` "Collapsed" :`self` (`self.PromptPanel`)))))

(event `ShowToast`
  (params (Message :type String) (Seconds :type Float))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Message) :`self` (`self.ToastText`))
  (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.ToastPanel`))
  (set `self.ToastT` (`KismetMathLibrary.FMax` Seconds 0.5)))

; the title is laid out three times, once per title font; a story shows one of them: "title" 毛笔楷书 (default),
; "display" 得意黑, "fun" 站酷快乐体
(event `SetTitleFont`
  (params (Font :type Name))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.TitleText`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.TitleTextB`))
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.TitleTextC`))
  (if (== Font "display")
    (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.TitleTextB`))
    (elif (== Font "fun")
      (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.TitleTextC`))
      (else (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.TitleText`))))))

(event `ShowTitle`
  (params (Title :type String) (Subtitle :type String) (Seconds :type Float))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Title) :`self` (`self.TitleText`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Title) :`self` (`self.TitleTextB`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Title) :`self` (`self.TitleTextC`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Subtitle) :`self` (`self.SubtitleText`))
  ; a long title is drawn smaller instead of running off the screen (9 characters fit at full size)
  (bind _ts (`KismetMathLibrary.FClamp` (/ 9.0 (`KismetMathLibrary.FMax` (`KismetStringLibrary.Len` Title) 1.0)) 0.45 1.0))
  (`Widget.SetRenderScale` (`KismetMathLibrary.MakeVector2D` _ts _ts) :`self` (`self.TitleText`))
  (`Widget.SetRenderScale` (`KismetMathLibrary.MakeVector2D` _ts _ts) :`self` (`self.TitleTextB`))
  (`Widget.SetRenderScale` (`KismetMathLibrary.MakeVector2D` _ts _ts) :`self` (`self.TitleTextC`))
  (`Widget.SetRenderOpacity` 0.0 :`self` (`self.TitlePanel`))
  (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.TitlePanel`))
  (set `self.TitleDur` (`KismetMathLibrary.FMax` Seconds 1.0))
  (set `self.TitleT` 0.0)
  (set `self.bTitle` true))

; corner label of the booth's self-playing demo
(event `SetDemo`
  (params (bOn :type Boolean))
  (if bOn
    (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.DemoText`))
    (else (`Widget.SetVisibility` "Collapsed" :`self` (`self.DemoText`)))))

; ------------------------------------------------------------------ fade / letterbox / waypoint
(event `FadeScreen`
  (params (Alpha :type Float) (Seconds :type Float))
  (set `self.FadeFrom` (`Widget.GetRenderOpacity` (`self.FadeImage`)))
  (set `self.FadeTo` Alpha)
  (set `self.FadeDur` (`KismetMathLibrary.FMax` Seconds 0.01))
  (set `self.FadeT` 0.0))

(event `SetLetterbox`
  (params (bOn :type Boolean))
  (set `self.LetterTarget` (select `bool` bOn :`true` 1.0 :`false` 0.0)))

(event `SetWaypoint`
  (params (Target :type "Actor Object Reference") (bShow :type Boolean))
  (set `self.WaypointActor` Target)
  (set `self.bWaypoint` (and bShow (`KismetSystemLibrary.IsValid` Target)))
  (if (not (`self.bWaypoint`))
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.Waypoint`))))

(fn `UpdateWaypoint`
  (if (and (`self.bWaypoint`) (`KismetSystemLibrary.IsValid` (`self.WaypointActor`)))
    (bind _loc (+ (`Actor.K2_GetActorLocation` (`self.WaypointActor`)) (`KismetMathLibrary.MakeVector` 0.0 0.0 (`self.WaypointZ`))))
    (bind (_pos _ok) (`WidgetLayoutLibrary.ProjectWorldLocationToWidgetPosition` (`self.GetOwningPlayer`) _loc false))
    (bind _size (/ (`WidgetLayoutLibrary.GetViewportSize`) (`WidgetLayoutLibrary.GetViewportScale`)))
    (if _ok
      (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.Waypoint`))
      (`CanvasPanelSlot.SetPosition` (`KismetMathLibrary.MakeVector2D` (`KismetMathLibrary.FClamp` (.x _pos) 70.0 (- (.x _size) 70.0)) (`KismetMathLibrary.FClamp` (.y _pos) 90.0 (- (.y _size) 90.0))) :`self` (`WidgetLayoutLibrary.SlotAsCanvasSlot` (`self.Waypoint`)))
      (if (`KismetSystemLibrary.IsValid` (`self.GetOwningPlayerPawn`))
        (`TextBlock.SetText` (`|FormatText` "{d} 米" :`d` (`KismetMathLibrary.Round` (/ (`KismetMathLibrary.Vector_Distance` (`Actor.K2_GetActorLocation` (`self.GetOwningPlayerPawn`)) _loc) 100.0))) :`self` (`self.WaypointText`)))
      (else (`Widget.SetVisibility` "Collapsed" :`self` (`self.Waypoint`))))))

(event `self.Tick`
  (params (MyGeometry) (InDeltaTime))
  ; typewriter
  (if (`self.bTyping`)
    (set `self.TypeProgress` (+ (`self.TypeProgress`) (* InDeltaTime (`self.CharsPerSecond`))))
    (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` (`KismetStringLibrary.GetSubstring` (`self.FullText`) 0 (`KismetMathLibrary.FFloor` (`self.TypeProgress`)))) :`self` (`self.ActiveText`))
    (if (>= (`KismetMathLibrary.FFloor` (`self.TypeProgress`)) (`KismetStringLibrary.Len` (`self.FullText`)))
      (`self.CompleteLine`)))
  ; screen fade
  (if (< (`self.FadeT`) 1.0)
    (set `self.FadeT` (`KismetMathLibrary.FMin` (+ (`self.FadeT`) (/ InDeltaTime (`self.FadeDur`))) 1.0))
    (`Widget.SetRenderOpacity` (`KismetMathLibrary.Lerp` (`self.FadeFrom`) (`self.FadeTo`) (`self.FadeT`)) :`self` (`self.FadeImage`)))
  ; letterbox bars slide in/out
  (set `self.LetterAlpha` (`KismetMathLibrary.FInterpTo` (`self.LetterAlpha`) (`self.LetterTarget`) InDeltaTime 5.0))
  (`Widget.SetRenderTranslation` (`KismetMathLibrary.MakeVector2D` 0.0 (* (- (`self.LetterAlpha`) 1.0) 130.0)) :`self` (`self.LetterTop`))
  (`Widget.SetRenderTranslation` (`KismetMathLibrary.MakeVector2D` 0.0 (* (- 1.0 (`self.LetterAlpha`)) 130.0)) :`self` (`self.LetterBottom`))
  ; toast
  (if (> (`self.ToastT`) 0.0)
    (set `self.ToastT` (- (`self.ToastT`) InDeltaTime))
    (`Widget.SetRenderOpacity` (`KismetMathLibrary.FClamp` (* (`self.ToastT`) 2.5) 0.0 1.0) :`self` (`self.ToastPanel`))
    (if (<= (`self.ToastT`) 0.0)
      (`Widget.SetVisibility` "Collapsed" :`self` (`self.ToastPanel`))))
  ; title card
  (if (`self.bTitle`)
    (set `self.TitleT` (+ (`self.TitleT`) InDeltaTime))
    (`Widget.SetRenderOpacity` (`KismetMathLibrary.FClamp` (`KismetMathLibrary.FMin` (/ (`self.TitleT`) 0.9) (/ (- (`self.TitleDur`) (`self.TitleT`)) 0.9)) 0.0 1.0) :`self` (`self.TitlePanel`))
    (if (>= (`self.TitleT`) (`self.TitleDur`))
      (set `self.bTitle` false)
      (`Widget.SetVisibility` "Collapsed" :`self` (`self.TitlePanel`))))
  (`self.UpdateWaypoint`))
