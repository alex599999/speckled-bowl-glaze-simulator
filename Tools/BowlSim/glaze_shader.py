"""The glaze's sums, written in the graphics card's own language (HLSL). ue_2_material.py puts them into the material.

What is worked out for every dot on the screen:
  1  where this dot is on the bowl, and how thick the melted glaze is there (from the flow result, T_Film)
  2  the clay: colour, pebbly grain, iron specks
  3  the glaze colour: a table made by following millions of light rays through coloured, cloudy glass over clay (T_LightTable)
  4  what grows in the glaze: colour drift, runs, flecks, crystals, crackle, beads
  5  two surfaces, each with its own slope and shine: the glassy skin on top and the clay or glaze body beneath
Lengths are mm of the real bowl."""

FUNCS = r"""
#define BSM View.MaterialTextureBilinearWrapedSampler
float4 BowlTex(Texture2D T, float2 c, float2 gx, float2 gy, float k, float lod){      // k = pictures per mm
#if PIXELSHADER
  return T.SampleGrad(BSM, c*k, gx*k, gy*k);
#else
  return T.SampleLevel(BSM, c*k, lod);
#endif
}
float4 BowlFlow(Texture2D T, float u, float q, float i){ return T.SampleLevel(BSM, float2(u,(i*512+0.5+saturate(q)*511)/3072), 0); }
// light through cloudy coloured glass h mm thick lying on something that reflects "under". K soaks light up, S scatters it back (both per mm)
float3 BowlGlass(Texture2D T, float3 K, float S, float h, float3 under){
  float ts=S/0.75*h; float3 ta=K*0.5*h; float u=(saturate(ts/(ts+2)/0.985)*47+0.5)/48; float3 v=(saturate(ta/(ta+0.5)/0.985)*47+0.5)/48;
  float4 a=T.SampleLevel(BSM,float2(u,v.x),0), b=T.SampleLevel(BSM,float2(u,v.y),0), c=T.SampleLevel(BSM,float2(u,v.z),0);
  return float3(a.x,b.x,c.x)+float3(a.y,b.y,c.y)*under*float3(a.z,b.z,c.z)/(1-under*float3(a.w,b.w,c.w)); }
float3 BowlSoak(float3 seen, float S){ float3 y=clamp(seen/0.955,0.0035,0.96), R=y/(0.3918+0.6082*y); return S*(1-R)*(1-R)/(2*R); }   // how strongly a glaze of this colour soaks up light
// colours made by an iron-oxide film a few hundred atoms thick (oil on water works the same way)
float3 BowlOilFilm(float c, float nm){ float ct=sqrt(1-(1-c*c)/8.41); float3 f=12.566*2.9*nm*ct/float3(610,550,465), a=float3(1,0.86,0.55)*0.312; float r=-0.487; return (r*r+a*a+2*r*a*cos(f))/(1+r*r*a*a+2*r*a*cos(f)); }
// flecks and crystals. kind: 0 uneven flecks, 1 spiky crystals, 2 blooms with fibres, 3 ringed rosettes, 4 glitter. Gives (cover, light or dark, how near its edge, random number)
float4 BowlFlecks(Texture2D TF, Texture2D TB, float2 c, float2 gx, float2 gy, float foot, float kind, float size, float cover, float lod){
  if (kind > 1.5 && kind < 3.5) {
    float k=2.95*pow(max(cover,0.01),0.42)/size*0.01; float4 t=BowlTex(TB,c,gx*0.6,gy*0.6,k,lod); float fib=(t.y-0.5)*2, seam=1-smoothstep(0.0,0.10,t.z), rel=saturate(t.x/max(cover,1e-3));
    // feathery: fine rays reach past the edge, the middle is dense, the fringe is thin and grainy
    float r_=t.x/max(cover,1e-3)*(1+(kind<2.5?0.55:0.22)*fib), w=max(kind<2.5?0.30:0.10,0.5*foot/size);
    float on=1-smoothstep(1-w,1+0.6*w,r_); on*=kind<2.5 ? lerp(1,saturate(0.58+0.60*fib),smoothstep(0.35,1.0,rel)) : 1;
    float tone=kind<2.5 ? 1.04+0.32*fib*(0.35+0.65*rel)-0.20*(1-smoothstep(0.05,0.35,rel))-0.15*seam : 0.90+(0.10+0.28*t.w)*sin(rel*(5.0+6.0*frac(t.w*7.3))+6.28*frac(t.w*13.7))*(1-0.4*rel)+0.24*fib-0.2*seam+0.22*(t.w-0.5);      // no two rosettes have the same rings
    return float4(on, tone, rel, t.w); }
  bool spiky=kind>0.5&&kind<1.5; float base=spiky?0.40:0.21, k=base/size*0.01; float4 t=BowlTex(TF,c,gx*0.45,gy*0.45,k,max(lod-1,0)); float2 q=spiky?t.zw:t.xy; float g=q.x*4, fr=spiky?saturate(t.x*2.2)-0.5:0; g+=0.75*fr*smoothstep(0.35,0.9,g);      // big spiky crystals are ragged at the edge and uneven inside
  bool glint=kind>3.5; float w=max(glint?0.09:spiky?0.24:0.20,0.55*foot/size), h1=frac(q.y*517.3), h2=frac(q.y*1931.7);
  float body=(1-smoothstep(1-w,1+w,g))*(glint?1:lerp(0.80,1,h2)), halo=glint?0:0.15*(1-smoothstep(0.9,1.6,g));      // crystals have a darker heart and bleed a little into the glaze around them
  return float4((q.y<cover/(spiky?0.29:0.27)?1:0)*max(body,halo), glint?1:(1+0.42*(h1-0.5))*lerp(0.74,1.12,smoothstep(0.0,1.15,g))*(1+0.45*fr), saturate(g), h2); }
"""

