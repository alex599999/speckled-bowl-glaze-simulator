"""Run inside Unreal (simulator stopped) to bring in the little library pictures, then run ue_5_logic.py again so the tiles use them.

glazes/pictures/<number>.png are pictures of OUR bowl taken in this simulator, one per line of glazes/glaze_looks.json. They are not the makers' photos.
"""
import os, json
SRC=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+"Tools/BowlSim/glazes/pictures/"; DST="/Game/BowlSim/Viewer/Thumbs"
tasks=[]
for n in sorted(os.listdir(SRC)):
    if not n.endswith(".png"): continue
    t=unreal.AssetImportTask(); t.set_editor_property("filename",SRC+n); t.set_editor_property("destination_path",DST); t.set_editor_property("destination_name","T_"+n[:-4])
    t.set_editor_property("automated",True); t.set_editor_property("replace_existing",True); t.set_editor_property("save",False); tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks); k=0
for t in tasks:
    a=unreal.load_asset(DST+"/"+t.get_editor_property("destination_name"))
    if not a: continue
    a.set_editor_property("compression_settings",unreal.TextureCompressionSettings.TC_EDITOR_ICON); a.set_editor_property("mip_gen_settings",unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS); a.set_editor_property("lod_group",unreal.TextureGroup.TEXTUREGROUP_UI); a.set_editor_property("never_stream",True)
    unreal.EditorAssetLibrary.save_loaded_asset(a,False); k+=1
"%d pictures of %d"%(k,len(tasks))
