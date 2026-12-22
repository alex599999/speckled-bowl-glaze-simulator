"""Run inside Unreal, first: brings in the surface pictures made by surface/make.sh (all worked out by the programs there, none are photos)."""
import os
SRC=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+"Tools/BowlSim/surface/out/"; DST="/Game/BowlSim/Surface"
C=unreal.TextureCompressionSettings; M=unreal.TextureMipGenSettings
EIGHT,FLOAT=C.TC_VECTOR_DISPLACEMENTMAP,C.TC_HDR
PLAN={"T_Clay":(EIGHT,1),"T_Skin":(FLOAT,1),"T_Fields":(EIGHT,1),"T_Streaks":(EIGHT,1),"T_Flecks":(EIGHT,1),"T_Blooms":(EIGHT,1),"T_Crackle":(EIGHT,1),"T_Specks":(EIGHT,1),"T_Film":(FLOAT,0),"T_Form":(FLOAT,0),"T_Line":(FLOAT,0),"T_LightTable":(FLOAT,0),"T_Window":(FLOAT,1),"T_Table":(EIGHT,1)}
try: ONLY
except NameError: ONLY=None
tasks=[]
for n in PLAN:
    if ONLY and n not in ONLY: continue
    f=next((SRC+n+e for e in (".tga",".exr") if os.path.exists(SRC+n+e)),None)
    if not f: continue
    t=unreal.AssetImportTask()
    for k,v in dict(filename=f,destination_path=DST,destination_name=n,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
    tasks.append((n,t))
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t for _,t in tasks])
out=[]
for n,_ in tasks:
    t=unreal.load_asset(DST+"/"+n)
    if not t: out.append(n+" MISSING"); continue
    comp,mips=PLAN[n]
    for k,v in dict(srgb=False,compression_settings=comp,never_stream=True,virtual_texture_streaming=False,mip_gen_settings=M.TMGS_SIMPLE_AVERAGE if mips else M.TMGS_NO_MIPMAPS,lod_group=unreal.TextureGroup.TEXTUREGROUP_WORLD,filter=unreal.TextureFilter.TF_DEFAULT,address_x=unreal.TextureAddress.TA_WRAP,address_y=unreal.TextureAddress.TA_WRAP).items():
        try: t.set_editor_property(k,v)
        except Exception as e: out.append("%s %s: %s"%(n,k,e))
    unreal.EditorAssetLibrary.save_asset(DST+"/"+n,False); out.append("%s %dx%d"%(n,t.blueprint_get_size_x(),t.blueprint_get_size_y())); await asyncio.sleep(0)
"; ".join(out)
