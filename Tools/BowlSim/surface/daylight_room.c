// A simple pottery room lit only by daylight through a window, worked out by following light rays (path tracing). Everything here is made up; no photos are used.
// Units: mm of the real world. The bowl stands at 0,0,0 on a table. X = away from the camera is negative, +Y = towards the window, Z = up.
// room <out folder> <samples>  ->  room_light.hdr (all light except the window itself), room_view.hdr (with the window, for the blurred background), T_Window.exr (the sky as seen through the window, without the bars)
#include "common.h"
#include "pngout.h"
static inline float sq_(float x){return x*x;}
typedef struct{f32 x,y,z;}V;
static inline V v(f32 x,f32 y,f32 z){return (V){x,y,z};} static inline V add(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);} static inline V sub(V a,V b){return v(a.x-b.x,a.y-b.y,a.z-b.z);} static inline V mul(V a,f32 k){return v(a.x*k,a.y*k,a.z*k);} static inline V had(V a,V b){return v(a.x*b.x,a.y*b.y,a.z*b.z);}
static inline f32 dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;} static inline V nrm(V a){return mul(a,1/sqrtf(dot(a,a)));}
typedef struct{V a,b,c;int k;f32 r;}Box; // k 0 box, 1 upright cylinder (a = centre of base, b.z = height, r), 2 ball
static Box B[256];static int nb=0;
static void box(f32 x0,f32 x1,f32 y0,f32 y1,f32 z0,f32 z1,V c){B[nb++]=(Box){v(x0,y0,z0),v(x1,y1,z1),c,0,0};}
static void cyl(f32 x,f32 y,f32 z,f32 h,f32 r,V c){B[nb++]=(Box){v(x,y,z),v(0,0,h),c,1,r};}
static void card(f32 x,f32 y,f32 h,f32 half,f32 nx,f32 ny,V c){f32 l=hypotf(nx,ny);B[nb++]=(Box){v(x,y,0),v(nx/l,ny/l,h),c,3,half};} // a flat card standing on the table, facing (nx, ny)
static void ball(f32 x,f32 y,f32 z,f32 r,V c){B[nb++]=(Box){v(x,y,z),v(0,0,0),c,2,r};}
#define X0 -2700.f
#define X1 2300.f
#define Y0 -2900.f
#define Y1 1250.f
#define Z0 -750.f
#define Z1 1850.f
// windows in the +Y wall: x range, z range
#define NW 2
static const f32 WN[NW][4]={{-750,550,430,1690},{-2250,-1550,430,1690}};
static V sky(V d){ // what is outside: bright overcast sky, softer near the horizon, blurred trees and a wall below
  f32 e=asinf(clampf(d.z,-1,1)),a=atan2f(d.x,d.y);f32 t=.055f+.05f*gnoise(a*3.1f,.5f,0,0,5)+.03f*gnoise(a*9,1.5f,0,0,6);f32 sk=smooth(t-.03f,t+.03f,e);
  f32 cl=1+.22f*fbm(a*1.7f,e*4,0,0,4,.5f,9);V s=mul(v(.93f,.98f,1.06f),(.62f+.55f*smooth(0,1.1f,e))*cl);V g=mul(v(.105f,.12f,.075f),1+.8f*fbm(a*7,e*9,0,0,3,.6f,12));if(e<-.12f)g=v(.16f,.155f,.14f);return add(mul(s,sk),mul(g,1-sk));}
