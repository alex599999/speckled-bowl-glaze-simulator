// Makes every surface picture the bowl uses: clay grain, iron specks, glaze skin, crystals, streaks, crackle, beads, the glaze flow and the light table.
// Everything is worked out by sums, nothing is taken from a photo. Sizes are in mm of the real bowl. Tiles repeat every 100 mm.
// surface_maps <profile.txt> <folder with film_*.bin> <light table .bin> <out folder> [only these, e.g. clay,skin]
#include "common.h"
#include "pngout.h"
#include <time.h>
#define N 2048
static const f32 TILE=100, DX=100.0f/N;
#define AT(a,x,y) a[(size_t)((y)&(N-1))*N+((x)&(N-1))]
static const size_t Z=(size_t)N*N;
static inline f32 sq(f32 x){return x*x;}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+1e-9*t.tv_nsec;}
static f32 wrapd(f32 d){return d-TILE*roundf(d/TILE);}
typedef cpx(^CGain)(f32,f32);
static void filt2(const f32*a,const f32*b,f32*oa,f32*ob,CGain g){
  cpx*c=malloc(sizeof(cpx)*(size_t)N*N),*d=malloc(sizeof(cpx)*(size_t)N*N);
  PAR(y,N){for(int x=0;x<N;x++)c[y*N+x]=(cpx){a[y*N+x],b?b[y*N+x]:0};}END;fft2(c,N,0);
  // a gain with g(-k)=conj(g(k)) keeps real fields real, so it may be applied straight to the packed pair
  PAR(y,N){f32 ky=(int)y<N/2?(f32)y:(f32)y-N;for(int x=0;x<N;x++){f32 kx=x<N/2?x:x-N;cpx q=g(kx,ky),v=c[y*N+x];d[y*N+x]=(cpx){v.r*q.r-v.i*q.i,v.r*q.i+v.i*q.r};}}END;
  fft2(d,N,1);PAR(y,N){for(int x=0;x<N;x++){oa[y*N+x]=d[y*N+x].r;if(ob)ob[y*N+x]=d[y*N+x].i;}}END;free(c);free(d);}
static f32 ring(f32 k,f32 k0,f32 w){if(k<.5f)return 0.0f;f32 l=logf(k/k0)/w;return expf(-.5f*l*l);}
static f32 bil(const f32*a,f32 x,f32 y){int X=(int)floorf(x),Y=(int)floorf(y);f32 u=x-X,v=y-Y;return mixf(mixf(AT(a,X,Y),AT(a,X+1,Y),u),mixf(AT(a,X,Y+1),AT(a,X+1,Y+1),u),v);}
// 1. RUTILE MOTTLE. Two independent fields a,b. lam = blob spacing in mm, w = spread of sizes (log), steps of Cahn-Hilliard sharpen and round the blobs
static void mottle(f32*a,f32*b,f32 lam,f32 w,int steps,u32 seed){f32 k0=TILE/lam;white(a,N,seed);white(b,N,seed+1);
  filt2(a,b,a,b,^(f32 kx,f32 ky){return (cpx){ring(hypotf(kx,ky),k0,w)*powf(hypotf(kx,ky)+.5f,-.5f),0};});
  norm01(a,(size_t)N*N);norm01(b,(size_t)N*N);size_t n=(size_t)N*N;for(size_t i=0;i<n;i++){a[i]*=.45f;b[i]*=.45f;}
  f32 kap=.5f*(lam/(2*PI))*(lam/(2*PI)),dt=3*kap,A=2,q1=2*PI/TILE; // fastest wave 2*pi*sqrt(2*kap)=lam ; growth time 4*kap
  cpx*c=malloc(sizeof(cpx)*n),*d=malloc(sizeof(cpx)*n);PAR(i,n>>11){for(size_t k=i<<11;k<(i+1)<<11;k++)c[k]=(cpx){a[k],b[k]};}END;fft2(c,N,0);
  for(int s=0;s<steps;s++){PAR(i,n>>11){for(size_t k=i<<11;k<(i+1)<<11;k++){f32 u=a[k],v=b[k];d[k]=(cpx){u*u*u-u-A*u,v*v*v-v-A*v};}}END;fft2(d,N,0);
    PAR(y,N){f32 ky=((int)y<N/2?(f32)y:(f32)y-N)*q1;for(int x=0;x<N;x++){f32 kx=(x<N/2?x:x-N)*q1,k2=kx*kx+ky*ky,g=1/(1+dt*k2*(A+kap*k2));size_t i=y*N+x;c[i].r=(c[i].r-dt*k2*d[i].r)*g;c[i].i=(c[i].i-dt*k2*d[i].i)*g;d[i]=c[i];}}END;
    fft2(d,N,1);PAR(i,n>>11){for(size_t k=i<<11;k<(i+1)<<11;k++){a[k]=d[k].r;b[k]=d[k].i;}}END;}
  free(c);free(d);}

// 2. STREAKS (y = downhill). One white field, four run lengths, so features stay put and stretch as the run grows. lam = spacing across, mm
static void streaks(f32*o[4],const f32 run[4],f32 lam,f32 w,u32 seed){f32*n=NEW((size_t)N*N),*wx=NEW((size_t)N*N);white(n,N,seed);
  // slow sideways wander: 0.5 mm over about 14 mm
  white(wx,N,seed+9);filt(wx,wx,N,^(f32 kx,f32 ky){f32 k=hypotf(kx,ky);return ring(k,TILE/14,.5f);});norm01(wx,(size_t)N*N);
  for(int p=0;p<4;p+=2){f32 k0=TILE/lam;
    f32*t0=o[p],*t1=o[p+1];for(int q=0;q<2;q++){f32 L=run[p+q];f32*t=q?t1:t0;
      filt2(n,0,t,0,^(f32 kx,f32 ky){f32 iso=ring(hypotf(kx,ky),k0,w),ac=ring(fabsf(kx)+.02f*fabsf(ky),k0,w),m=smooth(0,2*lam,L);f32 om=2*PI*ky/TILE*L; // one-sided tail: 1/(1+i w L)
        f32 den=1/(1+om*om),sm=expf(-.5f*sq(2*PI*ky/TILE*.12f*lam));f32 g=mixf(iso,ac*sm,m);return (cpx){g*den,-g*om*den};});
      f32*tmp=NEW((size_t)N*N);memcpy(tmp,t,(size_t)N*N*4);f32 am=.16f/DX*sat(L/8);PAR(y,N){for(int x=0;x<N;x++)t[y*N+x]=bil(tmp,x+am*wx[y*N+x],y);}END;free(tmp);equalise(t,(size_t)N*N);}}
  free(n);free(wx);}

