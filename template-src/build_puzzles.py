"""Step 6a: puzzle templates (解谜模板).

  BP_SI_Puzzle_Base      contract: SI_Event "activate" / "solve" / "reset", dispatcher OnSolved, OnHint
  BP_SI_Puzzle_Sequence  interact with scene objects — in order (敲钟、按顺序点灯) or in any order (收集、全部熄灭)
  BP_SI_Puzzle_Toggle    switches that must reach a target pattern (optionally linked to their neighbours)
  BP_SI_Puzzle_Code      UI: a wheel lock, the answer is hidden in the story (密码锁)
  BP_SI_Puzzle_Order     UI: put shuffled fragments back in order (诗句排序)

A script uses them with one beat:  {"type": "WaitPuzzle", "target": "<puzzle id>"}.
Every puzzle answers "solve" so the autopilot (attract mode / automated QA) can never get stuck, and the UI
puzzles reveal a hint after a few wrong tries so a booth visitor cannot get stuck either.
"""
from tb import TB
from build_ui import PANEL, GOLD, TEXT, DIM, ACCENT, BODY, TITLE, text, button, dialog

WORLD = "/Game/SI/World"
UI = "/Game/SI/UI"
BASE = WORLD + "/BP_SI_Puzzle_Base"
SEQ = WORLD + "/BP_SI_Puzzle_Sequence"
TOG = WORLD + "/BP_SI_Puzzle_Toggle"
CODE = WORLD + "/BP_SI_Puzzle_Code"
ORDER = WORLD + "/BP_SI_Puzzle_Order"
W_SLOT = UI + "/WBP_SI_CodeSlot"
W_CODE = UI + "/WBP_SI_PuzzleCode"
W_ORDER = UI + "/WBP_SI_PuzzleOrder"
BPI_C = "/Game/SI/Core/BPI_SI_Actor.BPI_SI_Actor_C"
I = "SI|Internal"
COMP = "/Game/SI/Core/BP_SI_InteractComp"
GETCOMP = '(cast `%s` (`Actor.GetComponentByClass` "%s.BP_SI_InteractComp_C" :`self` %%s) :!pure true)' % (COMP, COMP)

BASE_DSL = r'''
; BP_SI_Puzzle_Base — contract shared by every puzzle template. A puzzle is activated by the Director
; (SI_Event "activate"), reports OnSolved once, and must answer SI_Event "solve" (used by autopilot / QA).
(event `MarkSolved`
  (if (not (`self.bSolved`))
    (set `self.bSolved` true)
    (set `self.bActive` false)
    (`self.OnSolved` self)))

; a wrong attempt (the Director answers with a sound)
(event `Miss`
  (`self.OnWrong`))

; a short message for the player (the Director shows it as a toast)
(event `ShowHint`
  (params (Text :type String))
  (if (not (`KismetStringLibrary.IsEmpty` Text))
    (`self.OnHint` Text)))

(fn `FindByTag`
  (params (Id :type Name))
  (returns (Found :type "Actor Object Reference"))
  (bind _tagged (`GameplayStatics.GetAllActorsWithTag` Id))
  (if (> (`KismetArrayLibrary.Array_Length` _tagged) 0)
    (return (`|GetArrayItem` _tagged 0)))
  (`KismetSystemLibrary.PrintString` (`KismetStringLibrary.Concat_StrStr` "SI_WARN puzzle: no actor tagged " (`KismetStringLibrary.Conv_NameToString` Id)) false true)
  (return null))

(event `SetItemEnabled`
  (params (Item :type "Actor Object Reference") (bOn :type Boolean))
  (if (`KismetSystemLibrary.IsValid` Item)
    (bind _c %(getcomp_item)s)
    (if (`KismetSystemLibrary.IsValid` _c)
      (`/Game/SI/Core/BP_SI_InteractComp.SetEnabled` bOn :`self` _c))))

(event `SendTo`
  (params (Item :type "Actor Object Reference") (EventName :type Name))
  (if (and (`KismetSystemLibrary.IsValid` Item) (!= EventName "None"))
    (message `/Game/SI/Core/BPI_SI_Actor.SI_Event` Item EventName "")))

; UI puzzles: show a widget with the mouse cursor, freeze the player; EndUI gives the game back
(event `BeginUI`
  (params (Widget :type "UserWidget Object Reference"))
  (bind _pc (`GameplayStatics.GetPlayerController` 0))
  (`UserWidget.AddToViewport` 40 :`self` Widget)
  (set `PlayerController.bShowMouseCursor` _pc true)
  (`WidgetBlueprintLibrary.SetInputMode_GameAndUIEx` _pc null "DoNotLock" false false)
  (bind (_pl _ok) (cast `/Game/SI/Characters/BP_SI_Player` (`GameplayStatics.GetPlayerPawn` 0) :!pure true))
  (if _ok
    (`/Game/SI/Characters/BP_SI_Player.SI_SetControl` false :`self` _pl)))

(event `EndUI`
  (params (Widget :type "UserWidget Object Reference"))
  (bind _pc (`GameplayStatics.GetPlayerController` 0))
  (if (`KismetSystemLibrary.IsValid` Widget)
    (`Widget.RemoveFromParent` :`self` Widget))
  (set `PlayerController.bShowMouseCursor` _pc false)
  (`WidgetBlueprintLibrary.SetInputMode_GameOnly` _pc false))
''' % {"getcomp_item": GETCOMP % "Item"}

