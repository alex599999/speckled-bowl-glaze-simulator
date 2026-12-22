"""Run inside Unreal after ue_4_viewer.py and ue_5_camera.py: fills the glaze library, and connects the library and the controls to the bowl."""
import math, json
D="/Game/BowlSim/Viewer"; UM="UMGEditor.WidgetBlueprintEditorSubsystem."; BT="BlueprintToolsets.BlueprintToolset."; DS="BlueprintToolsets.BlueprintDslToolset."
EAL=unreal.EditorAssetLibrary; T=unreal.AssetToolsHelpers.get_asset_tools()
def ref(p): return {"refPath":p}
async def call(name,**a): return await call_tool(name,**a)
WP=D+"/WBP_BowlPanel.WBP_BowlPanel"
LOOKS=json.load(open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+"Tools/BowlSim/glazes/glaze_looks.json",encoding="utf-8"))
run=lambda m: math.log(1+m)/math.log(131)
opa=lambda o: math.log(max(o,0.05)/0.05)/math.log(400)
shi=lambda r: (0.6-r)/0.57
# plain colours for playing with; not shop products (same table as ue_4_viewer.py)
GLZ=dict(Pale=(0.60,0.63,0.62),White=(0.80,0.78,0.74),Honey=(0.50,0.25,0.055),Green=(0.33,0.47,0.34),Blue=(0.025,0.065,0.22),Brown=(0.075,0.028,0.014))
CLY=dict(Tan=(0.521,0.434,0.361),OffWhite=(0.76,0.70,0.63),Red=(0.27,0.115,0.070),Dark=(0.14,0.11,0.09))
IRON=dict(Tan=1.0,OffWhite=0.08,Red=1.3,Dark=1.3)      # how strongly the clay toasts golden under thin glaze (as in glaze_looks.py)
SL=["Inside","Outside","Runny","Opaque","Shine","Amount","Size","Bleed"]
async def var(bp,n,t,default=None):
    o={"defaultValue":default} if default is not None else {}
    await call(BT+"AddVariable",blueprint=ref(bp),variableName=n,typeName=t,options=o)
async def ovar(bp,n,c): await call(BT+"AddObjectVariable",blueprint=ref(bp),variableName=n,objectClass=ref(c),options={})
async def write(bp,d):
    r=await call(DS+"Write",assetPath=bp,dsl=d,scope=""); return r

# ---- the glaze lists: every number, colour and text the panel needs, kept as defaults of the panel itself
TP=D+"/WBP_GlazeTile.WBP_GlazeTile"; TA=D+"/WBP_GlazeTile"; CAM=D+"/BP_BowlCamera"
SCA=[("BreakAt","break_at"),("TwoDips","dips"),("GlazePepper","pepper"),("Mottle","mottle"),("PatternRate","rate"),("PatternStretch","stretch"),("PatternCrisp","crisp"),("StreakTiles","tiles"),
     ("PatchOn","patch_on"),("PatchAt","patch_at"),("PatchSoft","patch_soft"),("PatchRate","patch_rate"),("PatchRough","patch_rough"),
     ("FleckAmount","fleck_amount"),("FleckSize","fleck_size"),("FleckKind","fleck_kind"),("Fleck2Amount","fleck2_amount"),("Fleck2Size","fleck2_size"),("Fleck2Kind","fleck2_kind"),
     ("Beads","bead"),("Crackle","crackle"),("Metal","metal"),("Rainbow","rainbow")]
