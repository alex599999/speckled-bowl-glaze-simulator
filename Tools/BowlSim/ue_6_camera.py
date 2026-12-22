"""Run inside Unreal after ue_5_logic.py: orbit camera (drag to turn, scroll to zoom) and the start-up mode of BowlStudio."""
D="/Game/BowlSim/Viewer"; BT="BlueprintToolsets.BlueprintToolset."; DS="BlueprintToolsets.BlueprintDslToolset."
EAL=unreal.EditorAssetLibrary; T=unreal.AssetToolsHelpers.get_asset_tools()
def ref(p): return {"refPath":p}
async def call(name,**a): return await call_tool(name,**a)
def make(n,parent):
    p=D+"/"+n
    if EAL.does_asset_exist(p): return unreal.load_asset(p),False
    f=unreal.BlueprintFactory(); f.set_editor_property("parent_class",parent); return T.create_asset(n,D,unreal.Blueprint,f),True
cam,new=make("BP_BowlCamera",unreal.Pawn); CP=D+"/BP_BowlCamera.BP_BowlCamera"
if new:
    sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem); h=sub.k2_gather_subobject_data_for_blueprint(cam)
    pr=unreal.AddNewSubobjectParams(); pr.set_editor_property("parent_handle",h[0]); pr.set_editor_property("new_class",unreal.CameraComponent); pr.set_editor_property("blueprint_context",cam)
    nh,why=sub.add_new_subobject(pr); sub.rename_subobject(nh,"Camera")
    for n,v in dict(Yaw=180,Pitch=-32,Dist=430,GoYaw=180,GoPitch=-32,GoDist=430).items():
        await call(BT+"AddVariable",blueprint=ref(CP),variableName=n,typeName="Float",options={"defaultValue":str(v)})
    await call(BT+"AddFunctionGraph",blueprint=ref(CP),graphName="Orbit",flags={}); await call(BT+"AddFunctionGraph",blueprint=ref(CP),graphName="Zoom",flags={})
have=str(await call(BT+"ListVariables",blueprint=ref(CP)))
if "LastX" not in have:
    for n,ty,v in (("LastX","Float","0.0"),("LastY","Float","0.0"),("Held","Boolean","false")): await call(BT+"AddVariable",blueprint=ref(CP),variableName=n,typeName=ty,options={"defaultValue":v})
