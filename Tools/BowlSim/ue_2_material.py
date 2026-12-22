"""Run inside Unreal: builds /Game/BowlSim/Materials/M_BowlGlaze.

Colour model (Kubelka-Munk): light is absorbed and scattered inside the glaze layer, so the clay shows
through where the glaze is thin. Worked in red/green/blue, not a full spectrum: an approximation.
"""
M=unreal.MaterialEditingLibrary; T=unreal.AssetToolsHelpers.get_asset_tools()
path="/Game/BowlSim/Materials/M_BowlGlaze"
if unreal.EditorAssetLibrary.does_asset_exist(path):
    mat=unreal.load_asset(path); M.delete_all_material_expressions(mat)
else: mat=T.create_asset("M_BowlGlaze","/Game/BowlSim/Materials",unreal.Material,unreal.MaterialFactoryNew())
mat.set_editor_property("tangent_space_normal",False)
F1,F2,F3,F4=[getattr(unreal.CustomMaterialOutputType,"CMOT_FLOAT%d"%i) for i in (1,2,3,4)]
def ex(c,x,y,**kw):
    e=M.create_material_expression(mat,getattr(unreal,"MaterialExpression"+c),x,y)
    for k,v in kw.items(): e.set_editor_property(k,v)
    return e
def link(a,b,pin="",out=""):
    if not M.connect_material_expressions(a,out,b,pin): raise RuntimeError("link failed: "+pin)
def custom(name,x,y,out,code,inputs,pre=""):
    e=ex("Custom",x,y,description=name,output_type=out,code=code)
    if pre: e.set_editor_property("preamble",pre)
    for n,src in inputs.items():
        M.add_custom_input(e,n); link(src,e,n)
    return e
def scalar(n,v,lo,hi,g,y): return ex("ScalarParameter",-1900,y,parameter_name=n,default_value=v,slider_min=lo,slider_max=hi,group=g)
def colour(n,c,g,y):
    e=ex("VectorParameter",-1900,y,parameter_name=n,default_value=unreal.LinearColor(*c,1),group=g); return e
P=dict(Coat=scalar("CoatThickness",0.45,0.1,1.2,"Glaze",-900), CoatOut=scalar("OutsideCoat",0.19,0.02,1.2,"Glaze",-860), Melt=scalar("Melt",14,0,130,"Glaze",-820),
  Hide=scalar("Opacity",9,0.05,20,"Glaze",-740), Rough=scalar("GlazeRoughness",0.08,0.03,0.6,"Glaze",-660),
  Amt=scalar("SpeckAmount",1,0,1.4,"Speckles",-580), Size=scalar("SpeckSize",1,0.4,2.5,"Speckles",-500),
  Bleed=scalar("SpeckBleed",0.4,0,2,"Speckles",-420), Rings=scalar("ThrowingRings",0.4,0,1,"Clay",-340), Toast=scalar("ClayStain",0.085,0,0.3,"Clay",-300))
P.update(Break=scalar("BreakAt",0,0,0.6,"Glaze",-1060), Mot=scalar("Mottle",0,0,1,"Glaze",-1100), FA=scalar("FleckAmount",0,0,1,"Flecks",-1140), FS=scalar("FleckSize",0.3,0.1,1.5,"Flecks",-1180))
TC=colour("ThinColour",(0.40,0.415,0.405),"Glaze",360); FC=colour("FleckColour",(0.1,0.1,0.1),"Flecks",560)
P.update(PatS=scalar("PatternScale",4,0.5,20,"Pattern",-1220), PatT=scalar("PatternStretch",1,1,8,"Pattern",-1260), FCell=scalar("FleckCell",6.5,2,12,"Flecks",-1300),
  F2A=scalar("Fleck2Amount",0,0,1,"Flecks",-1340), F2S=scalar("Fleck2Size",0.3,0.1,3,"Flecks",-1380), F2C=scalar("Fleck2Cell",6.5,2,12,"Flecks",-1420),
  Bead=scalar("Beads",0,0,12,"Pattern",-1460), Crack=scalar("Crackle",0,0,1,"Pattern",-1500), Metal=scalar("Metal",0,0,1,"Glaze",-1540))
