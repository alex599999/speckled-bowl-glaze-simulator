"""Run inside Unreal after ue_0 and ue_1: builds /Game/BowlSim/Materials/M_BowlGlaze.

Two real layers, using Unreal's Substrate system: a clear glassy skin on top, and the coloured glaze or bare clay beneath, each with its own fine shape and shine.
The sums themselves are in glaze_shader.py."""
import json, math
HERE=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+"Tools/BowlSim/"
src={}; exec(open(HERE+"glaze_shader.py").read(),src)
d=json.load(open(HERE+"bowl_section.json")); P,lip,last=d["P"],d["lip"],d["last"]; S=[0.0]
for a,b in zip(P,P[1:]): S.append(S[-1]+math.dist(a,b))
half=next(S[i]+(S[i+1]-S[i])*(P[i][1]-20)/(P[i][1]-P[i+1][1]) for i in range(lip,len(P)-1) if P[i][1]>=20>P[i+1][1])
code=src["MAIN"]
for k,v in dict(SL=S[lip],SS=S[-1],SB=S[last],SM=half).items(): code=code.replace("@%s@"%k,"%.4f"%v)
M=unreal.MaterialEditingLibrary; T=unreal.AssetToolsHelpers.get_asset_tools(); EAL=unreal.EditorAssetLibrary
def open_mat(name):
    p="/Game/BowlSim/Materials/"+name
    if EAL.does_asset_exist(p): m=unreal.load_asset(p); M.delete_all_material_expressions(m)
    else: m=T.create_asset(name,"/Game/BowlSim/Materials",unreal.Material,unreal.MaterialFactoryNew())
    return m
mat=open_mat("M_BowlGlaze"); mat.set_editor_property("tangent_space_normal",False)
F1,F2,F3,F4=[getattr(unreal.CustomMaterialOutputType,"CMOT_FLOAT%d"%i) for i in (1,2,3,4)]
row=[0]
def ex(c,x=-1200,y=None,m=None,**kw):
    row[0]+=70; e=M.create_material_expression(m or mat,getattr(unreal,"MaterialExpression"+c),x,row[0] if y is None else y)
    for k,v in kw.items(): e.set_editor_property(k,v)
    return e
def link(a,b,pin="",out=""):
    if not M.connect_material_expressions(a,out,b,pin): raise RuntimeError("link failed: %s -> %s %s"%(out,b.get_class().get_name(),pin))
C=unreal.LinearColor
SCALARS=[  # name in the panel, short name in the sums, start value, lowest, highest, group
 ("CoatThickness","Coat",.349,.05,1.2,"Glaze"),("OutsideCoat","CoatOut",.151,.02,1.2,"Glaze"),("Melt","Melt",20,0,130,"Glaze"),("Opacity","Hide",6.95,.05,20,"Glaze"),("GlazeRoughness","Rough",.06,.03,.6,"Glaze"),
 ("SpeckAmount","Amt",1,0,1.4,"Speckles"),("SpeckSize","Size",1,.4,2.5,"Speckles"),("SpeckBleed","Bleed",.4,0,2,"Speckles"),("ThrowingRings","Rings",.4,0,1.5,"Clay"),("ClayStain","Toast",1,0,3,"Clay"),("ClayPepper","Pepper",.06,0,.5,"Clay"),("GlazePepper","PepperS",1,0,3,"Clay"),
 ("BreakAt","Break",0,0,.6,"Glaze"),("TwoDips","TwoDips",1,0,1,"Glaze"),("Metal","Metal",0,0,1,"Glaze"),("Rainbow","Irid",0,0,1,"Glaze"),
 ("Mottle","Mot",0,0,1,"Pattern"),("PatternRate","PatRate",1,.1,8,"Pattern"),("PatternStretch","PatStretch",1,.2,8,"Pattern"),("PatternCrisp","Crisp",1,.3,6,"Pattern"),("StreakTiles","StreakTiles",4,1,24,"Pattern"),
 ("PatchOn","PatchOn",0,0,1,"Patches"),("PatchAt","PatchAt",1,-3,3,"Patches"),("PatchSoft","PatchSoft",.1,.02,2,"Patches"),("PatchRate","PatchRate",1,.1,8,"Patches"),("PatchRough","PatchRough",.1,.03,.7,"Patches"),
 ("FleckAmount","FA",0,0,1,"Flecks"),("FleckSize","FS",.3,.05,5,"Flecks"),("FleckKind","FKind",0,0,4,"Flecks"),("Fleck2Amount","F2A",0,0,1,"Flecks"),("Fleck2Size","F2S",.3,.05,5,"Flecks"),("Fleck2Kind","F2Kind",0,0,4,"Flecks"),
 ("Beads","Bead",0,0,12,"Pattern"),("Crackle","Crack",0,0,1,"Pattern")]
