"""Run inside Unreal: builds the glaze library (left), the control panel (right) and the small library tile they use.

The glazes come from glazes/glaze_looks.json, written by glaze_looks.py. Every one is an approximation. ue_5_logic.py makes it all work.
"""
import math, json
D="/Game/BowlSim/Viewer"; UM="UMGEditor.WidgetBlueprintEditorSubsystem."; BT="BlueprintToolsets.BlueprintToolset."; DS="BlueprintToolsets.BlueprintDslToolset."
EAL=unreal.EditorAssetLibrary; T=unreal.AssetToolsHelpers.get_asset_tools()
async def call(name,**a):
    r=await call_tool(name,**a)
    return r
def ref(p): return {"refPath":p}
LOOKS=json.load(open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+"Tools/BowlSim/glazes/glaze_looks.json",encoding="utf-8"))

W=D+"/WBP_BowlPanel"; WP=W+".WBP_BowlPanel"; TW=D+"/WBP_GlazeTile"; TP=TW+".WBP_GlazeTile"
for a in (W,TW):
    if EAL.does_asset_exist(a): EAL.delete_asset(a)      # both are made by this script and rebuilt each time
# ---- 1. helpers ------------------------------------------------------------------------------------------
f=unreal.WidgetBlueprintFactory(); f.set_editor_property("parent_class",unreal.UserWidget)
T.create_asset("WBP_GlazeTile",D,unreal.WidgetBlueprint,f); CUR=[TP]
def obj(r):
    p=r["refPath"] if r else ""
    return unreal.find_object(None,p) if p else None
def find(r): return obj(r["widget"]),obj(r["slot"])
async def add(cls,name,parent=None,var=False):
    a=dict(widgetBlueprint=ref(CUR[0]),widgetClass=ref("/Script/UMG."+cls),widgetDisplayName=name)
    if parent: a["parentWidget"]=ref(parent.get_path_name())
    w,s=find(await call(UM+"CreateAndAddWidget",**a))
    if var: await call(UM+"ToggleWidgetAsVariable",widgetBlueprint=ref(CUR[0]),widget=ref(w.get_path_name()),bIsVariable=True)
    return w,s
INK=unreal.LinearColor(0.035,0.03,0.027,1); SOFT=unreal.LinearColor(0.17,0.155,0.14,1); LINE=unreal.LinearColor(0.60,0.57,0.53,1); ACC=unreal.LinearColor(0.27,0.115,0.05,1); CLEAR=unreal.LinearColor(0,0,0,0)
def sc(c): return unreal.SlateColor(c)
def brush(col,rad,ow=0,oc=None):
    b=unreal.SlateBrush(); b.set_editor_property("draw_as",unreal.SlateBrushDrawType.ROUNDED_BOX); b.set_editor_property("tint_color",sc(col))
    o=unreal.SlateBrushOutlineSettings(); o.set_editor_property("corner_radii",unreal.Vector4(rad,rad,rad,rad)); o.set_editor_property("rounding_type",unreal.SlateBrushRoundingType.FIXED_RADIUS)
    o.set_editor_property("width",ow); o.set_editor_property("color",sc(oc or CLEAR)); b.set_editor_property("outline_settings",o); return b
async def text(name,parent,txt,size,bold=False,col=INK,var=False,wrap=False):
    w,s=await add("TextBlock",name,parent,var); w.set_editor_property("text",txt); fo=w.get_editor_property("font"); fo.set_editor_property("size",size)
    fo.set_editor_property("typeface_font_name","Bold" if bold else "Regular"); w.set_editor_property("font",fo); w.set_editor_property("color_and_opacity",sc(col))
    if wrap: w.set_editor_property("auto_wrap_text",True)
    return w,s
def pad(s,l=0,t=0,r=0,b=0): s.set_editor_property("padding",unreal.Margin(l,t,r,b))
def fill(s): z=unreal.SlateChildSize(); z.set_editor_property("size_rule",unreal.SlateSizeRule.FILL); s.set_editor_property("size",z)
async def button(name,parent,col,edge,rad,padding):
    w,s=await add("Button",name,parent,True); st=w.get_editor_property("widget_style")
    hot=unreal.LinearColor(col.r*0.88,col.g*0.88,col.b*0.88,1)
    for k,c,o in (("normal",col,edge),("hovered",hot,ACC),("pressed",hot,INK)): st.set_editor_property(k,brush(c,rad,1.5 if k=="normal" else 2,o))
    m=unreal.Margin(*padding); st.set_editor_property("normal_padding",m); st.set_editor_property("pressed_padding",m); w.set_editor_property("widget_style",st)
    w.set_editor_property("background_color",unreal.LinearColor(1,1,1,1)); return w,s