// 3. CRYSTAL BLOOMS. Johnson-Mehl: seeds appear at random times, grow at one speed, stop where they meet.
// out: cover = rank of arrival time (cover<c paints exactly c of the area), fibre -1..1, seam = mm to the meeting line, ax/ay = fibre direction
typedef struct{f32 x,y,t,a;u32 h;}Seed;
static void blooms(f32*cover,f32*fibre,f32*seam,f32*dirx,f32*diry,f32 rmean,f32 spreadT,f32 fw,f32 jag,u32 seed){
  f32 rho=1/(PI*rmean*rmean);int n=(int)(rho*TILE*TILE*1.6f);Rng r={seed};Seed*s=malloc(sizeof(Seed)*n);for(int i=0;i<n;i++)s[i]=(Seed){rf(&r)*TILE,rf(&r)*TILE,rf(&r)*rf(&r)*spreadT*rmean,rf(&r)*2*PI,hash1(seed*31+i)};
  int B=(int)(TILE/(3*rmean));if(B<1)B=1;if(B>256)B=256;f32 bs=TILE/B;int*hd=malloc(sizeof(int)*(size_t)B*B),*nx=malloc(sizeof(int)*n);for(int i=0;i<B*B;i++)hd[i]=-1;for(int i=0;i<n;i++){int c=((int)(s[i].y/bs)%B)*B+(int)(s[i].x/bs)%B;nx[i]=hd[c];hd[c]=i;}
  PAR(y,N){for(int x=0;x<N;x++){f32 px=(x+.5f)*DX,py=(y+.5f)*DX,t1=1e9,t2=1e9;int b=-1;f32 bd=0,bx=0,by=0;int cx=(int)(px/bs),cy=(int)(py/bs);
      for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){if(B<5&&(abs(i)>B/2||abs(j)>B/2))continue;for(int k=hd[(((cy+j)%B+B)%B)*B+((cx+i)%B+B)%B];k>=0;k=nx[k]){f32 dx=wrapd(px-s[k].x),dy=wrapd(py-s[k].y),d=sqrtf(dx*dx+dy*dy);
          f32 t=s[k].t+d;if(t-jag*d<t2){f32 th=atan2f(dy,dx)+PI;f32 nz=gnoise(th*22/(2*PI),0.5f,22,0,s[k].h)+.6f*gnoise(th*57/(2*PI),0.5f,57,0,s[k].h+1);t=s[k].t+d*(1-jag*nz);if(t<t1){t2=t1;t1=t;b=k;bd=d;bx=dx;by=dy;}else if(t<t2)t2=t;}}}
      f32 th=atan2f(by,bx)+PI,m=log2f(fmaxf(2*PI*bd/fw,4)),m0=floorf(m),fr=m-m0;int p0=1<<(int)m0,p1=p0*2;f32 rr=bd/(8*fw);
      fibre[y*N+x]=mixf(gnoise(th*p0/(2*PI),rr,p0,0,s[b].h+7),gnoise(th*p1/(2*PI),rr,p1,0,s[b].h+7),smooth(.2f,.8f,fr))*1.4f;
      cover[y*N+x]=t1;seam[y*N+x]=.5f*(t2-t1);dirx[y*N+x]=bx/(bd+1e-4f);diry[y*N+x]=by/(bd+1e-4f);}}END;
  equalise(cover,(size_t)N*N);free(s);free(hd);free(nx);}


// natural randomness with a chosen size: spacing lam (mm) carries the most variation, spread = how mixed the sizes are (0.3 even, 0.8 very mixed). Result: mean 0, spread 1
static void band(f32*o,f32 lam,f32 spread,u32 seed){white(o,N,seed);filt(o,o,N,^(f32 kx,f32 ky){f32 k=hypotf(kx,ky);if(k<.5f)return 0.0f;f32 l=logf(k*lam/TILE)/spread;return expf(-.25f*l*l)/k;});norm01(o,Z);}
static void gauss(f32*a){equalise(a,Z);PAR(y,N){for(int x=0;x<N;x++)a[y*N+x]=invnorm(a[y*N+x]);}END;} // reshape to a bell curve, so cover can be set exactly
static void slopes(const f32*h,f32*gx,f32*gy){PAR(y,N){for(int x=0;x<N;x++){int a=x+1<N?x+1:0,b=x?x-1:N-1,c=(int)y+1<N?(int)y+1:0,d=y?(int)y-1:N-1;gx[y*N+x]=(h[y*N+a]-h[y*N+b])/(2*DX);gy[y*N+x]=(h[(size_t)c*N+x]-h[(size_t)d*N+x])/(2*DX);}}END;}
static f32 rms(const f32*a){f32 m,s;stats(a,Z,&m,&s);return s;}

// 4. SPECKS AND FLECKS. gauge = distance from the middle divided by the radius in that direction (below 1 = inside), rank 0..1 (show if rank < amount)
typedef struct{f32 x,y,r,rank,tone,hx,hy;f32 s[64],f[64];}Speck;
static int cmpr(const void*a,const void*b){f32 d=((Speck*)a)->rank-((Speck*)b)->rank;return d<0?-1:d>0;}
static void shape(Speck*s,Rng*r,f32 rough,f32 oval,f32 spikes){ // an uneven outline: oval, lumpy, sometimes with points. Same area as a round one
  f32 am[10],ph[10];for(int m=2;m<10;m++){am[m]=rough*powf(m,-1.25f)*2.2f*rn(r);ph[m]=rf(r)*2*PI;}am[2]+=oval*(.5f+.9f*rf(r));f32 sa[12],sw[12],sh[12];int ns=(int)(spikes*(.6f+.8f*rf(r)));if(ns>12)ns=12;for(int k=0;k<ns;k++){sa[k]=rf(r)*2*PI;sw[k]=.13f+.20f*rf(r);sh[k]=.25f+.65f*rf(r);}
  double A=0;for(int q=0;q<64;q++){f32 t=q*2*PI/64,l=0;for(int m=2;m<10;m++)l+=am[m]*cosf(m*t+ph[m]);l=expf(clampf(l,-.9f,.9f));for(int k=0;k<ns;k++){f32 e=fabsf(remainderf(t-sa[k],2*PI))/sw[k];l+=sh[k]*expf(-e*1.3f);}s->s[q]=l;A+=l*l;}f32 g=1/sqrtf(A/64);for(int q=0;q<64;q++)s->s[q]*=g;}