static int inwin(V p){for(int i=0;i<NW;i++)if(p.x>WN[i][0]&&p.x<WN[i][1]&&p.z>WN[i][2]&&p.z<WN[i][3])return i+1;return 0;}
typedef struct{f32 t;V n,c;int out;}Hit;
static Hit trace(V o,V d){Hit h={1e9f,{0,0,0},{0,0,0},0};V i=v(1/d.x,1/d.y,1/d.z);
  for(int k=0;k<nb;k++){Box*b=B+k;
    if(b->k==0){f32 ax=(b->a.x-o.x)*i.x,bx=(b->b.x-o.x)*i.x,ay=(b->a.y-o.y)*i.y,by=(b->b.y-o.y)*i.y,az=(b->a.z-o.z)*i.z,bz=(b->b.z-o.z)*i.z;f32 lx=fminf(ax,bx),ly=fminf(ay,by),lz=fminf(az,bz),n=fmaxf(fmaxf(lx,ly),lz),f=fminf(fminf(fmaxf(ax,bx),fmaxf(ay,by)),fmaxf(az,bz));
      if(n<=f&&n>.5f&&n<h.t){h.t=n;h.c=b->c;h.n=n==lx?v(d.x>0?-1:1,0,0):n==ly?v(0,d.y>0?-1:1,0):v(0,0,d.z>0?-1:1);}}
    else if(b->k==3){f32 nx=b->b.x,ny=b->b.y,q=d.x*nx+d.y*ny,t=((b->a.x-o.x)*nx+(b->a.y-o.y)*ny)/(fabsf(q)<1e-6f?1e-6f:q);if(t>.5f&&t<h.t){f32 px=o.x+t*d.x-b->a.x,py=o.y+t*d.y-b->a.y,z=o.z+t*d.z;if(z>0&&z<b->b.z&&fabsf(px*-ny+py*nx)<b->r){h.t=t;h.c=b->c;h.n=q<0?v(nx,ny,0):v(-nx,-ny,0);}}}
    else if(b->k==2){V q=sub(o,b->a);f32 bb=dot(q,d),c=dot(q,q)-b->r*b->r,D=bb*bb-c;if(D>0){f32 t=-bb-sqrtf(D);if(t>.5f&&t<h.t){h.t=t;h.c=b->c;h.n=mul(add(q,mul(d,t)),1/b->r);}}}
    else{f32 ox=o.x-b->a.x,oy=o.y-b->a.y,A=d.x*d.x+d.y*d.y,bb=ox*d.x+oy*d.y,c=ox*ox+oy*oy-b->r*b->r,D=bb*bb-A*c;if(D>0){f32 t=(-bb-sqrtf(D))/A,z=o.z+t*d.z-b->a.z;if(t>.5f&&t<h.t&&z>0&&z<b->b.z){h.t=t;h.c=b->c;h.n=v((ox+t*d.x)/b->r,(oy+t*d.y)/b->r,0);}
        f32 tt=(b->a.z+b->b.z-o.z)*i.z;f32 px=ox+tt*d.x,py=oy+tt*d.y;if(tt>.5f&&tt<h.t&&px*px+py*py<b->r*b->r){h.t=tt;h.c=mul(b->c,.35f);h.n=v(0,0,d.z>0?-1:1);}}}}
  // the room itself, seen from inside
  f32 tx=((d.x>0?X1:X0)-o.x)*i.x,ty=((d.y>0?Y1:Y0)-o.y)*i.y,tz=((d.z>0?Z1:Z0)-o.z)*i.z,t=fminf(tx,fminf(ty,tz));
  if(t<h.t){V p=add(o,mul(d,t));h.t=t;if(t==ty&&d.y>0&&inwin(p)){h.out=1;return h;}
    if(t==tz){if(d.z>0){h.n=v(0,0,-1);h.c=v(.80f,.79f,.76f);}else{h.n=v(0,0,1);f32 pl=floorf(p.y/140);h.c=mul(v(.40f,.29f,.19f),.85f+.3f*rnd(hash3((int)pl,3,8)));}}
    else{h.n=t==tx?v(d.x>0?-1:1,0,0):v(0,d.y>0?-1:1,0);h.c=v(.76f,.745f,.71f);if(p.z<-640)h.c=v(.7f,.7f,.68f);}}
  return h;}