def lay(slot,x0,y0,x1,y1,m):
    an=unreal.Anchors(); an.set_editor_property("minimum",unreal.Vector2D(x0,y0)); an.set_editor_property("maximum",unreal.Vector2D(x1,y1))
    ld=slot.get_editor_property("layout_data"); ld.set_editor_property("anchors",an); ld.set_editor_property("offsets",unreal.Margin(*m)); slot.set_editor_property("layout_data",ld)
PAPER=unreal.LinearColor(0.90,0.885,0.86,0.96); CARD=unreal.LinearColor(1,0.99,0.97,1)

# ---- 2. one tile of the library: a small picture of the bowl in that glaze, its name, and dots for how well supported it is
z,_=await add("SizeBox","Tile"); z.set_width_override(112); z.set_height_override(144)
b,_=await button("B",z,CARD,CLEAR,8,(4,4,4,3)); st=b.get_editor_property("widget_style")
b.set_editor_property("background_color",unreal.LinearColor(1,1,1,1)); b.set_editor_property("is_focusable",False) if hasattr(b,"is_focusable") else None
v,s=await add("VerticalBox","V",b); s.set_editor_property("horizontal_alignment",unreal.HorizontalAlignment.H_ALIGN_FILL); s.set_editor_property("vertical_alignment",unreal.VerticalAlignment.V_ALIGN_FILL)
z,_=await add("SizeBox","PicBox",v); z.set_height_override(78)
w,_=await add("Image","Pic",z,True); w.set_editor_property("brush",brush(unreal.LinearColor(1,1,1,1),6))
w,s=await text("Name",v,"",10,False,INK,True,True); w.set_editor_property("justification",unreal.TextJustify.CENTER); pad(s,0,3,0,0); fill(s)
w,s=await text("Dots",v,"",9,False,ACC,True); w.set_editor_property("justification",unreal.TextJustify.CENTER)
await call(UM+"CompileWidgetBlueprint",widgetBlueprint=ref(TP)); EAL.save_asset(TW)

# ---- 3. control panel (right)
f=unreal.WidgetBlueprintFactory(); f.set_editor_property("parent_class",unreal.UserWidget)
T.create_asset("WBP_BowlPanel",D,unreal.WidgetBlueprint,f); CUR[0]=WP
root,_=await add("CanvasPanel","Root")
panel,s=await add("Border","Panel",root,True); panel.set_editor_property("background",brush(PAPER,14)); panel.set_editor_property("padding",unreal.Margin(22,18,22,14))
lay(s,1,0,1,1,(-384,24,360,24))
scroll,_=await add("ScrollBox","Scroll",panel); box,_=await add("VerticalBox","Stack",scroll)
async def heading(name,txt,top=16):
    w,s=await text(name,box,txt,15,True); pad(s,0,top,0,6)
w,s=await text("Title",box,"Speckled bowl",24,True)
w,s=await text("Sub",box,"Glaze simulator",13,False,SOFT); pad(s,0,2,0,0)
w,s=await text("I_Name",box,"As photographed",15,True,INK,True,True); pad(s,0,14,0,0)
w,s=await text("I_About",box,"",12,False,SOFT,True,True); pad(s,0,3,0,0)
w,s=await text("I_Why",box,"",12,False,ACC,True,True); pad(s,0,4,0,0)

SL=[]   # variable name, label, low, high, start value
async def slider(v,label,lo,hi,val):
    r,s=await add("HorizontalBox","Row_"+v,box); pad(s,0,4,0,0)
    w,s=await text("L_"+v,r,label,13); fill(s)
    w,s=await text("V_"+v,r,"",13,False,SOFT,True)
    w,s=await add("Slider","S_"+v,box,True); pad(s,0,0,0,2)
    w.set_editor_property("min_value",lo); w.set_editor_property("max_value",hi); w.set_editor_property("value",val); w.set_editor_property("step_size",(hi-lo)/50)
    st=w.get_editor_property("widget_style"); st.set_editor_property("bar_thickness",4.0)
    for k in ("normal_bar_image","hovered_bar_image","disabled_bar_image"): st.set_editor_property(k,brush(LINE,2))
    for k,c in (("normal_thumb_image",INK),("hovered_thumb_image",ACC),("disabled_thumb_image",LINE)):
        b=brush(c,9); b.set_editor_property("image_size",unreal.DeprecateSlateVector2D(18,18) if hasattr(unreal,"DeprecateSlateVector2D") else unreal.Vector2D(18,18)); st.set_editor_property(k,b)
    w.set_editor_property("widget_style",st); w.set_editor_property("slider_bar_color",unreal.LinearColor(1,1,1,1)); w.set_editor_property("slider_handle_color",unreal.LinearColor(1,1,1,1))
    SL.append((v,lo,hi,val))