SEQ_DSL = r'''
; BP_SI_Puzzle_Sequence — interact with the listed scene objects. bOrdered: the order matters and a mistake
; resets everything (敲钟、按节气点灯); not ordered: just reach them all (收集物品、把灯全部熄灭).
(event `/Game/SI/Core/BPI_SI_Actor.SI_Event`
  (params (EventName) (Param))
  (switch `name` EventName
    (:`activate` (`self.Activate`))
    (:`solve` (`self.AutoSolve`))
    (:`reset` (`self.Wrong` false))))

(event `Activate`
  (set `self.bActive` true)
  (set `self.Progress` 0)
  (`KismetArrayLibrary.Array_Clear` (`self.StepActors`))
  (`KismetArrayLibrary.Array_Clear` (`self.Done`))
  (for _id (`self.Steps`)
    (bind _a (`self.FindByTag` _id))
    (`KismetArrayLibrary.Array_Add` (`self.StepActors`) _a)
    (`KismetArrayLibrary.Array_Add` (`self.Done`) false)
    (if (`KismetSystemLibrary.IsValid` _a)
      (bind _c %(getcomp_a)s)
      (if (`KismetSystemLibrary.IsValid` _c)
        (if (not (`KismetStringLibrary.IsEmpty` (`self.Prompt`)))
          (set `/Game/SI/Core/BP_SI_InteractComp.Prompt` _c (`self.Prompt`)))
        (`/Game/SI/Core/BP_SI_InteractComp.SetEnabled` true :`self` _c)
        (add `/Game/SI/Core/BP_SI_InteractComp.OnInteract` _c (`|CreateDelegate` :!event `HandleStep`))))))

(event `HandleStep`
  (params (Target :type "Actor Object Reference") (Interactor :type "Actor Object Reference"))
  (if (`self.bActive`)
    (bind _i (`KismetArrayLibrary.Array_Find` (`self.StepActors`) Target))
    (if (>= _i 0)
      (if (or (not (`self.bOrdered`)) (== _i (`self.Progress`)))
        (`self.Accept` _i)
        (else (`self.Wrong` true))))))

(event `Accept`
  (params (Index :type Integer))
  (bind _a (`|GetArrayItem` (`self.StepActors`) Index))
  (`self.SendTo` _a (`self.StepEvent`))
  (`self.SetItemEnabled` _a false)
  (`KismetArrayLibrary.Array_Set` (`self.Done`) Index true false)
  (set `self.Progress` (+ (`self.Progress`) 1))
  (if (>= (`self.Progress`) (`KismetArrayLibrary.Array_Length` (`self.StepActors`)))
    (`self.MarkSolved`)
    (else
      (`self.ShowHint` (`KismetStringLibrary.Replace` (`KismetStringLibrary.Replace` (`self.ProgressText`) "{n}" (`KismetStringLibrary.Conv_IntToString` (`self.Progress`)) "IgnoreCase") "{m}" (`KismetStringLibrary.Conv_IntToString` (`KismetArrayLibrary.Array_Length` (`self.StepActors`))) "IgnoreCase")))))

(event `Wrong`
  (params (bTell :type Boolean))
  (for (_a _i) (`self.StepActors`)
    (`self.SendTo` _a (`self.ResetEvent`))
    (`self.SetItemEnabled` _a true)
    (`KismetArrayLibrary.Array_Set` (`self.Done`) _i false false))
  (set `self.Progress` 0)
  (if bTell
    (`self.Miss`)
    (`self.ShowHint` (`self.WrongText`))))

(event `AutoSolve`
  (if (not (`self.bSolved`))
    (for (_a _i) (`self.StepActors`)
      (if (not (`|GetArrayItem` (`self.Done`) _i))
        (`self.SendTo` _a (`self.StepEvent`))
        (`self.SetItemEnabled` _a false)))
    (`self.MarkSolved`)))
''' % {"getcomp_a": GETCOMP % "_a"}

