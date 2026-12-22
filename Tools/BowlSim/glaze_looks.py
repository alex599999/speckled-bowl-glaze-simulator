"""Works out how each glaze in the Glaze library should look in the simulator. Plain Python: writes glazes/glaze_looks.json (a few seconds).

IN   ../../Glaze library/glazes.json        what each maker says (finish, see-through or solid, effects, firing)
     glazes/photo_measurements.json         numbers read from the makers' photos (no pictures)
     glazes/style_notes.py                  what kind of pattern each glaze has, noted by eye from the makers' photos
     glazes/light_table.bin                 light followed through cloudy coloured glass over clay (made by surface/light_table.c)
OUT  glazes/glaze_looks.json                one set of simulator settings per glaze, plus how well supported it is

HOW  Colour: the same light table the bowl's material uses is fitted to every photo of the glaze we could measure: 1, 2 and 3 coats, and white,
     speckled, tan and dark clay. That gives two real properties: how strongly the glaze soaks up each colour, and how cloudy it is.
     Patterns, specks and crystals: kind and size by eye, strength and colours from the flat part of the maker's sample.
     ESTIMATES, not measurements: 0.18 mm fired thickness per brushed coat, runniness, shine and metal shine.
"""
import json, math, os, re, struct, sys, statistics as st
from functools import lru_cache
from multiprocessing import Pool
HERE=os.path.dirname(os.path.abspath(__file__)); G_=lambda *p:os.path.join(HERE,"glazes",*p)
LIB=json.load(open(os.path.join(HERE,"..","..","Glaze library","glazes.json"),encoding="utf-8")); MEAS=json.load(open(G_("photo_measurements.json"),encoding="utf-8"))
STYLE={}; exec(open(G_("style_notes.py"),encoding="utf-8").read(),STYLE); STYLE=STYLE["N"]; TABLE=struct.unpack("<9216f",open(G_("light_table.bin"),"rb").read())
lin=lambda v:(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
def rgb(h): return tuple(lin(int(h[i:i+2],16)/255) for i in (0,2,4))
cut=lambda s:[s[i:i+6] for i in range(0,len(s),6)]
cr=lambda v:max(v,1e-4)**(1/3)
def lab(c):
    r,g,b=c; f=lambda t:cr(t) if t>.008856 else 7.787*t+16/116
    x,y,z=f((.4124*r+.3576*g+.1805*b)/.9505),f(.2126*r+.7152*g+.0722*b),f((.0193*r+.1192*g+.9505*b)/1.089); return (116*y-16,500*(x-y),200*(y-z))
dE=lambda a,b:math.dist(lab(a),lab(b))
def smooth(a,b,x): t=min(max((x-a)/(b-a),0),1); return t*t*(3-2*t)
# ---- the glaze as cloudy coloured glass: exactly the sums in glaze_shader.py
@lru_cache(None)
def column(ts):
    u=min(max(ts/(ts+2)/.985,0),1)*47; x=min(int(u),46); a=u-x; return [[TABLE[(y*48+x)*4+k]*(1-a)+TABLE[(y*48+x+1)*4+k]*a for k in range(4)] for y in range(48)]
def soak(c,S): y=min(max(c/.955,.0035),.96); R=y/(.3918+.6082*y); return S*(1-R)**2/(2*R)
def glass(K,S,h,under):
    ta=K*.5*h; v=min(max(ta/(ta+.5)/.985,0),1)*47; y=min(int(v),46); b=v-y; c=column(round(S/.75*h,4)); p,q=c[y],c[y+1]; t=[p[k]*(1-b)+q[k]*b for k in range(4)]; return t[0]+t[1]*under*t[2]/(1-under*t[3])
RUST=(.23,1.00,7.90); TOAST=dict(porc=.1,white=.08,wsp=.7,tan=1.0,tandrip=1.0,dark=1.3,mine=1.0)      # iron in the clay toasts golden where the glaze is thin (fitted to the real bowl)
COAT=.18; FULL=3*COAT; SIM=.50                                       # mm fired: one coat, a maker's three-coat sample, and the simulator's starting thickness
PH=.96                                                               # a photo's white is a little brighter than the thing itself
seen=lambda p:tuple(min(x*PH,.93) for x in p)
clays=dict(mine=(.521,.434,.361),white=(.76,.70,.63),porc=(.88,.86,.79))                  # bare clay: the bowl's own (measured), and white test clay and porcelain (set so that the makers' clear glazes come out right)
def clay_(k,h,i):                                                     # what lies under the glaze
    c=clays[k]; x=c[i]*(1+.22*smooth(.08,.40,c[1])); x/=(1+(x/.95)**8)**.125; w=min(h,.12)*math.exp(-max(h-.12,0)/.10); return min(max(x*math.exp(-2*TOAST[k]*RUST[i]*w),.003),.95)
def ch(c,S,h,k,i): return glass(soak(c,S),S,h,clay_(k,h,i))            # one colour channel as the bowl shows it
def shown(c,S,h,k): return tuple(ch(c[i],S,h,k,i) for i in range(3))
chroma=lambda c:math.hypot(*lab(c)[1:])
def washed(s,eff):                                                    # a reflection, not the glaze: a band as long as the whole patch, or pale grey patches on a darker glaze
    m,h=rgb(s[1]),rgb(s[3]); return (max(s[6],s[7])>=120 and s[4]>7) or (lab(h)[0]-lab(m)[0]>20 and chroma(h)<max(chroma(m),9) and not eff&{"Mottled","Crystals","Speckled"})
def id2(g): return re.sub(r"\D","",g["id"])
may={}
for k,v in MEAS["mayco"].items(): may.setdefault(v["i"],{}).setdefault(v["t"],v)
for t in ("tan","wsp","dark"):
    c=[rgb(cut(v[t]["r"])[13]) for v in may.values() if t in v]; clays[t]=seen([st.median(x[i] for x in c) for i in range(3)])
BG=[st.median(rgb(v[t]["bg"])[i] for v in may.values() for t in ("tan","wsp","dark") if t in v) for i in range(3)]
clays["tandrip"]=clays["tan"]
SGRID=[.05,.1,.2,.35,.6,1,1.6,2.5,4,6,9,13,18]; CG=[.0035*(265**(i/45)) for i in range(46)]
def chan(obs,S,i):                                                    # best glaze colour in one channel for these photos
    def err(c): return sum(w*(cr(ch(c,S,h,k,i))-cr(p[i]))**2 for k,h,p,w in obs)
    e=[err(c) for c in CG]; j=e.index(min(e)); lo,hi=CG[max(j-1,0)],CG[min(j+1,len(CG)-1)]
    for _ in range(12):
        a,b=lo+(hi-lo)*.382,lo+(hi-lo)*.618
        if err(a)<err(b): hi=b
        else: lo=a
    return (lo+hi)/2,err((lo+hi)/2)
def solve(obs,S): return tuple(chan(obs,S,i)[0] for i in range(3))
lum=lambda c:.2126*c[0]+.7152*c[1]+.0722*c[2]
def expose(t,v): return min(max(math.sqrt(lum(BG)/max(lum(rgb(v["bg"])),.05)*lum(clays[t])/PH/max(lum(rgb(cut(v["r"])[13])),.02)),.85),1.18)
def clear_view(v,glossy):                                             # curved shiny tiles mirror a lamp in their lower half: read them higher up instead
    a=rgb(v["s"][1])
    if glossy:
        b=sorted((rgb(x) for x in cut(v["r"])[5:8]),key=lambda c:lab(c)[0])[1]
        if lab(b)[0]<lab(a)[0]-6: a=b
    return a
def fit(obs,S0,strong):                                              # obs: (clay name, mm, colour, weight)
    best=None
    for S in SGRID:
        tot=(.00035 if strong else .00012)*math.log(S/S0)**2; col=[]
        for i in range(3): c,e=chan(obs,S,i); col.append(c); tot+=e
        if best is None or tot<best[0]: best=(tot,S,tuple(col))
    return best[2],best[1]
def family(c):                                                        # colour group for the few glazes the library could not sample
    L,a,b=lab(c); C=math.hypot(a,b); h=math.degrees(math.atan2(b,a))%360
    if C<9: return "Black" if L<25 else "White and cream" if L>78 else "Grey"
    if L<18: return "Black"
    if L>78 and C<24: return "White and cream"
    if h<25 or h>=345: return "Red" if C>40 and L<55 else "Pink and purple"
    if h<100: return "Brown and tan" if L<62 or C<35 else "Orange" if h<72 else "Yellow"
    return "Green" if h<195 else "Blue" if h<295 else "Pink and purple"
METAL=re.compile(r"pallad|bronze|copper|gold|gunmetal|steel|brass|pewter|silver|metal|satur|iron lust|platin",re.I)
def zcut(cover):                                                      # height on a bell curve above which a share "cover" lies
    lo,hi=-4.0,4.0
    for _ in range(40):
        m=(lo+hi)/2
        if .5*math.erfc(m/math.sqrt(2))>cover: lo=m
        else: hi=m
    return lo
def unmirror(p,m):                                                    # a metallic glaze is mostly a coloured mirror (see glaze_shader.py): what is left for the dark glass beneath, in the same hue
    q=max(max(p),.02); lo_,hi_=.002,.66
    for _ in range(24):                                              # a darker metal is also a duller mirror
        g=(lo_+hi_)/2; b=.24*m*.55*(.38+.62*smooth(.02,.45,g)); lo_,hi_=(g,hi_) if b+g*(1-.75*m)<q else (lo_,g)
    k=max(g,.10*min(q,.5))/q; return tuple(min(max(x*k,.004),.93) for x in p)
def look(g):
    """one glaze's settings. Colours corrected by eye do not change how well supported it is: that, and the colour to check against, still come from the measured photos"""
    sty=STYLE.get(g["id"],{}); r=look_(g,sty)
    if "base" in sty or "thin" in sty:
        e=look_(g,{k:v for k,v in sty.items() if k not in ("base","thin","clay")})
        for k in ("grade","tags","target"): r[k]=e[k]
        r["why"]=e["why"]+(" Main colour adjusted by eye." if "base" in sty else ""); r["fit"]=round(dE(r["chip"],e["target"]),1)
    return r
def look_(g,sty):
    m=g["maker"]; fin,eff,op=set(g["finish"]),set(g["effects"]),g["opacity"]; obs=[]; pat=None; notes=[]; coats=None; kind=sty.get("f","P")
    celadon="Celadon" in g["range"]; flux="Flux" in g["range"]; named_metal="Metallic or iridescent" in eff and METAL.search(g["name"])
    metal=sty.get("metal",.65 if named_metal else .0); irid=sty.get("irid",.30 if "Metallic or iridescent" in eff and not metal else 0)
    S0={"Opaque":11,"Semi-opaque":4,"Transparent":.15,"Varies with thickness":3}.get(op) or (.35 if celadon else 11 if g["range"]=="Satin Matte" else 5)
    if m=="Mayco":
        d=may[id2(g)]; pat=d["chip"]["s"]; c0=rgb(pat[1]); c1=rgb(cut(d["chip"]["q"])[2])
        obs.append(("white",FULL,seen(c1 if washed(pat,eff) and "Metallic or iridescent" in eff and lab(c1)[0]<lab(c0)[0]-12 else c0),1.0))
        for t,w in (("wsp",2),("tan",1.4),("dark",1),("tandrip",1.4)):   # the white speckled clay (wsp) is almost exactly the colour of the bowl's own clay
            if t in d and d[t]["s"]:
                c=clear_view(d[t],not fin or "Gloss" in fin or lab(rgb(d[t]["s"][1]))[0]<45) if "r" in d[t] else rgb(d[t]["s"][1]); c=tuple(x*expose(t,d[t]) for x in c) if "bg" in d[t] else c; obs.append((t,FULL,seen(c),w))
        cs=d.get("coats") or d.get("coats5")
        if cs and "Raised texture" not in fin:
            c3,c4=[[rgb(x) for x in cut(z)] for z in cs["l"]]; four=any("1 to 4" in (p["note"] or "") for p in g["photos"]); coats=(c4[0],c4[1],c4[2]) if four else tuple(c3)
        has_tan="tan" in d or "tandrip" in d or "wsp" in d
    else:
        P=[(k,v) for k,v in MEAS["others"].items() if k.split("|")[0]==g["id"]]; tiles=[v for _,v in P if v["k"] in "of" and v["s"]]; ct=[v for _,v in P if v["k"] in ("pc","t","b") and len([c for c in v["c"] if c])>=3]
        if m=="BOTZ" and len(tiles)>1:                                   # prefer the sample fired hottest: stoneware, like the bowl
            tm=[int((re.search(r"(1\d\d0)",g["photos"][int(k.split("|")[1])]["url"].split("/")[-1].replace("_9","_")) or [0,0])[1]) for k,v in P if v["k"] in "of" and v["s"]]; tiles=[tiles[tm.index(max(tm))]] if max(tm) else tiles
        pat=tiles[0]["s"] if tiles else ct[0]["c"][2]
        if ct:
            v=ct[0]; c=[x for x in v["c"] if x][:3]; coats=tuple(rgb(x[1]) for x in c)
            if v["k"]!="b": pat=c[2]
        if celadon and tiles and tiles[0]["k"]=="o":                    # carved sample: light where the glaze is thin, dark where it pools
            q=[seen(rgb(x)) for x in cut(tiles[0]["q"])]; obs=min(([("porc",a,q[4],.5),("porc",.40,q[2],1),("porc",b,q[0],.8)] for a in (.08,.14,.20,.27) for b in (.7,.9,1.1,1.5)),key=lambda o:sum(dE(shown(solve(o,.35),.35,h,k),p) for k,h,p,w in o))
        elif tiles: obs.append(("white",FULL,seen(rgb(tiles[0]["s"][1])),1.0 if not coats else .5))
        has_tan=False
    if coats and m=="BOTZ" and tiles and lab(rgb(tiles[0]["s"][1]))[0]<20: obs=[]      # nearly black in the photo: the strip shows its colour better
    elif coats and m=="BOTZ" and tiles:
        t0=rgb(tiles[0]["s"][1]); coats=tuple(tuple(min(max(x*min(max(t/max(z,.004),.3),2.5),.004),.95) for x,t,z in zip(c,t0,coats[2])) for c in coats)
    if coats: coats=tuple(seen(c) for c in coats)
    if coats and "Metallic or iridescent" in eff and lab(coats[2])[0]<20: obs=[x for x in obs if lab(x[2])[0]<lab(coats[2])[0]+18]
    if coats:                                                         # flat coat-test tiles are the most like a bowl's surface, so they count most
        if m=="AMACO": obs=[(k,h,p,1.6) for k,h,p,w in obs]             # label tile and coat test count the same
        obs+=[("white",2*COAT,coats[1],.5),("white",FULL,coats[2],1.6)]
    # two photos of the same thing that plainly disagree: averaging them would give a muddy colour that matches neither
    ends=None; F=[x for x in obs if x[0]=="white" and x[1]==FULL]
    if len(F)>1:
        a,b=max(((x,y) for x in F for y in F),key=lambda t:dE(t[0][2],t[1][2]))
        if dE(a[2],b[2])>13:
            if kind in "LRSC" or "Mottled" in eff: ends=sorted((a[2],b[2]),key=lum)      # the pattern runs between the two
            else:
                ref_=seen(rgb(g["hex"].strip("#"))) if g.get("hex") else a[2]; far_=max((a,b),key=lambda x:lum(x[2]) if metal>.2 else dE(x[2],ref_)); obs=[x for x in obs if x is not far_]
                if coats and far_[2]==coats[2]: obs=[x for x in obs if x[1]!=2*COAT]; coats=None
    if "base" in sty:
        obs=[("wsp" if sty.get("clay","tan")=="tan" and has_tan else "white",FULL,seen(rgb(sty["base"])),1.6)]; ends=None; coats=None if "thin" in sty else coats
    photo_on=[x for x in obs]                                          # what the photos show, before taking off any mirror shine
    if metal>.2: obs=[(k,h,unmirror(p,metal),w) for k,h,p,w in obs]; coats=tuple(unmirror(c,metal) for c in coats) if coats else None
    shared,S=fit(obs,S0,bool(op)); by={}
    if metal>.2: S=max(S,6)
    tan=[x for x in obs if x[0] in ("tan","tandrip","wsp")]
    if tan:                                                           # the match on tan clay comes first: hide the clay more if that is what it takes
        tries=[(max(st.mean(dE(shown(solve(tan,x),x,h,k),p) for k,h,p,w in tan),4.5)+.35*math.log(x/S)+1.5*sum(c>.9 for c in solve(tan,x)),x) for x in SGRID if x>=S]
        S=min(tries)[1]
    big=lambda x:x[1]>.45
    for name,ks in (("white",("white","porc")),("tan",("wsp","tan","tandrip")),("dark",("dark",))):
        o=[x for x in obs if x[0] in ks and (big(x) or (name=="white" and not any(big(y) for y in obs)) or celadon)]; by[name]=solve(o,S) if o else None
    col=by["tan"] or (shared if celadon else by["white"]) or shared; wcol=by["white"] or shared; dcol=by["dark"] or (col if S>3 else shared)
    use=[x for x in obs if x[0] in (("wsp","tan","tandrip") if by["tan"] else ("white","porc")) and (big(x) or celadon)] or obs
    res=st.mean(dE(shown(col,S,h,k),p) for k,h,p,w in use)
    spread=max([dE(x[2],y[2]) for x in obs for y in obs if x[0]==y[0] and x[1]==y[1]] or [0])
    # colour where the glaze is thin: one coat against three
    brk=0; thinc=None
    if coats:
        if dE(shown(wcol,S,COAT,"white"),coats[0])>7:
            tc=solve([("white",COAT,coats[0],1)],S); e=[]
            for B in (.16,.20,.25,.30,.36):
                t=smooth(.55*B,1.35*B,2*COAT); e.append((dE(shown(tuple(a+(b-a)*t for a,b in zip(tc,wcol)),S,2*COAT,"white"),coats[1]),B))
            brk=min(e)[1]; thinc=tc
    elif "Breaks over texture" in eff or flux:                                # no coat test: use the maker's textured area; the warmer end is taken as thin
        q=[seen(rgb(x)) for x in cut((may[id2(g)]["chip"] if m=="Mayco" else tiles[0])["q"])]; base=seen(rgb(pat[1])); t=max((q[0],q[4]),key=lambda c:lab(c)[2]-lab(base)[2]-.15*abs(lab(c)[0]-lab(base)[0]))
        if dE(t,base)>9: thinc=solve([("white",COAT,t,1)],S); brk=.24
    if "thin" in sty:
        brk=sty.get("brk",.26) if sty["thin"] else 0; thinc=solve([("white",COAT,seen(rgb(sty["thin"])),1)],S) if sty["thin"] else None
    twhite=tdark=thinc
    if thinc and by["dark"]: tdark=tuple(min(max(t*min(max(c/w,.55),1.6),.004),.93) for t,c,w in zip(thinc,dcol,wcol))
    if thinc and by["tan"]:                                           # on tan clay the thin colour shifts with the rest of the glaze
        thinc=tuple(min(max(t*min(max(math.sqrt(c/w),.6),1.4),.004),.93) for t,c,w in zip(thinc,col,wcol))
        if dE(thinc,col)<6: brk=0
    if not brk: thinc,twhite,tdark=col,wcol,dcol
    else:
        def cap(t,c): k=min(1,(1.45*lum(c)+.05)/max(lum(t),1e-4)); return tuple(max(x*k,.004) for x in t)
        if not sty.get("thin"): thinc,twhite,tdark=cap(thinc,col),cap(twhite,wcol),cap(tdark,dcol)
    # ---- pattern. Strength and colours: from the tan-clay sample when there is one, because some glazes look quite different on white. Kind and size: noted by eye
    carved=m!="Mayco" and tiles and tiles[0]["k"]=="o" and pat is tiles[0]["s"]; pclay="white"
    if m=="Mayco":
        t=next((t for t in ("tan","tandrip") if t in d and d[t]["s"] and not washed(d[t]["s"],eff)),None)
        flat=next((d[k]["s"][0] for k in ("coats","coats5") if k in d and d[k]["s"] and d[k]["s"][0] and not washed(d[k]["s"][0],eff)),None)
        if t: pat=d[t]["s"]; pclay="tan"
        elif flat and "Raised texture" not in fin: pat=flat
        elif any(t in d and d[t]["s"] for t in ("wsp","tan")):         # curved sample with bare clay in the way: use only its main and dark colours
            q=next(d[t]["s"] for t in ("wsp","tan") if t in d and d[t]["s"]); pat=[0,q[1],q[2],q[1],8,4.5 if eff else 1.5,20,30,0,0]; pclay="tan"
        elif washed(pat,eff):                                          # only a washed-out chip: take the pattern from its textured half, gently
            q=cut(d["chip"]["q"]); pat=[0,q[2],q[1],q[3],10,6 if eff&{"Mottled","Crystals","Runs or moves"} else 1.5,40,60,0,0]
    med,lo,hi=[seen(rgb(pat[i])) for i in (1,2,3)]; sd,rs=max(pat[4],.1),pat[5]; keep=min(rs/sd,1); mott=min(max((rs-1.6)/max(rs,1)*1.15,0),1)
    L0=lab(med)[0]; shiny="Gloss" in fin or not fin
    if flux and "Mottled" not in eff and not carved: mott*=.6           # the rippled tiles of this range carry light and shade
    if max(pat[6],pat[7])>=120 and kind in "PGM": mott*=.4
    if m=="Mayco" and pat is may[id2(g)]["chip"]["s"]: mott*=0 if not eff else .4 if eff=={"Breaks over texture"} else 1      # a pressed chip shows light and shade even when the glaze is plain
    if shiny and L0<22 and chroma(hi)<chroma(med)+4 and "hi" not in sty: mott*=.35 if kind in "PG" else .75
    if carved and kind in "PGM" and "amt" not in sty: mott*=.4                                # shading of the carved shape, not a pattern
    if kind in "LRSC": mott=max(mott,.70)
    elif kind in "GM": mott=min(max(mott,.35),.9)
    else: mott=min(mott,.15)
    mott*=sty.get("amt",0 if celadon else 1); par=lambda c:solve([(pclay,FULL,unmirror(c,metal) if metal>.2 else c,1)],S); base=par(med)
    def rat(c,k=1):                                                     # pattern colours are kept as multiples of the glaze colour
        q=par(c); return tuple(min(max(1+(q[i]/max(base[i],.004)-1)*k,.12),6) for i in range(3))
    ref=d["chip"]["s"] if m=="Mayco" and d["chip"]["s"] else pat; wbase=solve([("white",FULL,seen(rgb(sty.get("base") or ref[1])),1)],S)
    def byeye(h):
        q=solve([("white",FULL,seen(rgb(h)),1)],S); return tuple(min(max(1+(q[i]/max(wbase[i],.004)-1)*sty.get("eye",.7),.15),5) for i in range(3))
    far=lambda c,h:byeye(h) if h else rat(c,max(keep,.55 if kind in "LRSC" else 0))
    low,high=far(lo,sty.get("lo")),far(hi,sty.get("hi"))
    # crystals and patches noted by eye are drawn on their own, so they must not also colour the soft pattern under them (or they count twice and the bowl comes out too light or too dark)
    drawn=[(rgb(sty[k][0]),sty[k][-1]) for k in ("b","r","s","k","k2","g","patch") if k in sty]; drawn=[(c,v) for c,v in drawn if v>=.04]
    if drawn and not ends:
        up,dn=max(lab(hi)[0]-L0,0),max(L0-lab(lo)[0],0)
        if any(lab(c)[0]>L0+6 for c,v in drawn) and "hi" not in sty and up>1.1*dn+3: k_=(1.1*dn+3)/up; high=tuple(1+(x-1)*k_*.8 for x in high)
        if any(lab(c)[0]<L0-6 for c,v in drawn) and "lo" not in sty and dn>1.1*up+3: k_=(1.1*up+3)/dn; low=tuple(1+(x-1)*k_*.8 for x in low)
    if ends: low,high=[tuple(min(max(x/max(y,.004),.12),6) for x,y in zip(solve([("white",FULL,unmirror(c,metal) if metal>.2 else c,1)],S),wcol)) for c in ends]; mott=max(mott,.8*sty.get("amt",1)); res=min(res,dE(*ends)/2)*.5
    if "patch" in sty: low,high=tuple(min(max(x,.70),1.1) for x in low),tuple(max(min(x,1.40),.9) for x in high)
    if dE(lo,hi)<7 and kind in "LRSC" and not ("lo" in sty or "hi" in sty): low=tuple(x*.80 for x in low); high=tuple(x*1.15 for x in high)      # noted by eye but too soft to measure: keep it gentle
    mm=sty.get("mm",4.0); mix=[0,0,0,0]; smix=[0,0,0,0]; rate=1; tiles_=4; crisp=1.0
    if kind=="G": mix=[.12,.993,0,0]; rate=.85/max(mm,.75)      # finer grain than this cannot be seen on a whole bowl
    elif kind in "PMC": mix=[1,0,0,0]; rate=4/mm if kind!="P" else .6; crisp=.75 if kind=="C" else 1.0
    elif kind=="L": mix=[0,0,1,0]; rate=4/mm; crisp=1.5 if sty.get("soft") else 2.6
    elif kind=="R": mix=[0,0,0,1]; rate=2.6/mm; crisp=1.35
    elif kind=="S":
        mix=[.75,.20,.63,0]; rate=4/(1.25*max(mm,1.2)); tiles_=max(1,round(4*3.4/max(mm,1.5))); smix=[.25,.90,.36,sty.get("thread",.22)]; crisp=1.5 if sty.get("crisp") else 1.0
    if sty.get("also")=="R": mix=[0,0,0,1]; rate=2.6/2.0
    if sty.get("also")=="C": mix=[1,0,0,0]; rate=4/6.0; crisp=1.0
    if sty.get("also")=="S": smix=[.25,.90,.36,.25]
    patch=dict(on=0,at=1,soft=.1,rate=1,rough=.1,col=(.3,.3,.3))
    if "patch" in sty:
        h,cv=sty["patch"]; soft=sty.get("soft",0); patch=dict(on=1,at=zcut(cv),soft=.10+.9*soft,rate=4/sty.get("pmm",mm),rough=sty.get("prough",.10),col=par(seen(rgb(h))))
        if kind=="L" and not sty.get("also"): mix=[1,0,0,0]; rate=4/3.0; crisp=1.0; mott=min(mott,.35)
    # ---- flecks: (kind, radius in mm, share covered, colour)
    fl=[]; named=bool(eff&{"Speckled","Crystals"}) or bool(re.search("speck|granit",g["name"],re.I)); q_=lambda h:seen(rgb(h))
    if "b" in sty: h,r,cv=sty["b"]; fl.append((2,r,cv,q_(h)))
    if "r" in sty: h,r,cv=sty["r"]; fl.append((3,r/2,cv,q_(h)))
    if "s" in sty: h,r,cv=sty["s"]; fl.append((1,r/2,cv,q_(h)))
    if "k" in sty: h,r,cv=sty["k"]; fl.append((1 if sty.get("shape")=="s" else 0,r/2,cv,q_(h)))
    if "k2" in sty: h,r,cv=sty["k2"]; fl.append((0,r/2,cv,q_(h)))
    if "g" in sty: h,cv=sty["g"]; fl.append((4,.11,cv,q_(h)))
    if "dots" in sty: fl=[(0,.30,.022,q_(h)) for h in sty["dots"]]
    if not fl and named:                                                # not noted by eye: use what was measured
        w=85.0 if m=="Mayco" else 60.0
        for f in (pat[8],pat[9]):
            if f and f[1]>=4 and f[0]>=.35 and not carved and dE(rgb(f[3]),rgb(pat[1]))>=8: fl.append((0,min(max(f[2]/1000*w*.85,.12),1.2),min(max(f[0]/100*1.25,.004),.30),seen(rgb(f[3]))))
    fl=(fl[:2]+[None,None])[:2]; tup=lambda q:q if q else (0,.3,0,(.1,.1,.1)); A,B=tup(fl[0]),tup(fl[1])
    bead=4.0 if "Raised texture" in fin else 0
    if bead: brk=0; mott=.10; A=B=tup(None); S=max(S,9); patch["on"]=0; col=solve([("white",FULL,seen(rgb(sty.get("base") or (pat[1] if dE(rgb(pat[1]),(.8,.8,.8))>25 or "460" in g["id"] else pat[2]))),1)],S); thinc=wcol=dcol=twhite=tdark=col
    f=frozenset(fin); rough={frozenset(["Gloss"]):.06,frozenset(["Gloss","Satin"]):.15,frozenset(["Satin"]):.24,frozenset(["Satin","Matte"]):.33,frozenset(["Matte"]):.45,frozenset(["Gloss","Matte"]):.22,frozenset(["Gloss","Satin","Matte"]):.22}.get(f)
    if m=="Mayco" and fin>={"Gloss","Matte"}: rough=.09 if max([v["s"][0] for t,v in may[id2(g)].items() if t in ("chip","wsp","tan","dark") and v["s"]]+[0])>.6 else .30
    if rough is None: rough=.12 if bead else .33 if g["range"]=="Satin Matte" else .06 if celadon or pat[0]>1 else .10 if g["range"]!="PRO" else .08
    if metal>.5: rough=max(rough,.18)
    rough=sty.get("rough",rough)
    runs="Runs or moves" in eff; melt=(27 if flux else 17 if rough<.2 else 10) if runs else (4 if rough<.2 else 1.5)
    if kind=="S": melt=max(melt,24)
    melt=sty.get("melt",melt)
    # how well supported
    n=len([p for p in g["photos"] if not p["shared"]]); tan_seen=has_tan or any("Tan speckled" in (p["clay"] or "") for p in g["photos"])
    grade=3 if has_tan else 2 if coats or (m=="Mayco") or n>=3 or tan_seen else 1
    if res>11 and grade>1: grade-=1; notes.append("photos disagree")
    elif spread>16 and not has_tan and grade>1: notes.append("photos disagree")
    small=lambda s:s[0].lower()+s[1:] if s else s
    a=", ".join([ {"Gloss":"gloss","Satin":"satin","Matte":"matt","Raised texture":"raised beads"}[x] for x in g["finish"]]+([small(op)] if op else [])) or "finish not stated"
    say={"Runs or moves":"runs","Breaks over texture":"changes colour over edges","Mottled":"mottled","Crystals":"crystals","Speckled":"speckled","Metallic or iridescent":"metallic or iridescent","Crackle":"crackle"}
    b=", ".join(say[e] for e in g["effects"])
    about=(a[0].upper()+a[1:])+("; "+b if b else "")+". "+g["temp"].replace("Mid to high fire; see the maker's page","Firing range on the maker's page")+"."
    if g["food"]: about+=" "+g["food"]+"."
    why={3:"Well supported: matched to the maker's photo on speckled clay like yours.",2:"Fair: matched to the maker's photos, but not on clay like yours.",1:"Rough guess: only one sample tile, clay not stated." if not notes else "Rough guess: the maker's photos differ a lot from each other."}[grade]
    if notes: why+=" The photos vary a lot." if grade>1 else ""
    on=shown(col,S,SIM,"mine"); fam=g["family"] if g["family"]!="Not sampled" else family(on)
    if metal>.2: on=tuple(x*(1-.65*metal)+.05*metal for x in on)
    tags=[m,fam,{3:"Well supported",2:"Fair",1:"Rough guess"}[grade],{None:"Food use not stated","M":"Maker says fine for tableware","N":"Not for food surfaces"}[g["food"] and g["food"][0]]]
    tags+=[{"Gloss":"Gloss","Satin":"Satin","Matte":"Matt","Raised texture":"Raised beads"}[x] for x in g["finish"]] or ["Finish not stated"]
    tags+=[{"Runs or moves":"Runs","Breaks over texture":"Changes over edges","Metallic or iridescent":"Metallic"}.get(e,e) for e in g["effects"]]
    tgt=next((p for k,h,p,w in photo_on if k=="wsp"),None) or next((p for k,h,p,w in photo_on if k in("tan","tandrip")),None)
    return row(id=g["id"],maker=m,range=g["range"],label=g["name"],family=fam,tags=tags,about=about,why=why,grade=grade,cols=(col,wcol,dcol,thinc,twhite,tdark),low=low,high=high,chip=on,break_at=brk,mottle=mott,rate=rate,crisp=crisp,tiles=tiles_,stretch=1.4 if flux else 1,
      patch=patch,mix=mix,smix=smix,hide=S,rough=rough,melt=melt,A=A,B=B,bead=bead,crackle=.92 if "Crackle" in eff else 0,metal=metal if metal>.2 else 0,rainbow=irid,fit=res,target=tgt or shown(col,S,FULL,"mine"))
def row(id,maker,range,label,family,tags,about,why,grade,cols,low,high,chip,hide,rough,melt,break_at=0,mottle=0,rate=1,crisp=1,tiles=4,stretch=1,patch=None,mix=(1,0,0,0),smix=(0,0,0,0),A=None,B=None,bead=0,crackle=0,metal=0,rainbow=0,fit=0,target=None,inside=SIM,outside=SIM,dips=0,pepper=1,bleed=.4):
    z=lambda c:[round(min(max(x,.0035),.93),4) for x in c]; A,B=[q or (0,.3,0,(.1,.1,.1)) for q in (A,B)]; p=patch or dict(on=0,at=1,soft=.1,rate=1,rough=.1,col=(.3,.3,.3)); k=dict(zip(("glaze","glaze_white","glaze_dark","thin","thin_white","thin_dark"),map(z,cols)))
    return dict(id=id,maker=maker,range=range,label=label,family=family,tags=tags,about=about,why=why,grade=grade,**k,low=[round(x,3) for x in low],high=[round(x,3) for x in high],chip=z(chip),fleck=z(A[3]),fleck2=z(B[3]),patch=z(p["col"]),mix=[round(x,3) for x in mix],smix=[round(x,3) for x in smix],
      break_at=round(break_at,3),mottle=round(mottle,2),rate=round(rate,3),crisp=round(crisp,2),tiles=tiles,stretch=stretch,patch_on=p["on"],patch_at=round(p["at"],3),patch_soft=round(p["soft"],2),patch_rate=round(p["rate"],3),patch_rough=round(p["rough"],2),
      fleck_kind=A[0],fleck_size=round(A[1],3),fleck_amount=round(A[2],3),fleck2_kind=B[0],fleck2_size=round(B[1],3),fleck2_amount=round(B[2],3),hide=hide,rough=rough,melt=melt,bleed=bleed,inside=inside,outside=outside,dips=dips,pepper=pepper,bead=bead,crackle=crackle,metal=round(metal,2),rainbow=round(rainbow,2),fit=round(fit,1),target=[round(x,4) for x in target])
MC=(.86,.83,.79); P0=(.725,.708,.691)
EXTRA=row("SW-002","Mayco","Stoneware","Matte Clear","Clear",["Mayco","Clear","Rough guess","Food use not stated","Matt"],"Matt; clear, so your clay shows through. Cone 5 to 10 (about 1186 to 1285 °C).","Rough guess: not in the glaze library, set by hand from the maker's description.",1,(MC,)*6,(1,1,1),(1,1,1),shown(MC,.6,.35,"mine"),.6,.42,2,target=shown(MC,.6,.35,"mine"),inside=.35,outside=.35)
MY_BOWL=row("my-bowl","Your bowl","","As photographed","",[],"Matched to your photos of the real bowl. Its actual glaze is unknown.","",0,(P0,)*6,(1,1,1),(1,1,1),shown(P0,6.95,.349,"mine"),6.95,.06,20,target=shown(P0,6.95,.349,"mine"),inside=.349,outside=.151,dips=1)
if __name__=="__main__":
    L=sorted(LIB,key=lambda g:(["Mayco","AMACO","BOTZ"].index(g["maker"]),re.sub(r"\d+","",g["id"]),int(id2(g))))
    with Pool(8) as p: rows=p.map(look,L,chunksize=6)
    out=[MY_BOWL,EXTRA]+rows
    json.dump(out,open(G_("glaze_looks.json"),"w",encoding="utf-8"),separators=(",",":"),ensure_ascii=False)
    G=out[1:]; print(len(G),"glazes; well supported / fair / rough:",[sum(g["grade"]==i for g in G) for i in (3,2,1)],"median colour miss (dE)",st.median(g["fit"] for g in G),"worst",sorted(((g["fit"],g["id"]) for g in G),reverse=True)[:8])
    print("clays",{k:[round(x,2) for x in v] for k,v in clays.items()})
    print("with: pattern",sum(g["mottle"]>.25 for g in G),"flecks",sum(g["fleck_amount"]>0 for g in G),"two kinds",sum(g["fleck2_amount"]>0 for g in G),"thin colour",sum(g["break_at"]>0 for g in G),"patches",sum(g["patch_on"]>0 for g in G),"streaks",sum(g["smix"][3]>0 for g in G),"beads",sum(g["bead"]>0 for g in G),"crackle",sum(g["crackle"]>0 for g in G),"metal",sum(g["metal"]>0 for g in G),"rainbow",sum(g["rainbow"]>0 for g in G))
    from collections import Counter; print("cloudiness",sorted(Counter(g["hide"] for g in G).items()))