DOC='''
(fn `Orbit`
  (params (Right :type Float) (Up :type Float))
  (set `self.GoYaw` (+ (`self.GoYaw`) (* Right 2.5)))
  (set `self.GoPitch` (`KismetMathLibrary.FClamp` (+ (`self.GoPitch`) (* Up 2.0)) -89.0 -4.0)))
(fn `Zoom`
  (params (Steps :type Float))
  (set `self.GoDist` (`KismetMathLibrary.FClamp` (* (`self.GoDist`) (`KismetMathLibrary.Exp` (* Steps -0.1))) 140.0 900.0)))
(event `self.ReceiveBeginPlay`
  (bind PC (`GameplayStatics.GetPlayerController` 0))
  (set `PlayerController.bShowMouseCursor` PC true)
  (bind Panel (`|CreateWidget` :`Class` "/Game/BowlSim/Viewer/WBP_BowlPanel.WBP_BowlPanel_C" :`OwningPlayer` PC))
  (`UserWidget.AddToViewport` :`self` Panel :`ZOrder` 0)
  (`WidgetBlueprintLibrary.SetInputMode_GameAndUIEx` :`PlayerController` PC :`InMouseLockMode` "DoNotLock" :`bHideCursorDuringCapture` false))
(event `InputAxisKey|MouseWheelAxis`
  (params (AxisValue))
  (if (!= AxisValue 0.0) (`self.Zoom` AxisValue)))
(event `self.ReceiveTick`
  (params (DeltaSeconds))
  (bind P (`GameplayStatics.GetPlayerController` 0))
  (bind (MX MY Seen) (`PlayerController.GetMousePosition` :`self` P))
  (bind (VW VH) (`PlayerController.GetViewportSize` :`self` P))
  (bind Down (and Seen (`PlayerController.IsInputKeyDown` :`self` P :`Key` "LeftMouseButton")))
  (if (and Down (`self.Held`))
    (`self.Orbit` (* 110.0 (/ (- MX (`self.LastX`)) (`KismetMathLibrary.FMax` (`KismetMathLibrary.Conv_IntToDouble` VW) 1.0))) (* -80.0 (/ (- MY (`self.LastY`)) (`KismetMathLibrary.FMax` (`KismetMathLibrary.Conv_IntToDouble` VH) 1.0)))))
  (set `self.Held` Down)
  (if Seen (set `self.LastX` MX) (set `self.LastY` MY))
  (set `self.Yaw` (`KismetMathLibrary.FInterpTo` (`self.Yaw`) (`self.GoYaw`) DeltaSeconds 12.0))
  (set `self.Pitch` (`KismetMathLibrary.FInterpTo` (`self.Pitch`) (`self.GoPitch`) DeltaSeconds 12.0))
  (set `self.Dist` (`KismetMathLibrary.FInterpTo` (`self.Dist`) (`self.GoDist`) DeltaSeconds 12.0))
  (bind Look (`KismetMathLibrary.MakeRotator` 0.0 (`self.Pitch`) (`self.Yaw`)))
  (bind Side (`KismetMathLibrary.Multiply_VectorFloat` (`KismetMathLibrary.GetRightVector` Look) (* (`self.Dist`) -0.006)))
  (bind Lift (`KismetMathLibrary.Multiply_VectorFloat` (`KismetMathLibrary.GetUpVector` Look) (* (`self.Dist`) 0.0)))
  (bind Back (`KismetMathLibrary.Multiply_VectorFloat` (`KismetMathLibrary.GetForwardVector` Look) (`self.Dist`)))
  (`Actor.K2_SetActorLocationAndRotation` :`self` self :`NewLocation` (+ (+ (- (1 0 14) Back) Side) Lift) :`NewRotation` Look))
'''.replace("(- (1 0 14) Back)","(- (`KismetMathLibrary.MakeVector` 0.0 0.0 14.0) Back)")
await call(DS+"Write",assetPath=CP,dsl=DOC,scope="")
await call(BT+"CompileBlueprint",blueprint=ref(CP))
cdo=unreal.get_default_object(unreal.load_object(None,CP+"_C"))
for k in ("Dist","GoDist"): cdo.set_editor_property(k,560.0)      # the bowl sits between the two panels
gm,_=make("BP_BowlMode",unreal.GameModeBase); g=unreal.get_default_object(unreal.load_object(None,D+"/BP_BowlMode.BP_BowlMode_C"))
g.set_editor_property("default_pawn_class",unreal.load_object(None,CP+"_C"))
await call(BT+"CompileBlueprint",blueprint=ref(D+"/BP_BowlMode.BP_BowlMode"))
# camera lens
sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem); n=0
for h in sub.k2_gather_subobject_data_for_blueprint(cam):
    o=unreal.SubobjectDataBlueprintFunctionLibrary.get_object(sub.k2_find_subobject_data_from_handle(h))
    if isinstance(o,unreal.CameraComponent): o.set_editor_property("field_of_view",30.0); n+=1
await call(BT+"CompileBlueprint",blueprint=ref(CP))
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); w.get_world_settings().set_editor_property("default_game_mode",unreal.load_object(None,D+"/BP_BowlMode.BP_BowlMode_C"))
for a in ("BP_BowlCamera","BP_BowlMode"): EAL.save_asset(D+"/"+a)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
"cameras=%d world=%s mode=%s"%(n,w.get_name(),w.get_world_settings().get_editor_property("default_game_mode"))