TOG_DSL = r'''
; BP_SI_Puzzle_Toggle — every item is on or off; interacting flips it (and its neighbours when bLinked).
; Solved when the states spell TargetPattern, e.g. "1010" (1 = on).
(event `/Game/SI/Core/BPI_SI_Actor.SI_Event`
  (params (EventName) (Param))
  (switch `name` EventName
    (:`activate` (`self.Activate`))
    (:`solve` (`self.AutoSolve`))
    (:`reset` (`self.Activate`))))

(event `Activate`
  (set `self.bActive` true)
  (`KismetArrayLibrary.Array_Clear` (`self.ItemActors`))
  (`KismetArrayLibrary.Array_Clear` (`self.States`))
  (for (_id _i) (`self.Items`)
    (bind _a (`self.FindByTag` _id))
    (`KismetArrayLibrary.Array_Add` (`self.ItemActors`) _a)
    (`KismetArrayLibrary.Array_Add` (`self.States`) (== (`KismetStringLibrary.GetSubstring` (`self.StartPattern`) _i 1) "1"))
    (if (`KismetSystemLibrary.IsValid` _a)
      (bind _c %(getcomp_a)s)
      (if (`KismetSystemLibrary.IsValid` _c)
        (if (not (`KismetStringLibrary.IsEmpty` (`self.Prompt`)))
          (set `/Game/SI/Core/BP_SI_InteractComp.Prompt` _c (`self.Prompt`)))
        (`/Game/SI/Core/BP_SI_InteractComp.SetEnabled` true :`self` _c)
        (add `/Game/SI/Core/BP_SI_InteractComp.OnInteract` _c (`|CreateDelegate` :!event `HandleToggle`)))))
  (`self.ApplyAll`))

(event `ApplyAll`
  (for (_a _i) (`self.ItemActors`)
    (`self.SendTo` _a (`KismetMathLibrary.SelectName` (`self.OnEvent`) (`self.OffEvent`) (`|GetArrayItem` (`self.States`) _i)))))

(event `Flip`
  (params (Index :type Integer))
  (if (and (>= Index 0) (< Index (`KismetArrayLibrary.Array_Length` (`self.States`))))
    (`KismetArrayLibrary.Array_Set` (`self.States`) Index (not (`|GetArrayItem` (`self.States`) Index)) false)))

(event `HandleToggle`
  (params (Target :type "Actor Object Reference") (Interactor :type "Actor Object Reference"))
  (if (`self.bActive`)
    (bind _i (`KismetArrayLibrary.Array_Find` (`self.ItemActors`) Target))
    (if (>= _i 0)
      (`self.Flip` _i)
      (if (`self.bLinked`)
        (`self.Flip` (- _i 1))
        (`self.Flip` (+ _i 1)))
      (`self.ApplyAll`)
      (`self.Check`))))

(event `Check`
  (set `self.Matches` 0)
  (for (_s _i) (`self.States`)
    (if (== _s (== (`KismetStringLibrary.GetSubstring` (`self.TargetPattern`) _i 1) "1"))
      (set `self.Matches` (+ (`self.Matches`) 1))))
  (if (>= (`self.Matches`) (`KismetArrayLibrary.Array_Length` (`self.States`)))
    (for _a (`self.ItemActors`)
      (`self.SetItemEnabled` _a false))
    (`self.MarkSolved`)))

(event `AutoSolve`
  (if (not (`self.bSolved`))
    (for (_s _i) (`self.States`)
      (`KismetArrayLibrary.Array_Set` (`self.States`) _i (== (`KismetStringLibrary.GetSubstring` (`self.TargetPattern`) _i 1) "1") false))
    (`self.ApplyAll`)
    (`self.Check`)))
''' % {"getcomp_a": GETCOMP % "_a"}