async def swatches(pre,cols):
    r,s=await add("HorizontalBox","Row_"+pre,box); pad(s,0,4,0,2)
    for n,c in cols:
        z,s=await add("SizeBox","Box_%s_%s"%(pre,n),r); pad(s,0,0,10,0); z.set_editor_property("width_override",40); z.set_editor_property("height_override",32); z.set_editor_property("override_width_override",True) if False else None
        w,_=await button("%s_%s"%(pre,n),z,unreal.LinearColor(*c,1),LINE,8,(0,0,0,0)); w.set_editor_property("tool_tip_text",TIPS[pre+n])

run=lambda melt: math.log(1+melt)/math.log(131)
opa=lambda o: math.log(o/0.05)/math.log(400)
shi=lambda r: (0.6-r)/0.57
# plain colours: the colour a very thick layer would have. Clays: fired and unglazed. "Tan" is measured from the real bowl, off-white and dark from the makers' test clays, red is an estimate
GLZ=dict(Pale=(0.60,0.63,0.62),White=(0.80,0.78,0.74),Honey=(0.50,0.25,0.055),Green=(0.33,0.47,0.34),Blue=(0.025,0.065,0.22),Brown=(0.075,0.028,0.014))
CLY=dict(Tan=(0.521,0.434,0.361),OffWhite=(0.76,0.70,0.63),Red=(0.27,0.115,0.070),Dark=(0.14,0.11,0.09))
TIPS=dict(G_Pale="Plain colour: pale grey-white",G_White="Plain colour: warm white",G_Honey="Plain colour: honey",G_Green="Plain colour: soft green",G_Blue="Plain colour: deep blue",G_Brown="Plain colour: iron brown",C_Tan="Sandy tan, like the real bowl",C_OffWhite="Off-white",C_Red="Red-brown",C_Dark="Dark brown")
TIPS={k.replace("_",""):v for k,v in TIPS.items()}
g0=LOOKS[0]; d=(g0["inside"],g0["outside"],run(g0["melt"]),opa(g0["hide"]),shi(g0["rough"]),1.0,1.0,g0["bleed"])
await heading("H_Glaze","Glaze")
await slider("Inside","Thickness inside",0.05,1.2,d[0]); await slider("Outside","Thickness outside",0.02,1.2,d[1]); await slider("Runny","Runniness in the kiln",0,1,d[2])
await slider("Opaque","How much it hides the clay",0,1,d[3]); await slider("Shine","Shine",0,1,d[4])
w,s=await text("L_Own",box,"Or a plain colour of your own",13); pad(s,0,4,0,0); await swatches("G",GLZ.items())
await heading("H_Speck","Speckles")
await slider("Amount","Amount",0,1.4,d[5]); await slider("Size","Size",0.4,2.5,d[6]); await slider("Bleed","Bleed into the glaze",0,2,d[7])
await heading("H_Clay","Clay"); await swatches("C",CLY.items())
w,s=await button("B_Flip",box,unreal.LinearColor(1,0.99,0.97,1),LINE,8,(12,7,12,7)); pad(s,0,14,0,0); w2,_=await text("T_Flip",w,"Turn the bowl over",13,var=True)
w,s=await button("B_Photo",box,unreal.LinearColor(1,0.99,0.97,1),LINE,8,(12,7,12,7)); pad(s,0,8,0,0); w2,_=await text("T_Photo",w,"Photo quality: off",13,var=True)
w.set_editor_property("tool_tip_text","Follows real light rays. The picture starts grainy and clears in about half a minute; moving the bowl goes back to the quick view until you let go.")
w,s=await text("Note",box,"These are approximations. Glaze colours were matched to the makers' own sample photos. Thickness, runniness, shine and metal are estimates. Your clay and kiln would change the result.",11,False,SOFT,wrap=True); pad(s,0,14,0,0)
h,s=await text("Hint",root,"Drag to turn the bowl. Scroll to zoom.",13,False,unreal.LinearColor(0.10,0.095,0.09,1))
lay(s,0.5,1,0.5,1,(16,-54,400,30)); ld=s.get_editor_property("layout_data"); ld.set_editor_property("alignment",unreal.Vector2D(0.5,0)); s.set_editor_property("layout_data",ld); h.set_editor_property("justification",unreal.TextJustify.CENTER)

