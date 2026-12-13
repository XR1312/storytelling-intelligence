; WBP_SI_Emote — the comic-style bubble that pops above a character's head (漫画式表情气泡).
; Lives in a screen-space WidgetComponent of BP_SI_Character, so it follows the head by itself.

(event `self.Construct`
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.Icon`)))

(event `Play`
  (params (Texture :type "Texture2D Object Reference") (Seconds :type Float))
  (`Image.SetBrushFromTexture` Texture false :`self` (`self.Icon`))
  (set `self.T` 0.0)
  (set `self.Dur` (`KismetMathLibrary.FMax` Seconds 0.6))
  (set `self.bPlaying` true)
  (`Widget.SetRenderScale` (`KismetMathLibrary.MakeVector2D` 0.0 0.0) :`self` (`self.Icon`))
  (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.Icon`)))

(event `Stop`
  (set `self.bPlaying` false)
  (`Widget.SetVisibility` "Collapsed" :`self` (`self.Icon`)))

(event `self.Tick`
  (params (MyGeometry) (InDeltaTime))
  (if (`self.bPlaying`)
    (set `self.T` (+ (`self.T`) InDeltaTime))
    ; pop in with a little overshoot, bob, shrink out
    (bind _in (`KismetMathLibrary.FClamp` (/ (`self.T`) 0.22) 0.0 1.0))
    (bind _out (`KismetMathLibrary.FClamp` (/ (- (`self.Dur`) (`self.T`)) 0.16) 0.0 1.0))
    (bind _s (* (+ _in (* 0.3 (`KismetMathLibrary.Sin` (* 3.14159 _in)))) _out))
    (`Widget.SetRenderScale` (`KismetMathLibrary.MakeVector2D` _s _s) :`self` (`self.Icon`))
    (`Widget.SetRenderTranslation` (`KismetMathLibrary.MakeVector2D` 0.0 (* -5.0 (`KismetMathLibrary.Sin` (* (`self.T`) 5.0)))) :`self` (`self.Icon`))
    (if (>= (`self.T`) (`self.Dur`))
      (`self.Stop`))))