COLOURS=[("GlazeColour","Glaze",(0.725,0.708,0.691,1),"Glaze"),("ThinColour","Thin",(0.725,0.708,0.691,1),"Glaze"),("LowColour","Low",(1,1,1,1),"Pattern"),("HighColour","High",(1,1,1,1),"Pattern"),("PatchColour","Patch",(.3,.3,.3,1),"Patches"),
 ("ClayColour","Clay",(.521,.434,.361,1),"Clay"),("SpeckColour","Iron",(.030,.018,.012,1),"Speckles"),("FleckColour","Fleck",(.1,.1,.1,1),"Flecks"),("Fleck2Colour","Fleck2",(.1,.1,.1,1),"Flecks"),
 ("PatternMix","PatMix",(1,0,0,0),"Pattern"),("StreakMix","StreakMix",(0,1,0,0),"Pattern")]
node=ex("Custom",-500,400,description="Glaze over clay",output_type=F3,code=code); node.set_editor_property("preamble",src["FUNCS"])
outs=[]
for n,t in (("OutTop",F3),("OutUnder",F3),("OutRough",F3),("OutShine",F3),("OutCover",F1),("OutBody",F2),("OutDepth",F3)):
    o=unreal.CustomOutput(); o.set_editor_property("output_name",n); o.set_editor_property("output_type",t); outs.append(o)
node.set_editor_property("additional_outputs",outs)
def feed(name,e,out=""): M.add_custom_input(node,name); link(e,node,name,out)
feed("UV",ex("TextureCoordinate")); feed("Pos",ex("LocalPosition",included_offsets=unreal.PositionIncludedOffsets.EXCLUDE_OFFSETS))
W2L=dict(transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
L2W=dict(transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
for n,c in (("N","VertexNormalWS"),("V","CameraVectorWS")):
    t=ex("Transform",-900,**W2L); link(ex(c,-1100),t); feed(n,t)
for n in ("Clay","Skin","Fields","Streaks","Flecks","Blooms","Crackle","Specks","Film","Form","Line","LightTable"):
    tex=unreal.load_asset("/Game/BowlSim/Surface/T_"+n); hdr=n in("Skin","Film","Form","Line","LightTable")
    e=ex("TextureObject",texture=tex,sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR); feed("TLight" if n=="LightTable" else "T"+n,e)
for n,short,v,lo,hi,g in SCALARS: feed(short,ex("ScalarParameter",-1500,parameter_name=n,default_value=v,slider_min=lo,slider_max=hi,group=g))
for n,short,c,g in COLOURS: feed(short,ex("VectorParameter",-1500,parameter_name=n,default_value=C(*c),group=g),"RGBA" if short in("PatMix","StreakMix") else "")
def world(out,y):
    t=ex("Transform",-150,y,**L2W); link(node,t,"",out); return t
def part(e,out,y,**k):
    c=ex("ComponentMask",-150,y,r=k.get("r",False),g=k.get("g",False),b=k.get("b",False),a=False); link(e,c,"",out); return c
zero=ex("Constant3Vector",-150,1500,constant=C(0,0,0,1)); clear=ex("Constant3Vector",-150,1560,constant=C(1000,1000,1000,1))
body=ex("SubstrateSlabBSDF",250,900,sub_surface_type=unreal.MaterialSubSurfaceType.MSS_DIFFUSION)
link(node,body,"Diffuse Albedo"); link(part(node,"OutBody",900,r=True),body,"Roughness"); link(part(node,"OutBody",960,g=True),body,"F0"); link(world("OutUnder",1020),body,"Normal")
sw=ex("PathTracingQualitySwitch",100,1100); link(zero,sw,"Normal"); link(node,sw,"PathTraced","OutDepth"); link(sw,body,"SSS MFP")   # light only spreads sideways inside the glaze in photo mode
skin=ex("SubstrateSlabBSDF",250,300); link(zero,skin,"Diffuse Albedo"); link(node,skin,"F0","OutShine"); link(world("OutTop",300),skin,"Normal"); link(clear,skin,"SSS MFP")
link(part(node,"OutRough",360,r=True),skin,"Roughness"); link(part(node,"OutRough",420,g=True),skin,"Second Roughness"); link(part(node,"OutRough",480,b=True),skin,"Second Roughness Weight")
wt=ex("SubstrateWeight",550,300); link(skin,wt,"A"); link(node,wt,"Weight","OutCover")
v=ex("SubstrateVerticalLayering",750,500); link(wt,v,"Top"); link(body,v,"Bottom")
if not M.connect_material_property(v,"",unreal.MaterialProperty.MP_FRONT_MATERIAL): raise RuntimeError("front material")
M.recompile_material(mat)
sm=unreal.load_asset("/Game/BowlSim/Meshes/SM_Bowl"); sm.set_material(0,mat); EAL.save_asset("/Game/BowlSim/Materials/M_BowlGlaze"); EAL.save_asset("/Game/BowlSim/Meshes/SM_Bowl")
st=M.get_statistics(mat)
"errors=%s pixel=%s samplers=%s"%([str(e) for e in M.get_material_error_expressions(mat)],st.num_pixel_shader_instructions,st.num_samplers)
