"""Bowl shape and glaze-flow model (plain Python, no extra packages). Units: mm.

1. SHAPE   A smooth cross-section, spun round the middle, fitted to Alex's photos of the real bowl.
2. GLAZE   A thin layer of thick liquid creeping over that shape: gravity pulls it down the walls and
           surface tension pulls it off sharp edges such as the lip. (Standard thin-film equation.)

The glaze result is stored for several "melt" values:  melt = density * g * time / (3 * viscosity), per mm.
For a 30-minute soak, melt 14 is about 1000 Pa.s (stiff) and melt 140 about 100 Pa.s (runny).
Assumed, not measured: density 2400 kg/m3, surface tension 0.30 N/m, no movement of the glaze line.
"""
import json, math, os, sys

# --- MEASURED / GIVEN (easy to change) ---------------------------------------------------------
WIDTH  = 145.0   # Alex's estimate 14.5 cm; solving five photos together gives 145.1 (about +/- 0.5)
HEIGHT = 30.0    # Alex's measurement 3 cm; the photos give 29.6 (about +/- 1)
BASE_FLAT_R = 48.8   # photos: edge of the flat base
GROOVE_R = 48.2      # photos: line scratched round the base
WALL = (16.3, 4.0, 14.5)   # photos: curve of the outside wall (two handle lengths, lean at the top in degrees)
FLOOR = 8.6          # photos: height of the inside floor above the table (about +/- 1)
# inside, from matching speckles between two photos (radius, height). Level to about 52 mm, then it turns up
INNER_POINTS = [(50,8.5),(52,8.5),(54,8.7),(56,9.75),(58,10.75),(60,12.25),(61,13.7),(62,14.5),(64,17.25),(66,20.75)]
# height of the uneven glaze line round the outside, by direction in degrees. 26-152 measured, the rest guessed
GLAZE_LINE = {0:9,26:8.1,36:8.5,50:11,62:9.9,74:7.4,84:7.8,92:9.9,100:11.8,122:11.8,138:13.3,152:14.5,185:13,220:10.5,260:9.5,300:11,340:10}
WHITE_PATCHES = [(87,14,5.0),(39,12,5.0)]   # photos: thicker glaze just above the line (direction, half-width deg, height mm)
# --- ESTIMATES -----------------------------------------------------------------------------------
LIP = 3.8            # thickness at the lip
GROOVE_DEPTH = 0.7
GLAZE_LINE_Z = 10.0  # line height the flow is solved for; stretched to GLAZE_LINE afterwards
COAT = 0.5           # coat thickness the flow is solved for
CAP2 = 0.30 / (2400 * 9.81) * 1e6    # surface tension / (density*g), mm^2
MELTS = [0, 2, 6, 18, 50, 130]       # stored snapshots
STEP = 0.5                           # spacing along the section

def bez(p, n):
    out=[]
    for i in range(n+1):
        t=i/n; u=1-t; w=(u*u*u,3*u*u*t,3*u*t*t,t*t*t)
        out.append((sum(w[k]*p[k][0] for k in range(4)), sum(w[k]*p[k][1] for k in range(4))))
    return out

def resample(P, step):
    S=[0.0]
    for a,b in zip(P,P[1:]): S.append(S[-1]+math.dist(a,b))
    n=max(2,round(S[-1]/step)); out=[]; j=0
    for i in range(n+1):
        s=S[-1]*i/n
        while j<len(P)-2 and S[j+1]<s: j+=1
        d=S[j+1]-S[j]; f=(s-S[j])/d if d else 0
        out.append((P[j][0]+f*(P[j+1][0]-P[j][0]), P[j][1]+f*(P[j+1][1]-P[j][1])))
    return out

def smooth(P, passes):
    P=[tuple(p) for p in P]
    for _ in range(passes):
        P=[P[0]]+[((a[0]+2*b[0]+c[0])/4,(a[1]+2*b[1]+c[1])/4) for a,b,c in zip(P,P[1:],P[2:])]+[P[-1]]
    return P

