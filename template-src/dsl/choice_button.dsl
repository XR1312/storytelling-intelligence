; WBP_SI_ChoiceButton — one dialogue option.
(event `Setup`
  (params (InIndex :type Integer) (InLabel :type String))
  (set `self.Index` InIndex)
  (`TextBlock.SetText` (`|FormatText` "{n}.  {t}" :`n` (+ InIndex 1) :`t` InLabel) :`self` (`self.Label`)))

(event `self.Btn.OnClicked`
  (`self.OnChosen` (`self.Index`)))