CODE_DSL = r'''
; BP_SI_Puzzle_Code — a wheel lock on screen. Answer = the code; Charset = what every wheel cycles through.
(event `/Game/SI/Core/BPI_SI_Actor.SI_Event`
  (params (EventName) (Param))
  (switch `name` EventName
    (:`activate` (`self.Activate`))
    (:`solve` (`self.Finish`))))

(event `Activate`
  (if (not (`self.bActive`))
    (set `self.bActive` true)
    (set `self.Tries` 0)
    (set `self.UI` (cast `/Game/SI/UI/WBP_SI_PuzzleCode` (`|CreateWidget` "/Game/SI/UI/WBP_SI_PuzzleCode.WBP_SI_PuzzleCode_C" (`GameplayStatics.GetPlayerController` 0)) :!pure true))
    (`/Game/SI/UI/WBP_SI_PuzzleCode.Setup` (`self.Title`) (`self.Hint`) (`KismetStringLibrary.Len` (`self.Answer`)) (`self.Charset`) :`self` (`self.UI`))
    (add `/Game/SI/UI/WBP_SI_PuzzleCode.OnSubmit` (`self.UI`) (`|CreateDelegate` :!event `HandleSubmit`))
    (`self.BeginUI` (`self.UI`))))

(event `HandleSubmit`
  (params (Code :type String))
  (if (`KismetStringLibrary.EqualEqual_StrStr` Code (`self.Answer`))
    (`self.Finish`)
    (else
      (set `self.Tries` (+ (`self.Tries`) 1))
      (`self.Miss`)
      (if (and (> (`self.RevealAfter`) 0) (>= (`self.Tries`) (`self.RevealAfter`)))
        (`/Game/SI/UI/WBP_SI_PuzzleCode.ShowMessage` (`KismetStringLibrary.Concat_StrStr` "提示：答案是 " (`self.Answer`)) :`self` (`self.UI`))
        (else (`/Game/SI/UI/WBP_SI_PuzzleCode.ShowMessage` (`self.WrongText`) :`self` (`self.UI`)))))))

(event `Finish`
  (if (not (`self.bSolved`))
    (`self.EndUI` (`self.UI`))
    (`self.MarkSolved`)))
'''

ORDER_DSL = r'''
; BP_SI_Puzzle_Order — the fragments in Items (given in the right order) are shown shuffled; the player picks
; them one by one to rebuild the sentence (诗句排序、步骤排序).
(event `/Game/SI/Core/BPI_SI_Actor.SI_Event`
  (params (EventName) (Param))
  (switch `name` EventName
    (:`activate` (`self.Activate`))
    (:`solve` (`self.Finish`))))

(event `Activate`
  (if (not (`self.bActive`))
    (set `self.bActive` true)
    (set `self.Tries` 0)
    (set `self.UI` (cast `/Game/SI/UI/WBP_SI_PuzzleOrder` (`|CreateWidget` "/Game/SI/UI/WBP_SI_PuzzleOrder.WBP_SI_PuzzleOrder_C" (`GameplayStatics.GetPlayerController` 0)) :!pure true))
    (`/Game/SI/UI/WBP_SI_PuzzleOrder.Setup` (`self.Title`) (`self.Hint`) (`self.Items`) (`self.Joiner`) :`self` (`self.UI`))
    (add `/Game/SI/UI/WBP_SI_PuzzleOrder.OnSubmit` (`self.UI`) (`|CreateDelegate` :!event `HandleSubmit`))
    (`self.BeginUI` (`self.UI`))))

(event `HandleSubmit`
  (params (bCorrect :type Boolean))
  (if bCorrect
    (`self.Finish`)
    (else
      (set `self.Tries` (+ (`self.Tries`) 1))
      (`self.Miss`)
      (`/Game/SI/UI/WBP_SI_PuzzleOrder.Rebuild` :`self` (`self.UI`))
      (if (and (> (`self.RevealAfter`) 0) (>= (`self.Tries`) (`self.RevealAfter`)))
        (`/Game/SI/UI/WBP_SI_PuzzleOrder.ShowMessage` (`KismetStringLibrary.Concat_StrStr` "提示：第一句是「" (`KismetStringLibrary.Concat_StrStr` (`|GetArrayItem` (`self.Items`) 0) "」")) :`self` (`self.UI`))
        (else (`/Game/SI/UI/WBP_SI_PuzzleOrder.ShowMessage` (`self.WrongText`) :`self` (`self.UI`)))))))

(event `Finish`
  (if (not (`self.bSolved`))
    (`self.EndUI` (`self.UI`))
    (`self.MarkSolved`)))
'''