static void blot(Speck*s,f32*o,Rng*r,f32 rough,f32 oval){f32 am[17],ph[17];for(int m=2;m<17;m++){am[m]=m<9?rough*powf(m/2.f,-1.35f)*2.0f*rn(r):0;ph[m]=rf(r)*2*PI;}am[2]=oval*(.5f+rf(r));double A=0;for(int q=0;q<64;q++){f32 t=q*2*PI/64,l=0;for(int m=2;m<17;m++)l+=am[m]*cosf(m*t+ph[m]);o[q]=expf(clampf(l,-.8f,.7f));A+=o[q]*o[q];}f32 g=1/sqrtf(A/64);for(int q=0;q<64;q++)o[q]*=g;}
static inline f32 edge_at(const Speck*s,f32 dx,f32 dy){f32 t=(atan2f(dy,dx)+PI)*64/(2*PI);int q=(int)t;return mixf(s->s[q&63],s->s[(q+1)&63],t-q);}
static inline f32 fringe_at(const Speck*s,f32 dx,f32 dy){f32 t=(atan2f(dy,dx)+PI)*64/(2*PI);int q=(int)t;return mixf(s->f[q&63],s->f[(q+1)&63],t-q);}
static int flecks(f32*gauge,f32*rank,f32*tone,f32*rad,f32 percm2,f32 median,f32 spread,f32 rough,f32 oval,f32 spikes,f32 clump,u32 seed){ // repeating tile. clump: 0 scattered evenly, 1 gathered in drifts
  int n=(int)(percm2*TILE*TILE/100+.5f);Speck*s=malloc(sizeof(Speck)*n);Rng r={seed};f32*c=0;if(clump>0){c=NEW(Z);band(c,9,.5f,seed+3);equalise(c,Z);}
  for(int i=0;i<n;i++){do{s[i].x=rf(&r)*TILE;s[i].y=rf(&r)*TILE;}while(c&&rf(&r)>mixf(1,sq(AT(c,(int)(s[i].x/DX),(int)(s[i].y/DX))),clump));s[i].r=median*expf(clampf(spread*rn(&r),-1.1f,1.1f));s[i].rank=rf(&r);s[i].tone=rf(&r);shape(s+i,&r,rough,oval,spikes);}
  qsort(s,n,sizeof(Speck),cmpr);for(size_t i=0;i<Z;i++){gauge[i]=4;rank[i]=1;if(tone)tone[i]=.5f;if(rad)rad[i]=median;}
  int BD=64;PAR(b,BD){int y0=b*N/BD,y1=(b+1)*N/BD;for(int i=0;i<n;i++){f32 ex=s[i].r*4.0f;int R=(int)(ex/DX)+1,cy=(int)(s[i].y/DX),cx=(int)(s[i].x/DX);
      for(int j=-R;j<=R;j++){int Y=(cy+j)&(N-1);if(Y<y0||Y>=y1)continue;for(int k=-R;k<=R;k++){f32 dx=(cx+k+.5f)*DX-s[i].x,dy=(cy+j+.5f)*DX-s[i].y,d=sqrtf(dx*dx+dy*dy);if(d>ex)continue;f32 g=d/(s[i].r*mixf(1,edge_at(s+i,dx,dy),smooth(3.6f,1.6f,d/s[i].r)));size_t z=(size_t)Y*N+((cx+k)&(N-1));
          f32 o=gauge[z];if(o>=1.15f&&g<(rank[z]<1?o*.62f:o)){gauge[z]=g;rank[z]=s[i].rank;if(tone)tone[z]=s[i].tone;if(rad)rad[z]=s[i].r;}}}}}END;free(s);free(c);return n;}

// 7. SAND GRAIN of bare clay, height in mm: rounded grains packed together with narrow valleys between them, finer grit on top, some proud grains and a few pits
static void sand(f32*h,f32 lam,f32 rmsmm,u32 seed){f32*g=NEW(Z),*k=NEW(Z),*t=NEW(Z),*r=NEW(Z);band(h,lam,.26f,seed);band(g,lam*.42f,.30f,seed+1);band(k,lam*2.6f,.40f,seed+2);
  PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;f32 n=h[i];n=-logf(1+expf(-1.7f*(n+.35f)));h[i]=n*(1+.35f*clampf(k[i],-2,2))+.20f*g[i]+.22f*k[i];}}END;norm01(h,Z);for(size_t i=0;i<Z;i++)h[i]*=rmsmm;
  flecks(g,k,t,r,45,.22f,.35f,.05f,.14f,0,0,seed+5);PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;f32 q=g[i]/1.35f;if(q<1&&k[i]<1){f32 d=1-q*q;h[i]+=.16f*r[i]*d*d*(.25f+t[i]);}}}END;
  flecks(g,k,t,r,9,.13f,.4f,.08f,.2f,0,0,seed+6);PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;f32 q=g[i]/1.3f;if(q<1&&k[i]<1){f32 d=1-q*q;h[i]-=.45f*r[i]*d*d;}}}END;free(g);free(k);free(t);free(r);}

// ---- writing pictures: 8-bit TGA for patterns, half-float EXR where smooth shine depends on it, and small previews
static const char*OUT;static char PATH_[1200];
static const char*fn(const char*n,const char*e){snprintf(PATH_,1200,"%s/%s.%s",OUT,n,e);return PATH_;}
static f32*halve(const f32*a){int M=N/2;f32*o=NEW((size_t)M*M);PAR(y,M){for(int x=0;x<M;x++)o[y*M+x]=.25f*(a[2*y*N+2*x]+a[2*y*N+2*x+1]+a[(2*y+1)*N+2*x]+a[(2*y+1)*N+2*x+1]);}END;return o;}
static void prev(const char*nm,int n,f32*const*c){int P=512;static uint8_t b[512*2+0][1];(void)b;uint8_t*o=malloc((size_t)P*4*P);for(int k=0;k<4;k++)for(int y=0;y<P;y++)for(int x=0;x<P;x++)o[(size_t)y*P*4+k*P+x]=sat(c[k][(size_t)y*n+x])*255;char q[99];snprintf(q,99,"p_%s",nm);png(fn(q,"png"),P*4,P,1,o);free(o);} // first 512 dots of each layer at full size
static void enc(f32*a,f32 mul,f32 add){PAR(y,N){for(int x=0;x<N;x++)a[y*N+x]=a[y*N+x]*mul+add;}END;}
static void save(const char*nm,int small,int hdr_,f32*r,f32*g,f32*b,f32*a){static f32*c[4];c[0]=r;c[1]=g;c[2]=b;c[3]=a;int n=N;if(small){n=N/2;for(int k=0;k<4;k++)c[k]=halve(c[k]);}if(hdr_)exr(fn(nm,"exr"),n,n,4,c);else tga(fn(nm,"tga"),n,n,4,c);if(!hdr_)prev(nm,n,c);if(small)for(int k=0;k<4;k++)free(c[k]);}