VEC=[("LowColour","low"),("HighColour","high"),("FleckColour","fleck"),("Fleck2Colour","fleck2"),("PatchColour","patch"),("PatternMix","mix"),("StreakMix","smix")]
GS=["Inside","Outside","Runny","Opaque","Shine","Bleed"]; NN=len(GS)+len(SCA)
COLS=["glaze","glaze_white","glaze_dark","thin","thin_white","thin_dark"]+[k for _,k in VEC]+["chip"]; NC=len(COLS)
nums=[]; cols=[]; titles=[]; abouts=[]; whys=[]; tags=[]; names=[]; dots=[]
for g in LOOKS:
    nums+=[g["inside"],g["outside"],run(g["melt"]),opa(g["hide"]),shi(g["rough"]),g["bleed"]]+[g[k] for _,k in SCA]
    cols+=[unreal.LinearColor(*(list(g[k])+[1])[:4]) for k in COLS]; mine=g["id"]=="my-bowl"
    names.append("From photos" if mine else g["label"]); titles.append(g["label"] if mine else "%s %s %s"%(g["maker"],g["id"],g["label"])); abouts.append(g["about"]); whys.append(g["why"])
    dots.append("your bowl" if mine else g["id"]+"  "+"●"*g["grade"]); tags.append("|"+"|".join(g["tags"])+"| "+titles[-1]+" "+g["range"]+" "+" ".join(g["tags"]))
have=str(await call(BT+"ListVariables",blueprint=ref(WP)))
if "BowlMat" not in have:
    await ovar(WP,"BowlMat","/Script/Engine.MaterialInstanceDynamic"); await ovar(WP,"BowlActor","/Script/Engine.Actor")
    for n in ("GlazeCol","ThinCol","ClayCol"): await call(BT+"AddStructVariable",blueprint=ref(WP),variableName=n,structType=ref("/Script/CoreUObject.LinearColor"),options={})
    await var(WP,"Flipped","Boolean","false"); await var(WP,"Current","Integer","0"); await var(WP,"ClayKind","Integer","0"); await var(WP,"Shown","Integer","0"); await var(WP,"Fits","Boolean","false")
    for n in ("Nums",): await var(WP,n,"Array of Float")
    await var(WP,"Cols","Array of LinearColor Structure")
    for n in ("Names","Titles","Abouts","Whys","Tags","Dots","Words"): await var(WP,n,"Array of String")
    await var(WP,"Thumbs","Array of Texture2D Object Reference"); await var(WP,"Tiles","Array of "+TP+"_C Object Reference")
    for g in ("Apply","Tint","Pick","SetPlain","Filter","Keep","OnMouseButtonDown","OnMouseWheel"):   # the last two stop the panels passing drags and scrolls to the bowl
        await call(BT+"AddFunctionGraph",blueprint=ref(WP),graphName=g,flags={})
    await var(TP,"Index","Integer","0"); await var(TP,"Panel",WP+"_C Object Reference")
    await call(UM+"CompileWidgetBlueprint",widgetBlueprint=ref(TP)); await call(UM+"CompileWidgetBlueprint",widgetBlueprint=ref(WP))
val=lambda n:"(`Slider.GetValue` (`self.S_%s`))"%n
sca=lambda p,e:'  (`MaterialInstanceDynamic.SetScalarParameterValue` (`self.BowlMat`) "%s" %s)'%(p,e)
vec=lambda p,e:'  (`MaterialInstanceDynamic.SetVectorParameterValue` (`self.BowlMat`) "%s" %s)'%(p,e)
at=lambda a,i:"(`|GetArrayItem` (`self.%s`) %s)"%(a,i)
txt=lambda e:"(`KismetTextLibrary.Conv_StringToText` %s)"%e
def show(n,e,dec,unit): return '  (`TextBlock.SetText` (`self.V_%s`) (`KismetTextLibrary.Conv_StringToText` (`KismetStringLibrary.Concat_StrStr` (`KismetTextLibrary.Conv_TextToString` (`KismetTextLibrary.Conv_DoubleToText` %s :`MinimumFractionalDigits` %d :`MaximumFractionalDigits` %d)) "%s")))'%(n,e,dec,dec,unit)
col=lambda c:"(struct :`R` %g :`G` %g :`B` %g :`A` 1.0)"%tuple(c)
f=lambda x:repr(round(float(x),4))
APPLY="\n".join(["(fn `Apply`","  (bind Cam (cast `%s` (`GameplayStatics.GetPlayerPawn` 0) :!pure true))"%CAM,"  (`%s.Stir` Cam)"%CAM,
 sca("CoatThickness",val("Inside")),sca("OutsideCoat",val("Outside")),
 sca("Melt","(- (`KismetMathLibrary.Exp` (* %s %s)) 1.0)"%(val("Runny"),f(math.log(131)))),
 sca("Opacity","(* 0.05 (`KismetMathLibrary.Exp` (* %s %s)))"%(val("Opaque"),f(math.log(400)))),
 sca("GlazeRoughness","(- 0.6 (* 0.57 %s))"%val("Shine")),
 sca("SpeckAmount",val("Amount")),sca("SpeckSize",val("Size")),sca("SpeckBleed",val("Bleed")),
 vec("GlazeColour","(`self.GlazeCol`)"),vec("ThinColour","(`self.ThinCol`)"),vec("ClayColour","(`self.ClayCol`)"),
 show("Inside",val("Inside"),2," mm"),show("Outside",val("Outside"),2," mm"),
 show("Runny","(* 100.0 %s)"%val("Runny"),0,"%"),show("Opaque","(* 100.0 %s)"%val("Opaque"),0,"%"),show("Shine","(* 100.0 %s)"%val("Shine"),0,"%"),
 show("Amount","(* 100.0 %s)"%val("Amount"),0,"% of the real bowl"),show("Size",val("Size"),1," x"),show("Bleed","(* 50.0 %s)"%val("Bleed"),0,"%"),")"])