# ----------------------------------------------------------------------------- widgets
SLOT_TREE = {"class": "VerticalBox", "name": "Box", "children": [
    button("Up", "▲", 20, (22, 4, 22, 4), slot={"h": "fill"}),
    {"class": "Border", "name": "Cell", "brush": {"color": (0, 0, 0, 0.55), "radius": 10, "outline": GOLD, "outline_width": 2.0},
     "padding": (26, 6, 26, 6), "slot": {"pad": (0, 8, 0, 8), "h": "fill"},
     "children": [text("Char", "0", 58, TEXT, justify="center", slot={"h": "center", "v": "center"})]},
    button("Down", "▼", 20, (22, 4, 22, 4), slot={"h": "fill"}),
]}

SLOT_DSL = r'''
; WBP_SI_CodeSlot — one wheel of the code lock.
(event `Setup`
  (params (InCharset :type String) (InPos :type Integer))
  (set `self.Charset` InCharset)
  (set `self.Pos` InPos)
  (`self.Refresh`))

(event `Refresh`
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` (`KismetStringLibrary.GetSubstring` (`self.Charset`) (`self.Pos`) 1)) :`self` (`self.Char`)))

(event `self.Up.OnClicked`
  (set `self.Pos` (`KismetMathLibrary.Percent_IntInt` (+ (`self.Pos`) 1) (`KismetMathLibrary.Max` (`KismetStringLibrary.Len` (`self.Charset`)) 1)))
  (`self.Refresh`))

(event `self.Down.OnClicked`
  (bind _n (`KismetMathLibrary.Max` (`KismetStringLibrary.Len` (`self.Charset`)) 1))
  (set `self.Pos` (`KismetMathLibrary.Percent_IntInt` (+ (- (`self.Pos`) 1) _n) _n))
  (`self.Refresh`))
'''

CODE_TREE = dialog([
    text("TitleText", "密码锁", 46, ACCENT, font=TITLE, justify="center", slot={"h": "center"}),
    text("HintText", "线索藏在故事里", 22, DIM, justify="center", wrap=True, slot={"h": "fill", "pad": (0, 10, 0, 24)}),
    {"class": "HorizontalBox", "name": "Slots", "var": True, "slot": {"h": "center"}},
    text("MessageText", " ", 22, ACCENT, justify="center", slot={"h": "center", "pad": (0, 20, 0, 16)}),
    button("ConfirmBtn", "确  定", 26, slot={"h": "center"}),
])

W_CODE_DSL = r'''
; WBP_SI_PuzzleCode — the wheel lock. Reports the entered code through OnSubmit.
(event `Setup`
  (params (InTitle :type String) (InHint :type String) (Length :type Integer) (InCharset :type String))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` InTitle) :`self` (`self.TitleText`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` InHint) :`self` (`self.HintText`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` " ") :`self` (`self.MessageText`))
  (`PanelWidget.ClearChildren` :`self` (`self.Slots`))
  (for _i (range Length)
    (bind _s (cast `/Game/SI/UI/WBP_SI_CodeSlot` (`|CreateWidget` "/Game/SI/UI/WBP_SI_CodeSlot.WBP_SI_CodeSlot_C" (`self.GetOwningPlayer`))))
    (`/Game/SI/UI/WBP_SI_CodeSlot.Setup` InCharset 0 :`self` _s)
    (bind _slot (cast `HorizontalBoxSlot` (`PanelWidget.AddChild` _s :`self` (`self.Slots`))))
    (`HorizontalBoxSlot.SetPadding` (make `Margin` 8.0 0.0 8.0 0.0) :`self` _slot)))

(event `ShowMessage`
  (params (Text :type String))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Text) :`self` (`self.MessageText`)))

(event `self.ConfirmBtn.OnClicked`
  (set `self.Code` "")
  (for _i (range (`PanelWidget.GetChildrenCount` (`self.Slots`)))
    (bind (_s _ok) (cast `/Game/SI/UI/WBP_SI_CodeSlot` (`PanelWidget.GetChildAt` _i :`self` (`self.Slots`)) :!pure true))
    (if _ok
      (set `self.Code` (`KismetStringLibrary.Concat_StrStr` (`self.Code`) (`KismetStringLibrary.GetSubstring` (`/Game/SI/UI/WBP_SI_CodeSlot.Charset` _s) (`/Game/SI/UI/WBP_SI_CodeSlot.Pos` _s) 1)))))
  (`self.OnSubmit` (`self.Code`)))
'''

