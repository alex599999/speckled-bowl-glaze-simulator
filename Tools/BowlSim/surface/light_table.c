// Bakes a 2-D table for a glaze layer (n=1.52) in optical contact with a Lambertian body.
// Axes: u = ts/(ts+2), v = ta/(ta+0.5)  with ts = mus'*d, ta = mua*d.  4 channels: R0, Tin, Tout, Rint (diffuse light from outside; Lambertian light from the body).
// Exact combination for any body reflectance rho:  R = R0 + Tin*rho*Tout/(1-rho*Rint)
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <stdint.h>
#include <pthread.h>
#define NU 48
#define NV 48
static const double N=1.52; static float T[NV][NU][4]; static int NP=100000;
typedef struct{uint64_t a,b;}Rng; static inline double U(Rng*r){uint64_t a=r->a,b=r->b;r->a=b;a^=a<<23;r->b=a^b^(a>>17)^(b>>26);return ((r->b+b)>>11)*(1.0/9007199254740992.0);}
static double fres(double c,double n){ double g2=n*n-1+c*c; if(g2<=0) return 1; double g=sqrt(g2),a=(g-c)/(g+c),b=(c*(g+c)-1)/(c*(g-c)+1); return 0.5*a*a*(1+b*b);}
void cell(double ts,double ta,int np,Rng*r,double out[4]){ double R0=0,Ti=0,To=0,Ri=0; for(int s=0;s<2;s++) for(int i=0;i<np;i++){ double w=1,mu,z; int dir; double q=(i+U(r))/np;
    if(s==0){ double c=sqrt(q); if(c<1e-6)c=1e-6; w=1-fres(c,N); mu=sqrt(1-(1-c*c)/(N*N)); z=0;dir=1; } else { mu=sqrt(q); if(mu<1e-6)mu=1e-6; z=1;dir=-1; }
    for(;;){ double L=ts>0?-log(1-U(r))/ts:1e30, D=(dir>0)?(1-z)/mu:z/mu; if(L<D){ w*=exp(-ta*L); z+=dir*mu*L; double c=2*U(r)-1; if(fabs(c)<1e-9)c=1e-9; dir=c>0?1:-1; mu=fabs(c);} 
      else { w*=exp(-ta*D); if(dir>0){ if(s==0)Ti+=w; else Ri+=w; break; } z=0; double F=fres(mu,1/N); if(s==0)R0+=w*(1-F); else To+=w*(1-F); w*=F; dir=1; }
      if(w<1e-4){ if(U(r)<0.1)w*=10; else break; } } } out[0]=R0/np;out[1]=Ti/np;out[2]=To/np;out[3]=Ri/np; }
static double axis(int i,int n,double c){ double u=(double)i/(n-1)*0.985; return c*u/(1-u);} // texel centre i maps to u=0.985*i/(n-1)
static void*work(void*p){ long t=(long)p; Rng r={0x9E3779B97F4A7C15ULL*(t+1),0xD1B54A32D192ED03ULL+t*7919}; for(int k=0;k<40;k++)U(&r); for(int c=t;c<NU*NV;c+=8){ int j=c/NU,i=c%NU; double o[4]; cell(axis(i,NU,2.0),axis(j,NV,0.5),NP,&r,o); for(int q=0;q<4;q++)T[j][i][q]=o[q]; } return 0;}
static void look(double ts,double ta,double o[4]){ double u=ts/(ts+2)/0.985*(NU-1), v=ta/(ta+0.5)/0.985*(NV-1); if(u>NU-1.001)u=NU-1.001; if(v>NV-1.001)v=NV-1.001; int i=u,j=v; double fu=u-i,fv=v-j; for(int q=0;q<4;q++) o[q]=(1-fv)*((1-fu)*T[j][i][q]+fu*T[j][i+1][q])+fv*((1-fu)*T[j+1][i][q]+fu*T[j+1][i+1][q]); }
int main(int argc,char**argv){ if(argc>1)NP=atoi(argv[1]); pthread_t th[8]; for(long t=0;t<8;t++)pthread_create(&th[t],0,work,(void*)t); for(int t=0;t<8;t++)pthread_join(th[t],0);
  FILE*f=fopen("glaze_lut_48x48_rgba32f.bin","wb"); fwrite(T,sizeof(T),1,f); fclose(f);
  Rng r={12345,67890}; for(int k=0;k<40;k++)U(&r); double maxe=0,rms=0,mb=0; int n=0; for(int k=0;k<220;k++){ double S=exp(log(0.02)+U(&r)*log(40/0.02)),a=exp(log(0.01)+U(&r)*log(8/0.01)),d=0.05+1.1*U(&r); double o[4],l[4]; cell(S/0.75*d,a*d,150000,&r,o); look(S/0.75*d,a*d,l); for(double rho=0.1;rho<0.95;rho+=0.35){ double R=o[0]+o[1]*rho*o[2]/(1-rho*o[3]),Q=l[0]+l[1]*rho*l[2]/(1-rho*l[3]); double e=fabs(R-Q); if(e>maxe)maxe=e; rms+=e*e; n++; } }
  printf("table vs direct photon simulation, %d random glazes: rms error %.5f, worst %.5f\n",n,sqrt(rms/n),maxe);
  double t[4]; look(0,0,t); printf("clear: R0 %.4f Tin %.4f (1-k1=%.4f) Tout %.4f (1-k2=%.4f) Rint %.4f\n",t[0],t[1],1-0.0947,t[2],1-0.6082,t[3]);
  double rho=0.45; for(double d=0.3;d<=1;d+=0.3){ look(0,1.0*d,t); printf("clear mua=1 d=%.1f rho=.45 -> %.4f (MC above .088 .042)\n",d,t[0]+t[1]*rho*t[2]/(1-rho*t[3])); } }