static V window_only(V d0,V p){V q=sub(p,v(0,0,0));(void)q;return sky(d0);}
static V cosdir(V n,Rng*r){f32 u=rf(r),a=2*PI*rf(r),s=sqrtf(u);V t=fabsf(n.x)>.5f?v(0,1,0):v(1,0,0);V b=nrm(v(n.y*t.z-n.z*t.y,n.z*t.x-n.x*t.z,n.x*t.y-n.y*t.x));V c=v(n.y*b.z-n.z*b.y,n.z*b.x-n.x*b.z,n.x*b.y-n.y*b.x);return nrm(add(add(mul(b,s*cosf(a)),mul(c,s*sinf(a))),mul(n,sqrtf(1-u))));}
static V light(V p,V n,Rng*r){V L=v(0,0,0);for(int w=0;w<NW;w++){f32 W=WN[w][1]-WN[w][0],H=WN[w][3]-WN[w][2];V q=v(WN[w][0]+W*rf(r),Y1,WN[w][2]+H*rf(r));V d=sub(q,p);f32 l2=dot(d,d);d=mul(d,1/sqrtf(l2));l2=fmaxf(l2,240*240);f32 c=dot(n,d);if(c<=0||d.y<=0)continue;Hit h=trace(add(p,mul(n,.6f)),d);if(h.out)L=add(L,mul(sky(d),c*d.y*W*H/(l2*PI)));}return L;}
static V radiance(V o,V d,Rng*r,int*win,V*alb,V*nn){V T=v(1,1,1),L=v(0,0,0);*win=0;
  for(int k=0;k<6;k++){Hit h=trace(o,d);if(h.out){if(k==0){*win=1;*alb=v(1,1,1);*nn=v(0,0,0);return sky(d);}break;}V p=add(o,mul(d,h.t));if(k==0){*alb=h.c;*nn=h.n;}T=had(T,h.c);L=add(L,had(T,light(p,h.n,r)));o=add(p,mul(h.n,.6f));d=cosdir(h.n,r);if(k>2){f32 q=fmaxf(T.x,fmaxf(T.y,T.z));if(rf(r)>q)break;T=mul(T,1/q);}}return L;}
static void hdr(const char*p,int w,int h,const V*c){FILE*f=fopen(p,"wb");fprintf(f,"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n",h,w);uint8_t*b=malloc((size_t)w*4);for(int y=0;y<h;y++){for(int x=0;x<w;x++){V q=c[y*w+x];f32 m=fmaxf(q.x,fmaxf(q.y,q.z));uint8_t*o=b+x*4;if(m<1e-9f)memset(o,0,4);else{int e;f32 k=frexpf(m,&e)*256/m;o[0]=q.x*k;o[1]=q.y*k;o[2]=q.z*k;o[3]=e+128;}}
    uint8_t hd[4]={2,2,w>>8,w};fwrite(hd,1,4,f);for(int k=0;k<4;k++)for(int x=0;x<w;){int n=w-x<128?w-x:128;fputc(n,f);for(int i=0;i<n;i++)fputc(b[(x+i)*4+k],f);x+=n;}}fclose(f);free(b);}