ORDER_TREE = dialog([
    text("TitleText", "排序", 46, ACCENT, font=TITLE, justify="center", slot={"h": "center"}),
    text("HintText", "按正确的顺序依次点选", 22, DIM, justify="center", wrap=True, slot={"h": "fill", "pad": (0, 10, 0, 18)}),
    {"class": "Border", "name": "AnswerPanel", "brush": {"color": (0, 0, 0, 0.5), "radius": 12, "outline": GOLD, "outline_width": 1.0}, "padding": (26, 18, 26, 18),
     "slot": {"h": "fill", "pad": (0, 0, 0, 18)},
     "children": [{"class": "SizeBox", "name": "AnswerSize", "size_box": {"min_h": 84},
                   "children": [text("AnswerText", "", 30, TEXT, wrap=True, justify="center", slot={"h": "fill", "v": "center"})]}]},
    {"class": "VerticalBox", "name": "PoolBox", "var": True, "slot": {"h": "center"}},
    text("MessageText", " ", 22, ACCENT, justify="center", wrap=True, slot={"h": "fill", "pad": (0, 16, 0, 12)}),
    button("ResetBtn", "重  来", 22, slot={"h": "center"}),
], min_w=760)

W_ORDER_DSL = r'''
; WBP_SI_PuzzleOrder — shuffled fragments; click them in the right order. Reports through OnSubmit(bCorrect).
(event `Setup`
  (params (InTitle :type String) (InHint :type String) (InItems :type "Array of String") (InJoiner :type String))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` InTitle) :`self` (`self.TitleText`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` InHint) :`self` (`self.HintText`))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` " ") :`self` (`self.MessageText`))
  (set `self.Items` InItems)
  (set `self.Joiner` InJoiner)
  (`KismetArrayLibrary.Array_Clear` (`self.Order`))
  (for _i (range (`KismetArrayLibrary.Array_Length` (`self.Items`)))
    (`KismetArrayLibrary.Array_Add` (`self.Order`) _i))
  (`KismetArrayLibrary.Array_Shuffle` (`self.Order`))
  ; never show the solution: if the first fragment stayed first, swap it away
  (if (and (> (`KismetArrayLibrary.Array_Length` (`self.Order`)) 1) (== (`|GetArrayItem` (`self.Order`) 0) 0))
    (`KismetArrayLibrary.Array_Swap` (`self.Order`) 0 1))
  (`self.Rebuild`))

(event `Rebuild`
  (`KismetArrayLibrary.Array_Clear` (`self.Picked`))
  (`PanelWidget.ClearChildren` :`self` (`self.PoolBox`))
  (for (_item _pos) (`self.Order`)
    (bind _btn (cast `/Game/SI/UI/WBP_SI_ChoiceButton` (`|CreateWidget` "/Game/SI/UI/WBP_SI_ChoiceButton.WBP_SI_ChoiceButton_C" (`self.GetOwningPlayer`))))
    (`/Game/SI/UI/WBP_SI_ChoiceButton.Setup` _pos (`|GetArrayItem` (`self.Items`) _item) :`self` _btn)
    (add `/Game/SI/UI/WBP_SI_ChoiceButton.OnChosen` _btn (`|CreateDelegate` :!event `HandlePick`))
    (`PanelWidget.AddChild` _btn :`self` (`self.PoolBox`)))
  (`self.RefreshAnswer`))

(event `RefreshAnswer`
  (set `self.Tmp` "")
  (for (_p _i) (`self.Picked`)
    (if (> _i 0)
      (set `self.Tmp` (`KismetStringLibrary.Concat_StrStr` (`self.Tmp`) (`self.Joiner`))))
    (set `self.Tmp` (`KismetStringLibrary.Concat_StrStr` (`self.Tmp`) (`|GetArrayItem` (`self.Items`) _p))))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` (`self.Tmp`)) :`self` (`self.AnswerText`)))

(event `HandlePick`
  (params (Index :type Integer))
  (if (and (>= Index 0) (< Index (`KismetArrayLibrary.Array_Length` (`self.Order`))))
    (`KismetArrayLibrary.Array_Add` (`self.Picked`) (`|GetArrayItem` (`self.Order`) Index))
    (`Widget.SetVisibility` "Hidden" :`self` (`PanelWidget.GetChildAt` Index :`self` (`self.PoolBox`)))
    (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` " ") :`self` (`self.MessageText`))
    (`self.RefreshAnswer`)
    (if (>= (`KismetArrayLibrary.Array_Length` (`self.Picked`)) (`KismetArrayLibrary.Array_Length` (`self.Items`)))
      (set `self.bOk` true)
      (for (_p _i) (`self.Picked`)
        (if (!= _p _i) (set `self.bOk` false)))
      (`self.OnSubmit` (`self.bOk`)))))

(event `ShowMessage`
  (params (Text :type String))
  (`TextBlock.SetText` (`KismetTextLibrary.Conv_StringToText` Text) :`self` (`self.MessageText`)))

(event `self.ResetBtn.OnClicked`
  (`self.Rebuild`))
'''


