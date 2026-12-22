"""Run inside Unreal after ue_4_viewer.py: the camera (drag to turn, scroll to zoom, a real lens that focuses on the bowl, photo quality) and the start-up mode of BowlStudio.

Photo quality follows light rays the way they really travel (Unreal's path tracer). It needs a still picture, so it switches itself on once everything has been still for a moment
(never while the mouse button is down), and back to the quick view while the bowl is being turned or a slider is moving.
The picture is built from random rays, so it starts as pure grain, and Unreal only cleans the grain away after the very last ray. So:
- the last clean quick picture is held on screen (WBP_PhotoCopy keeps a copy of the window, WBP_PhotoHold shows it) while the photo builds up behind it.
  Unreal only takes the copy while something shows it, so WBP_PhotoHold is always there, at 1% when it is not needed;
- after the first few rays the photo is cleaned and faded in, cleaned once more on the way, and a last time at the end (CLEAN, SAMPLES);
- whether the bowl is moving is decided before the camera glides on, so a slow computer or a big window can never leave the slow picture running during a drag.
Each clean-up runs on the main processor and holds the window for about half a second at 1280 x 730 (longer in bigger windows), so there are only a few."""
D="/Game/BowlSim/Viewer"; BT="BlueprintToolsets.BlueprintToolset."; DS="BlueprintToolsets.BlueprintDslToolset."
EAL=unreal.EditorAssetLibrary; T=unreal.AssetToolsHelpers.get_asset_tools()
DOTS=0.9e6                    # when the bowl fills a big window the quick view draws fewer dots than this and sharpens them up, so turning stays smooth (photo quality always draws them all)
SAMPLES=128; CLEAN=(8,40)     # light paths per dot in photo quality; how many are done when the grain is cleaned away early (it is always cleaned at the end as well)
FADE=0.35                     # seconds the photo takes to fade in
START=560.0                   # how far away the camera starts (the bowl sits between the two panels)
def ref(p): return {"refPath":p}
async def call(name,**a): return await call_tool(name,**a)
def make(n,parent):
    p=D+"/"+n
    if EAL.does_asset_exist(p): return unreal.load_asset(p),False
    f=unreal.BlueprintFactory(); f.set_editor_property("parent_class",parent); return T.create_asset(n,D,unreal.Blueprint,f),True
# ---- the held picture: a material that shows Unreal's copy of the window, one widget that takes the copy and one that shows it
MEL=unreal.MaterialEditingLibrary; MP=D+"/M_PhotoHold"; UM="UMGEditor.WidgetBlueprintEditorSubsystem."
for a in ("WBP_PhotoHold","WBP_PhotoCopy","M_PhotoHold"):
    if EAL.does_asset_exist(D+"/"+a): EAL.delete_asset(D+"/"+a)
m=T.create_asset("M_PhotoHold",D,unreal.Material,unreal.MaterialFactoryNew()); m.set_editor_property("material_domain",unreal.MaterialDomain.MD_UI); m.set_editor_property("blend_mode",unreal.BlendMode.BLEND_TRANSLUCENT)
fn=MEL.create_material_expression(m,unreal.MaterialExpressionMaterialFunctionCall,-400,0); fn.set_material_function(unreal.load_asset("/Engine/Functions/UserInterface/GetSlatePost0"))
cu=MEL.create_material_expression(m,unreal.MaterialExpressionCustom,-200,0); cu.set_editor_property("output_type",unreal.CustomMaterialOutputType.CMOT_FLOAT3); q=unreal.CustomInput(); q.set_editor_property("input_name","C"); cu.set_editor_property("inputs",[q])
cu.set_editor_property("code","float3 c=saturate(C.rgb); return c<=0.04045 ? c/12.92 : pow((c+0.055)/1.055,2.4);")      # the copy holds screen colours; materials work in plain light
MEL.connect_material_expressions(fn,"",cu,"C"); MEL.connect_material_property(cu,"",unreal.MaterialProperty.MP_EMISSIVE_COLOR)
one=MEL.create_material_expression(m,unreal.MaterialExpressionConstant,-400,200); one.set_editor_property("r",1.0); MEL.connect_material_property(one,"",unreal.MaterialProperty.MP_OPACITY)
MEL.recompile_material(m); EAL.save_asset(MP)
for n,c in (("WBP_PhotoCopy","PostBufferUpdate"),("WBP_PhotoHold","Image")):
    f=unreal.WidgetBlueprintFactory(); f.set_editor_property("parent_class",unreal.UserWidget); T.create_asset(n,D,unreal.WidgetBlueprint,f); WP=D+"/"+n+"."+n
    r=await call(UM+"CreateAndAddWidget",widgetBlueprint=ref(WP),widgetClass=ref("/Script/UMG."+c),widgetDisplayName="It"); w=unreal.find_object(None,r["widget"]["refPath"])
    if c=="Image": b=unreal.SlateBrush(); b.set_editor_property("resource_object",m); w.set_editor_property("brush",b)
    else: q=unreal.SlatePostBufferUpdateInfo(); q.set_editor_property("buffer_to_update",unreal.SlatePostRT.E_SLATE_POST_RT_0); w.set_editor_property("update_buffer_infos",[q])
    await call(BT+"CompileBlueprint",blueprint=ref(WP)); EAL.save_asset(D+"/"+n)
