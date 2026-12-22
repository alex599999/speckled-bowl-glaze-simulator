// Shared helpers for the bowl surface maker: threads, random numbers, noise, FFT, picture files. Plain C, Mac only (uses the Mac's own picture writer).
#pragma once
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
#include <dispatch/dispatch.h>
#define PI 3.14159265358979f
typedef float f32; typedef uint32_t u32;
#define PAR(i,n) dispatch_apply((size_t)(n),dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^(size_t i)
#define END )
static inline f32 clampf(f32 x,f32 a,f32 b){return x<a?a:x>b?b:x;}
static inline f32 sat(f32 x){return clampf(x,0,1);}
static inline f32 mixf(f32 a,f32 b,f32 t){return a+(b-a)*t;}
static inline f32 smooth(f32 a,f32 b,f32 x){f32 t=sat((x-a)/(b-a));return t*t*(3-2*t);}
static inline u32 hash1(u32 x){x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;x^=x>>16;return x;}
static inline u32 hash3(int x,int y,u32 s){return hash1((u32)x*0x9E3779B1U^hash1((u32)y*0x85EBCA77U^hash1(s*0xC2B2AE3DU+0x27D4EB2FU)));}
static inline f32 rnd(u32 h){return (h>>8)*(1.0f/16777216.0f);}
typedef struct{u32 s;} Rng;
static inline f32 rf(Rng*r){r->s=r->s*747796405U+2891336453U;u32 w=((r->s>>((r->s>>28)+4))^r->s)*277803737U;return rnd((w>>22)^w);}
static inline f32 rn(Rng*r){f32 u=rf(r)+1e-7f,v=rf(r);return sqrtf(-2*logf(u))*cosf(2*PI*v);}
// repeating gradient noise: period px,py cells. about -1..1
static inline f32 gnoise(f32 x,f32 y,int px,int py,u32 seed){
  int ix=(int)floorf(x),iy=(int)floorf(y); f32 fx=x-ix,fy=y-iy,u=fx*fx*fx*(fx*(fx*6-15)+10),v=fy*fy*fy*(fy*(fy*6-15)+10); f32 g[4];
  for(int k=0;k<4;k++){int cx=ix+(k&1),cy=iy+(k>>1); if(px>0)cx=((cx%px)+px)%px; if(py>0)cy=((cy%py)+py)%py; f32 a=rnd(hash3(cx,cy,seed))*2*PI; g[k]=cosf(a)*(fx-(k&1))+sinf(a)*(fy-(k>>1));}
  return mixf(mixf(g[0],g[1],u),mixf(g[2],g[3],u),v)*1.5f;}
static inline f32 fbm(f32 x,f32 y,int px,int py,int oct,f32 gain,u32 seed){f32 s=0,a=1,t=0;for(int i=0;i<oct;i++){s+=a*gnoise(x,y,px,py,seed+i*17);t+=a*a;a*=gain;x*=2;y*=2;px*=2;py*=2;}return s/sqrtf(t);}
// --- fast Fourier transform (power of two), used for exact smoothing and for making natural random textures
typedef struct{f32 r,i;} cpx;
static void fft1(cpx*a,int n,int inv,const cpx*w){ // w: n/2 twiddles
  for(int i=1,j=0;i<n;i++){int b=n>>1;for(;j&b;b>>=1)j^=b;j^=b;if(i<j){cpx t=a[i];a[i]=a[j];a[j]=t;}}
  for(int len=2;len<=n;len<<=1){int h=len/2,st=n/len;for(int i=0;i<n;i+=len)for(int k=0;k<h;k++){cpx W=w[k*st];if(inv)W.i=-W.i;cpx u=a[i+k],v={a[i+k+h].r*W.r-a[i+k+h].i*W.i,a[i+k+h].r*W.i+a[i+k+h].i*W.r};a[i+k]=(cpx){u.r+v.r,u.i+v.i};a[i+k+h]=(cpx){u.r-v.r,u.i-v.i};}}
}
static void fft2(cpx*a,int n,int inv){
  cpx*w=malloc(sizeof(cpx)*n/2);for(int k=0;k<n/2;k++){double t=-2*M_PI*k/n;w[k]=(cpx){(f32)cos(t),(f32)sin(t)};}
  PAR(y,n){fft1(a+y*n,n,inv,w);}END;
  int B=16; PAR(b,n/B){cpx*t=malloc(sizeof(cpx)*n*B);for(int y=0;y<n;y++)for(int k=0;k<B;k++)t[k*n+y]=a[(size_t)y*n+b*B+k];for(int k=0;k<B;k++)fft1(t+k*n,n,inv,w);for(int y=0;y<n;y++)for(int k=0;k<B;k++)a[(size_t)y*n+b*B+k]=t[k*n+y];free(t);}END;
  if(inv){f32 s=1.0f/((f32)n*n);PAR(y,n){for(int x=0;x<n;x++){a[y*n+x].r*=s;a[y*n+x].i*=s;}}END;}
  free(w);}
// apply a filter given as gain(wavenumber x, wavenumber y) in cycles per tile. In and out are real pictures, repeating
typedef f32(^Gain)(f32,f32);
static void filt(const f32*in,f32*out,int n,Gain g){cpx*c=malloc(sizeof(cpx)*(size_t)n*n);PAR(y,n){for(int x=0;x<n;x++)c[y*n+x]=(cpx){in[y*n+x],0};}END;fft2(c,n,0);
  PAR(y,n){f32 ky=(int)y<n/2?(f32)y:(f32)y-n;for(int x=0;x<n;x++){f32 kx=x<n/2?x:x-n,q=g(kx,ky);c[y*n+x].r*=q;c[y*n+x].i*=q;}}END;fft2(c,n,1);PAR(y,n){for(int x=0;x<n;x++)out[y*n+x]=c[y*n+x].r;}END;free(c);}