def section():
    """points (radius, height) from the middle of the inside, over the lip, down to the middle of the base"""
    R,rho=WIDTH/2,LIP/2; a,b,lean=WALL; la=math.radians(lean); cr,cz=R-rho,HEIGHT-rho
    top=(cr+rho*math.cos(la),cz-rho*math.sin(la))
    out=bez([(BASE_FLAT_R,0),(BASE_FLAT_R+a,0),(top[0]-b*math.sin(la),top[1]-b*math.cos(la)),top],200)
    li=la+math.radians(3); end=(cr-rho*math.cos(li),cz+rho*math.sin(li))   # inside wall leans a little more
    lip=[(cr+rho*math.cos(t),cz+rho*math.sin(t)) for t in [math.pi-li+(-la-math.pi+li)*i/60 for i in range(61)]]
    best=None
    for flat in range(42,55):             # choose where the floor ends and how it turns up, to fit the measured points
        for h1 in range(2,24,2):
            for h2 in range(3,22,2):
                c=bez([(flat,FLOOR),(flat+h1,FLOOR),(end[0]-h2*math.sin(li),end[1]-h2*math.cos(li)),end],80)
                d=[min(math.dist(p,q) for p in c+[(min(q[0],flat),FLOOR)]) for q in INNER_POINTS]
                score=math.sqrt(sum(x*x for x in d)/len(d))
                if best is None or score<best[0]: best=(score,c,max(d),flat,h1,h2)
    t=[min(math.dist(p,q) for q in out[::4]) for p in best[1][::6]]      # wall thickness, checked below
    P=[(0,FLOOR)]+best[1]+lip[1:]+out[::-1][1:]+[(BASE_FLAT_R-3,0),(0,0)]
    P=smooth(resample(P,0.1),14)            # rounds joins over ~0.4 mm so curvature is continuous
    f=lambda r,z: z+GROOVE_DEPTH*math.exp(-((r-GROOVE_R)/0.95)**2) if z<0.8 and r<GROOVE_R+3 else z
    P=[(r,f(r,z)) for r,z in P]
    P=resample(P,STEP); P[0]=(0.0,P[0][1]); P[-1]=(0.0,P[-1][1])
    return P,dict(inner_rms=best[0],inner_worst=best[2],floor_flat_to=best[3],turn_out=best[4],turn_up=best[5],wall_min=min(t),wall_max=max(t))

def geom(P):
    """outward normals and total curvature (positive = convex, e.g. the lip)"""
    n=len(P); N=[];K=[]
    for i in range(n):
        a,b=P[max(i-1,0)],P[min(i+1,n-1)]; tr,tz=b[0]-a[0],b[1]-a[1]; l=math.hypot(tr,tz)
        N.append((-tz/l,tr/l))
    N[0]=(0,1);N[-1]=(0,-1)
    for i in range(n):
        a,b=max(i-1,0),min(i+1,n-1); d=math.dist(P[a],P[i])+math.dist(P[i],P[b])
        t=((P[b][0]-P[a][0])/d,(P[b][1]-P[a][1])/d)
        k1=((N[b][0]-N[a][0])*t[0]+(N[b][1]-N[a][1])*t[1])/d
        K.append(k1+(N[i][0]/P[i][0] if P[i][0]>1 else k1))
    return N,K

def solve_band(A,b):          # bandwidth 2, no pivoting (diagonally strong here)
    n=len(b)
    for i in range(n):
        p=A[i][2]
        for j in (1,2):
            if i+j<n:
                m=A[i+j][2-j]/p
                if m:
                    for k in range(0,3): 
                        if 2-j+k<5: A[i+j][2-j+k]-=m*A[i][2+k]
                    b[i+j]-=m*b[i]
    for i in range(n-1,-1,-1):
        s=b[i]
        for k in (1,2):
            if i+k<n: s-=A[i][2+k]*b[i+k]
        b[i]=s/A[i][2]
    return b