LO=colour("LowColour",(1,1,1),"Pattern",760); HI=colour("HighColour",(1,1,1),"Pattern",960); FK2=colour("Fleck2Colour",(0.1,0.1,0.1),"Flecks",1160)
GC=colour("GlazeColour",(0.40,0.415,0.405),"Glaze",-240); CC=colour("ClayColour",(0.50,0.435,0.355),"Clay",-40); IC=colour("SpeckColour",(0.040,0.018,0.008),"Speckles",160)
uv=[ex("TextureCoordinate",-1500,-1100+70*i,coordinate_index=i) for i in range(8)]
lp=ex("LocalPosition",-1900,400,included_offsets=unreal.PositionIncludedOffsets.EXCLUDE_OFFSETS)
vn=ex("VertexNormalWS",-1900,500)
wl=ex("Transform",-1700,500,transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
link(vn,wl)

film=custom("Glaze thickness here (mm) and its slope",-1100,-900,F2,"""
float coat = lerp(lerp(Coat, CoatOut, Side.x), Coat*0.9, Edge.y);   // inside, outside, and the thick white patches
float melt = Melt * (coat/0.5) * (coat/0.5);   // thicker coats run more
float t = log(1.0 + melt);
float K[6] = {0.0, 1.0986, 1.9459, 2.9444, 3.9318, 4.8752};  // log(1 + 0,2,6,18,50,130)
float H[6] = {A.x, A.y, B.x, B.y, C.x, C.y};
float D[6] = {DA.x, DA.y, DB.x, DB.y, DC.x, DC.y};
float2 r = float2(H[5], D[5]);
for (int i = 0; i < 5; i++)
    if (t < K[i+1]) { r = lerp(float2(H[i],D[i]), float2(H[i+1],D[i+1]), saturate((t-K[i])/(K[i+1]-K[i]))); break; }
float w = 0.6 + coat, x = saturate(Edge.x/w);         // rounded edge where the glaze stops
float e = sqrt(max(1-(1-x)*(1-x), 0));
return float2(r.x*e, r.y*e - (x < 1 && x > 0 ? r.x*(1-x)/max(e,0.3)/w : 0)) * coat;
""",dict(A=uv[1],B=uv[2],C=uv[3],DA=uv[4],DB=uv[5],DC=uv[6],Side=uv[0],Edge=uv[7],Coat=P["Coat"],CoatOut=P["CoatOut"],Melt=P["Melt"]))

lift=custom("Raise the surface by the glaze thickness",-600,-1000,F3,"""
return N * F.x * 0.1 * UnitScale;   // mm to cm, times the actor's display scale
""",dict(N=vn,F=film,UnitScale=scalar("DisplayScale",10,1,10,"Setup",-980)))
M.connect_material_property(lift,"",unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

NOISE="""
float3 BowlHash3(float3 p){ p = frac(p*float3(0.1031,0.1030,0.0973)); p += dot(p, p.yxz+33.33); return frac((p.xxy+p.yxx)*p.zyx); }
float BowlNoise(float3 p){ float3 i=floor(p), f=frac(p); f=f*f*(3-2*f);
  #define BH(o) BowlHash3(i+o).x
  return lerp(lerp(lerp(BH(float3(0,0,0)),BH(float3(1,0,0)),f.x),lerp(BH(float3(0,1,0)),BH(float3(1,1,0)),f.x),f.y),
              lerp(lerp(BH(float3(0,0,1)),BH(float3(1,0,1)),f.x),lerp(BH(float3(0,1,1)),BH(float3(1,1,1)),f.x),f.y),f.z);
  #undef BH
}
"""
CELLS="""
// distance to the nearest and second nearest of scattered points: used for raised beads and for crackle lines
float2 BowlCells(float3 q){ float3 i=floor(q), f=q-i; float2 d=9;
  for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) for(int z=-1;z<=1;z++){ float3 o=float3(x,y,z); float l=length(o+0.12+0.76*BowlHash3(i+o+31)-f); if(l<d.x){ d.y=d.x; d.x=l; } else d.y=min(d.y,l); }
  return d; }
float BowlBead(float3 p, float size){            // height of a rounded bead: 1 on top, 0 in the bare gaps. Beads vary in size and some join up
  float3 w=float3(BowlNoise(p*0.35),BowlNoise(p*0.35+19),BowlNoise(p*0.35+47))-0.5;
  float3 q=(p+w*size*0.35)/size, i=floor(q), f=q-i; float t=0;
  for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) for(int z=-1;z<=1;z++){ float3 o=float3(x,y,z), k=BowlHash3(i+o+31); float r=lerp(0.34,0.72,k.x*k.y+0.25*k.z); float l=length(o+0.15+0.7*k-f)/r; t=max(t,1-l*l); }
  return sqrt(saturate(t)); }
"""
SPECK=NOISE+CELLS+"""
float BowlFbm(float3 q){ return (BowlNoise(q)-0.5)*0.55+(BowlNoise(q*2.13+7)-0.5)*0.30+(BowlNoise(q*4.41+17)-0.5)*0.18; }
float3 BowlLayer(float3 K, float S, float h, float3 under){   // Kubelka-Munk: a layer h mm thick over something below
  float3 a=1+K/S, b=sqrt(max(a*a-1,1e-6)), x=clamp(b*S*h,1e-4,12), c=1/tanh(x);
  return saturate((1-under*(a-b*c))/(a-under+b*c));
}
// iron specks as small lumps scattered through the clay body; returns (speck, stain around it)
float2 BowlSpecks(float3 p, float cell, float rad, float amount, float seed, float aa, float spread){
  float2 o=0; float3 q=p/cell, i0=floor(q);
  for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) for(int z=-1;z<=1;z++){
    float3 c=i0+float3(x,y,z); float3 h=BowlHash3(c+seed+71.0); float3 k=BowlHash3(c*1.7+seed+213.0);
    if(k.x>amount) continue;
    float R=min(rad*exp((k.y-0.5)*1.5), cell*0.55);
    float d=length(p-(c+0.1+0.8*h)*cell)-R;
    if(d>R+4*spread) continue;
    d+=(BowlNoise(p*(1.6/R)+k.z*50)-0.5)*R*0.7;
    o.x=max(o.x, 1-smoothstep(-aa,aa,d));
    o.y+=exp(-max(d,0)/max(spread,0.02))*saturate(R/0.35);
  }
  return o;
}
"""
surf=custom("Glaze over clay: colour and roughness",-500,-300,F4,"""
float3 p = Pos*10;                                   // mm
float aa = max(0.5*length(fwidth(p)), 0.03);
float h = max(F.x,0);
// photo counts per square cm: about 50 of 0.1-0.3 mm, 5 of 0.3-0.7 mm, 0.7 of 0.7-2 mm. Amt = 1 matches them.
float2 a = BowlSpecks(p, 0.66, 0.095*Size, Amt*0.7, 0, aa, 0.04+0.05*Bleed);
float2 b = BowlSpecks(p, 1.95, 0.22*Size, Amt*0.7, 400, aa, 0.08+0.15*Bleed);
float2 c = BowlSpecks(p, 5.0, 0.50*Size, Amt*0.7, 900, aa, 0.12+0.35*Bleed);
float speck = max(max(a.x*0.30,b.x*0.6),c.x);          // photos: the fine specks are faint, the big ones dark
float stain = saturate(a.y*0.15+b.y*0.6+c.y);
float grain = BowlNoise(p*3.1)*0.6+BowlNoise(p*0.45)*0.4;
float3 clay = Clay.rgb*(0.92+0.16*grain);
float3 Rg = clamp(lerp(clay, Iron.rgb, speck), 0.004, 0.95);

const float k2 = 0.6;                                // light trapped by the shiny surface (Saunderson)
// some glazes "break" to another colour where they are thin (Break, mm), and drift in patches as they melt (Mot)
// the pattern runs from Low through Glaze to High colour; on the sloping wall it is drawn out in the direction the glaze flows
float u = 0.5;
if (Mot > 0.001) {
  float3 w = float3(BowlNoise(p/PatS*0.45+5), BowlNoise(p/PatS*0.45+25), BowlNoise(p/PatS*0.45+45))-0.5;
  float3 n = normalize(N); float wall = smoothstep(0.10,0.45,1-abs(n.z));
  float2 c2 = p.xy/max(length(p.xy),1e-3)*62;
  float a1 = BowlFbm(p/PatS + w*1.5 + 11), a2 = BowlFbm(float3(c2, UV.y*100/PatT + (UV.x>0.5?300:0))/PatS + w*float3(1.1,1.1,0.8) + 61);
  float z = (a1*(1-wall)+a2*wall)/sqrt(wall*wall+(1-wall)*(1-wall));
  u = 1/(1+exp(-z*11.0));
}
float ring = sin(UV.y*115+BowlNoise(float3(normalize(p.xy+1e-4)*1.5,UV.y*5))*3)*smoothstep(4,14,length(p.xy))*smoothstep(-6,0,Edge.x);
h = max(h*(1+0.5*(u-0.5)*Mot*saturate(Melt/60)) - 0.045*Rings*ring*saturate(h*4), 0);   // glaze is a little thinner on the ridges
float t = Break > 0.001 ? smoothstep(0.55*Break, 1.35*Break, h*(1+0.7*(u-0.5)*Mot)) : 1;
float3 body = Glaze.rgb * (u < 0.5 ? lerp(Low.rgb, 1, smoothstep(0.02,0.5,u)) : lerp(1, High.rgb, smoothstep(0.5,0.98,u)));   // Low and High are multiples of the glaze colour
float3 seen = clamp(lerp(Thin.rgb, lerp(Glaze.rgb, body, Mot), t), 0.004, 0.93);
float bead = 1;
if (Bead > 0.01) { bead = BowlBead(p, Bead); h *= smoothstep(0.0,0.35,bead)*(0.7+0.9*bead); }
float3 Ri = seen/(1-k2+k2*seen);
float S = max(Hide,0.02);
float3 K = S*(1-Ri)*(1-Ri)/(2*Ri);
K += speck*speck*float3(9,14,19)/max(h,0.15);         // photos: big specks melt through and show dark at the surface
K += Bleed*stain*float3(1.1,2.4,3.6);                // iron from the specks dissolving into the glaze (estimate)
// iron from the clay only colours the glaze right next to it, so a thin rim looks ochre while thick glaze stays clean (estimate, tuned to the photos)
const float zone = 0.12;
float3 r1 = BowlLayer(K + Toast*float3(0,11,55), S, min(h,zone), Rg);
float3 R = saturate(BowlLayer(K, S, max(h-zone,1e-4), r1));
float3 out_ = (1-k2)*R/(1-k2*R);
if (FA > 0.001) {                                    // flecks or crystals that belong to the glaze itself
  float big = smoothstep(1.6,2.6,FS);                  // large crystals: soft feathery edge, fine rays, and a heart where the glaze below shows
  float2 k = BowlSpecks(p, FS*FCell, FS, FA, 1700, max(aa,lerp(0.12,0.34,big)*FS), 0.45*FS);
  float3 fc = Fleck.rgb;
  if (big > 0.01) {
    float2 k2_ = BowlSpecks(p, FS*FCell, FS*0.40, FA, 1700, 0.28*FS, 0.3*FS);
    float ray = BowlNoise(p*2.6+BowlNoise(p*0.8)*4)*0.6+BowlNoise(p*6.5)*0.4;
    fc = lerp(fc, fc*(0.72+0.56*ray), big*0.8); fc = lerp(fc, lerp(out_, fc, 0.35), k2_.x*big*0.75);
  }
  out_ = lerp(out_, fc, saturate(k.x*0.92 + k.y*0.16)*smoothstep(0.02,0.12,h));
}
if (F2A > 0.001) {
  float2 k = BowlSpecks(p+137, F2S*F2C, F2S, F2A, 2900, max(aa,0.12*F2S), 0.45*F2S);
  out_ = lerp(out_, Fleck2.rgb, saturate(k.x*0.92 + k.y*0.16)*smoothstep(0.02,0.12,h));
}
if (Crack > 0.001) {                                  // crackle: fine cracks in the glass, a big net with a smaller one inside
  float2 d1 = BowlCells(p/9.0+3), d2 = BowlCells(p/3.6+9); float w1 = 0.05+aa*0.5;
  float line_ = max((1-smoothstep(0.4*w1,1.3*w1,(d1.y-d1.x)*9*0.5))*0.8, (1-smoothstep(0.3*w1,1.1*w1,(d2.y-d2.x)*3.6*0.5))*0.45);
  out_ *= 1 - Crack*line_*float3(0.45,0.55,0.65)*smoothstep(0.05,0.2,h);
}
float cover = smoothstep(0.004,0.03,h);
float grit = exp(-h*h/0.058);                         // thin glaze keeps the clay's grit
float rough = lerp(clamp(Rough + (0.5-u)*0.10*Mot*saturate(Rough*6), 0.03, 0.7), 0.88, grit);
return float4(lerp(Rg,out_,cover), rough + (Metal*(1-grit) > 0.02 ? 2+floor(Metal*(1-grit)*20) : 0));   // metal shine is packed above 2
""",dict(Pos=lp,F=film,Glaze=GC,Clay=CC,Iron=IC,Hide=P["Hide"],Rough=P["Rough"],Amt=P["Amt"],Size=P["Size"],Bleed=P["Bleed"],Toast=P["Toast"],Thin=TC,Fleck=FC,Break=P["Break"],Mot=P["Mot"],FA=P["FA"],FS=P["FS"],Low=LO,High=HI,Fleck2=FK2,PatS=P["PatS"],PatT=P["PatT"],FCell=P["FCell"],F2A=P["F2A"],F2S=P["F2S"],F2C=P["F2C"],Bead=P["Bead"],Crack=P["Crack"],Metal=P["Metal"],Melt=P["Melt"],Rings=P["Rings"],N=wl,UV=uv[0],Edge=uv[7]),SPECK)

nrm=custom("Surface direction: glaze slope, throwing rings, clay grain",-500,300,F3,"""
float3 p = Pos*10; float3 n = normalize(N);
float3 th = normalize(float3(-p.y,p.x,0)+float3(0,1e-4,0));
float3 along = cross(th,n);                          // centre -> lip -> foot
float s = UV.y*100;
float bare = exp(-F.x*F.x/0.058);
float wob = BowlNoise(float3(th.xy*1.5,s*0.05))*3;
float ring = Rings*0.030*sin(s*1.15+wob)*smoothstep(4,14,length(p.xy));
ring *= smoothstep(-6,0,Edge.x);                     // the trimmed base has no throwing rings
float slope = F.y + ring;
float3 g=0, w=0; float e=0.12, f=2.6;                  // fine sandy grit of the clay
#define GRAD(q,e,f) float3(BowlNoise((q+float3(e,0,0))*f)-BowlNoise((q-float3(e,0,0))*f), BowlNoise((q+float3(0,e,0))*f)-BowlNoise((q-float3(0,e,0))*f), BowlNoise((q+float3(0,0,e))*f)-BowlNoise((q-float3(0,0,e))*f))
g = (GRAD(p,e,f)*0.85 + GRAD(p,0.3,1.2)*0.22)*bare*saturate(1.2-1.5*length(fwidth(p)));
w = GRAD(p,0.5,0.17)*0.06;                             // gentle ripple of the melted glaze
#undef GRAD
if (Bead > 0.01) { float b0=BowlBead(p,Bead), q=0.18*Bead/5;
  g += float3(BowlBead(p+float3(q,0,0),Bead)-b0, BowlBead(p+float3(0,q,0),Bead)-b0, BowlBead(p+float3(0,0,q),Bead)-b0)/q*0.42*(Bead/5)*saturate(F.x*6); }
g += w; g -= n*dot(g,n);
return normalize(n - along*slope - g);
""",dict(Pos=lp,N=wl,UV=uv[0],F=film,Edge=uv[7],Rings=P["Rings"],Bead=P["Bead"]),(NOISE+CELLS).replace("Bowl","BowlN").replace("BH(","BHN("))
nrm.set_editor_property("code",nrm.get_editor_property("code").replace("BowlNoise","BowlNNoise").replace("BowlBead","BowlNBead"))
lw=ex("Transform",-150,300,transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
link(nrm,lw)
rgb=ex("ComponentMask",-150,-300,r=True,g=True,b=True,a=False); link(surf,rgb)
al=ex("ComponentMask",-350,-150,r=False,g=False,b=False,a=True); link(surf,al)
ro=custom("Roughness",-150,-150,F1,"return A > 1.99 ? frac(A) : A;",dict(A=al)); me=custom("Metal shine",-150,-50,F1,"return A > 1.99 ? saturate((floor(A)-2)/20.0) : 0;",dict(A=al))
for e,p in ((rgb,"MP_BASE_COLOR"),(ro,"MP_ROUGHNESS"),(me,"MP_METALLIC"),(lw,"MP_NORMAL")):
    if not M.connect_material_property(e,"",getattr(unreal.MaterialProperty,p)): raise RuntimeError(p)
M.recompile_material(mat)

def simple(name,col,rough,emis=None):
    p="/Game/BowlSim/Materials/"+name
    if unreal.EditorAssetLibrary.does_asset_exist(p): m=unreal.load_asset(p); M.delete_all_material_expressions(m)
    else: m=T.create_asset(name,"/Game/BowlSim/Materials",unreal.Material,unreal.MaterialFactoryNew())
    c=M.create_material_expression(m,unreal.MaterialExpressionConstant3Vector,-300,0); c.set_editor_property("constant",unreal.LinearColor(*col,1))
    M.connect_material_property(c,"",unreal.MaterialProperty.MP_BASE_COLOR)
    r=M.create_material_expression(m,unreal.MaterialExpressionConstant,-300,200); r.set_editor_property("r",rough)
    M.connect_material_property(r,"",unreal.MaterialProperty.MP_ROUGHNESS); m.set_editor_property("two_sided",True)
    M.recompile_material(m); unreal.EditorAssetLibrary.save_asset(p)
simple("M_Backdrop",(0.34,0.335,0.33),0.9)
sm=unreal.load_asset("/Game/BowlSim/Meshes/SM_Bowl"); sm.set_material(0,mat)
unreal.EditorAssetLibrary.save_asset(path); unreal.EditorAssetLibrary.save_asset("/Game/BowlSim/Meshes/SM_Bowl")
st=M.get_statistics(mat)
"errors=%s pixel=%s vertex=%s"%([str(e) for e in M.get_material_error_expressions(mat)],st.num_pixel_shader_instructions,st.num_vertex_shader_instructions)