# the same glaze looks different on white, tan and dark clay, so its colour is chosen by clay
TINT="\n".join(["(fn `Tint`","  (if (>= (`self.Current`) 0)","    (bind K (+ (* (`self.Current`) %d) (`self.ClayKind`)))"%NC,
 "    (set `self.GlazeCol` %s)"%at("Cols","K"),"    (set `self.ThinCol` %s))"%at("Cols","(+ K 3)"),"  (`self.Apply`))"])
PICK="\n".join(["(fn `Pick`","  (params (Index :type Integer))","  (bind N (* Index %d))"%NN,"  (bind C (* Index %d))"%NC,
 "  (if (and (>= (`self.Current`) 0) (> (`KismetArrayLibrary.Array_Length` (`self.Tiles`)) (`self.Current`)))","    (`Button.SetBackgroundColor` (`%s.B` %s) (struct :`R` 1.0 :`G` 1.0 :`B` 1.0 :`A` 1.0)))"%(TA,at("Tiles","(`self.Current`)")),
 "  (set `self.Current` Index)","  (`Button.SetBackgroundColor` (`%s.B` %s) (struct :`R` 0.62 :`G` 0.36 :`B` 0.20 :`A` 1.0))"%(TA,at("Tiles","Index"))]
 +[sca(p,at("Nums","(+ N %d)"%(len(GS)+i))) for i,(p,_) in enumerate(SCA)]
 +[vec(p,at("Cols","(+ C %d)"%COLS.index(k))) for p,k in VEC]
 +["  (`Slider.SetValue` (`self.S_%s`) %s)"%(n,at("Nums","(+ N %d)"%i)) for i,n in enumerate(GS)]
 +["  (`TextBlock.SetText` (`self.I_%s`) %s)"%(w,txt(at(a,"Index"))) for w,a in (("Name","Titles"),("About","Abouts"),("Why","Whys"))]+["  (`self.Tint`))"])
PLAIN="\n".join(["(fn `SetPlain`","  (params (Glaze :type `LinearColor Structure`))",
 "  (if (>= (`self.Current`) 0) (`Button.SetBackgroundColor` (`%s.B` %s) (struct :`R` 1.0 :`G` 1.0 :`B` 1.0 :`A` 1.0)))"%(TA,at("Tiles","(`self.Current`)")),
 "  (set `self.Current` -1)","  (set `self.GlazeCol` Glaze)","  (set `self.ThinCol` Glaze)"]+[sca(p,"0.0") for p in ("BreakAt","Mottle","PatchOn","FleckAmount","Fleck2Amount","Beads","Crackle","Metal","Rainbow")]+
 ['  (`TextBlock.SetText` (`self.I_Name`) "Your own colour")','  (`TextBlock.SetText` (`self.I_About`) "A plain colour, not a shop glaze.")','  (`TextBlock.SetText` (`self.I_Why`) "")',"  (`self.Apply`))"])
