"""Works out how each glaze in the Glaze library should look in the simulator. Plain Python: writes glazes/glaze_looks.json.

IN   ../../Glaze library/glazes.json        what each maker says (finish, see-through or solid, effects, firing)
     glazes/photo_measurements.json         numbers read from the makers' photos (no pictures)
OUT  glazes/glaze_looks.json                one set of simulator settings per glaze, plus how well supported it is

HOW  Colour: a Kubelka-Munk layer (the same sums as the bowl's material) is fitted to every photo of the glaze we could measure:
     1, 2 and 3 coats, and white, speckled, tan and dark clay. That gives the glaze's own colour and how strongly it hides the clay.
     Patterns, specks and crystals: size, amount and colours come from the flat part of the maker's sample.
     ESTIMATES, not measurements: 0.15 mm fired thickness per coat, the real size of each sample tile, runniness, shine and metal shine.
"""
import json, math, os, re, statistics as st
HERE=os.path.dirname(os.path.abspath(__file__)); LIB=json.load(open(os.path.join(HERE,"..","..","Glaze library","glazes.json"),encoding="utf-8"))
MEAS=json.load(open(os.path.join(HERE,"glazes","photo_measurements.json"),encoding="utf-8"))
lin=lambda v:(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
def rgb(h): return tuple(lin(int(h[i:i+2],16)/255) for i in (0,2,4))
cut=lambda s:[s[i:i+6] for i in range(0,len(s),6)]
cr=lambda v:max(v,1e-4)**(1/3)
def lab(c):
    r,g,b=c; f=lambda t:cr(t) if t>.008856 else 7.787*t+16/116
    x,y,z=f((.4124*r+.3576*g+.1805*b)/.9505),f(.2126*r+.7152*g+.0722*b),f((.0193*r+.1192*g+.9505*b)/1.089); return (116*y-16,500*(x-y),200*(y-z))
dE=lambda a,b:math.dist(lab(a),lab(b))
# photo colour -> glaze colour. Measured in the running simulator: dark and mid colours show about twice as bright, light ones 1.5 times.
def paint1(p): t=min(max((p-.42)/.4,0),1); return p*(.50+.17*t*t*(3-2*t))
def paint(c): return tuple(paint1(x) for x in c)
TAB=[(paint1(i/400),i/400) for i in range(0,641)]
def photo1(x):
    lo,hi=0,640
    while hi-lo>1:
        m=(lo+hi)//2
        if TAB[m][0]<x: lo=m
        else: hi=m
    a,b=TAB[lo],TAB[hi]; return a[1]+(b[1]-a[1])*min(max((x-a[0])/max(b[0]-a[0],1e-9),0),1)
photo=lambda c:tuple(photo1(x) for x in c)
WHITE=paint((.84,.80,.74)); MINE=(.50,.435,.355)                      # white test clay; the bowl's own clay
IRON=(0,11,55); k2=.6; ZONE=.12; STAIN=dict(white=.012,wsp=.02,tan=.03,dark=.03,mine=.03)
def layer(K,S,h,u):
    a=1+K/S; b=math.sqrt(max(a*a-1,1e-6)); x=min(max(b*S*h,1e-4),12); c=1/math.tanh(x); return min(max((1-u*(a-b*c))/(a-u+b*c),0),1)
def ch(seen,S,h,clay,iron):                                          # one colour channel, as the material works it out
    seen=min(max(seen,.004),.93); R=seen/(1-k2+k2*seen); K=S*(1-R)**2/(2*R); R=layer(K,S,max(h-ZONE,1e-4),layer(K+iron,S,min(h,ZONE),clay)); return (1-k2)*R/(1-k2*R)
METALFIX=json.load(open(os.path.join(HERE,"glazes","metal_correction.json")))   # metallic glazes mirror the studio: measured in the simulator, colour aimed for / colour seen
def onscreen(c,rough,fix):                                            # allow for the light a surface scatters: matt ones look paler than their pigment (measured over 330 renders)
    sm=lambda a,b,x:(lambda t:t*t*(3-2*t))(min(max((x-a)/(b-a),0),1)); o=[]
    for x,k in zip(photo(c),fix): e=(.012+.055*sm(.12,.36,rough))*max(1-2*x,0); o.append(min(max(paint1(max(x-e,.6*x)+.035*sm(.45,.7,x)*(1-sm(.12,.36,rough)))*k,.004),.93))
    return tuple(o)
def shown(seen,S,h,clay,stain): return photo([ch(seen[i],S,h,clay[i],stain*IRON[i]) for i in range(3)])

chroma=lambda c:math.hypot(*lab(c)[1:])
def washed(s,eff):                                                    # a reflection, not the glaze: a band as long as the whole patch, or pale grey patches on a darker glaze
    m,h=rgb(s[1]),rgb(s[3]); return (max(s[6],s[7])>=120 and s[4]>7) or (lab(h)[0]-lab(m)[0]>20 and chroma(h)<max(chroma(m),9) and not eff&{"Mottled","Crystals","Speckled"})
def id2(g): return re.sub(r"\D","",g["id"])
may={}
for k,v in MEAS["mayco"].items(): may.setdefault(v["i"],{}).setdefault(v["t"],v)
clays={}
for t in ("tan","wsp","dark"):
    c=[rgb(cut(v[t]["r"])[13]) for v in may.values() if t in v]; clays[t]=paint([st.median(x[i] for x in c) for i in range(3)])
BG=[st.median(rgb(v[t]["bg"])[i] for v in may.values() for t in ("tan","wsp","dark") if t in v) for i in range(3)]
clays["tandrip"]=clays["tan"]; clays["white"]=WHITE
SGRID=[.05,.08,.13,.2,.35,.6,1,1.6,2.5,4,6,9,13,18]; CG=[.004*(232.5**(i/45)) for i in range(46)]
def chan(obs,S,i):                                                    # best glaze colour in one channel for these photos
    def err(c): return sum(w*(cr(photo1(ch(c,S,h,clays[k][i],STAIN.get(k[:3] if k!="white" else k,.02)*IRON[i])))-cr(p[i]))**2 for k,h,p,w in obs)
    e=[err(c) for c in CG]; j=e.index(min(e)); lo,hi=CG[max(j-1,0)],CG[min(j+1,len(CG)-1)]
    for _ in range(14):
        a,b=lo+(hi-lo)*.382,lo+(hi-lo)*.618
        if err(a)<err(b): hi=b
        else: lo=a
    return (lo+hi)/2,err((lo+hi)/2)
def solve(obs,S): return tuple(chan(obs,S,i)[0] for i in range(3))
def expose(t,v):
    y=lambda c:.2126*c[0]+.7152*c[1]+.0722*c[2]
    return min(max(math.sqrt(y(BG)/max(y(rgb(v["bg"])),.05)*y(photo(clays[t]))/max(y(rgb(cut(v["r"])[13])),.02)),.85),1.18)
def clear_view(v,glossy):                                             # curved shiny tiles mirror a lamp in their lower half: read them higher up instead
    a=rgb(v["s"][1])
    if glossy:
        b=sorted((rgb(x) for x in cut(v["r"])[5:8]),key=lambda c:lab(c)[0])[1]
        if lab(b)[0]<lab(a)[0]-6: a=b
    return a
def fit(obs,S0,strong):                                              # obs: (clay name, mm, photo colour, weight)
    best=None
    for S in SGRID:
        tot=(.00035 if strong else .00012)*math.log(S/S0)**2; col=[]
        for i in range(3): c,e=chan(obs,S,i); col.append(c); tot+=e
        tot+=.0015*sum(c>.9 for c in col)*(max(photo1(c) for c in WHITE)>.8)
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
# set by eye from the makers' photos, where the automatic reading cannot separate large crystals or tiny coloured dots: (radius mm, cover %, colour) and dot colours
BIG={"SW-150":(3.0,15,"c9d9da"),"SW-151":(3.4,16,"849a78"),"SW-156":(3.0,16,"9a9aa6"),"SW-170":(2.6,20,"b3c0cc"),"SW-181":(2.6,10,"93a3ab"),"SW-190":(2.8,12,"8f8fb4")}
DOTS={"SW-230":("8a6a9c","dd8a4c"),"SW-231":("6f6fae","dd9a5c"),"SW-232":("5f7fae","d99a66")}
METAL=re.compile(r"pallad|bronze|copper|gold|gunmetal|steel|brass|pewter|silver|metal|satur|iron lust|platin",re.I)
def look(g):
    m=g["maker"]; fin,eff,op=set(g["finish"]),set(g["effects"]),g["opacity"]; obs=[]; pat=None; width=50.0; notes=[]; thin=None; coats=None; stretch_src=None
    celadon="Celadon" in g["range"]; flux="Flux" in g["range"]
    S0={"Opaque":14,"Semi-opaque":4,"Transparent":.08,"Varies with thickness":2.5}.get(op) or (.12 if celadon else 14 if g["range"]=="Satin Matte" else 5)
    if m=="Mayco":
        d=may[id2(g)]; pat=d["chip"]["s"]; c0=rgb(pat[1]); c1=rgb(cut(d["chip"]["q"])[2])
        obs.append(("white",.45,c1 if washed(pat,eff) and "Metallic or iridescent" in eff and lab(c1)[0]<lab(c0)[0]-12 else c0,1.0))
        for t,w in (("wsp",2),("tan",1.4),("dark",1),("tandrip",1.4)):   # the white speckled clay (wsp) is almost exactly the colour of the bowl's own clay
            if t in d and d[t]["s"]:
                c=clear_view(d[t],not fin or "Gloss" in fin or lab(rgb(d[t]["s"][1]))[0]<45) if "r" in d[t] else rgb(d[t]["s"][1]); c=tuple(x*expose(t,d[t]) for x in c) if "bg" in d[t] else c; obs.append((t,.45,c,w)); stretch_src=d[t]["s"] if t!="tandrip" else stretch_src
        cs=d.get("coats") or d.get("coats5")
        if cs and "Raised texture" not in fin:
            c3,c4=[[rgb(x) for x in cut(z)] for z in cs["l"]]; four=any("1 to 4" in (p["note"] or "") for p in g["photos"]); coats=(c4[0],c4[1],c4[2]) if four else tuple(c3)
        has_tan="tan" in d or "tandrip" in d or "wsp" in d
    else:
        P=[(k,v) for k,v in MEAS["others"].items() if k.split("|")[0]==g["id"]]; tiles=[v for _,v in P if v["k"] in "of" and v["s"]]; ct=[v for _,v in P if v["k"] in ("pc","t","b") and len([c for c in v["c"] if c])>=3]
        if m=="BOTZ" and len(tiles)>1:                                   # prefer the sample fired hottest: stoneware, like the bowl
            tm=[int((re.search(r"(1\d\d0)",g["photos"][int(k.split("|")[1])]["url"].split("/")[-1].replace("_9","_")) or [0,0])[1]) for k,v in P if v["k"] in "of" and v["s"]]; tiles=[tiles[tm.index(max(tm))]] if max(tm) else tiles
        pat=tiles[0]["s"] if tiles else ct[0]["c"][2]; width={"o":60.0,"f":100.0}[tiles[0]["k"]] if tiles else 100.0
        if ct:
            v=ct[0]; c=[x for x in v["c"] if x][:3]; coats=tuple(rgb(x[1]) for x in c)
            if v["k"]!="b": pat=c[2]; width=220.0 if v["k"]=="pc" else 200.0
        if celadon and tiles and tiles[0]["k"]=="o":                    # carved sample: light where the glaze is thin, dark where it pools
            q=[rgb(x) for x in cut(tiles[0]["q"])]; obs=min(([("white",a,q[4],.7),("white",.32,q[2],1),("white",b,q[0],.8)] for a in (.05,.09,.14) for b in (.75,1.2,1.8)),key=lambda o:sum(dE(shown(solve(o,.08),.08,h,WHITE,.012),p) for k,h,p,w in o))
        elif tiles: obs.append(("white",.45,rgb(tiles[0]["s"][1]),1.0 if not coats else .5))
        has_tan=False
    if coats and m=="BOTZ" and tiles and lab(rgb(tiles[0]["s"][1]))[0]<20: obs=[]      # nearly black in the photo: the strip shows its colour better
    elif coats and m=="BOTZ" and tiles:
        t0=rgb(tiles[0]["s"][1]); coats=tuple(tuple(min(max(x*min(max(t/max(z,.004),.3),2.5),.004),.95) for x,t,z in zip(c,t0,coats[2])) for c in coats)
    if coats and "Metallic or iridescent" in eff and lab(coats[2])[0]<20: obs=[x for x in obs if lab(x[2])[0]<lab(coats[2])[0]+18]
    if coats:                                                         # flat coat-test tiles are the most like a bowl's surface, so they count most
        if m=="AMACO": obs=[(k,h,p,1.6) for k,h,p,w in obs]             # label tile and coat test count the same
        obs+=[("white",.30,coats[1],.5),("white",.45,coats[2],1.6)]
    shared,S=fit(obs,S0,bool(op)); by={}
    if "Metallic or iridescent" in eff and METAL.search(g["name"]): S=max(S,6)
    tan=[x for x in obs if x[0] in ("tan","tandrip","wsp")]
    if tan:                                                           # the match on tan clay comes first: hide the clay more if that is what it takes
        tries=[(max(st.mean(dE(shown(solve(tan,x),x,h,clays[k],.03),p) for k,h,p,w in tan),4.5)+.35*math.log(x/S)+1.5*sum(c>.9 for c in solve(tan,x)),x) for x in SGRID if x>=S]
        S=min(tries)[1]
    for name,ks in (("white",("white",)),("tan",("wsp","tan","tandrip")),("dark",("dark",))):
        o=[x for x in obs if x[0] in ks and (x[1]>.4 or (name=="white" and not any(y[1]>.4 for y in obs)) or celadon)]; by[name]=solve(o,S) if o else None
    col=by["tan"] or (shared if celadon else by["white"]) or shared; wcol=by["white"] or shared; dcol=by["dark"] or (col if S>3 else shared)
    use=[x for x in obs if x[0] in (("wsp","tan","tandrip") if by["tan"] else ("white",)) and (x[1]>.4 or celadon)] or obs
    res=st.mean(dE(shown(col,S,h,clays[k],STAIN.get(k[:3] if k!="white" else k,.02)),p) for k,h,p,w in use)
    spread=max([dE(x[2],y[2]) for x in obs for y in obs if x[0]==y[0] and x[1]==y[1]] or [0])
    # colour where the glaze is thin: one coat against three
    brk=0; thinc=None
    if coats:
        if dE(shown(wcol,S,.15,WHITE,.012),coats[0])>7:
            tc=solve([("white",.15,coats[0],1)],S); e=[]
            for B in (.13,.17,.21,.25,.30):
                x=min(max((.30-.55*B)/(.8*B),0),1); t=x*x*(3-2*x); e.append((dE(shown(tuple(a+(b-a)*t for a,b in zip(tc,wcol)),S,.30,WHITE,.012),coats[1]),B))
            brk=min(e)[1]; thinc=tc
    elif "Breaks over texture" in eff or flux:                                # no coat test: use the maker's textured area; the warmer end is taken as thin
        q=[rgb(x) for x in cut((may[id2(g)]["chip"] if m=="Mayco" else tiles[0])["q"])]; base=rgb(pat[1]); t=max((q[0],q[4]),key=lambda c:lab(c)[2]-lab(base)[2]-.15*abs(lab(c)[0]-lab(base)[0]))
        if dE(t,base)>9: thinc=solve([("white",.15,t,1)],S); brk=.20
    twhite=tdark=thinc
    if thinc and by["dark"]: tdark=tuple(min(max(t*min(max(c/w,.55),1.6),.004),.93) for t,c,w in zip(thinc,dcol,wcol))
    if thinc and by["tan"]:                                           # on tan clay the thin colour shifts with the rest of the glaze
        thinc=tuple(min(max(t*min(max(math.sqrt(c/w),.6),1.4),.004),.93) for t,c,w in zip(thinc,col,wcol))
        if dE(photo(thinc),photo(col))<6: brk=0
    if not brk: thinc,twhite,tdark=col,wcol,dcol
    else:
        y=lambda c:.2126*c[0]+.7152*c[1]+.0722*c[2]
        def cap(t,c): k=min(1,(1.45*y(c)+.05)/max(y(t),1e-4)); return tuple(max(x*k,.004) for x in t)
        thinc,twhite,tdark=cap(thinc,col),cap(twhite,wcol),cap(tdark,dcol)
    # pattern: from the tan-clay sample when there is one, because some glazes look quite different on white
    carved=m!="Mayco" and tiles and tiles[0]["k"]=="o" and pat is tiles[0]["s"]; chip_dark=None
    if m=="Mayco":
        t=next((t for t in ("tan","tandrip") if t in d and d[t]["s"] and not washed(d[t]["s"],eff)),None)
        flat=next((d[k]["s"][0] for k in ("coats","coats5") if k in d and d[k]["s"] and d[k]["s"][0] and not washed(d[k]["s"][0],eff)),None)
        if t: chip_dark=d["chip"]["s"][8] or (flat and flat[8]); pat=d[t]["s"]; width=85.0
        elif flat and "Raised texture" not in fin: pat=flat; width=100.0
        elif any(t in d and d[t]["s"] for t in ("wsp","tan")):         # curved sample with bare clay in the way: use only its main and dark colours
            q=next(d[t]["s"] for t in ("wsp","tan") if t in d and d[t]["s"]); pat=[0,q[1],q[2],q[1],8,4.5 if eff else 1.5,20,30,0,0]; width=85.0
        elif washed(pat,eff):                                          # only a washed-out chip: take the pattern from its textured half, gently
            q=cut(d["chip"]["q"]); pat=[0,q[2],q[1],q[3],10,6 if eff&{"Mottled","Crystals","Runs or moves"} else 1.5,40,60,0,0]
    med,lo,hi=rgb(pat[1]),rgb(pat[2]),rgb(pat[3]); sd,rs=max(pat[4],.1),pat[5]; keep=min(rs/sd,1); mott=min(max((rs-1.8)/max(rs,1)*1.15,0),1)
    if "Mottled" not in eff and rs<4.5: mott*=.6
    named=bool(eff&{"Mottled","Crystals","Speckled","Runs or moves","Breaks over texture"}); L0=lab(med)[0]
    shiny="Gloss" in fin or not fin
    if flux and "Mottled" not in eff and not carved: mott*=.5           # the rippled tiles of this range carry light and shade
    if m=="AMACO" and max(pat[6],pat[7])>=120: mott*=.5
    if m=="Mayco" and max(pat[6],pat[7])>=120 and not eff&{"Mottled","Crystals","Runs or moves"}: mott*=.2
    if m=="Mayco" and pat is may[id2(g)]["chip"]["s"]: mott*=0 if not eff else .4 if eff=={"Breaks over texture"} else 1      # a pressed chip shows light and shade even when the glaze is plain
    if shiny and L0<22 and chroma(hi)<chroma(med)+4: mott*=.35 if not eff&{"Mottled","Crystals","Speckled"} else .75
    elif shiny and not named: mott*=.5
    if carved and not eff&{"Mottled","Crystals","Speckled"}: mott*=.25   # shading of the carved shape, not a pattern
    rat=lambda c:tuple(min(max(1+(paint1(c[i])/max(paint1(med[i]),.004)-1)*keep,.15),5) for i in range(3))     # pattern colours are kept as multiples of the glaze colour
    size=min(max(math.sqrt(max(pat[6],1)*max(pat[7],1))/1000*width/.42,1.0),14); 
    ss=stretch_src or pat; ratio=max(ss[7],1)/max(ss[6],1); runs="Runs or moves" in eff; stretch=min(max(ratio,2.4 if runs else 1),5 if runs else 2)
    fl=[]
    lab_=bool(eff&{"Speckled","Crystals"}) or bool(re.search("speck|granit",g["name"],re.I)); on_tan=m=="Mayco" and any(t in may[id2(g)] and pat is may[id2(g)][t]["s"] for t in ("tan","tandrip"))
    for k,f in enumerate((pat[8],pat[9])):
        if f and f[1]>=4 and f[0]>=.35:
            c=rgb(f[3]); df=dE(c,med)
            if (carved or on_tan) and not lab_: continue                 # carving highlights, or the clay's own specks (the bowl adds those itself)
            if not lab_: continue
            if on_tan and k==0 and not (chip_dark and chip_dark[0]>=.35): continue
            if "Runs or moves" in eff and "Crystals" not in eff and f[2]/1000*width>1.0:   # big marks in a runny glaze are streaks, not dots
                if k==0: lo=c; mott=max(mott,.55)
                continue
            if df>=(8 if lab_ else 13) and (lab_ or f[0]>1.2): fl.append((f[0]*df,f,c))
    if g["id"] in BIG: r0,cv,c=BIG[g["id"]]; fl=[(99,[cv,20,r0/.85/width*1000,c],rgb(c))]; mott=min(mott,.35)
    if g["id"] in DOTS: fl=[(99-i,[1.6,20,.34/.85/width*1000,c],rgb(c)) for i,c in enumerate(DOTS[g["id"]])]; mott=min(mott,.2)
    fl=sorted(fl,key=lambda x:-x[0])[:2]; F=[]
    for _,f,c in fl:
        cov=min(max(f[0]/100*1.25,.004),.35); r=min(max(f[2]/1000*width*.85,.10),3.6); F.append(dict(col=paint(c),r=r,cell=min(max((4.19*1.35*.85/cov)**(1/3),2.2),12)))
    while len(F)<2: F.append(None)
    bead=5.0 if "Raised texture" in fin else 0
    if bead: brk=0; mott=.12; F=[None,None]; S=max(S,9); col=paint(rgb(pat[1] if dE(rgb(pat[1]),(.8,.8,.8))>25 or "460" in g["id"] else pat[2])); thinc=wcol=dcol=twhite=tdark=col
    f=frozenset(fin); rough={frozenset(["Gloss"]):.06,frozenset(["Gloss","Satin"]):.15,frozenset(["Satin"]):.26,frozenset(["Satin","Matte"]):.34,frozenset(["Matte"]):.46,frozenset(["Gloss","Matte"]):.24,frozenset(["Gloss","Satin","Matte"]):.24}.get(f)
    if m=="Mayco" and fin>={"Gloss","Matte"}: rough=.09 if max([v["s"][0] for t,v in may[id2(g)].items() if t in ("chip","wsp","tan","dark") and v["s"]]+[0])>.6 else .30
    guess=rough is None
    if guess: rough=.30 if bead else .34 if g["range"]=="Satin Matte" else .06 if celadon or pat[0]>1 else .10 if g["range"]!="PRO" else .08
    metal=0
    if "Metallic or iridescent" in eff: metal=.65 if METAL.search(g["name"]) else .3
    melt=(80 if flux else 55 if rough<.2 else 35) if runs else (14 if rough<.2 else 7)
    # how well supported
    n=len([p for p in g["photos"] if not p["shared"]]); tan_seen=has_tan or any("Tan speckled" in (p["clay"] or "") for p in g["photos"])
    grade=3 if has_tan else 2 if coats or (m=="Mayco") or n>=3 or tan_seen else 1
    if res>11 and grade>1: grade-=1; notes.append("photos disagree")
    elif spread>16 and not has_tan and grade>1: notes.append("photos disagree")
    low=lambda s:s[0].lower()+s[1:] if s else s
    a=", ".join([ {"Gloss":"gloss","Satin":"satin","Matte":"matt","Raised texture":"raised beads"}[x] for x in g["finish"]]+([low(op)] if op else [])) or "finish not stated"
    say={"Runs or moves":"runs","Breaks over texture":"changes colour over edges","Mottled":"mottled","Crystals":"crystals","Speckled":"speckled","Metallic or iridescent":"metallic or iridescent","Crackle":"crackle"}
    b=", ".join(say[e] for e in g["effects"])
    about=(a[0].upper()+a[1:])+("; "+b if b else "")+". "+g["temp"].replace("Mid to high fire; see the maker's page","Firing range on the maker's page")+"."
    if g["food"]: about+=" "+g["food"]+"."
    why={3:"Well supported: matched to the maker's photo on speckled clay like yours.",2:"Fair: matched to the maker's photos, but not on clay like yours.",1:"Rough guess: only one sample tile, clay not stated." if not notes else "Rough guess: the maker's photos differ a lot from each other."}[grade]
    if notes: why+=" The photos vary a lot." if grade>1 else ""
    on=shown(col,S,.45,MINE,STAIN["mine"]); fix=[max(x,.95) for x in METALFIX.get(g["id"],(1,1,1))] if metal else (1,1,1); 
    if S>=2 or bead: col,wcol,dcol,thinc,twhite,tdark=[onscreen(c,rough,fix) for c in (col,wcol,dcol,thinc,twhite,tdark)]     # see-through glazes take most of their colour from the clay, so they are left alone
    z=lambda c:[round(min(max(x,.004),.93),4) for x in c]
    if bead: on=photo(z(col))
    fk=lambda q:(z(q["col"]),round(q["r"],2),round(q["cell"],2),.85) if q else ([.1,.1,.1],.3,6.5,0)
    A,B=fk(F[0]),fk(F[1])
    fam=g["family"] if g["family"]!="Not sampled" else family(on)
    tags=[m,fam,{3:"Well supported",2:"Fair",1:"Rough guess"}[grade],{None:"Food use not stated","M":"Maker says fine for tableware","N":"Not for food surfaces"}[g["food"] and g["food"][0]]]
    tags+=[{"Gloss":"Gloss","Satin":"Satin","Matte":"Matt","Raised texture":"Raised beads"}[x] for x in g["finish"]] or ["Finish not stated"]
    tags+=[{"Runs or moves":"Runs","Breaks over texture":"Changes over edges","Metallic or iridescent":"Metallic"}.get(e,e) for e in g["effects"]]
    return dict(id=g["id"],maker=m,range=g["range"],label=g["name"],family=fam,tags=tags,about=about,why=why,grade=grade,glaze=z(col),glaze_white=z(wcol),glaze_dark=z(dcol),thin=z(thinc),thin_white=z(twhite),thin_dark=z(tdark),low=[round(x,3) for x in rat(lo)],high=[round(x,3) for x in rat(hi)],chip=[round(min(x,1),4) for x in on],
      break_at=round(brk,3),mottle=round(mott,2),pat=round(size,2),stretch=round(stretch,2),hide=S,rough=rough,melt=melt,stain=.03,bleed=.4,inside=.45,outside=.45,
      fleck=A[0],fleck_size=A[1],fleck_cell=A[2],fleck_amount=A[3],fleck2=B[0],fleck2_size=B[1],fleck2_cell=B[2],fleck2_amount=B[3],bead=bead,crackle=.8 if "Crackle" in eff else 0,metal=metal,fit=round(res,1),target=[round(x,4) for x in next((p for k,h,p,w in obs if k=="wsp"),on)])
P0=(.40,.415,.405)
MC=(.737,.67,.67)
EXTRA=dict(id="SW-002",maker="Mayco",range="Stoneware",label="Matte Clear",family="Clear",tags=["Mayco","Clear","Rough guess","Food use not stated","Matt"],about="Matt; clear, so your clay shows through. Cone 5 to 10 (about 1186 to 1285 °C).",why="Rough guess: not in the glaze library, set by hand from the maker's description.",grade=1,
  glaze=MC,glaze_white=MC,glaze_dark=MC,thin=MC,thin_white=MC,thin_dark=MC,low=(1,1,1),high=(1,1,1),chip=(.608,.582,.535),break_at=0,mottle=0,pat=4,stretch=1,hide=.2,rough=.42,melt=8,stain=.012,bleed=.4,inside=.35,outside=.35,
  fleck=(.1,.1,.1),fleck_size=.3,fleck_cell=6.5,fleck_amount=0,fleck2=(.1,.1,.1),fleck2_size=.3,fleck2_cell=6.5,fleck2_amount=0,bead=0,crackle=0,metal=0,fit=0,target=(.608,.582,.535))
MY_BOWL=dict(id="my-bowl",maker="Your bowl",range="",label="As photographed",family="",tags=[],about="Matched to your photos of the real bowl. Its actual glaze is unknown.",why="",grade=0,glaze=P0,glaze_white=P0,glaze_dark=P0,thin=P0,thin_white=P0,thin_dark=P0,low=(1,1,1),high=(1,1,1),chip=(.62,.64,.62),break_at=0,mottle=0,pat=4,stretch=1,hide=9,rough=.08,melt=14,stain=.085,bleed=.4,
  inside=.45,outside=.19,fleck=(.1,.1,.1),fleck_size=.3,fleck_cell=6.5,fleck_amount=0,fleck2=(.1,.1,.1),fleck2_size=.3,fleck2_cell=6.5,fleck2_amount=0,bead=0,crackle=0,metal=0,fit=0,target=(.62,.64,.62))
if __name__=="__main__":
    rows=[look(g) for g in sorted(LIB,key=lambda g:(["Mayco","AMACO","BOTZ"].index(g["maker"]),re.sub(r"\d+","",g["id"]),int(id2(g))))]; at=0; out=[MY_BOWL]+rows[:at]+[EXTRA]+rows[at:]
    json.dump(out,open(os.path.join(HERE,"glazes","glaze_looks.json"),"w",encoding="utf-8"),separators=(",",":"),ensure_ascii=False)
    G=out[1:]; print(len(G),"glazes; well supported / fair / rough:",[sum(g["grade"]==i for g in G) for i in (3,2,1)],"median colour miss (dE)",st.median(g["fit"] for g in G),"worst",sorted(((g["fit"],g["id"]) for g in G),reverse=True)[:8])
    print("clays",{k:[round(x,2) for x in v] for k,v in clays.items()})
    print("with: pattern",sum(g["mottle"]>.25 for g in G),"flecks",sum(g["fleck_amount"]>0 for g in G),"two kinds",sum(g["fleck2_amount"]>0 for g in G),"thin colour",sum(g["break_at"]>0 for g in G),"beads",sum(g["bead"]>0 for g in G),"crackle",sum(g["crackle"]>0 for g in G),"metal",sum(g["metal"]>0 for g in G))
