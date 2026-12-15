; BP_SI_Sky — sky box + dynamic lighting of a story level in one actor: sun and moon (two directional lights),
; sky atmosphere, real-time sky light, height fog, clouds, a sky dome with stars and a textured moon, colour grading,
; and a soft fill light from the camera that only reaches characters (lighting channel 1).
; A "mood" is one row of DT_SI_Moods; the Director switches moods (SI_Event "mood") and the sky blends between them.

(fn `UserConstructionScript`
  (set `self.DomeMID` (`PrimitiveComponent.CreateDynamicMaterialInstance` 0 :`self` (`self.Dome`)))
  (`SceneComponent.SetVisibility` (`self.bClouds`) false :`self` (`self.Clouds`))
  (`self.SetMoodNow` (`self.StartMood`)))

(event `self.ReceiveBeginPlay`
  (`self.SetMoodNow` (`self.StartMood`)))

(event `/Game/SI/Core/BPI_SI_Actor.SI_Event`
  (params (EventName) (Param))
  (switch `name` EventName
    (:`moodtime` (set `self.BlendTime` (`KismetStringLibrary.Conv_StringToDouble` Param)))
    (:`mood` (`self.SI_SetMood` (`KismetStringLibrary.Conv_StringToName` Param) (`self.BlendTime`)))))

(fn `SetMoodNow`
  (params (Mood :type Name))
  (if (`KismetSystemLibrary.IsValid` (`self.Moods`))
    (`|GetDataTableRow` (`self.Moods`) Mood
      (:`then`
        (set `self.MoodFrom` _returnvalue)
        (set `self.MoodTo` _returnvalue)
        (set `self.CurrentMood` Mood)
        (set `self.bBlending` false)
        (`self.ApplyBlend` 1.0))
      (:`RowNotFound` _))))