// ---- the bowl's own shape: position along the section -> radius and height
static int np;static f32*ps,*pr,*pz;static f32 S,SLIP;
static f32 lk(const f32*a,f32 s){int i=0,j=np-1;s=clampf(s,0,S);while(j-i>1){int m=(i+j)/2;if(ps[m]<=s)i=m;else j=m;}return a[i]+(a[j]-a[i])*sat((s-ps[i])/(ps[j]-ps[i]));}
static f32 s_at_height(f32 z){for(f32 s=SLIP;s<S;s+=.02f)if(lk(pz,s)<=z)return s;return S;}
// 5. CRACKLE. Cracks open one after another at the point furthest from other cracks, cross the shortest way, turn to meet at right angles and stop.
// Stored: dist = mm to the nearest crack, birth = half the width (mm) of the piece it split. Show a crack where birth > spacing/2, spacing = c * glaze thickness
#define CM 1024
static const f32 CX=100.0f/CM;
static f32 cd(const f32*D,f32 x,f32 y){x/=CX;y/=CX;int X=(int)floorf(x),Y=(int)floorf(y);f32 u=x-X,v=y-Y;
  #define D_(a,b) D[(size_t)((b)&(CM-1))*CM+((a)&(CM-1))]
  return mixf(mixf(D_(X,Y),D_(X+1,Y),u),mixf(D_(X,Y+1),D_(X+1,Y+1),u),v);}
static int crackle(f32*dist,f32*birth,f32 smin,f32 wob,u32 seed){size_t m=(size_t)CM*CM;f32*D=malloc(m*4),*BI=malloc(m*4);for(size_t i=0;i<m;i++){D[i]=22;BI[i]=99;}Rng r={seed};size_t Z=(size_t)N*N;for(size_t i=0;i<Z;i++){dist[i]=9;birth[i]=0;}
  f32(*P)[2]=malloc(8*20000);int made=0,fail=0;f32 cap=22;
  while(made<20000&&fail<400){f32 bx=0,by=0,bs=0;int tries=cap>8?64:400;for(int k=0;k<tries;k++){f32 x=rf(&r)*TILE,y=rf(&r)*TILE,d=cd(D,x,y)*(.8f+.2f*rf(&r));if(d>bs){bs=d;bx=x;by=y;}}
    for(int k=0;k<12;k++){f32 e=.15f*bs,x=bx+(rf(&r)-.5f)*2*e,y=by+(rf(&r)-.5f)*2*e;if(cd(D,x,y)>cd(D,bx,by)){bx=x;by=y;}}
    f32 B=cd(D,bx,by);cap=B;if(B<smin*.5f){fail++;continue;}fail=0;
    // direction: shortest way across the piece, by stepping along the distance field, with some scatter
    f32 best=1e9,ba=0;for(int k=0;k<18;k++){f32 a=(k+rf(&r))*PI/18,len=0;for(int s=-1;s<=1;s+=2){f32 t=.6f*B;while(t<60){f32 d=cd(D,bx+s*t*cosf(a),by+s*t*sinf(a));if(d<.12f)break;t+=fmaxf(d*.8f,.1f);}len+=t;}len*=1+.35f*rf(&r);if(len<best){best=len;ba=a;}}
    static f32 T[2][6000][2];int nt[2]={0,0};f32 pb=99;
    for(int s=0;s<2;s++){f32 x=bx,y=by,a=ba+(s?PI:0),st=.2f,cv=0;for(int k=0;k<1200;k++){cv=.9f*cv+wob*.05f*rn(&r)/sqrtf(1+.3f*B);a+=cv*st*2;f32 d=cd(D,x,y);
          if(d<.55f*B){f32 e=.25f,gx=cd(D,x+e,y)-cd(D,x-e,y),gy=cd(D,x,y+e)-cd(D,x,y-e),g=hypotf(gx,gy)+1e-6f;f32 cx=cosf(a),cy=sinf(a),dt=-(gx*cx+gy*cy)/g;if(dt>-.35f){f32 w=(dt>.3f?.22f:.40f)*(1-d/(.55f*B));a=atan2f(cy*(1-w)-gy/g*w,cx*(1-w)-gx/g*w);}}
          x+=st*cosf(a);y+=st*sinf(a);T[s][nt[s]][0]=x;T[s][nt[s]][1]=y;nt[s]++;d=cd(D,x,y);if(d<.14f){int X=(int)(x/CX+.5f),Y=(int)(y/CX+.5f);f32 q=99;for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++)if(D_(X+i,Y+j)<.12f)q=fminf(q,D_(0,0)*0+BI[(size_t)((Y+j)&(CM-1))*CM+((X+i)&(CM-1))]);if(q<pb)pb=q;break;}
          int hit=0;for(int o=0;o<2&&!hit;o++)for(int j=0;j<nt[o];j++){int near=o==s?(nt[s]-j)<30:(j+nt[s])<30;if(near)continue;if(fabsf(wrapd(T[o][j][0]-x))<.2f&&fabsf(wrapd(T[o][j][1]-y))<.2f){hit=1;break;}}if(hit)break;}}
    if(pb<99)B=fminf(B,pb*.999f); // never outlives the crack it ends on
    int np=0;for(int k=nt[1]-1;k>=0;k--){P[np][0]=T[1][k][0];P[np][1]=T[1][k][1];np++;}P[np][0]=bx;P[np++][1]=by;for(int k=0;k<nt[0];k++){P[np][0]=T[0][k][0];P[np][1]=T[0][k][1];np++;}
    // update the coarse distance (points thinned while pieces are still large) and write the fine lines
    int sk=(int)clampf(B*.12f/.2f,1,12);int R=(int)(fminf(cap*1.6f+1,22)/CX);int np_=np;f32(*Q)[2]=P;PAR(b,32){int y0=b*CM/32,y1=(b+1)*CM/32;for(int k=0;k<np_;k+=sk){f32 fx=Q[k][0]/CX,fy=Q[k][1]/CX;int X=(int)floorf(fx),Y=(int)floorf(fy);for(int j=-R;j<=R;j++){int yy=(Y+j)&(CM-1);if(yy<y0||yy>=y1)continue;for(int i=-R;i<=R;i++){f32 dx=(X+i-fx)*CX,dy=(Y+j-fy)*CX,d2=dx*dx+dy*dy;size_t z=(size_t)yy*CM+((X+i)&(CM-1));if(d2<D[z]*D[z])D[z]=sqrtf(d2);}}}}END; // far field from thinned points, then every point close by
    PAR(b,32){int y0=b*CM/32,y1=(b+1)*CM/32;for(int k=0;k<np_;k++){f32 fx=Q[k][0]/CX,fy=Q[k][1]/CX;int X=(int)floorf(fx),Y=(int)floorf(fy);for(int j=-16;j<=16;j++){int yy=(Y+j)&(CM-1);if(yy<y0||yy>=y1)continue;for(int i=-16;i<=16;i++){f32 dx=(X+i-fx)*CX,dy=(Y+j-fy)*CX,d2=dx*dx+dy*dy;size_t z=(size_t)yy*CM+((X+i)&(CM-1));if(d2<D[z]*D[z])D[z]=sqrtf(d2);}}}}END;
    for(int k=0;k<np;k++){int X=(int)floorf(P[k][0]/CX+.5f),Y=(int)floorf(P[k][1]/CX+.5f);for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){size_t z=(size_t)((Y+j)&(CM-1))*CM+((X+i)&(CM-1));if(BI[z]>98)BI[z]=B;}}
    for(int k=0;k+1<np;k++){f32 ax=P[k][0],ay=P[k][1],ux=P[k+1][0]-ax,uy=P[k+1][1]-ay,uu=ux*ux+uy*uy+1e-9f;int X=(int)(ax/DX),Y=(int)(ay/DX),q=(int)(.7f/DX);for(int j=-q;j<=q;j++)for(int i=-q;i<=q;i++){f32 qx=(X+i+.5f)*DX-ax,qy=(Y+j+.5f)*DX-ay,t=sat((qx*ux+qy*uy)/uu),d=hypotf(qx-t*ux,qy-t*uy);size_t z=(size_t)((Y+j)&(N-1))*N+((X+i)&(N-1));if(d<dist[z]&&!(dist[z]<.06f&&birth[z]>B)){dist[z]=d;birth[z]=B;}}}
    made++;}
  free(D);free(BI);free(P);return made;}