def build_base(t):
    t.ensure_bp(WORLD, "BP_SI_Puzzle_Base", "/Script/Engine.Actor")
    t.add_interface(BASE, BPI_C)
    t.add_vars(BASE, [
        {"name": "SI_Id", "type": "Name", "editable": True},
        {"name": "Hint", "type": "String", "editable": True, "tooltip": "what the player should do; shown in the puzzle UI / as the objective"},
        {"name": "bActive", "type": "Boolean", "category": I},
        {"name": "bSolved", "type": "Boolean", "category": I},
    ])
    t.add_dispatchers(BASE, [("OnSolved", [("Puzzle", "obj:/Script/Engine.Actor")]), ("OnHint", [("Text", "String")]), ("OnWrong", [])])
    t.add_fns(BASE, ["FindByTag"])
    t.write(BASE, BASE_DSL)
    t.compile(BASE)


def build_widgets(t):
    t.py("E.j(E.build_widget(%r, 'WBP_SI_CodeSlot', %r, default_font=%r))" % (UI, SLOT_TREE, BODY))
    t.add_vars(W_SLOT, [{"name": "Charset", "type": "String", "default": "0123456789"}, {"name": "Pos", "type": "Integer"}])
    t.write(W_SLOT, SLOT_DSL)
    t.compile(W_SLOT)

    t.py("E.j(E.build_widget(%r, 'WBP_SI_PuzzleCode', %r, default_font=%r))" % (UI, CODE_TREE, BODY))
    t.add_vars(W_CODE, [{"name": "Code", "type": "String", "category": I}])
    t.add_dispatchers(W_CODE, [("OnSubmit", [("Code", "String")])])
    t.write(W_CODE, W_CODE_DSL)
    t.compile(W_CODE)

    t.py("E.j(E.build_widget(%r, 'WBP_SI_PuzzleOrder', %r, default_font=%r))" % (UI, ORDER_TREE, BODY))
    t.add_vars(W_ORDER, [
        {"name": "Items", "type": "String", "container": "Array", "category": I},
        {"name": "Order", "type": "Integer", "container": "Array", "category": I},
        {"name": "Picked", "type": "Integer", "container": "Array", "category": I},
        {"name": "Joiner", "type": "String", "category": I}, {"name": "Tmp", "type": "String", "category": I},
        {"name": "bOk", "type": "Boolean", "category": I},
    ])
    t.add_dispatchers(W_ORDER, [("OnSubmit", [("bCorrect", "Boolean")])])
    t.write(W_ORDER, W_ORDER_DSL)
    t.compile(W_ORDER)