static void white(f32*o,int n,u32 seed){PAR(y,n){Rng r={hash3((int)y,77,seed)};for(int x=0;x<n;x++)o[y*n+x]=rn(&r);}END;}
static void stats(const f32*a,size_t n,f32*m,f32*s){double M=0,S=0;for(size_t i=0;i<n;i++)M+=a[i];M/=n;for(size_t i=0;i<n;i++)S+=(a[i]-M)*(a[i]-M);*m=M;*s=sqrt(S/n);}
static void norm01(f32*a,size_t n){f32 m,s;stats(a,n,&m,&s);for(size_t i=0;i<n;i++)a[i]=(a[i]-m)/s;}
// spread values evenly 0..1 (rank order), so "x above 0.9" always covers exactly 10% of the surface
static void equalise(f32*a,size_t n){f32 lo=1e30,hi=-1e30;for(size_t i=0;i<n;i++){if(a[i]<lo)lo=a[i];if(a[i]>hi)hi=a[i];}int B=65536;double*h=calloc(B+1,sizeof(double));f32 k=(B-1)/(hi-lo+1e-20f);for(size_t i=0;i<n;i++)h[(int)((a[i]-lo)*k)+1]++;for(int i=1;i<=B;i++)h[i]+=h[i-1];
  for(size_t i=0;i<n;i++){f32 t=(a[i]-lo)*k;int j=(int)t;a[i]=(h[j]+(h[j+1]-h[j])*(t-j))/n;}free(h);}
static f32 invnorm(f32 p){p=clampf(p,1e-5f,1-1e-5f);f32 q=p<.5f?p:1-p,t=sqrtf(-2*logf(q)),z=t-(2.515517f+.802853f*t+.010328f*t*t)/(1+1.432788f*t+.189269f*t*t+.001308f*t*t*t);return p<.5f?-z:z;}
// --- files: 8-bit TGA and half-float EXR, both read by Unreal
static uint16_t half(f32 f){union{f32 f;u32 u;}v={f};u32 s=(v.u>>16)&0x8000;int e=(int)((v.u>>23)&255)-112;u32 m=v.u&0x7fffff;if(e<=0){if(e<-10)return s;m|=0x800000;int sh=14-e;return s|((m+(1u<<(sh-1)))>>sh);}if(e>=31)return s|0x7bff;u32 r=((u32)e<<10)|(m>>13);r+=(m>>12)&1;return s|r;}
static void tga(const char*p,int w,int h,int ch,f32*const*c){ // c: ch pictures valued 0..1 (R,G,B,A)
  FILE*f=fopen(p,"wb");if(!f){perror(p);exit(1);}uint8_t hd[18]={0,0,2};hd[12]=w;hd[13]=w>>8;hd[14]=h;hd[15]=h>>8;hd[16]=ch*8;hd[17]=0x20|(ch==4?8:0);if(ch==1)hd[2]=3;fwrite(hd,1,18,f);
  uint8_t*b=malloc((size_t)w*h*ch);PAR(y,h){Rng r={hash3((int)y,5,99)};for(int x=0;x<w;x++)for(int k=0;k<ch;k++){f32 v=sat(c[k][y*w+x])*255+rf(&r);int q=(int)v;b[(y*w+x)*ch+(ch>=3&&k<3?2-k:k)]=q>255?255:q;}}END;fwrite(b,ch,(size_t)w*h,f);free(b);fclose(f);}
static void exr(const char*p,int w,int h,int ch,f32*const*c){ // half float, no compression
  FILE*f=fopen(p,"wb");if(!f){perror(p);exit(1);}
  #define W4(v) do{int _i=(v);fwrite(&_i,4,1,f);}while(0)
  #define WS(s) fwrite(s,1,strlen(s)+1,f)
  W4(20000630);W4(2);const char*nm[4]={"A","B","G","R"};static const int src_[4]={3,2,1,0};const int*src=src_;int st=ch==4?0:ch==3?1:3;
  WS("channels");WS("chlist");W4((4-st)*18+1);for(int k=st;k<4;k++){WS(nm[k]);W4(1);W4(0);W4(1);W4(1);}fputc(0,f);
  WS("compression");WS("compression");W4(1);fputc(0,f);
  WS("dataWindow");WS("box2i");W4(16);W4(0);W4(0);W4(w-1);W4(h-1);WS("displayWindow");WS("box2i");W4(16);W4(0);W4(0);W4(w-1);W4(h-1);
  WS("lineOrder");WS("lineOrder");W4(1);fputc(0,f);f32 one=1,z2[2]={0,0};WS("pixelAspectRatio");WS("float");W4(4);fwrite(&one,4,1,f);WS("screenWindowCenter");WS("v2f");W4(8);fwrite(z2,4,2,f);WS("screenWindowWidth");WS("float");W4(4);fwrite(&one,4,1,f);fputc(0,f);
  int n=4-st;size_t row=(size_t)w*2*n;uint64_t o=ftell(f)+8ull*h;for(int y=0;y<h;y++){fwrite(&o,8,1,f);o+=8+row;}
  uint8_t*b=malloc((row+8)*(size_t)h);PAR(y,h){uint8_t*q=b+(row+8)*y;int a[2]={(int)y,(int)row};memcpy(q,a,8);uint16_t*d=(uint16_t*)(q+8);for(int k=st;k<4;k++)for(int x=0;x<w;x++)*d++=half(c[src[k]][y*w+x]);}END;fwrite(b,row+8,h,f);free(b);fclose(f);}
#define NEW(n) (f32*)calloc((size_t)(n),sizeof(f32))