cam,new=make("BP_BowlCamera",unreal.Pawn); CP=D+"/BP_BowlCamera.BP_BowlCamera"
sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
if new:
    h=sub.k2_gather_subobject_data_for_blueprint(cam)
    pr=unreal.AddNewSubobjectParams(); pr.set_editor_property("parent_handle",h[0]); pr.set_editor_property("new_class",unreal.CameraComponent); pr.set_editor_property("blueprint_context",cam)
    nh,why=sub.add_new_subobject(pr); sub.rename_subobject(nh,"Camera")
have=str(await call(BT+"ListVariables",blueprint=ref(CP))); graphs=str(await call(DS+"Read",assetPath=CP,scope="",bIncludePositions=False))
for n,ty,v in [(n,"Float",str(v)) for n,v in dict(Yaw=180.0,Pitch=-32.0,Dist=START,GoYaw=180.0,GoPitch=-32.0,GoDist=START,LastX=0.0,LastY=0.0,Quiet=0.0,Sharp=100.0,Rays=0.0).items()]+[(n,"Boolean","false") for n in ("Held","Photo","Showing","Cleaning")]:
    if "'%s'"%n not in have and '"%s"'%n not in have: await call(BT+"AddVariable",blueprint=ref(CP),variableName=n,typeName=ty,options={"defaultValue":v})
for n in ("Copy","Hold"):
    if "'%s'"%n not in have and '"%s"'%n not in have: await call(BT+"AddVariable",blueprint=ref(CP),variableName=n,typeName="UserWidget Object Reference",options={})
for g in ("Orbit","Zoom","Stir","SetPhoto"):
    if "(fn `%s`"%g not in graphs: await call(BT+"AddFunctionGraph",blueprint=ref(CP),graphName=g,flags={})
