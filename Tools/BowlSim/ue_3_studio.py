"""Run inside Unreal: builds the studio level /Game/BowlSim/Maps/BowlStudio (bowl shown at 10x size for cleaner light and shadow)."""
import math
REBUILD_BACKDROP=True
MAP="/Game/BowlSim/Maps/BowlStudio"
les=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(MAP): les.load_level(MAP)
else: les.new_level(MAP)
await asyncio.sleep(0.5)
for a in eas.get_all_level_actors():
    if a.actor_has_tag("BowlSim"): eas.destroy_actor(a)
# curved paper backdrop
swp="/Game/BowlSim/Meshes/SM_Backdrop"
old=[x for x in eas.get_all_level_actors() if x.get_actor_label()=="Backdrop"]
if REBUILD_BACKDROP or not unreal.EditorAssetLibrary.does_asset_exist(swp):
    # a round studio floor that curves up into a wall, so there is no edge to see from any direction
    prof=[(0,0),(60,0),(200,0),(500,0),(1000,0)]+[(1000+400*math.sin(a),400-400*math.cos(a)) for a in [math.pi/2*i/24 for i in range(1,25)]]+[(1400,1500)]
    b=unreal.GeometryScriptSimpleMeshBuffers(); V=[];T=[];N=[];U=[]; SG=96
    for i,(x,z) in enumerate(prof):
        p,q=prof[max(i-1,0)],prof[min(i+1,len(prof)-1)]; dx,dz=q[0]-p[0],q[1]-p[1]; l=math.hypot(dx,dz)
        for j in range(SG+1):
            t=2*math.pi*(j%SG)/SG; V.append(unreal.Vector(x*math.cos(t),x*math.sin(t),z)); N.append(unreal.Vector(-dz/l*math.cos(t),-dz/l*math.sin(t),dx/l)); U.append(unreal.Vector2D(i,j/SG))
    for i in range(len(prof)-1):
        for j in range(SG):
            a=i*(SG+1)+j; c=a+SG+1
            if i>0: T.append(unreal.IntVector(a,a+1,c))
            T.append(unreal.IntVector(a+1,c+1,c))
    b.set_editor_property("vertices",V);b.set_editor_property("normals",N);b.set_editor_property("uv0",U);b.set_editor_property("triangles",T)
    m=unreal.DynamicMesh(); unreal.GeometryScript_MeshEdits.append_buffers_to_mesh(m,b)
    o=unreal.GeometryScriptCreateNewStaticMeshAssetOptions(); o.set_editor_property("enable_recompute_normals",False)
    if unreal.EditorAssetLibrary.does_asset_exist(swp):
        sm=unreal.load_asset(swp); w=unreal.GeometryScriptCopyMeshToAssetOptions(); w.set_editor_property("enable_recompute_normals",False)
        unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(m,sm,w,unreal.GeometryScriptMeshWriteLOD())
    else: sm,_=unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(m,swp,o)
    sm.set_material(0,unreal.load_asset("/Game/BowlSim/Materials/M_Backdrop")); unreal.EditorAssetLibrary.save_asset(swp)
def put(cls,label,loc,rot=(0,0,0)):
    a=eas.spawn_actor_from_class(cls,unreal.Vector(*loc),unreal.Rotator(pitch=rot[0],yaw=rot[1],roll=rot[2]))
    a.set_actor_label(label); a.set_editor_property("tags",["BowlSim"]); return a
def mesh(label,path,loc,s=1,mv=unreal.ComponentMobility.STATIC):
    a=put(unreal.StaticMeshActor,label,loc); c=a.static_mesh_component; c.set_mobility(mv); c.set_static_mesh(unreal.load_asset(path)); a.set_actor_scale3d(unreal.Vector(s,s,s)); return a
mesh("Backdrop",swp,(0,0,0))
bowl=mesh("Bowl","/Game/BowlSim/Meshes/SM_Bowl",(0,0,0.05),10,unreal.ComponentMobility.MOVABLE); bowl.set_editor_property("tags",["BowlSim","Bowl"])
def soft(label,loc,target,w,h,cd,k):
    d=[t-l for t,l in zip(target,loc)]; a=put(unreal.RectLight,label,loc,(math.degrees(math.atan2(d[2],math.hypot(d[0],d[1]))),math.degrees(math.atan2(d[1],d[0])),0))
    c=a.get_component_by_class(unreal.RectLightComponent); c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_editor_property("intensity_units",unreal.LightUnits.CANDELAS)
    for k_,v in dict(intensity=cd,source_width=w,source_height=h,attenuation_radius=3000,use_temperature=True,temperature=k,barn_door_angle=88,barn_door_length=0).items(): c.set_editor_property(k_,v)
soft("Softbox main",(-120,-420,420),(0,0,20),260,200,150,6500)
soft("Softbox fill",(250,520,300),(0,0,20),260,260,38,6500)
soft("Strip back",(-430,160,330),(0,0,20),60,320,55,6500)
sk=put(unreal.SkyLight,"Room light",(0,0,400)); c=sk.get_component_by_class(unreal.SkyLightComponent); c.set_mobility(unreal.ComponentMobility.MOVABLE)
c.set_editor_property("source_type",unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP); c.set_editor_property("cubemap",unreal.load_asset("/Engine/EngineResources/GrayLightTextureCube")); c.set_editor_property("intensity",4.0)
c.recapture_sky()
pp=put(unreal.PostProcessVolume,"Camera look",(0,0,0)); pp.set_editor_property("unbound",True); s=pp.get_editor_property("settings")
def pset(**kw):
    for k,v in kw.items(): s.set_editor_property("override_"+k,True); s.set_editor_property(k,v)
pset(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,auto_exposure_apply_physical_camera_exposure=False,auto_exposure_bias=-0.9,tone_curve_amount=0.35,expand_gamut=0.0,blue_correction=0.0,bloom_intensity=0.0,vignette_intensity=0.0,motion_blur_amount=0.0,ambient_occlusion_intensity=0.0,
     lumen_scene_detail=2.0,lumen_final_gather_quality=2.0,lumen_reflection_quality=2.0)
pp.set_editor_property("settings",s)
les.save_current_level()
"cubemap=%s actors=%s"%(c.get_editor_property("cubemap"),[a.get_actor_label() for a in eas.get_all_level_actors()])