FB=["Maker","Colour","Finish","Effect","Proof","Food"]
KEEP="\n".join(["(fn `Keep`","  (params (Tag :type String) (Choice :type String))",      # one dropdown: "Any ..." lets everything through
 '  (if (not (or (`KismetStringLibrary.StartsWith` Choice "Any ") (`KismetStringLibrary.Contains` Tag (`KismetStringLibrary.Concat_StrStr` (`KismetStringLibrary.Concat_StrStr` "|" Choice) "|"))))','    (set `self.Fits` false)))'])
FILTER="\n".join(["(fn `Filter`","  (set `self.Shown` 0)","  (set `self.Words` (`KismetStringLibrary.ParseIntoArray` (`KismetTextLibrary.Conv_TextToString` (`EditableTextBox.GetText` (`self.Search`))) \" \" true))",
 "  (for (Tile I) (`self.Tiles`)","    (set `self.Fits` true)","    (bind Tag %s)"%at("Tags","I"),"    (if (> I 0)",
 "      (for W (`self.Words`) (if (not (`KismetStringLibrary.Contains` Tag W)) (set `self.Fits` false)))"]
 +["      (`self.Keep` Tag (`ComboBoxString.GetSelectedOption` (`self.F_%s`)))"%n for n in FB]
 +["      (if (`self.Fits`) (set `self.Shown` (+ (`self.Shown`) 1))))",'    (`Widget.SetVisibility` Tile (select `bool` (`self.Fits`) :`true` (enumliteral `ESlateVisibility` "Visible") :`false` (enumliteral `ESlateVisibility` "Collapsed"))))',
 '  (`TextBlock.SetText` (`self.Count`) (`|FormatText` "{Shown} of %d glazes" :`Shown` (`self.Shown`)))'%(len(LOOKS)-1),"  (`ScrollBox.ScrollToStart` (`self.Grid`)))"])
WHITE1="(struct :`R` 1.0 :`G` 1.0 :`B` 1.0 :`A` 1.0)"
EV=["(event `self.Construct`",
 '  (bind Found (`GameplayStatics.GetAllActorsWithTag` "Bowl"))','  (for A Found','    (set `self.BowlActor` A)',
 "    (set `self.BowlMat` (`PrimitiveComponent.CreateDynamicMaterialInstance` :`self` (`Actor.GetComponentByClass` A \"/Script/Engine.StaticMeshComponent\") :`ElementIndex` 0)))",
 "  (`KismetArrayLibrary.Array_Clear` (`self.Tiles`))",
 "  (for (Nm I) (`self.Names`)",
 '    (bind T (`|CreateWidget` :`Class` "%s_C" :`OwningPlayer` (`UserWidget.GetOwningPlayer`)))'%TP,
 "    (set `%s.Index` T I)"%TA,"    (set `%s.Panel` T self)"%TA,
 "    (`TextBlock.SetText` (`%s.Name` T) %s)"%(TA,txt("Nm")),"    (`TextBlock.SetText` (`%s.Dots` T) %s)"%(TA,txt(at("Dots","I"))),
 "    (if (> (`KismetArrayLibrary.Array_Length` (`self.Thumbs`)) I)","      (`Image.SetBrushFromTexture` :`self` (`%s.Pic` T) :`Texture` %s)"%(TA,at("Thumbs","I")),
 "     (else (`Image.SetColorAndOpacity` :`self` (`%s.Pic` T) :`InColorAndOpacity` %s)))"%(TA,at("Cols","(+ (* I %d) %d)"%(NC,COLS.index("chip")))),
 "    (`KismetArrayLibrary.Array_Add` (`self.Tiles`) T)","    (`WrapBox.AddChildToWrapBox` (`self.Wrap`) T))",
 "  (set `self.ClayCol` %s)"%col(CLY["Tan"]),"  (`self.Filter`)","  (`self.Pick` 0))"]