say=lambda c:'(`KismetSystemLibrary.ExecuteConsoleCommand` "%s")'%c
DOC='''
(fn `Orbit`
  (params (Right :type Float) (Up :type Float))
  (set `self.GoYaw` (+ (`self.GoYaw`) (* Right 2.5)))
  (set `self.GoPitch` (`KismetMathLibrary.FClamp` (+ (`self.GoPitch`) (* Up 2.0)) -89.0 -4.0)))
(fn `Zoom`
  (params (Steps :type Float))
  (set `self.GoDist` (`KismetMathLibrary.FClamp` (* (`self.GoDist`) (`KismetMathLibrary.Exp` (* Steps -0.1))) 140.0 900.0)))
(fn `Stir`
  (set `self.Quiet` 0.0))
(fn `SetPhoto`
  (params (On :type Boolean))
  (set `self.Photo` On)
  (set `self.Quiet` 0.3))
(event `self.ReceiveBeginPlay`
  (bind PC (`GameplayStatics.GetPlayerController` 0))
  (set `PlayerController.bShowMouseCursor` PC true)
  @SETUP@
  (set `self.Copy` (`|CreateWidget` :`Class` "/Game/BowlSim/Viewer/WBP_PhotoCopy.WBP_PhotoCopy_C" :`OwningPlayer` PC))
  (set `self.Hold` (`|CreateWidget` :`Class` "/Game/BowlSim/Viewer/WBP_PhotoHold.WBP_PhotoHold_C" :`OwningPlayer` PC))
  (`Widget.SetVisibility` :`self` (`self.Copy`) :`InVisibility` "HitTestInvisible")
  (`Widget.SetVisibility` :`self` (`self.Hold`) :`InVisibility` "HitTestInvisible")
  (`Widget.SetRenderOpacity` :`self` (`self.Hold`) :`InOpacity` 0.01)
  (`UserWidget.AddToViewport` :`self` (`self.Copy`) :`ZOrder` -2)
  (`UserWidget.AddToViewport` :`self` (`self.Hold`) :`ZOrder` -1)
  (bind Panel (`|CreateWidget` :`Class` "/Game/BowlSim/Viewer/WBP_BowlPanel.WBP_BowlPanel_C" :`OwningPlayer` PC))
  (`UserWidget.AddToViewport` :`self` Panel :`ZOrder` 0)
  (`WidgetBlueprintLibrary.SetInputMode_GameAndUIEx` :`PlayerController` PC :`InMouseLockMode` "DoNotLock" :`bHideCursorDuringCapture` false))
(event `self.ReceiveEndPlay`
  (params (EndPlayReason))
  (`KismetRenderingLibrary.EnablePathTracing` false)
  @TIDY@)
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
  (bind Gap (+ (+ (`KismetMathLibrary.Abs` (- (`self.Yaw`) (`self.GoYaw`))) (`KismetMathLibrary.Abs` (- (`self.Pitch`) (`self.GoPitch`)))) (`KismetMathLibrary.Abs` (- (`self.Dist`) (`self.GoDist`)))))
  (if (> Gap 0.002) (set `self.Quiet` 0.0) (else (set `self.Quiet` (+ (`self.Quiet`) DeltaSeconds))))
  (bind Want (and (and (`self.Photo`) (> (`self.Quiet`) 0.5)) (or (`self.Showing`) (not Down))))
  (if (`self.Cleaning`)
    (set `self.Cleaning` false)
    @CLEAN1@)
  (if (!= Want (`self.Showing`))
    (set `self.Showing` Want)
    (set `self.Rays` 0.0)
    (`KismetRenderingLibrary.EnablePathTracing` Want)
    (if Want
      (`Widget.SetVisibility` :`self` (`self.Copy`) :`InVisibility` "Collapsed")
      (`Widget.SetRenderOpacity` :`self` (`self.Hold`) :`InOpacity` 1.0)
    (else
      (`Widget.SetVisibility` :`self` (`self.Copy`) :`InVisibility` "HitTestInvisible")
      (`Widget.SetRenderOpacity` :`self` (`self.Hold`) :`InOpacity` 0.01))))
  (if (`self.Showing`)
    (if @STEPS@
      (set `self.Cleaning` true)
      @CLEAN2@)
    (if (> (`self.Rays`) @READY@)
      (`Widget.SetRenderOpacity` :`self` (`self.Hold`) :`InOpacity` (`KismetMathLibrary.FMax` 0.0 (- (`Widget.GetRenderOpacity` :`self` (`self.Hold`)) (`KismetMathLibrary.FMin` 0.34 (/ DeltaSeconds @FADE@))))))
    (set `self.Rays` (+ (`self.Rays`) 1.0)))
  (bind Step (select `bool` (`self.Showing`) :`true` 0.0 :`false` DeltaSeconds))
  (set `self.Yaw` (`KismetMathLibrary.FInterpTo` (`self.Yaw`) (`self.GoYaw`) Step 12.0))
  (set `self.Pitch` (`KismetMathLibrary.FInterpTo` (`self.Pitch`) (`self.GoPitch`) Step 12.0))
  (set `self.Dist` (`KismetMathLibrary.FInterpTo` (`self.Dist`) (`self.GoDist`) Step 12.0))
  (bind Look (`KismetMathLibrary.MakeRotator` 0.0 (`self.Pitch`) (`self.Yaw`)))
  (bind Side (`KismetMathLibrary.Multiply_VectorFloat` (`KismetMathLibrary.GetRightVector` Look) (* (`self.Dist`) -0.006)))
  (bind Back (`KismetMathLibrary.Multiply_VectorFloat` (`KismetMathLibrary.GetForwardVector` Look) (`self.Dist`)))
  (`Actor.K2_SetActorLocationAndRotation` :`self` self :`NewLocation` (+ (- (`KismetMathLibrary.MakeVector` 0.0 0.0 14.0) Back) Side) :`NewRotation` Look)
  (setmembers `PostProcessSettings` :`StructRef` (`CameraComponent.PostProcessSettings` (`self.Camera`))
    :`DepthOfFieldFocalDistance` (- (+ (`self.Dist`) 12.0) (* (* 50.0 (`KismetMathLibrary.DegCos` (`self.Pitch`))) (`KismetMathLibrary.FClamp` (/ (- (`self.Dist`) 140.0) 420.0) 0.0 1.0)))
    :`DepthOfFieldSensorWidth` (* 360.0 (`KismetMathLibrary.FMin` (/ (`self.Dist`) 560.0) 1.0)))
  (bind Dots (* (* (`KismetMathLibrary.Conv_IntToDouble` VW) (`KismetMathLibrary.Conv_IntToDouble` VH)) (+ 0.35 (* 0.65 (`KismetMathLibrary.FMin` 1.0 (`KismetMathLibrary.Exp` (* 2.0 (`KismetMathLibrary.Loge` (/ 260.0 (`self.Dist`))))))))))
  (bind Fine (* 10.0 (`KismetMathLibrary.Conv_IntToDouble` (`KismetMathLibrary.Round` (`KismetMathLibrary.FClamp` (* 10.0 (`KismetMathLibrary.Sqrt` (/ @DOTS@ (`KismetMathLibrary.FMax` Dots 1.0)))) 6.0 10.0)))))
  (bind Use (select `bool` (`self.Showing`) :`true` 100.0 :`false` Fine))
  (if (!= Use (`self.Sharp`))
    (set `self.Sharp` Use)
    (`KismetSystemLibrary.ExecuteConsoleCommand` (`KismetStringLibrary.Concat_StrStr` "r.ScreenPercentage " (`KismetStringLibrary.Conv_IntToString` (`KismetMathLibrary.Round` Use))))))
'''
SETUP=["r.ScreenPercentage 100","Slate.CopyBackbufferToSlatePostRenderTargets 1","r.PathTracing.SamplesPerPixel %d"%SAMPLES,"r.PathTracing.MaxBounces 32","r.PathTracing.Denoiser 1","r.PathTracing.TemporalDenoiser.mode 1","NNEDenoiser.Runtime.Type 0","NNEDenoiser.Asset 1","r.PathTracing.ProgressDisplay 0"]
DOC=DOC.replace("@DOTS@","%.1f"%DOTS).replace("@SETUP@","\n  ".join(say(c) for c in SETUP)).replace("@TIDY@",say("r.ScreenPercentage 0")+"\n  "+say("r.PathTracing.TemporalDenoiser.mode 1"))
steps="(== (`self.Rays`) %.1f)"%CLEAN[0]
for c in CLEAN[1:]: steps="(or %s (== (`self.Rays`) %.1f))"%(steps,c)
DOC=DOC.replace("@STEPS@",steps).replace("@READY@","%.1f"%(CLEAN[0]+1)).replace("@FADE@","%.2f"%FADE).replace("@CLEAN1@",say("r.PathTracing.TemporalDenoiser.mode 1")).replace("@CLEAN2@",say("r.PathTracing.TemporalDenoiser.mode 2"))     # mode 2 = clean every frame; it is on for one frame at a time
print(str(await call(DS+"Write",assetPath=CP,dsl=DOC,scope=""))[-600:])
await call(BT+"CompileBlueprint",blueprint=ref(CP))
# the lens: the same picture angle as a 67 mm lens on a full-frame camera. The bowl is shown 10 times real size, so the camera is too (360 mm wide sensor instead of 36)
n=0
for h in sub.k2_gather_subobject_data_for_blueprint(cam):
    o=unreal.SubobjectDataBlueprintFunctionLibrary.get_object(sub.k2_find_subobject_data_from_handle(h))
    if isinstance(o,unreal.CameraComponent):
        o.set_editor_property("field_of_view",30.0); s=o.get_editor_property("post_process_settings"); n+=1
        for k,v in dict(depth_of_field_fstop=20.0,depth_of_field_sensor_width=360.0,depth_of_field_focal_distance=530.0,depth_of_field_blade_count=7).items(): s.set_editor_property("override_"+k,True); s.set_editor_property(k,v)
        o.set_editor_property("post_process_settings",s)
await call(BT+"CompileBlueprint",blueprint=ref(CP))
cdo=unreal.get_default_object(unreal.load_object(None,CP+"_C"))
for k,v in dict(Dist=START,GoDist=START,Yaw=180.0,GoYaw=180.0,Pitch=-32.0,GoPitch=-32.0).items(): cdo.set_editor_property(k,v)
gm,_=make("BP_BowlMode",unreal.GameModeBase); g=unreal.get_default_object(unreal.load_object(None,D+"/BP_BowlMode.BP_BowlMode_C"))
g.set_editor_property("default_pawn_class",unreal.load_object(None,CP+"_C"))
await call(BT+"CompileBlueprint",blueprint=ref(D+"/BP_BowlMode.BP_BowlMode"))
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); w.get_world_settings().set_editor_property("default_game_mode",unreal.load_object(None,D+"/BP_BowlMode.BP_BowlMode_C"))
for a in ("BP_BowlCamera","BP_BowlMode"): EAL.save_asset(D+"/"+a)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
"cameras=%d world=%s mode=%s"%(n,w.get_name(),w.get_world_settings().get_editor_property("default_game_mode"))