(event `SI_SetMood`
  (params (Mood :type Name) (Time :type Float))
  (if (<= Time 0.02)
    (`self.SetMoodNow` Mood)
    (else
      (`|GetDataTableRow` (`self.Moods`) Mood
        (:`then`
          (set `self.MoodFrom` (`self.MoodNow`))
          (set `self.MoodTo` _returnvalue)
          (set `self.CurrentMood` Mood)
          (set `self.BlendT` 0.0)
          (set `self.BlendDur` Time)
          (set `self.bBlending` true))
        (:`RowNotFound`
          (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` "SI_WARN unknown mood " (`KismetStringLibrary.Conv_NameToString` Mood)) false true))))))

(event `self.ReceiveTick`
  (params (DeltaSeconds))
  (if (`self.bBlending`)
    (set `self.BlendT` (+ (`self.BlendT`) DeltaSeconds))
    (`self.ApplyBlend` (`KismetMathLibrary.FInterpEaseInOut` 0.0 1.0 (`KismetMathLibrary.FClamp` (/ (`self.BlendT`) (`KismetMathLibrary.FMax` (`self.BlendDur`) 0.01)) 0.0 1.0) 2.0))
    (if (>= (`self.BlendT`) (`self.BlendDur`))
      (set `self.bBlending` false)))
  ; the dome and the moon follow the camera so they never show parallax. The camera manager does not exist on the
  ; first frames (and never in a map the player has not possessed yet): leave the sky and the fill where they are
  ; instead of reading through a null camera manager, which the blueprint VM reports as a runtime error.
  (bind _cm (`GameplayStatics.GetPlayerCameraManager` 0))
  (if (`KismetSystemLibrary.IsValid` _cm)
    (`self.PlaceSky` (`PlayerCameraManager.GetCameraLocation` _cm))
    ; the character fill always comes from the upper left of whatever camera is live
    (`SceneComponent.K2_SetWorldRotation` (`KismetMathLibrary.ComposeRotators` (`KismetMathLibrary.MakeRotator` 0.0 -16.0 28.0) (`PlayerCameraManager.GetCameraRotation` _cm)) false false :`self` (`self.Fill`))))

(fn `PlaceSky`
  (params (Center :type "Vector Structure"))
  (`SceneComponent.K2_SetWorldLocation` Center false false :`self` (`self.Dome`)))

(fn `ApplyBlend`
  (params (A :type Float))
  (bind (f_sp f_sy f_si f_sc f_mp f_my f_mi f_mc f_ki f_kc f_fd f_ff f_fc f_st f_ex f_sa f_co f_ti f_te f_bl f_vi f_fi f_fl) (break `/Game/SI/Data/S_SI_Mood` (`self.MoodFrom`)))
  (bind (t_sp t_sy t_si t_sc t_mp t_my t_mi t_mc t_ki t_kc t_fd t_ff t_fc t_st t_ex t_sa t_co t_ti t_te t_bl t_vi t_fi t_fl) (break `/Game/SI/Data/S_SI_Mood` (`self.MoodTo`)))
  (bind _sunrot (`KismetMathLibrary.RLerp` (`KismetMathLibrary.MakeRotator` 0.0 f_sp f_sy) (`KismetMathLibrary.MakeRotator` 0.0 t_sp t_sy) A true))
  (bind _moonrot (`KismetMathLibrary.RLerp` (`KismetMathLibrary.MakeRotator` 0.0 f_mp f_my) (`KismetMathLibrary.MakeRotator` 0.0 t_mp t_my) A true))
  (bind _si (`KismetMathLibrary.Lerp` f_si t_si A))
  (bind _sc (`KismetMathLibrary.LinearColorLerp` f_sc t_sc A))
  (bind _mi (`KismetMathLibrary.Lerp` f_mi t_mi A))
  (bind _mc (`KismetMathLibrary.LinearColorLerp` f_mc t_mc A))
  (bind _ki (`KismetMathLibrary.Lerp` f_ki t_ki A))
  (bind _kc (`KismetMathLibrary.LinearColorLerp` f_kc t_kc A))
  (bind _fd (`KismetMathLibrary.Lerp` f_fd t_fd A))
  (bind _ff (`KismetMathLibrary.Lerp` f_ff t_ff A))
  (bind _fc (`KismetMathLibrary.LinearColorLerp` f_fc t_fc A))
  (bind _st (`KismetMathLibrary.Lerp` f_st t_st A))
  (bind _ex (`KismetMathLibrary.Lerp` f_ex t_ex A))
  (bind _sa (`KismetMathLibrary.Lerp` f_sa t_sa A))
  (bind _co (`KismetMathLibrary.Lerp` f_co t_co A))
  (bind _ti (`KismetMathLibrary.LinearColorLerp` f_ti t_ti A))
  (bind _te (`KismetMathLibrary.Lerp` f_te t_te A))
  (bind _bl (`KismetMathLibrary.Lerp` f_bl t_bl A))
  (bind _vi (`KismetMathLibrary.Lerp` f_vi t_vi A))
  (bind _fi (`KismetMathLibrary.Lerp` f_fi t_fi A))
  (bind _fl (`KismetMathLibrary.LinearColorLerp` f_fl t_fl A))
  ; remember where we are so a new mood can start from here
  (set `self.MoodNow` (make `/Game/SI/Data/S_SI_Mood` (.pitch _sunrot) (.yaw _sunrot) _si _sc (.pitch _moonrot) (.yaw _moonrot) _mi _mc _ki _kc _fd _ff _fc _st _ex _sa _co _ti _te _bl _vi _fi _fl))
  ; sun
  (`SceneComponent.K2_SetWorldRotation` _sunrot false false :`self` (`self.Sun`))
  (`LightComponent.SetIntensity` _si :`self` (`self.Sun`))
  (`LightComponent.SetLightColor` _sc true :`self` (`self.Sun`))
  (`SceneComponent.SetVisibility` (> _si 0.01) false :`self` (`self.Sun`))
  ; moon
  (`SceneComponent.K2_SetWorldRotation` _moonrot false false :`self` (`self.Moon`))
  (`LightComponent.SetIntensity` _mi :`self` (`self.Moon`))
  (`LightComponent.SetLightColor` _mc true :`self` (`self.Moon`))
  (`SceneComponent.SetVisibility` (> _mi 0.01) false :`self` (`self.Moon`))
  ; character fill
  (`LightComponent.SetIntensity` _fi :`self` (`self.Fill`))
  (`LightComponent.SetLightColor` _fl true :`self` (`self.Fill`))
  (`SceneComponent.SetVisibility` (> _fi 0.005) false :`self` (`self.Fill`))
  ; sky light, fog
  (`SkyLightComponent.SetIntensity` _ki :`self` (`self.SkyLight`))
  (`SkyLightComponent.SetLightColor` _kc :`self` (`self.SkyLight`))
  (`ExponentialHeightFogComponent.SetFogDensity` _fd :`self` (`self.Fog`))
  (`ExponentialHeightFogComponent.SetFogHeightFalloff` _ff :`self` (`self.Fog`))
  (`ExponentialHeightFogComponent.SetFogInscatteringColor` _fc :`self` (`self.Fog`))
  ; stars
  (if (`KismetSystemLibrary.IsValid` (`self.DomeMID`))
    (`MaterialInstanceDynamic.SetScalarParameterValue` "Stars" _st :`self` (`self.DomeMID`))
    (`MaterialInstanceDynamic.SetScalarParameterValue` "Moon" (`KismetMathLibrary.FClamp` (* _mi 8.0) 0.0 1.0) :`self` (`self.DomeMID`)))
  ; colour grading
  (setmembers `PostProcessSettings` :`StructRef` (`PostProcessComponent.Settings` (`self.Post`))
    :`AutoExposureMinBrightness` (`self.BaseEV`)
    :`AutoExposureMaxBrightness` (`self.BaseEV`)
    :`AutoExposureBias` _ex
    :`ColorSaturation` (`KismetMathLibrary.MakeVector4` _sa _sa _sa 1.0)
    :`ColorContrast` (`KismetMathLibrary.MakeVector4` _co _co _co 1.0)
    :`SceneColorTint` _ti
    :`WhiteTemp` _te
    :`BloomIntensity` _bl
    :`VignetteIntensity` _vi)
  (`self.PlaceSky` (`self.K2_GetActorLocation`)))