// 6. CRAWL BEADS. Glaze cracked into cells, drawn back into rounded islands: cells -> gap -> area-keeping rounding (blur and re-threshold) -> dome from the distance to the edge
static void beads(f32*in,f32*half/*height*/,f32 cell,f32 cover,f32 roundmm,u32 seed){Rng r={seed};int G=(int)(TILE/cell+.5f);f32 gs=TILE/G;f32*sx=NEW(G*G),*sy=NEW(G*G),*sw=NEW(G*G);for(int i=0;i<G*G;i++){sx[i]=((i%G)+.5f+.85f*(rf(&r)-.5f))*gs;sy[i]=((i/G)+.5f+.85f*(rf(&r)-.5f))*gs;sw[i]=.52f*gs*fminf(rn(&r),1.7f);}
  size_t Z=(size_t)N*N;f32*f=NEW(Z);PAR(y,N){for(int x=0;x<N;x++){f32 px=(x+.5f)*DX,py=(y+.5f)*DX,a=1e9,b=1e9;int cx=(int)(px/gs),cy=(int)(py/gs);px+=.35f*gnoise(x*DX/2.5f,y*DX/2.5f,40,40,seed+3);py+=.35f*gnoise(x*DX/2.5f,y*DX/2.5f,40,40,seed+4);
      for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){int c=((cy+j+G)%G)*G+(cx+i+G)%G;f32 d=hypotf(wrapd(px-sx[c]),wrapd(py-sy[c]))-sw[c];if(d<a){b=a;a=d;}else if(d<b)b=d;}f32 near=0,T=.24f*gs;for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){int c=((cy+j+G)%G)*G+(cx+i+G)%G;near+=expf(-(hypotf(wrapd(px-sx[c]),wrapd(py-sy[c]))-sw[c]-a)/T);}
      f[y*N+x]=-T*logf(fmaxf(near-1,1e-12f));}}END; // every neighbour pushes a little, so drops come out round instead of many-sided
  uint8_t*m=malloc(Z);equalise(f,Z);for(int it=0;it<6;it++){f32 s=roundmm*(it<3?1:.6f);if(it)filt(f,f,N,^(f32 kx,f32 ky){f32 k=2*PI*hypotf(kx,ky)/TILE*s;return expf(-.5f*k*k);});equalise(f,Z);if(it<5)for(size_t i=0;i<Z;i++)f[i]=f[i]>1-cover?1:0;}
  // dome: solve lap(u) = -1 inside, u = 0 outside (a liquid cap of even pressure) on a half-size grid, red-black over-relaxation
  int H=N/2;f32*u=NEW((size_t)H*H),dx=2*DX,om=1.86f;for(int it=0;it<90;it++)for(int c=0;c<2;c++){PAR(y,H){for(int x=((int)y+c)&1;x<H;x+=2){size_t i=y*H+x;if(f[(size_t)(2*y)*N+2*x]<=1-cover){u[i]=0;continue;}
      f32 q=.25f*(u[y*H+((x+1)&(H-1))]+u[y*H+((x-1)&(H-1))]+u[((y+1)&(H-1))*H+x]+u[((y-1)&(H-1))*H+x]+dx*dx);u[i]+=om*(q-u[i]);}}END;}
  f32 sm=.22f*cell;PAR(y,N){for(int x=0;x<N;x++){f32 X=(x-.5f)/2,Y=((f32)y-.5f)/2;int a=(int)floorf(X),b=(int)floorf(Y);f32 p=X-a,q=Y-b;
      #define U_(i,j) u[(size_t)((j)&(H-1))*H+((i)&(H-1))]
      f32 v=mixf(mixf(U_(a,b),U_(a+1,b),p),mixf(U_(a,b+1),U_(a+1,b+1),p),q);half[y*N+x]=sqrtf(v+sm*sm)-sm;in[y*N+x]=f[y*N+x]-(1-cover);}}END; // half = height for contact slope 1, in = rank above the edge
  free(f);free(m);free(u);free(sx);free(sy);free(sw);}


