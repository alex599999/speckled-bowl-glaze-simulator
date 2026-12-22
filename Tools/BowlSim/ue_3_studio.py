"""Run inside Unreal after ue_2: builds the level /Game/BowlSim/Maps/BowlStudio. The bowl stands on a plaster table in a small pottery room lit by daylight from a window.
The room's light comes from surface/daylight_room.c (everything in it is made up). The bowl is shown at 10x size, so 1 mm in real life = 1 unit here; the window, table and lens are scaled the same way."""
import math
HERE=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+"Tools/BowlSim/"
MAP="/Game/BowlSim/Maps/BowlStudio"; SUR="/Game/BowlSim/Surface"; MATS="/Game/BowlSim/Materials"
M=unreal.MaterialEditingLibrary; T=unreal.AssetToolsHelpers.get_asset_tools(); EAL=unreal.EditorAssetLibrary; C=unreal.LinearColor
# ---- the room as light: two all-round pictures, one without the windows (they are real lights below), one with them for the blurred background
for n,f in (("T_RoomLight","room_light.hdr"),("T_RoomView","room_view.hdr")):
    if True:
        t=unreal.AssetImportTask()
        for k,v in dict(filename=HERE+"surface/out/"+f,destination_path=SUR,destination_name=n,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
        T.import_asset_tasks([t])
    c=unreal.load_asset(SUR+"/"+n)
    for k,v in dict(never_stream=True,mip_gen_settings=unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE).items():
        try: c.set_editor_property(k,v)
        except Exception: pass
    EAL.save_asset(SUR+"/"+n,False)
# ---- small materials
def open_mat(name,**kw):
    p=MATS+"/"+name
    if EAL.does_asset_exist(p): m=unreal.load_asset(p); M.delete_all_material_expressions(m)
    else: m=T.create_asset(name,MATS,unreal.Material,unreal.MaterialFactoryNew())
    for k,v in kw.items(): m.set_editor_property(k,v)
    return m
def ex(m,c,x=0,y=0,**kw):
    e=M.create_material_expression(m,getattr(unreal,"MaterialExpression"+c),x,y)
    for k,v in kw.items(): e.set_editor_property(k,v)
    return e
def link(a,b,pin="",out=""):
    if not M.connect_material_expressions(a,out,b,pin): raise RuntimeError("link failed: %s -> %s %s"%(out,b.get_class().get_name(),pin))
def custom(m,out,code,inputs,extra=(),y=0):
    e=ex(m,"Custom",-400,y,output_type=getattr(unreal.CustomMaterialOutputType,"CMOT_FLOAT%d"%out),code=code)
    if extra:
        o=[]
        for n,t in extra: q=unreal.CustomOutput(); q.set_editor_property("output_name",n); q.set_editor_property("output_type",getattr(unreal.CustomMaterialOutputType,"CMOT_FLOAT%d"%t)); o.append(q)
        e.set_editor_property("additional_outputs",o)
    for n,(s,pin) in inputs.items(): M.add_custom_input(e,n); link(s,e,n,pin)
    return e
def finish(m,ends):
    for e,out,p in ends:
        if not M.connect_material_property(e,out,getattr(unreal.MaterialProperty,p)): raise RuntimeError(p)
    M.recompile_material(m); EAL.save_asset(m.get_path_name().split(".")[0])
tab=open_mat("M_Table",tangent_space_normal=False)
tc=custom(tab,3,"""
float2 c=W.xy/500; float4 a=Texture2DSample(T,TSampler,c), b=Texture2DSample(T,TSampler,c.yx*2.37+0.31), d=Texture2DSample(T,TSampler,c*0.43+0.17);
float tone=1+0.050*(d.x-0.5)*8+0.026*(a.x-0.5)*8+0.012*(a.y-0.5)*8+0.008*(b.y-0.5)*8;
float2 s=((a.zw-0.5)+(b.wz-0.5)*0.6)*0.16*0.22; Rough=clamp(0.62-0.035*(a.y-0.5)*8-0.03*(d.x-0.5)*8,0.42,0.8); Dir=normalize(float3(-s*0.9*(N.z>0.5?1:0),0)+N);
return float3(0.31,0.30,0.28)*tone;""",dict(W=(ex(tab,"WorldPosition",-800),""),N=(ex(tab,"VertexNormalWS",-800,200),""),T=(ex(tab,"TextureObject",-800,400,texture=unreal.load_asset(SUR+"/T_Table"),sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),"")),(("Rough",1),("Dir",3)))
finish(tab,[(tc,"","MP_BASE_COLOR"),(tc,"Rough","MP_ROUGHNESS"),(tc,"Dir","MP_NORMAL")])
room=open_mat("M_Room",shading_model=unreal.MaterialShadingModel.MSM_UNLIT,two_sided=True)
rc=custom(room,3,"return TextureCubeSampleLevel(T,TSampler,normalize(W-float3(0,0,45)),Blur).rgb*16;",dict(W=(ex(room,"WorldPosition",-800),""),T=(ex(room,"TextureObject",-800,300,texture=unreal.load_asset(SUR+"/T_RoomView"),sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),""),Blur=(ex(room,"ScalarParameter",-800,500,parameter_name="Blur",default_value=3.0),"")))
finish(room,[(rc,"","MP_EMISSIVE_COLOR")])
# the last step before the screen: show every colour as it is, and only roll off the brightest highlights. Unreal's usual film look would wash the glaze colours out
true_=open_mat("M_TrueColour",material_domain=unreal.MaterialDomain.MD_POST_PROCESS,blendable_location=unreal.BlendableLocation.BL_REPLACING_TONEMAPPER)
def scene(i,y): return ex(true_,"SceneTexture",-900,y,scene_texture_id=i)
pc=custom(true_,3,"""
float3 c=max((A.rgb+B.rgb)*E,0)*float3(1.022,1,1.0); float p=max(c.r,max(c.g,c.b));
if(p>0.80){ float n=1-0.04/(p-0.60); c*=n/p; c=lerp(c,n.xxx,1-1/(0.15*(p-n)+1)); }
float2 px=Parameters.SvPosition.xy; float g=frac(52.9829189*frac(dot(px,float2(0.06711056,0.00583715)))); c=saturate(c);
return select(c<=0.0031308,12.92*c,1.055*pow(max(c,1e-6),1/2.4)-0.055)+(g-0.5)/255.0;""",dict(A=(scene(unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0,0),"Color"),B=(scene(unreal.SceneTextureId.PPI_POST_PROCESS_INPUT2,200),"Color"),E=(ex(true_,"EyeAdaptation",-900,400),"")))
finish(true_,[(pc,"","MP_EMISSIVE_COLOR")])
# ---- the level
les=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if EAL.does_asset_exist(MAP): les.load_level(MAP)
else: les.new_level(MAP)
await asyncio.sleep(0.5)
for a in eas.get_all_level_actors():
    if a.actor_has_tag("BowlSim"): eas.destroy_actor(a)
def lathe(path,prof,seg,inside=False):          # spin an outline (distance, height) round the middle
    b=unreal.GeometryScriptSimpleMeshBuffers(); V=[];Tr=[];N=[];U=[]
    for i,(x,z) in enumerate(prof):
        p,q=prof[max(i-1,0)],prof[min(i+1,len(prof)-1)]; dx,dz=q[0]-p[0],q[1]-p[1]; l=math.hypot(dx,dz) or 1
        for j in range(seg+1):
            t=2*math.pi*(j%seg)/seg; V.append(unreal.Vector(x*math.cos(t),x*math.sin(t),z)); N.append(unreal.Vector(-dz/l*math.cos(t),-dz/l*math.sin(t),dx/l)); U.append(unreal.Vector2D(i,j/seg))
    for i in range(len(prof)-1):
        for j in range(seg):
            a=i*(seg+1)+j; c=a+seg+1
            if i>0: Tr.append(unreal.IntVector(a,a+1,c))
            Tr.append(unreal.IntVector(a+1,c+1,c))
    for k,v in (("vertices",V),("normals",N),("uv0",U),("triangles",Tr)): b.set_editor_property(k,v)
    m=unreal.DynamicMesh(); unreal.GeometryScript_MeshEdits.append_buffers_to_mesh(m,b)
    if EAL.does_asset_exist(path):
        sm=unreal.load_asset(path); w=unreal.GeometryScriptCopyMeshToAssetOptions(); w.set_editor_property("enable_recompute_normals",False)
        unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(m,sm,w,unreal.GeometryScriptMeshWriteLOD())
    else:
        o=unreal.GeometryScriptCreateNewStaticMeshAssetOptions(); o.set_editor_property("enable_recompute_normals",False); sm,_=unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(m,path,o)
    return sm
RT,TK=680,32         # a round table 1.36 m across, 32 mm thick, with a softened edge
edge=[(RT-9+9*math.sin(a),-9+9*math.cos(a)) for a in [math.pi/2*i/8 for i in range(9)]]+[(RT-9+9*math.cos(a),-TK+9-9*math.sin(a)) for a in [math.pi/2*i/8 for i in range(9)]]
top=lathe("/Game/BowlSim/Meshes/SM_Table",[(0,0),(40,0),(90,0),(160,0),(260,0),(380,0),(520,0),(RT-30,0)]+edge+[(RT-60,-TK),(0,-TK)],160); top.set_material(0,tab); EAL.save_asset("/Game/BowlSim/Meshes/SM_Table")
def put(cls,label,loc,rot=(0,0,0)):
    a=eas.spawn_actor_from_class(cls,unreal.Vector(*loc),unreal.Rotator(pitch=rot[0],yaw=rot[1],roll=rot[2])); a.set_actor_label(label); a.set_editor_property("tags",["BowlSim"]); return a
def mesh(label,path,loc,s=1,mv=unreal.ComponentMobility.STATIC):
    a=put(unreal.StaticMeshActor,label,loc); c=a.static_mesh_component; c.set_mobility(mv); c.set_static_mesh(unreal.load_asset(path)); a.set_actor_scale3d(unreal.Vector(s,s,s)); return a
mesh("Table","/Game/BowlSim/Meshes/SM_Table",(0,0,0))
bowl=mesh("Bowl","/Game/BowlSim/Meshes/SM_Bowl",(0,0,0.05),10,unreal.ComponentMobility.MOVABLE); bowl.set_editor_property("tags",["BowlSim","Bowl"])
far=mesh("Room view","/Engine/BasicShapes/Sphere",(0,0,45),90); far.static_mesh_component.set_material(0,room)      # only seen directly, blurred; it gives no light and is not in reflections
for k,v in dict(cast_shadow=False,affect_dynamic_indirect_lighting=False,affect_distance_field_lighting=False,visible_in_ray_tracing=False,visible_in_reflection_captures=False,visible_in_real_time_sky_captures=False).items():
    try: far.static_mesh_component.set_editor_property(k,v)
    except Exception as e: print("room view",k,e)
def window(label,x0,x1,z0,z1,y,nits,tex=None,across=1,down=3):      # frame 34 mm, upright bar 24 mm and cross bars 13 mm either side, as in daylight_room.c
    # a window in the far wall: flat, softly glowing panes the true size of the glass. Each pane is its own light, because the quick view works out
    # how much of a light the bowl's rim hides as one number per light; with a single big light the inside of the bowl came out a fifth too dark
    for i in range(across):
        for j in range(down):
            W,H=(x1-x0)/across,(z1-z0)/down; l=i*W+(34 if i==0 else 24); r=(i+1)*W-(34 if i==across-1 else 24); t=j*H+(34 if j==0 else 13); b=(j+1)*H-(34 if j==down-1 else 13); w,h=r-l,b-t
            a=put(unreal.RectLight,"%s %d-%d"%(label,i+1,j+1),(x1-(l+r)/2,y,z1-(t+b)/2),(0,-90,0)); c=a.get_component_by_class(unreal.RectLightComponent); c.set_mobility(unreal.ComponentMobility.MOVABLE)
            c.set_editor_property("intensity_units",unreal.LightUnits.NITS)
            for k,v in dict(intensity=nits,source_width=w,source_height=h,attenuation_radius=9000,barn_door_angle=88,barn_door_length=0,light_color=unreal.Color(255,255,255,255),cast_shadows=True).items(): c.set_editor_property(k,v)
            if tex:
                c.set_editor_property("source_texture",unreal.load_asset(tex))
                V2=getattr(unreal,"Vector2f",unreal.Vector2D); c.set_editor_property("source_texture_scale",V2(w/(x1-x0),h/(z1-z0))); c.set_editor_property("source_texture_offset",V2(l/(x1-x0),t/(z1-z0)))
# Unreal's rectangular lights shine twice as brightly as the number says (measured on a grey card), so about half the sky's own brightness matches the room's own sums
WIN=0.52; UP=16       # every light is 16 times the room's own numbers and the camera 16 times less sensitive: the picture is the same, but Unreal keeps more detail in this range
window("Window",-750,550,430,1690,1250,WIN*UP,SUR+"/T_Window",2,3); window("Far window",-2250,-1550,430,1690,1250,0.8*WIN*UP)
sk=put(unreal.SkyLight,"Room light",(0,0,400)); c=sk.get_component_by_class(unreal.SkyLightComponent); c.set_mobility(unreal.ComponentMobility.MOVABLE)
for k,v in dict(source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP,cubemap=unreal.load_asset(SUR+"/T_RoomLight"),cubemap_resolution=1024,intensity=UP,lower_hemisphere_is_black=False).items(): c.set_editor_property(k,v)
c.recapture_sky()
pp=put(unreal.PostProcessVolume,"Camera look",(0,0,0)); pp.set_editor_property("unbound",True); s=pp.get_editor_property("settings")
def pset(**kw):
    for k,v in kw.items(): s.set_editor_property("override_"+("b_" if k=="mega_lights" else "")+k,True); s.set_editor_property(k,v)
# exposure: set on a grey card shaped like the bowl, so that colours on the bowl's floor show a little under their true brightness and those facing the window a little over
pset(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,auto_exposure_apply_physical_camera_exposure=False,auto_exposure_bias=math.log2(1/(0.083*UP)),
     local_exposure_highlight_contrast_scale=1.0,local_exposure_shadow_contrast_scale=1.0,tone_curve_amount=0.0,expand_gamut=0.0,blue_correction=0.0,bloom_intensity=0.06,vignette_intensity=0.0,motion_blur_amount=0.0,ambient_occlusion_intensity=0.0,
     lumen_scene_detail=2.0,lumen_final_gather_quality=1.0,lumen_reflection_quality=1.0,lumen_ray_lighting_mode=unreal.LumenRayLightingModeOverride.HIT_LIGHTING_FOR_REFLECTIONS,mega_lights=True)
b=unreal.WeightedBlendables(); w=unreal.WeightedBlendable(); w.set_editor_property("weight",1.0); w.set_editor_property("object",true_); b.set_editor_property("array",[w]); s.set_editor_property("weighted_blendables",b)
pp.set_editor_property("settings",s)
les.save_current_level()
"actors=%s"%([a.get_actor_label() for a in eas.get_all_level_actors()])