EV+=["(event `self.S_%s.OnValueChanged` (`self.Apply`))"%n for n in SL]
EV+=["(event `self.G_%s.OnClicked` (`self.SetPlain` %s))"%(n,col(c)) for n,c in GLZ.items()]
EV+=["(event `self.C_%s.OnClicked` (set `self.ClayCol` %s) (set `self.ClayKind` %d) (`MaterialInstanceDynamic.SetScalarParameterValue` (`self.BowlMat`) \"ClayStain\" %s) (`self.Tint`))"%(n,col(c),dict(Tan=0,Red=0,OffWhite=1,Dark=2)[n],f(IRON[n])) for n,c in CLY.items()]
EV+=["(event `self.Search.OnTextChanged` (`self.Filter`))"]+["(event `self.F_%s.OnSelectionChanged` (`self.Filter`))"%n for n in FB]
EV+=["(event `self.B_Clear.OnClicked`",'  (`EditableTextBox.SetText` (`self.Search`) "")']+["  (`ComboBoxString.SetSelectedIndex` (`self.F_%s`) 0)"%n for n in FB]+["  (`self.Filter`))"]
EV+=["(event `self.B_Flip.OnClicked`","  (set `self.Flipped` (not (`self.Flipped`)))","  (if (`self.Flipped`)",
 "    (`Actor.K2_SetActorLocationAndRotation` :`self` (`self.BowlActor`) :`NewLocation` (0 0 30.2) :`NewRotation` (struct :`Roll` 180.0))","    (`TextBlock.SetText` (`self.T_Flip`) \"Turn it the right way up\")",
 "   (else (`Actor.K2_SetActorLocationAndRotation` :`self` (`self.BowlActor`) :`NewLocation` (0 0 0.05) :`NewRotation` (struct :`Roll` 0.0))","    (`TextBlock.SetText` (`self.T_Flip`) \"Turn the bowl over\"))))"]
EV+=["(event `self.B_Photo.OnClicked`","  (bind Cam (cast `%s` (`GameplayStatics.GetPlayerPawn` 0) :!pure true))"%CAM,"  (`%s.SetPhoto` Cam (not (`%s.Photo` Cam)))"%(CAM,CAM),
 "  (if (`%s.Photo` Cam) (`TextBlock.SetText` (`self.T_Photo`) \"Photo quality: on\") (else (`TextBlock.SetText` (`self.T_Photo`) \"Photo quality: off\"))))"%CAM]
D3="(fn `OnMouseButtonDown` (return (`WidgetBlueprintLibrary.Handled`)))\n(fn `OnMouseWheel` (return (`WidgetBlueprintLibrary.Handled`)))"
for d in (APPLY,TINT,PICK,PLAIN,KEEP,FILTER,D3,"\n".join(EV)): await write(WP,d)
await write(TP,"(event `self.B.OnClicked` (`%s.Pick` (`self.Panel`) (`self.Index`)))"%(D+"/WBP_BowlPanel"))
await call(UM+"CompileWidgetBlueprint",widgetBlueprint=ref(TP)); await call(UM+"CompileWidgetBlueprint",widgetBlueprint=ref(WP))
cdo=unreal.get_default_object(unreal.load_object(None,WP+"_C"))
TH=D+"/Thumbs"; pics=[unreal.load_asset("%s/T_%03d"%(TH,i)) if EAL.does_asset_exist("%s/T_%03d"%(TH,i)) else None for i in range(len(LOOKS))]
for k,v in (("Nums",nums),("Cols",cols),("Names",names),("Titles",titles),("Abouts",abouts),("Whys",whys),("Tags",tags),("Dots",dots),("Thumbs",pics if all(pics) else [])): cdo.set_editor_property(k,v)
unreal.load_object(None,WP).modify(); 
for a in ("/WBP_GlazeTile","/WBP_BowlPanel"): EAL.save_asset(D+a,False)
"panel ok: %d glazes, %d numbers, %d colours, %d pictures"%(len(cdo.get_editor_property("Names")),len(cdo.get_editor_property("Nums")),len(cdo.get_editor_property("Cols")),len(cdo.get_editor_property("Thumbs")))