# ---- 4. the glaze library (left): search, filters and a scrolling grid. ue_5 fills the grid when the simulator starts
lib,s=await add("Border","Library",root,True); lib.set_editor_property("background",brush(PAPER,14)); lib.set_editor_property("padding",unreal.Margin(18,18,8,14)); lay(s,0,0,0,1,(24,24,392,24))
col_,_=await add("VerticalBox","LibStack",lib)
w,s=await text("LibTitle",col_,"Glaze library",20,True)
w,s=await text("Count",col_,"",12,False,SOFT,True); pad(s,0,1,0,8)
w,s=await add("EditableTextBox","Search",col_,True); pad(s,0,0,10,8); w.set_editor_property("hint_text","Search by name, number, colour or effect")
st=w.get_editor_property("widget_style")
for k,c in (("background_image_normal",LINE),("background_image_hovered",ACC),("background_image_focused",ACC),("background_image_read_only",LINE)): st.set_editor_property(k,brush(CARD,8,1.5,c))
st.set_editor_property("padding",unreal.Margin(10,7,10,7)); st.set_editor_property("foreground_color",sc(INK)); st.set_editor_property("focused_foreground_color",sc(INK)); ts=st.get_editor_property("text_style"); fo=ts.get_editor_property("font"); fo.set_editor_property("size",13); ts.set_editor_property("font",fo); ts.set_editor_property("color_and_opacity",sc(INK)); st.set_editor_property("text_style",ts); w.set_editor_property("widget_style",st)
used={t for g in LOOKS for t in g["tags"]}
FILT=[("Maker","Any maker",["Mayco","AMACO","BOTZ"]),("Colour","Any colour",["White and cream","Grey","Black","Brown and tan","Red","Orange","Yellow","Green","Blue","Pink and purple","Clear"]),
 ("Finish","Any finish",["Gloss","Satin","Matt","Raised beads","Finish not stated"]),("Effect","Any effect",["Changes over edges","Runs","Mottled","Crystals","Speckled","Metallic","Crackle"]),
 ("Proof","Any support",["Well supported","Fair","Rough guess"]),("Food","Any food use",["Maker says fine for tableware","Not for food surfaces","Food use not stated"])]
lost=[t for t in used if not any(t in x[2] for x in FILT)]
for k in range(0,6,2):
    row,s=await add("HorizontalBox","FRow%d"%k,col_); pad(s,0,0,10,6)
    for j,(n,any_,opts) in enumerate(FILT[k:k+2]):
        w,s=await add("ComboBoxString","F_"+n,row,True); fill(s); pad(s,0,0,6 if j==0 else 0,0)
        w.set_editor_property("default_options",[any_]+[o for o in opts if o in used]); w.set_editor_property("selected_option",any_)
        fo=w.get_editor_property("font"); fo.set_editor_property("size",11); w.set_editor_property("font",fo); w.set_editor_property("foreground_color",sc(INK)); w.set_editor_property("content_padding",unreal.Margin(8,5,4,5))
        st=w.get_editor_property("widget_style"); cb=st.get_editor_property("combo_button_style"); bs=cb.get_editor_property("button_style")
        for kk,c in (("normal",LINE),("hovered",ACC),("pressed",INK)): bs.set_editor_property(kk,brush(CARD,8,1.5,c))
        for kk in ("normal_foreground","hovered_foreground","pressed_foreground"): bs.set_editor_property(kk,sc(INK))
        cb.set_editor_property("button_style",bs); cb.set_editor_property("menu_border_brush",brush(CARD,8,1.5,LINE)); da=cb.get_editor_property("down_arrow_image"); da.set_editor_property("tint_color",sc(INK)); cb.set_editor_property("down_arrow_image",da); st.set_editor_property("combo_button_style",cb); w.set_editor_property("widget_style",st)
        it=w.get_editor_property("item_style")
        for kk in ("even_row_background_brush","odd_row_background_brush"): it.set_editor_property(kk,brush(CARD,0))
        for kk in ("even_row_background_hovered_brush","odd_row_background_hovered_brush","active_brush","active_hovered_brush","inactive_brush","inactive_hovered_brush"): it.set_editor_property(kk,brush(unreal.LinearColor(0.80,0.74,0.67,1),4))
        it.set_editor_property("text_color",sc(INK)); it.set_editor_property("selected_text_color",sc(INK)); w.set_editor_property("item_style",it)
w,_=await button("B_Clear",col_,CARD,LINE,8,(10,4,10,4)); s=w.get_editor_property("slot"); pad(s,0,0,10,8); await text("T_Clear",w,"Clear search and filters",11)
sb,s=await add("ScrollBox","Grid",col_,True); fill(s); sb.set_editor_property("always_show_scrollbar",True)
w,_=await add("WrapBox","Wrap",sb,True); w.set_editor_property("inner_slot_padding",unreal.Vector2D(5,5))
w,s=await text("Key",col_,"●●● matched on clay like yours   ●● fair   ● rough guess",10,False,SOFT); pad(s,0,8,0,0)
json.dumps([len(SL),len(LOOKS),lost])