int main(int ac,char**av){OUT=av[4];const char*only=ac>5?av[5]:"";
  FILE*f=fopen(av[1],"r");int lip,last;if(!f||fscanf(f,"%d %d %d",&np,&lip,&last)!=3)return 1;ps=NEW(np);pr=NEW(np);pz=NEW(np);f32 q1,q2;for(int i=0;i<np;i++)if(fscanf(f,"%f %f %f %f %f",ps+i,pr+i,pz+i,&q1,&q2)!=5)return 1;fclose(f);S=ps[np-1];SLIP=ps[lip];
  f32*a=NEW(Z),*b=NEW(Z),*c=NEW(Z),*d=NEW(Z),*e=NEW(Z),*g=NEW(Z);double t;
  #define DO(s) if(!*only||strstr(only,s))
  DO("clay"){t=now(); // R,G slope of the fired clay grain, B pepper (fine light and dark grain), A tiny iron specks (0.1 to 0.32 mm)
    sand(a,.62f,.0185f,71);slopes(a,b,c);printf("clay grain: height %.4f mm, slope %.3f\n",rms(a),rms(b));band(d,.56f,.46f,74);filt(a,e,N,^(f32 kx,f32 ky){f32 k=hypotf(kx,ky);if(k<.5f)return 0.0f;f32 l=logf(k*.60f/TILE)/.46f;return expf(-.25f*l*l);});norm01(e,Z);PAR(y,N){for(int x=0;x<N;x++)d[y*N+x]=.8f*d[y*N+x]+.6f*e[y*N+x];}END;norm01(d,Z);
    f32*op=g;{int n=(int)(58*TILE*TILE/100);Speck*s=malloc(sizeof(Speck)*n);Rng r={97};for(int i=0;i<n;i++){f32 p=2.2f,A=powf(.12f,-p),B=powf(.34f,-p),dd=powf(A+(B-A)*rf(&r),-1/p);s[i].x=rf(&r)*TILE;s[i].y=rf(&r)*TILE;s[i].r=.5f*dd*1.35f;s[i].tone=(.22f+.78f*rf(&r))*(.6f+.4f*smooth(.12f,.25f,dd));shape(s+i,&r,.10f,.18f,0);}memset(op,0,Z*4);
      PAR(bn,64){int y0=bn*N/64,y1=(bn+1)*N/64;for(int i=0;i<n;i++){int R=(int)(s[i].r*2.2f/DX)+3,cy=(int)(s[i].y/DX),cx=(int)(s[i].x/DX);for(int j=-R;j<=R;j++){int Y=(cy+j)&(N-1);if(Y<y0||Y>=y1)continue;for(int k=-R;k<=R;k++){f32 dx=(cx+k+.5f)*DX-s[i].x,dy=(cy+j+.5f)*DX-s[i].y,q=hypotf(dx,dy)-s[i].r*edge_at(s+i,dx,dy);size_t z=(size_t)Y*N+((cx+k)&(N-1));op[z]=fmaxf(op[z],s[i].tone*(1-smooth(-.07f,.06f,q)));}}}}END;free(s);}
    enc(b,1/1.6f,.5f);enc(c,1/1.6f,.5f);enc(d,.125f,.5f);save("T_Clay",0,0,b,c,d,op);printf("clay %.1f s\n",now()-t);}
  DO("skin"){t=now(); // R,G slope of the melted surface, B its height, A pinholes. Half-float: shine shows the smallest step
    static const f32 lo[4]={.35f,1,3,10},am[4]={.0016f,.0042f,.0042f,.0040f};memset(a,0,Z*4);for(int k=0;k<4;k++){band(d,lo[k]*1.75f,.40f,81+k);for(size_t i=0;i<Z;i++)a[i]+=am[k]*d[i];}
    f32*rk=e,*rr=g;flecks(d,rk,0,rr,4.5f,.17f,.42f,.05f,.05f,0,0,91);PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;f32 q=d[i];d[i]=rk[i]<1?1-smooth(.35f,1.05f,q):0;if(rk[i]<1)a[i]-=.18f*rr[i]*sq(1-sq(fminf(q/1.15f,1)));}}END;
    slopes(a,b,c);printf("glaze skin: height %.4f mm, slope %.4f\n",rms(a),rms(b));enc(a,1/.0075f,0);save("T_Skin",1,1,b,c,a,d);printf("skin %.1f s\n",now()-t);}
  DO("fields"){t=now(); // four kinds of colour drift, each a bell curve (value = z/8 + 0.5): R mist and cloud, G fine crystal grain, B lichen patches with grainy edges, A rutile droplets
    band(a,4,.72f,101);gauss(a);
    band(b,.85f,.34f,103);f32*bw=e;band(bw,.45f,.30f,104);PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;b[i]=b[i]-.55f*fabsf(bw[i]);}}END;gauss(b);
    band(c,4,.42f,105);band(d,1.5f,.45f,106);band(e,.55f,.35f,107);for(size_t i=0;i<Z;i++)c[i]=c[i]+.42f*d[i]+.26f*e[i];gauss(c);
    mottle(d,e,2.6f,.60f,6,11);mottle(e,g,.9f,.45f,3,12);for(size_t i=0;i<Z;i++)d[i]+=.40f*e[i];gauss(d);
    for(int k=0;k<4;k++)enc((f32*[]){a,b,c,d}[k],.125f,.5f);save("T_Fields",1,0,a,b,c,d);printf("fields %.1f s\n",now()-t);}
  DO("streak"){t=now(); // runs down the wall (picture height = downhill): R fine threads, G broad ribbons, B rivulets that merge, A short runs
    f32*q[4]={a,b,c,d};f32 run[4]={2.5f,6,14,45};streaks(q,run,1.0f,.50f,21);f32*u=NEW(Z),*v=NEW(Z),*w=NEW(Z),*x_=NEW(Z);f32*q2[4]={u,v,w,x_};f32 run2[4]={4,9,22,70};streaks(q2,run2,3.4f,.55f,27);
    gauss(b);gauss(d);gauss(x_);gauss(w);for(size_t i=0;i<Z;i++){a[i]=w[i];c[i]=.80f*x_[i]+.45f*d[i];}gauss(c); // a: broad ribbons, b: short runs, c: rivulets, d: fine threads
    for(int k=0;k<4;k++)enc((f32*[]){a,b,c,d}[k],.125f,.5f);save("T_Streaks",1,0,d,a,c,b);free(u);free(v);free(w);free(x_);printf("streaks %.1f s\n",now()-t);}
  DO("fleck"){t=now(); // R uneven flecks (gauge/4), G their rank, B spiky crystals (gauge/4), A their rank
    int n=flecks(a,b,0,0,150,.21f,.40f,.17f,.20f,0,.35f,41);int m=flecks(c,d,0,0,42,.40f,.42f,.14f,.25f,7,.25f,43);enc(a,.25f,0);enc(c,.25f,0);save("T_Flecks",0,0,a,b,c,d);printf("flecks %d and crystals %d, %.1f s\n",n,m,now()-t);}
  DO("bloom"){t=now(); // crystal blooms: R order of arrival (value below c covers exactly c of the surface), G fibres, B distance to the meeting line, A distance from the seed
    f32*dd=g;blooms(a,b,c,d,e,2.6f,2.6f,.16f,.12f,31);PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;b[i]=.5f+.5f*b[i];c[i]=sat(c[i]/1.5f);dd[i]=.5f+.35f*d[i];}}END;save("T_Blooms",1,0,a,b,c,dd);printf("blooms %.1f s\n",now()-t);}
  DO("crack"){t=now(); // R distance to the nearest crack (mm), G half the width of the piece it split (mm/12), B bead height, A bead cover order
    int n=crackle(a,b,1.6f,.40f,51);beads(c,d,3.6f,.57f,.32f,61);printf("cracks %d\n",n);PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;a[i]=sat(a[i]/.8f);b[i]=sat(b[i]/12);d[i]=sat(d[i]);c[i]=sat(.5f+c[i]);}}END;save("T_Crackle",0,0,a,b,d,c);printf("crackle and beads %.1f s\n",now()-t);}
  DO("speck"){t=now(); // the clay's own iron specks, each placed once on this bowl. Left half = inside seen from above, right half = outside seen from below. R gauge/4 of the dark heart, G rank, B size, A gauge/4 of the whole melted blot
    enum{W=4096,H=2048};const f32 HALF=96,PX=2*HALF/H;double area=0;for(int i=0;i+1<np;i++)area+=2*PI*.5f*(pr[i]+pr[i+1])*(ps[i+1]-ps[i])/100;
    f32 dmin=.32f,dmax=2.1f;int n=(int)(1.4*.40*(pow(dmin,-2.2)-pow(dmax,-2.2))*area);Speck*s=malloc(sizeof(Speck)*n);Rng r={2027};for(int i=0;i<n;i++){f32 A=powf(dmin,-2.2f),B=powf(dmax,-2.2f),dd=powf(A+(B-A)*rf(&r),-1/2.2f);f32 ss;do ss=rf(&r)*S;while(rf(&r)*72.6f>lk(pr,ss));s[i].x=ss;s[i].y=rf(&r)*2*PI;s[i].r=dd/2;s[i].rank=rf(&r);s[i].tone=rf(&r);f32 big=smooth(.38f,.75f,dd);blot(s+i,s[i].f,&r,.030f+.065f*big,.10f+.10f*big);blot(s+i,s[i].s,&r,.065f,.13f);f32 kh=mixf(1,rf(&r)<.20f*(1-smooth(.6f,1.0f,dd))?.02f:.35f+.55f*rf(&r),big),oa=rf(&r)*2*PI,od=rf(&r)*.30f*big*s[i].r;for(int q=0;q<64;q++)s[i].s[q]=mixf(s[i].f[q],s[i].s[q],big)*kh;s[i].hx=od*cosf(oa);s[i].hy=od*sinf(oa);}
    qsort(s,n,sizeof(Speck),cmpr);static f32*o[4];for(int k=0;k<4;k++)o[k]=NEW((size_t)W*H);for(size_t i=0;i<(size_t)W*H;i++){o[0][i]=1;o[1][i]=1;o[2][i]=.2f;o[3][i]=1;}
    PAR(bn,64){int y0=bn*H/64,y1=(bn+1)*H/64;for(int side=0;side<2;side++)for(int i=0;i<n;i++){f32 q0=side?S-s[i].x:s[i].x;if(q0>HALF+3)continue;f32 r0=fmaxf(lk(pr,s[i].x),.5f),ex=s[i].r*3.2f+.5f,bx=ex*fmaxf(1,q0/r0)*1.15f;f32 px=q0*cosf(s[i].y),py=q0*sinf(s[i].y);int R=(int)(bx/PX)+2,cx=(int)((px+HALF)/PX),cy=(int)((py+HALF)/PX);
        for(int j=-R;j<=R;j++){int Y=cy+j;if(Y<y0||Y>=y1||Y<0||Y>=H)continue;for(int k=-R;k<=R;k++){int X=cx+k;if(X<0||X>=H)continue;f32 x=(X+.5f)*PX-HALF,y=(Y+.5f)*PX-HALF,q=hypotf(x,y),ss=side?S-q:q;if(ss<0||ss>S)continue;f32 dt=remainderf(atan2f(y,x)-s[i].y,2*PI),rr=.5f*(lk(pr,ss)+r0);if(q0<4){f32 dx=x-px,dy=y-py;dt=hypotf(dx,dy);dt=0;}
              f32 ds=ss-s[i].x,tt=dt*rr;if(q0<4){ds=x-px;tt=y-py;}f32 dd=hypotf(ds,tt);if(dd>ex)continue;f32 gg=dd/(s[i].r*fringe_at(s+i,ds,tt));size_t z=(size_t)Y*W+side*H+X;f32 old=o[3][z]*4;if(old>=1.1f&&gg<(o[1][z]<1?old*.62f:old)){f32 hx=ds-s[i].hx,hy=tt-s[i].hy;o[3][z]=gg/4;o[1][z]=s[i].rank;o[2][z]=log2f(s[i].r/.125f)/4;o[0][z]=hypotf(hx,hy)/(s[i].r*fmaxf(edge_at(s+i,hx,hy),.03f))/4;}}}}}END;
    tga(fn("T_Specks","tga"),W,H,4,o);uint8_t*pv=malloc((size_t)W/2*H/2);for(int y=0;y<H/2;y++)for(int x=0;x<W/2;x++)pv[y*W/2+x]=255*mixf(.75f+.25f*smooth(.22f,.34f,o[3][(size_t)2*y*W+2*x]),0,1-smooth(.22f,.28f,o[0][(size_t)2*y*W+2*x]));png(fn("p_T_Specks","png"),W/2,H/2,1,pv);printf("%d specks over %.0f square cm, %.1f s\n",n,area,now()-t);}
  DO("form"){t=now(); // shape of the clay by hand, and the glaze flow. Across = direction round the bowl, down = distance from the middle over the lip to the foot
    enum{T=1024,R=512};size_t n=(size_t)T*R;char p[1200];f32*C=NEW(n);snprintf(p,1200,"%s/relief.bin",av[2]);f=fopen(p,"rb");if(!f||fread(C,4,n,f)!=n)return 1;fclose(f);f32 ds=S/(R-1);
    static f32*o[4];for(int k=0;k<4;k++)o[k]=NEW(n);static f32*z6[4];for(int k=0;k<4;k++)z6[k]=NEW(n*6);
    #define G(u,i,j) u[(size_t)(i)*T+((j)&(T-1))]
    PAR(i,R){f32 s=i*ds,r=fmaxf(lk(pr,s),.8f);int A=i?(int)i-1:0,B=(int)i<R-1?(int)i+1:R-1;for(int j=0;j<T;j++){f32 th=j*2*PI/T,x=s*cosf(th),y=s*sinf(th);f32 fade=smooth(1.5f,6,r);o[0][i*T+j]=(G(C,B,j)-G(C,A,j))/((B-A)*ds)*fade;o[1][i*T+j]=(G(C,i,j+1)-G(C,i,j-1))/(2*r*2*PI/T)*fade;
          o[2][i*T+j]=s<SLIP?fbm(x/26+7,y/26+7,0,0,3,.5f,61):fbm((S-s)*cosf(th)/26+70,(S-s)*sinf(th)/26+7,0,0,3,.5f,62);
          // Alex's bowl was dipped twice: a band of thicker glaze lies across the floor. Value = mm inside the band, from its two edges (one crisp, one soft)
          f32 wob=.85f*gnoise(x/6+3,2.5f,0,0,63)+.35f*gnoise(x/2.1f+3,9.5f,0,0,64)+1.6f*gnoise(x/31+3,5.5f,0,0,65);f32 e1=(23+wob)-y,e2=y-(-14-.5f*wob+1.2f*gnoise(x/11+9,1.5f,0,0,66));o[3][i*T+j]=smooth(-1.6f,1.4f,e1)*smooth(-2.3f,2.1f,e2);}}END;
    exr(fn("T_Form","exr"),T,R,4,o);
    f32*h=NEW(n*2);for(int m=0;m<6;m++){snprintf(p,1200,"%s/film_%d.bin",av[2],m);f=fopen(p,"rb");if(!f||fread(h,4,n*2,f)!=n*2)return 1;fclose(f);f32*X=h+n;int L=(int)(ps[last]/ds+.5f);for(int i=L+1;i<R;i++)for(int j=0;j<T;j++){G(h,i,j)=G(h,L,j);G(X,i,j)=G(X,L,j)+(i-L)*ds;}
      PAR(i,R){f32 s=i*ds,r=fmaxf(lk(pr,s),.8f),fade=smooth(1.5f,6,r);int A=i?(int)i-1:0,B=(int)i<R-1?(int)i+1:R-1;for(int j=0;j<T;j++){size_t q=((size_t)m*R+i)*T+j;z6[0][q]=G(h,i,j)/.5f;z6[1][q]=fminf(fmaxf(s-G(X,i,j),-26),26);z6[2][q]=(G(h,B,j)-G(h,A,j))/((B-A)*ds)/.5f*fade*((int)i<=L?1:0);z6[3][q]=(G(h,i,j+1)-G(h,i,j-1))/(2*r*2*PI/T)/.5f*fade;}}END;
      double tm=0,tv=0;for(int i=0;i<=L;i++)for(int j=0;j<T;j++){tm=fmax(tm,fabs(s_at_height(99)*0+(i*ds-G(X,i,j))));tv+=i*ds-G(X,i,j);}printf("melt step %d: glaze travels up to %.1f mm\n",m,tm);}
    exr(fn("T_Film","exr"),T,R*6,4,z6);
    // the lower edge of the glaze: R distance along the section (mm), G how far drips reach at this spot (0..1), B height of the thick white patches above it (mm), A small wobble
    static const f32 LD[16]={0,26,36,50,62,74,84,92,100,122,138,152,185,220,260,300},LZ[16]={9,8.1,8.5,11,9.9,7.4,7.8,9.9,11.8,11.8,13.3,14.5,13,10.5,9.5,11};enum{TL=2048};static f32*l[4];for(int k=0;k<4;k++)l[k]=NEW(TL*4);
    PAR(j,TL){f32 u=(f32)j/TL,deg=360-u*360;if(deg>=360)deg-=360;f32 x[18],y[18];int m=0;for(int k=0;k<16;k++){x[m]=LD[k];y[m++]=LZ[k];}x[m]=340;y[m++]=10;x[m]=360;y[m++]=9;int k=0;while(k<m-2&&x[k+1]<deg)k++;f32 tt=(deg-x[k])/(x[k+1]-x[k]);tt=tt*tt*(3-2*tt);f32 zz=mixf(y[k],y[k+1],tt);
      f32 wb=.30f*gnoise(u*42,.5f,42,0,71)+.16f*gnoise(u*110,.5f,110,0,72)+.07f*gnoise(u*290,.5f,290,0,73);f32 dr=0;for(int q=0;q<3;q++){int M=q?q==1?31:47:19;f32 v=u*M+.35f*gnoise(u*M*.5f,.5f,0,0,75),fr=v-floorf(v);u32 id=hash3(((int)floorf(v)%M+M)%M,q,77);f32 w=.10f+.10f*rnd(id),c0=.3f+.4f*rnd(hash1(id)),am=rnd(hash1(id+5));am=am*am*am;dr=fmaxf(dr,am*expf(-sq((fr-c0)/w)*.5f));}
      f32 pt=0;static const f32 PD[2]={87,39},PW[2]={14,12};for(int q=0;q<2;q++){f32 z=fabsf(remainderf(deg-PD[q],360))/PW[q];pt=fmaxf(pt,(q?5:8)*powf(fmaxf(0,1-z*z),.35f)*(1+.16f*gnoise(u*30,.5f,30,0,78)));}for(int r_=0;r_<4;r_++){l[0][r_*TL+j]=s_at_height(zz)+wb;l[1][r_*TL+j]=sat(dr);l[2][r_*TL+j]=pt;l[3][r_*TL+j]=wb;}}END;
    exr(fn("T_Line","exr"),TL,4,4,l);printf("form, flow and glaze line %.1f s\n",now()-t);}
  DO("table"){t=now(); // the table top: smooth limewashed plaster. One tile stands for 500 mm. R broad tone, G trowel marks and fine tone, B,A slope of the surface
    band(a,34,.75f,201);band(b,3.2f,.7f,202);band(c,.9f,.6f,203);white(d,N,204);filt(d,d,N,^(f32 kx,f32 ky){f32 k=hypotf(kx,ky);if(k<.5f)return 0.0f;f32 c1=kx*.94f+ky*.34f,s1=-kx*.34f+ky*.94f;f32 l=logf((fabsf(s1)+.02f*k+.01f)*1.6f/TILE)/.6f;return expf(-.5f*l*l)*expf(-.5f*sq(c1*9/TILE))/sqrtf(k);});norm01(d,Z);
    PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;e[i]=.010f*b[i]+.0032f*c[i]+.0035f*d[i];b[i]=.55f*b[i]+.35f*c[i]+.6f*d[i];}}END;flecks(d,g,0,c,.30f,.16f,.5f,.10f,.15f,0,.4f,207);PAR(y,N){for(int x=0;x<N;x++){size_t i=y*N+x;f32 q=d[i]/1.2f;if(q<1&&g[i]<1){e[i]-=.030f*sq(1-q*q);b[i]-=1.4f*sq(1-q*q);}}}END;slopes(e,c,d);printf("table slope %.4f\n",rms(c));
    norm01(b,Z);enc(a,.125f,.5f);enc(b,.125f,.5f);enc(c,1/.16f,.5f);enc(d,1/.16f,.5f);save("T_Table",0,0,a,b,c,d);printf("table %.1f s\n",now()-t);}
  DO("light"){f=fopen(av[3],"rb");static f32 T4[48*48][4];if(!f||fread(T4,16,48*48,f)!=48*48)return 1;fclose(f);static f32*o[4];for(int k=0;k<4;k++){o[k]=NEW(48*48);for(int i=0;i<48*48;i++)o[k][i]=T4[i][k];}exr(fn("T_LightTable","exr"),48,48,4,o);printf("light table written\n");}
  return 0;}