# numbers about the bowl's shape are filled in where @NAME@ stands
MAIN = r"""
const float SL=@SL@, SS=@SS@, SB=@SB@, SM=@SM@;                       // lip, end, end of the solved flow, half-way down the outside (mm along the section)
float2 P=UV.xy*100, dx=0, dy=0;
#if PIXELSHADER
dx=ddx(UV.xy)*100; dy=ddy(UV.xy)*100;
#endif
bool fast=GetRayTracingQualitySwitch(), photo=GetPathTracingQualitySwitch(); float lod=fast?2.0:0.0;
float s=max(length(P),1e-2); float2 dir=P/s, prp=float2(-dir.y,dir.x); float3 p=Pos*10; float r=max(length(p.xy),0.6);
float a_=atan2(P.y,P.x)/6.2831853; float around=a_-floor(a_);
bool outer=s>SL; float sg=outer?-1:1, side=smoothstep(SL-0.5,SL+3.0,s);
float flip_=SS/s-1; float2 gx=outer?dx*flip_-dir*(flip_+1)*dot(dir,dx):dx, gy=outer?dy*flip_-dir*(flip_+1)*dot(dir,dy):dy;
float2 Q=outer?P*flip_:P; float kt=length(Q)/r;                        // flat map of the inside, or of the outside
// every glaze is a different pot: turn the specks and patterns by an angle that belongs to the glaze (none for Alex's own bowl)
float seed=frac(dot(Low.rgb-1,float3(3.17,5.71,1.93))+dot(High.rgb-1,float3(2.39,7.13,4.57))), sn_, cn_; sincos(6.2831853*seed,sn_,cn_); float2x2 turn=float2x2(cn_,-sn_,sn_,cn_);
float2 Qt=mul(turn,Q), hx=mul(turn,gx), hy=mul(turn,gy), shift=seed*float2(61,37);
float foot=max(max(length(gx),length(gy)),1e-4);

// ---- 1. how thick is the glaze here
float4 Ln=TLine.SampleLevel(BSM,float2(around,0.5),0), Fm=TForm.SampleLevel(BSM,float2(around,(0.5+s/SS*511)/512),0);
float up0=Ln.x-s;                                                      // mm above the lower edge of the glaze
float4 cg=BowlTex(TClay,Q+shift,gx,gy,0.01,lod), sk=BowlTex(TSkin,Q+shift,gx,gy,0.01,max(lod-1,0)); float pz=(cg.z-0.5)*8;      // pz: the fine grain, a bell curve
float patch=side*smoothstep(-1.3,1.3,Ln.z-up0+Ln.w+0.25*pz)*smoothstep(-0.3,0.3,Ln.z-0.6);
// the inside is glazed first and runs over the lip; the outside is glazed second and laps back over it, so the lip itself gets a little of both
float wi=1-smoothstep(SL+1.5,SL+6.0,s), wo=smoothstep(SL-2.5,SL+0.8,s), dips=1+1.58*TwoDips*smoothstep(0.02,0.98,Fm.w+0.07*pz);
float2 coat=float2(Coat,lerp(CoatOut,max(1.53*Coat,CoatOut),patch)), h2=0; float3 fl=0; float runs=0, up=up0, x0=1, w0=1;
for(int k=0;k<2;k++){ float wk=k?wo:wi; if(wk<=0) continue;
  float mc=k?CoatOut:Coat, melt=Melt*9*mc*mc, t_=log(1+melt); int i0=t_>3.9318?4:t_>2.9444?3:t_>1.9459?2:t_>1.0986?1:0; const float lg[6]={0.0,1.0986,1.9459,2.9444,3.9318,4.8752};
  float f_=saturate((t_-lg[i0])/(lg[i0+1]-lg[i0]));
  if(k){ runs=7.0*saturate(t_/4.9-0.30)*Ln.y*side; up=up0+runs; }       // runny glaze creeps below its line in drips
  float q=s<SM?s:SM+(s-SM)*(SB-SM)/(Ln.x-SM); float4 F=lerp(BowlFlow(TFilm,around,q/SS,i0),BowlFlow(TFilm,around,q/SS,i0+1),f_);
  float c_=coat[k]*(k?1:dips); h2[k]=c_*F.x*wk; fl+=float3(c_*F.zw,F.y)*wk; }
float h0=h2.x+h2.y; w0=clamp(1.7*h0+0.15,0.2,1.5); x0=saturate(up/w0); float e0=sqrt(saturate(1-(1-x0)*(1-x0)));
float h=h0*e0*exp(0.25*PepperS*pz-0.031*PepperS*PepperS); float2 gl=fl.xy*e0; if(up>0&&up<w0) gl.x-=h0*(1-x0)/max(e0,0.35)/w0;
if(StreakMix.a>0.01) fl.z*=clamp(1+0.55*(TStreaks.SampleLevel(BSM,float2((around+seed)*StreakTiles,0.37),1).g-0.5)*8,0.15,2.4);   // real runs are uneven: some go far, some hardly move
float s0=s-fl.z/max(wi+wo,1); float2 Q0=dir*(outer?SS-s0:s0);           // where this bit of glaze was before it ran
// (the coat is about 25 % uneven over the sandy clay, measured from the grain in Alex's photos: plain to see where thin or milky, invisible where thick and solid)

// ---- 2. the clay
float2 cs=(cg.xy-0.5)*1.6; cs=float2(dot(cs,dir)*sg,dot(cs,prp)*kt); float2 ks=float2(dot(sk.xy,dir)*sg,dot(sk.xy,prp)*kt);
float4 sp=TSpecks.SampleLevel(BSM,float2(outer?0.75:0.25,0.5)+Qt*float2(1.0/384,1.0/192),0); float rad=0.125*exp2(sp.z*4), on=sp.y<Amt/1.4?1:0, rag=pz*0.030;
float e1=(sp.x*4-Size)*rad+rag*1.6, e2=(sp.w*4-Size)*rad+rag*1.6, aa=0.5*foot;
float core=on*(1-smoothstep(-0.05-aa,0.05+aa,e2+0.10*rad)), fine=cg.w*saturate(Amt*1.2)*lerp(1,0.8+0.5*Size,0.5);
float3 clay=Clay.rgb*(1+0.045*Fm.z+0.050*pz);
float3 bare=lerp(clay*(1-0.75*fine),Iron.rgb*0.35,core);
clay*=(1+0.22*smoothstep(0.08,0.40,Clay.g))*(1+Pepper*clamp(pz,-3,2)); clay/=pow(1+pow(clay/0.95,8),0.125);                                                                  // the fine light and dark grain that shows up through the glaze

// ---- 3 and 4. colour of the glaze: it drifts, runs, and breaks to another colour where thin
float bunch=1;
#if PIXELSHADER
bunch=clamp(length(float2(ddx(s0),ddy(s0)))/max(length(float2(ddx(s),ddy(s))),1e-6),1,8);
#endif
float2 px=hx*bunch, py=hy*bunch, Q2=mul(turn,Q0), Q1=float2(Q2.x*0.80-Q2.y*0.60,Q2.x*0.60+Q2.y*0.80);
float4 f1=(BowlTex(TFields,Q2+float2(31,-17),px,py,PatRate*0.01,max(lod-1,0))-0.5)*8; float z=dot(f1,PatMix)+0.26*f1.y*PatMix.x*PatMix.x*(1-StreakMix.a), zb=dot((BowlTex(TFields,Q1+float2(5,43),px*1.23,py*1.23,PatRate*0.0123,max(lod-1,0))-0.5)*8,PatMix);
z=lerp(z,0.80*z+0.60*zb,saturate((PatMix.x+PatMix.z)*(1-PatMix.w)))*lerp(1,0.5,saturate((bunch-1.6)/2.5));
float zl=(BowlTex(TFields,Q2+float2(-71,23),px,py,PatRate*0.0021,max(lod-2,0)).x-0.5)*8, zq=0.60*saturate(PatMix.z+PatMix.w+0.12*PatMix.y); z=(z+zq*zl)/sqrt(1+zq*zq);      // crystals gather in some places and leave others bare
if(StreakMix.a>0.01){
  float2 c=float2((around+seed)*StreakTiles,s0*StreakTiles/415.0/PatStretch);
#if PIXELSHADER
  float2 cx=float2(dot(prp,dx)/(6.2831853*s)*StreakTiles,dot(dir,dx)*StreakTiles/415.0/PatStretch), cy=float2(dot(prp,dy)/(6.2831853*s)*StreakTiles,dot(dir,dy)*StreakTiles/415.0/PatStretch);
  float4 st=TStreaks.SampleGrad(BSM,c,cx,cy);
#else
  float4 st=TStreaks.SampleLevel(BSM,c,1);
#endif
  float zs=dot((st.rgb-0.5)*8,StreakMix.rgb), wl=StreakMix.a*(outer?1:smoothstep(47,60,s0)); z=(z*(1-wl)+zs*wl)/sqrt((1-wl)*(1-wl)+wl*wl); }
float u=1/(1+exp(-1.7*z*Crisp));
h*=(1+0.5*(u-0.5)*Mot*saturate(Melt/60))*(1+0.06*clamp(zl,-2,2)*saturate(seed*1000)); float drift=clamp(1+0.30*zl*(1-0.75*PatMix.y),0.45,1.35);      // no coat is perfectly even, and patterns are stronger in some places than in others
float bead=1; float2 bs=0;
if(Bead>0.01){ float k=0.034/Bead, st_=0.10/k*0.01*2; float b0=BowlTex(TCrackle,Q0,gx,gy,k,lod).z, bx=BowlTex(TCrackle,Q0+float2(st_,0),gx,gy,k,lod).z, by=BowlTex(TCrackle,Q0+float2(0,st_),gx,gy,k,lod).z; float cv=BowlTex(TCrackle,Q0,gx,gy,k,lod).w;
  bead=smoothstep(0.47,0.53,cv); float bh=Bead/3.4*0.85; bs=float2(bx-b0,by-b0)/st_*bh*saturate(h*4); bs=float2(dot(bs,dir)*sg,dot(bs,prp)*kt); h=h*bead*(0.55+1.1*b0*1.6); }
float thick=Break>0.001?smoothstep(0.55*Break,1.35*Break,h*(1+0.7*(u-0.5)*Mot)):1;
float ul=saturate((u-0.02)/0.48), uh=saturate((u-0.5)/0.48); ul=lerp(ul,ul*ul*(3-2*ul),0.4); uh=lerp(uh,uh*uh*(3-2*uh),0.4); float3 tint=u<0.5?lerp(Low.rgb,1,ul):lerp(1,High.rgb,uh);
float3 seen=lerp(Thin.rgb,Glaze.rgb*max(lerp(1,tint,Mot*drift),0.05),thick); float rough=Rough+(0.5-u)*0.10*Mot*saturate(Rough*6), S=max(Hide,0.02);
float patchy=0;
if(PatchOn>0.001){ float zp=(BowlTex(TFields,Q2+37,px,py,PatchRate*0.01,max(lod-1,0)).z-0.5)*8; zp=(zp+0.60*zl+0.16*pz)/1.18; float ps=PatchSoft*clamp(1+0.5*zb,0.6,2.2)+0.06; patchy=smoothstep(PatchAt-ps,PatchAt+ps,zp)*PatchOn; seen=lerp(seen,Patch.rgb,patchy); rough=lerp(rough,max(rough,PatchRough),patchy); }
seen=clamp(seen,0.003,0.93);
float3 K=BowlSoak(seen,S);
float3 rust=exp(-2*Toast*float3(0.23,1.00,7.90)*min(h,0.12)*exp(-max(h-0.12,0)/0.10));                // where the glaze is thin, air reaches the clay's iron during firing and toasts it golden (fitted to Alex's bowl)
float hk=1.15*max(coat.x*wi,coat.y*wo), over=max(h-hk,0)*clamp(0.75+0.40*zl,0.2,1.3), hc=min(h,hk)+over/(1+over/max(0.35*hk,1e-3));      // where glaze pools its colour deepens only so far: a thick pool holds more bubbles and undissolved bits
float3 R=BowlGlass(TLight,K,S,max(hc,1e-3),clamp(clay*rust,0.003,0.95)), A=R/0.9053;
// flecks run with the glaze; crystals grow while it cools, after it has stopped running, and need thick glaze, so there are none on the lip
float hid=smoothstep(0.02,0.12,h), gather=clamp(1+0.55*zl*(1-0.7*PatMix.y),0.15,2.2), grow=smoothstep(0.10,0.28,h)*smoothstep(0.5,4.5,abs(s-SL)), glit=0; float2 tilt=0, Qf=mul(turn,lerp(Q,Q0,saturate((Melt-6)/22)));
if(FA>0.001){ float4 k=BowlFlecks(TFlecks,TBlooms,FKind>0.5?Qt:Qf,hx,hy,foot,FKind,FS,FA*(FKind<1.5?gather:1),lod); float3 fc=Fleck.rgb*k.y;
  if(FKind>1.5&&FKind<2.5){ fc*=lerp(1,pow(max(Fleck.rgb,0.02)/max(Fleck.r,max(Fleck.g,Fleck.b)),0.7),smoothstep(0.50,0.95,k.z)); k.x*=1-0.45*(1-smoothstep(0.10,0.50,k.z)); }      // blooms: a stronger coloured rim, and the glaze showing through the middle
  float a=k.x*(FKind>0.5?grow:hid)*(FKind<1.5?0.94:0.88); A=lerp(A,saturate(fc),a); rough=lerp(rough,FKind>3.5?0.12:max(rough,FKind>1.5?0.20:0.12),a);
  if(FKind>3.5){ glit=a; tilt=(float2(k.w,frac(k.w*37.7))-0.5)*0.9*a; } }
if(F2A>0.001){ float4 k=BowlFlecks(TFlecks,TBlooms,(F2Kind>0.5?Qt:Qf).yx+51,hx.yx,hy.yx,foot,F2Kind,F2S,F2A*(F2Kind<1.5?gather:1),lod); float a=k.x*(F2Kind>0.5?grow:hid)*0.92; A=lerp(A,saturate(Fleck2.rgb*k.y),a); if(F2Kind>3.5){ glit=max(glit,a); tilt+=(float2(k.w,frac(k.w*37.7))-0.5)*0.9*a; } }
// iron specks melt up through the glaze: honey brown where thin, most with a dark heart; the smallest stay grey-black (colours measured on the real bowl)
float reach=saturate(rad*Size*2.6/(h*(0.35+S/14)+0.05)-0.15)*on, brown=smoothstep(0.15,0.30,rad*Size), hr=frac(sp.y*517.3), hq=frac(sp.y*1931.7);
float blot=1-smoothstep(-0.09-0.28*Bleed,0.06+0.30*Bleed+aa,e2), heart=1-smoothstep(-0.17,0.10+aa,e1);
float3 honey=lerp(float3(1.0,1.75,2.9),float3(1.7,2.3,2.8),hr); if(hq<0.12) honey=1.2;
A*=exp(-reach*(blot*lerp(1.25,honey,brown)+heart*float3(1.5,2.2,1.7)*brown));
A*=1-fine*float3(0.74,0.79,0.86)*saturate(0.55/(h*(0.4+S/12)+0.12)-0.25);
// crackle: fine cracks, closer together where the glaze is thin, darkened by tea and time
float2 ck=0; if(Crack>0.001){ float2 jig=(BowlTex(TFields,Qt,hx,hy,0.022,lod).xz-0.5)*8; float4 c=BowlTex(TCrackle,Qt+0.55*jig,hx*0.7,hy*0.7,0.01,lod); float wd=clamp(1.1+0.35*jig.x,0.75,2.0); float gap=lerp(2.0,4.5,saturate(h/0.8)); float ln=(c.y*24>gap?1:0)*(1-smoothstep(0.035*wd,0.11*wd+0.6*foot,c.x*0.8))*saturate(0.34*wd/(0.05+foot)); A*=1-Crack*ln*float3(0.80,0.92,0.99)*hid; }

// ---- 5. the two surfaces
float cover=smoothstep(0.004,0.035,h)*(Bead>0.01?bead:1); if(cover<0.01) cover=0;
float grit=exp(-h/0.17), rings=Rings/0.4;                               // thin glaze keeps the clay's grain, thick glaze levels it
float2 form=Fm.xy*rings, top=form+gl+ks*lerp(1,2.2,smoothstep(0.2,0.45,rough))+cs*(1.15*grit+0.10*smoothstep(0.18,0.42,rough))+bs+tilt, under=form+gl*0.5*cover+cs*lerp(1,0.28*exp(-0.35*S*h),cover);
float seen_=saturate(1.35-foot*1.6), lost=2*0.026*pow(1.15*grit,2)*(1-seen_*seen_);   // grain too small to see still blurs the shine
float3 n=normalize(N), tt=normalize(float3(-p.y,p.x,0)+float3(0,1e-5,0)), tsv=cross(tt,n);
float3 topN=normalize(n-tsv*top.x-tt*top.y), botN=normalize(n-tsv*under.x-tt*under.y);
rough=clamp(rough,0.03,0.75); float hz=smoothstep(0.075,0.46,rough), r1=rough<0.10?rough:lerp(0.10,0.24,saturate((rough-0.10)/0.36)); r1=lerp(r1,rough,smoothstep(0.42,0.56,rough));
r1=sqrt(sqrt(r1*r1*r1*r1+lost)); float r2=max(lerp(0.40,0.60,saturate((rough-0.08)/0.45)),r1);
float3 F0=0.045; float nv=saturate(abs(dot(normalize(V),topN)));
if(Metal>0.01){ float m=Metal*(0.65+0.7*u)*smoothstep(0.05,0.16,h); m=saturate(m); float3 mc=lerp(float3(0.22,0.215,0.21),saturate(Glaze.rgb/max(max(Glaze.r,Glaze.g),max(Glaze.b,0.02)))*0.56,0.85)*lerp(0.38,1,smoothstep(0.02,0.45,max(Glaze.r,max(Glaze.g,Glaze.b)))); F0=lerp(F0,mc,m); A*=1-0.75*m; }
if(Irid>0.01){ float nm=70+34*z+26*(h/0.45-1); F0=lerp(F0,BowlOilFilm(nv,clamp(nm,30,230))*0.85,Irid*smoothstep(-1.2,0.6,z)*smoothstep(0.05,0.16,h)); }
F0=lerp(F0,0.20,glit*0.8);
float bodyR=lerp(lerp(0.92,0.28,core*(1-cover)),0.92,cover); if(fast) bodyR=lerp(0.9,lerp(r1,r2,hz),cover);
OutTop=topN; OutUnder=botN; OutRough=float3(r1,r2,hz); OutShine=F0; OutCover=cover; OutBody=float2(bodyR,0.045*(1-cover)*(1-0.4*(1-core)));
float3 Aout=lerp(bare/0.98,A,cover); OutDepth=photo?cover*(0.06+0.30*Aout):0;
return clamp(Aout,0.002,0.97);
"""