int main(int ac,char**av){int W=2048,H=1024,N=atoi(av[2]);char p[1024];
  V wood=v(.46f,.34f,.22f),white_=v(.80f,.79f,.76f),beam=v(.50f,.38f,.26f);
  box(-900,800,-560,520,-45,0,v(.31f,.30f,.28f));card(60,-540,620,440,0,1,v(.86f,.86f,.85f));card(640,-330,560,360,-.62f,.78f,v(.86f,.86f,.85f));for(int i=0;i<4;i++)box(i&1?730:-880,i&1?780:-830,i&2?440:-540,i&2?490:-490,-750,-45,wood);           // table, and two white cards standing on it to lighten the shadows, as pottery photographers do
  for(int i=0;i<3;i++){f32 x=-1900+i*1500;box(x,x+130,Y0,Y1,1690,1850,beam);}                                                                      // ceiling beams
  for(int w=0;w<NW;w++){f32 a=WN[w][0],b=WN[w][1],c=WN[w][2],d=WN[w][3];int nx=w?1:2;box(a-70,b+70,1130,1260,c-45,c,white_);box(a-70,a,1235,1250,c-45,d+70,white_);box(b,b+70,1235,1250,c-45,d+70,white_);box(a-70,b+70,1235,1250,d,d+70,white_); // sill and frame
    for(int i=0;i<=nx;i++){f32 x=a+(b-a)*i/nx,t=i==0||i==nx?34:24;box(x-t,x+t,1205,1249,c,d,white_);}for(int i=0;i<=3;i++){f32 z=c+(d-c)*i/3,t=i==0||i==3?34:13;box(a,b,1212,1249,z-t,z+t,white_);}}                      // glazing bars
  for(int k=0;k<4;k++){f32 z=-250+k*430;box(X0,X0+290,-2300,-250,z,z+32,wood);Rng r={hash1(k*7+3)};for(f32 y=-2200;y<-330;){f32 q=45+rf(&r)*70,h=70+rf(&r)*190;V c=rf(&r)<.5f?mul(v(.62f,.57f,.48f),.5f+.7f*rf(&r)):rf(&r)<.5f?mul(v(.25f,.36f,.42f),.4f+rf(&r)):mul(v(.45f,.24f,.14f),.5f+.8f*rf(&r));if(y+q>-300)break;cyl(X0+150,y+q,z+32,h,q,c);y+=2*q+25+rf(&r)*120;}} // shelves of pots
  box(900,1780,Y0,Y0+45,Z0,1280,v(.58f,.56f,.50f));box(860,900,Y0,Y0+60,Z0,1320,white_);box(1780,1820,Y0,Y0+60,Z0,1320,white_);box(860,1820,Y0,Y0+60,1280,1330,white_);                                                    // door
  box(X1-25,X1,-1900,-1150,350,1150,v(.12f,.10f,.09f));box(X1-30,X1-20,-1860,-1190,390,1110,v(.55f,.52f,.44f));box(X1-25,X1,-800,-350,500,1050,v(.45f,.36f,.25f));box(X1-30,X1-20,-770,-380,530,1020,v(.30f,.36f,.38f));          // pictures
  box(X1-560,X1,100,1000,Z0,150,mul(wood,.8f));ball(X1-300,420,330,180,v(.35f,.40f,.30f));cyl(X1-300,800,150,300,90,v(.7f,.68f,.62f));                                                                                   // cupboard, bowl, vase
  cyl(-700,-1300,1150,700,6,v(.05f,.05f,.05f));ball(-700,-1300,1080,190,v(.82f,.80f,.74f));                                                                                                                                   // hanging lamp (off)
  box(-2000,-1300,-2700,-2050,-750,-300,mul(wood,.7f));box(-2000,-1930,-2700,-2050,-300,250,mul(wood,.7f));
  size_t n=(size_t)W*H;V*c=calloc(n,sizeof(V)),*al=calloc(n,sizeof(V)),*nn=calloc(n,sizeof(V));f32*win=NEW(n);V eye=v(0,0,45);
  PAR(y,H){Rng r={hash3((int)y,1,1234)};for(int x=0;x<W;x++){V s=v(0,0,0),A=s,M=s;f32 wi=0;for(int k=0;k<N;k++){f32 a=(x+rf(&r))/W*2*PI,e=(.5f-(y+rf(&r))/H)*PI;V d=v(cosf(e)*cosf(a),cosf(e)*sinf(a),sinf(e));int w;V a1=s,n1=s;V q=radiance(eye,d,&r,&w,&a1,&n1);wi+=w;A=add(A,w?v(0,0,0):a1);M=add(M,n1);if(!w){f32 m=fmaxf(q.x,fmaxf(q.y,q.z));if(m>.45f)q=mul(q,.45f/m);s=add(s,q);}}
      size_t i=y*W+x;c[i]=mul(s,1.f/N);al[i]=mul(A,1.f/N);nn[i]=mul(M,1.f/N);win[i]=wi/N;}}END;
  // tidy the grain without blurring edges: divide out the paint colour, smooth where the surface and its direction agree
  for(int it=0;it<5;it++){int st=1<<it;V*o=malloc(n*sizeof(V));PAR(y,H){for(int x=0;x<W;x++){size_t i=y*W+x;V s=v(0,0,0);f32 w=0;f32 l0=dot(c[i],v(.3,.6,.1))/(dot(al[i],v(.3,.6,.1))+.02f);for(int dy=-2;dy<=2;dy++)for(int dx=-2;dx<=2;dx++){int yy=(int)y+dy*st,xx=(x+dx*st+W)&(W-1);if(yy<0||yy>=H)continue;size_t j=(size_t)yy*W+xx;V da=sub(al[i],al[j]),dn=sub(nn[i],nn[j]);f32 l1=dot(c[j],v(.3,.6,.1))/(dot(al[j],v(.3,.6,.1))+.02f);f32 q=expf(-dot(da,da)*900-dot(dn,dn)*30-fabsf(win[i]-win[j])*8-sq_((l1-l0)/(.12f*l0+.004f))*(it?.6f:.25f)-(dx*dx+dy*dy)*.35f);V u=v(c[j].x/(al[j].x+.02f),c[j].y/(al[j].y+.02f),c[j].z/(al[j].z+.02f));s=add(s,mul(u,q));w+=q;}
      s=mul(s,1/w);o[i]=v(s.x*(al[i].x+.02f),s.y*(al[i].y+.02f),s.z*(al[i].z+.02f));}}END;memcpy(c,o,n*sizeof(V));free(o);}
  snprintf(p,1024,"%s/room_light.hdr",av[1]);hdr(p,W,H,c);
  V*vw=malloc(n*sizeof(V));PAR(y,H){for(int x=0;x<W;x++){size_t i=y*W+x;f32 a=(x+.5f)/W*2*PI,e=(.5f-(y+.5f)/H)*PI;V d=v(cosf(e)*cosf(a),cosf(e)*sinf(a),sinf(e));vw[i]=add(c[i],mul(sky(d),win[i]));}}END;
  snprintf(p,1024,"%s/room_view.hdr",av[1]);hdr(p,W,H,vw);
  double up=0,uw=0;for(int y=0;y<H/2;y++)for(int x=0;x<W;x++){size_t i=(size_t)y*W+x;f32 e=(.5f-(y+.5f)/H)*PI,w=cosf(e)*sinf(e);up+=w*c[i].y;uw+=w*(vw[i].y-c[i].y);}printf("light arriving on a level surface: room %.4f, window %.4f (share of window %.0f%%)\n",up*2*PI/W*PI/H/PI,uw*2*PI/W*PI/H/PI,100*uw/(up+uw));
  // the first window as seen from the bowl, for the light's picture: 512 x 512, across = +X to -X as the light faces the bowl
  int Q=512;static f32*wc[3];for(int k=0;k<3;k++)wc[k]=NEW(Q*Q);PAR(y,Q){Rng r={hash3((int)y,9,4)};for(int x=0;x<Q;x++){V s=v(0,0,0);for(int k=0;k<32;k++){V q=v(WN[0][0]+(WN[0][1]-WN[0][0])*(x+rf(&r))/Q,Y1,WN[0][3]-(WN[0][3]-WN[0][2])*(y+rf(&r))/Q);s=add(s,sky(nrm(sub(q,eye))));}wc[0][y*Q+x]=s.x/32;wc[1][y*Q+x]=s.y/32;wc[2][y*Q+x]=s.z/32;}}END;snprintf(p,1024,"%s/T_Window.exr",av[1]);exr(p,Q,Q,3,wc);double m[3]={0};for(int k=0;k<3;k++)for(int i=0;i<Q*Q;i++)m[k]+=wc[k][i]/(Q*Q);printf("window mean %.3f %.3f %.3f\n",m[0],m[1],m[2]);
  uint8_t*o=malloc(n*3);f32 ex=ac>3?atof(av[3]):3;for(size_t i=0;i<n;i++){f32 q[3]={vw[i].x,vw[i].y,vw[i].z};for(int k=0;k<3;k++){f32 a=q[k]*ex;a=a/(1+a*.35f);a=a<=.0031308f?12.92f*a:1.055f*powf(a,1/2.4f)-.055f;o[i*3+k]=sat(a)*255;}}snprintf(p,1024,"%s/room.png",av[1]);png(p,W,H,3,o);return 0;}