def flow(P,K,last):
    """Film thickness / COAT at every section point 0..last, for each melt value."""
    n=last+1; ds=sum(math.dist(P[i],P[i+1]) for i in range(last))/last
    r=[max(P[i][0],ds/4) for i in range(n)]
    rf=[(P[i][0]+P[i+1][0])/2 for i in range(n-1)]
    down=[-(P[i+1][1]-P[i][1])/ds-CAP2*(K[i+1]-K[i])/ds for i in range(n-1)]   # drive along the section
    vol=[(r[i] if i else P[1][0]/4)*ds*(1 if 0<i<n-1 else .5) for i in range(n)]
    h=[COAT]*n; t=0.0; out=[[1.0]*n]; tot0=sum(a*b for a,b in zip(vol,h))
    dt=0.0005
    for goal in MELTS[1:]:
        while t<goal-1e-9:
            step=min(dt,goal-t)
            A=[[0,0,1.0,0,0] for _ in range(n)]
            for i in range(n-1):
                hm=(h[i]+h[i+1])/2; m3=hm*h[i]*h[i+1]
                g=rf[i]*down[i]; up=i if g>0 else i+1
                q={up:g*h[up]**2}
                c=rf[i]*m3*CAP2/ds**3         # flattening by surface tension: q += c*(h'' right - h'' left)
                for j,w in ((i+2,1),(i+1,-3),(i,3),(i-1,-1)):
                    j=0-j if j<0 else j
                    if j>n-1: j=2*(n-1)-j
                    q[j]=q.get(j,0)+c*w
                for j,w in q.items():
                    A[i][2+j-i]+=step*w/vol[i]
                    if 0<=2+j-i-1<5: A[i+1][2+j-i-1]-=step*w/vol[i+1]
            new=solve_band(A,h[:])
            big=max(abs(x-y)/max(y,.02) for x,y in zip(new,h))
            if big>0.25 or min(new)<=0: dt=step/2; continue
            h=new; t+=step
            if big<0.06: dt*=1.3
        out.append([x/COAT for x in h])
    return out, sum(a*b for a,b in zip(vol,h))/tot0

def build():
    P,info=section(); N,K=geom(P)
    lip=max(range(len(P)),key=lambda i:P[i][1])
    last=min(i for i in range(lip,len(P)) if P[i][1]<GLAZE_LINE_Z)
    film,mass=flow(P,K,last)
    pad=len(P)-last-1
    film=[f+[0.0]*pad for f in film]
    return dict(P=P,N=N,K=K,lip=lip,last=last,film=film,mass=mass,info=info,melts=MELTS,coat=COAT,line=sorted(GLAZE_LINE.items()),patches=WHITE_PATCHES,width=WIDTH,height=HEIGHT)

if __name__=="__main__":
    d=build(); here=os.path.dirname(os.path.abspath(__file__))
    json.dump(d,open(os.path.join(here,"bowl_section.json"),"w"))
    P=d["P"]; print("points",len(P),"glazed to",d["last"],{k:round(v,2) for k,v in d["info"].items()},"glaze kept %.4f"%d["mass"])
    print("width %.1f height %.1f lip radius %.2f"%(2*max(p[0] for p in P),max(p[1] for p in P),1/max(d["K"][d["lip"]-4:d["lip"]+5])))
    marks={"floor":20,"well":min(range(d["lip"]),key=lambda i:abs(P[i][0]-54)),"mid wall in":min(range(d["lip"]),key=lambda i:abs(P[i][1]-19)),"lip":d["lip"],
      "mid wall out":min(range(d["lip"],d["last"]),key=lambda i:abs(P[i][1]-19)),"foot line":d["last"]-1}
    print("melt        "+"".join("%8g"%m for m in MELTS))
    for k,i in marks.items(): print("%-12s"%k+"".join("%8.2f"%f[i] for f in d["film"]))
    print("holds about %.0f ml"%sum(math.pi*(a[0]+b_[0])**2/4*(b_[1]-a[1])/1000 for a,b_ in zip(P[:d["lip"]],P[1:d["lip"]+1])))
    print("min/max", [(round(min(f[:d['last']+1]),2),round(max(f),2)) for f in d["film"]])
