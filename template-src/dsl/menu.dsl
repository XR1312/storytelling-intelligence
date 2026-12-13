; WBP_SI_Menu — title screen, pause menu and ending screen in one widget: a title, a subtitle, a paragraph and
; up to three buttons. BP_SI_Director fills it (Setup) and reacts to OnButton(Index).

(event `Setup`
  (params (Title :type String) (Subtitle :type String) (Body :type String) (L0 :type String) (L1 :type String) (L2 :type String) (DimAlpha :type Float) (bFooter :type Boolean))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Title) :`self` (`self.TitleText`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Title) :`self` (`self.TitleTextB`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Title) :`self` (`self.TitleTextC`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Subtitle) :`self` (`self.SubtitleText`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Body) :`self` (`self.BodyText`))
  (`Widget.SetRenderOpacity` DimAlpha :`self` (`self.Dim`))
  (if (`KismetStringLibrary.IsEmpty` Body)
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.BodyText`))
    (else (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.BodyText`))))
  (if bFooter
    (`Widget.SetVisibility` "HitTestInvisible" :`self` (`self.FooterText`))
    (else (`Widget.SetVisibility` "Collapsed" :`self` (`self.FooterText`))))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` L0) :`self` (`self.Btn0Text`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` L1) :`self` (`self.Btn1Text`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` L2) :`self` (`self.Btn2Text`))
  (if (`KismetStringLibrary.IsEmpty` L0)
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.Btn0Box`))
    (else (`Widget.SetVisibility` "Visible" :`self` (`self.Btn0Box`))))
  (if (`KismetStringLibrary.IsEmpty` L1)
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.Btn1Box`))
    (else (`Widget.SetVisibility` "Visible" :`self` (`self.Btn1Box`))))
  (if (`KismetStringLibrary.IsEmpty` L2)
    (`Widget.SetVisibility` "Collapsed" :`self` (`self.Btn2Box`))
    (else (`Widget.SetVisibility` "Visible" :`self` (`self.Btn2Box`)))))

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

(event `self.Btn0.OnClicked` (`self.OnButton` 0))
(event `self.Btn1.OnClicked` (`self.OnButton` 1))
(event `self.Btn2.OnClicked` (`self.OnButton` 2))