def build_templates(t):
    parent = BASE + ".BP_SI_Puzzle_Base_C"
    P = "SI|Puzzle"
    N, S, B = "Name", "String", "Boolean"

    t.ensure_bp(WORLD, "BP_SI_Puzzle_Sequence", parent)
    t.add_vars(SEQ, [
        {"name": "Steps", "type": N, "container": "Array", "editable": True, "category": P, "tooltip": "ids (actor tags) of the objects, in the required order"},
        {"name": "bOrdered", "type": B, "default": "true", "editable": True, "category": P},
        {"name": "StepEvent", "type": N, "default": "on", "editable": True, "category": P, "tooltip": "SI_Event sent to an object when it is accepted (on / off / hide / open ...)"},
        {"name": "ResetEvent", "type": N, "default": "off", "editable": True, "category": P, "tooltip": "SI_Event sent to every object after a mistake"},
        {"name": "Prompt", "type": S, "editable": True, "category": P, "tooltip": "interaction prompt of the objects while the puzzle is active (empty = keep theirs)"},
        {"name": "WrongText", "type": S, "default": "顺序不对，再想想……", "editable": True, "category": P},
        {"name": "ProgressText", "type": S, "default": "{n} / {m}", "editable": True, "category": P},
        {"name": "Progress", "type": "Integer", "category": I},
        {"name": "StepActors", "type": "obj:/Script/Engine.Actor", "container": "Array", "category": I},
        {"name": "Done", "type": B, "container": "Array", "category": I},
    ])
    t.write(SEQ, SEQ_DSL)
    t.compile(SEQ)

    t.ensure_bp(WORLD, "BP_SI_Puzzle_Toggle", parent)
    t.add_vars(TOG, [
        {"name": "Items", "type": N, "container": "Array", "editable": True, "category": P},
        {"name": "StartPattern", "type": S, "default": "000", "editable": True, "category": P, "tooltip": "initial states, one character per item (1 = on)"},
        {"name": "TargetPattern", "type": S, "default": "111", "editable": True, "category": P},
        {"name": "bLinked", "type": B, "default": "false", "editable": True, "category": P, "tooltip": "flipping an item also flips its two neighbours"},
        {"name": "OnEvent", "type": N, "default": "on", "editable": True, "category": P},
        {"name": "OffEvent", "type": N, "default": "off", "editable": True, "category": P},
        {"name": "Prompt", "type": S, "editable": True, "category": P},
        {"name": "ItemActors", "type": "obj:/Script/Engine.Actor", "container": "Array", "category": I},
        {"name": "States", "type": B, "container": "Array", "category": I},
        {"name": "Matches", "type": "Integer", "category": I},
    ])
    t.write(TOG, TOG_DSL)
    t.compile(TOG)

    t.ensure_bp(WORLD, "BP_SI_Puzzle_Code", parent)
    t.add_vars(CODE, [
        {"name": "Answer", "type": S, "default": "1234", "editable": True, "category": P},
        {"name": "Charset", "type": S, "default": "0123456789", "editable": True, "category": P, "tooltip": "the characters every wheel cycles through"},
        {"name": "Title", "type": S, "default": "密码锁", "editable": True, "category": P},
        {"name": "WrongText", "type": S, "default": "不对，再想想……", "editable": True, "category": P},
        {"name": "RevealAfter", "type": "Integer", "default": "3", "editable": True, "category": P, "tooltip": "show the answer after this many wrong tries (0 = never)"},
        {"name": "Tries", "type": "Integer", "category": I},
        {"name": "UI", "type": "obj:/Game/SI/UI/WBP_SI_PuzzleCode.WBP_SI_PuzzleCode_C", "category": I},
    ])
    t.write(CODE, CODE_DSL)
    t.compile(CODE)

    t.ensure_bp(WORLD, "BP_SI_Puzzle_Order", parent)
    t.add_vars(ORDER, [
        {"name": "Items", "type": S, "container": "Array", "editable": True, "category": P, "tooltip": "the fragments, in the correct order"},
        {"name": "Joiner", "type": S, "editable": True, "category": P, "tooltip": "text put between picked fragments in the answer line"},
        {"name": "Title", "type": S, "default": "排序", "editable": True, "category": P},
        {"name": "WrongText", "type": S, "default": "顺序不对，再试一次", "editable": True, "category": P},
        {"name": "RevealAfter", "type": "Integer", "default": "3", "editable": True, "category": P},
        {"name": "Tries", "type": "Integer", "category": I},
        {"name": "UI", "type": "obj:/Game/SI/UI/WBP_SI_PuzzleOrder.WBP_SI_PuzzleOrder_C", "category": I},
    ])
    t.write(ORDER, ORDER_DSL)
    t.compile(ORDER)


def build(t):
    build_base(t)
    build_widgets(t)
    build_templates(t)


if __name__ == "__main__":
    build(TB())
