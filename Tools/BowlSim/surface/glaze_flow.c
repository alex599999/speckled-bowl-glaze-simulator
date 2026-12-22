// Glaze flow: a thin layer of thick liquid creeping over the thrown bowl. Works on a grid of direction (NT) by distance from the middle, over the lip, to the foot (NS).
// Same sums as bowl_model.py (gravity plus surface tension), but in two directions, so uneven brushing, ridges, thin edges and pools appear.
// glaze_flow <profile.txt> <out folder>   ->  film_0..5.bin (thickness mm, then where the surface glaze started), relief.bin (clay unevenness mm)
#include "common.h"
static inline f32 sq2(f32 x){return x*x;}
#define NT 1024
#define NS 512
#define NM 6
static const f32 MELTS[NM]={0,2,6,18,50,130}; static const f32 COAT=.5f, CAP2=.30f/(2400*9.81f)*1e6f;
static f32 S,ds,dth=2*PI/NT; static int np,LAST,LIPI; static f32 *ps,*pr,*pz,*pk,*pk2; static f32 R[NS],Z[NS],K0[NS],K2[NS],RF[NS];
static f32 look(const f32*a,f32 s){int i=0,j=np-1;while(j-i>1){int m=(i+j)/2;if(ps[m]<=s)i=m;else j=m;}return a[i]+(a[j]-a[i])*sat((s-ps[i])/(ps[j]-ps[i]));}
#define AT(a,i,j) a[(size_t)(i)*NT+(j)]
static const int FL=7; // all terms on: levelling by gravity (1), thick-layer bending (2), the film's own pull on its surface (4)
static f32 K1[NS],NZ[NS]; static f32 *H,*C,*X; // glaze thickness, clay relief (mm), where along the section this bit of surface glaze started
static void lap(const f32*u,f32*o){ // surface Laplacian
  PAR(i,NS){int a=i?i-1:0,b=i<NS-1?i+1:NS-1;f32 r=fmaxf(R[i],ds*.5f),ra=i?RF[i-1]:0,rb=i<NS-1?RF[i]:0,k=1/(r*r*dth*dth);
    for(int j=0;j<NT;j++){f32 c=AT(u,i,j),up=i?AT(u,a,j):0,dn=AT(u,b,j);f32 d=((i<NS-1?rb*(dn-c):0)-(i?ra*(c-up):0))/(r*ds*ds);AT(o,i,j)=d+k*(AT(u,i,(j+1)&(NT-1))+AT(u,i,(j-1)&(NT-1))-2*c);}}END;}
static void pad(f32*u){for(int i=LAST+1;i<NS;i++)memcpy(u+(size_t)i*NT,u+(size_t)LAST*NT,NT*sizeof(f32));} // hold the edge value past the glaze line, so the edge does not pull
static void smooth_theta_pole(f32*u){PAR(i,NS){f32 r=R[i],w=1-smooth(1.5f,5,r);if(w>0){f32 m=0;for(int j=0;j<NT;j++)m+=AT(u,i,j);m/=NT;for(int j=0;j<NT;j++)AT(u,i,j)=mixf(AT(u,i,j),m,w);}}END;}
int main(int ac,char**av){
  FILE*f=fopen(av[1],"r");int lip,last;if(fscanf(f,"%d %d %d",&np,&lip,&last)!=3)return 1;ps=NEW(np);pr=NEW(np);pz=NEW(np);pk=NEW(np);pk2=NEW(np);for(int i=0;i<np;i++)if(fscanf(f,"%f %f %f %f %f",ps+i,pr+i,pz+i,pk+i,pk2+i)!=5)return 1;fclose(f);
  S=ps[np-1];ds=S/(NS-1);LAST=(int)(ps[last]/ds+.5f);LIPI=(int)(ps[lip]/ds+.5f);
  for(int i=0;i<NS;i++){f32 s=i*ds;R[i]=look(pr,s);Z[i]=look(pz,s);K0[i]=look(pk,s);K2[i]=look(pk2,s);}for(int i=0;i<NS-1;i++)RF[i]=.5f*(R[i]+R[i+1]);
  for(int i=0;i<NS;i++){K1[i]=K0[i]-K2[i];int a=i?i-1:0,b=i<NS-1?i+1:i;f32 dr=R[b]-R[a],dz=Z[b]-Z[a],l=hypotf(dr,dz);NZ[i]=dr/l;}size_t n=(size_t)NS*NT;f32*CL=NEW(n);H=NEW(n);C=NEW(n);X=NEW(n);f32*L=NEW(n),*W=NEW(n),*KT=NEW(n);
  // --- clay relief (mm). Alex's bowl: two or three soft finger ridges just under the lip on the inside, 3.2 to 4.3 mm apart, gone 10 mm down. Elsewhere only slow, irregular unevenness
  f32 sl=ps[lip],S0=S;PAR(i,NS){f32 s=i*ds;int in=(int)i<LIPI;f32 d=fabsf(s-sl);f32 zone=in?smooth(1.0f,2.6f,d)*(1-smooth(6.5f,12.5f,d)):0,edge=smooth(1.5f,8,d)*(in?1:smooth(3,10,Z[i]));
    for(int j=0;j<NT;j++){f32 u=(f32)j/NT,q=in?s:S0-s,x=q*cosf(j*dth),y=q*sinf(j*dth);u32 sd=in?0:500;
      f32 w=d/(3.7f*(1+.13f*gnoise(d/7,3.7f,0,0,11)))-u+.16f*gnoise(u*5,d/11,5,0,21)+.05f*gnoise(u*17,d/6,17,0,22),c=cosf(2*PI*w);
      f32 ridge=.034f*(1+.55f*gnoise(u*6,d/5,6,0,23))*(.75f*c+.25f*c*c-.12f);
      f32 slow=.046f*gnoise(x/19+40,y/19+40,0,0,24+sd)+.020f*gnoise(x/8.5f+90,y/8.5f+90,0,0,25+sd)+.0075f*gnoise(x/4.2f+150,y/4.2f+150,0,0,26+sd);
      AT(C,i,j)=ridge*zone+slow*edge;}}END;smooth_theta_pole(C);
  // --- glaze as put on: a little uneven, in soft patches and in faint strokes that go round with the brush
  PAR(i,NS){f32 s=i*ds;int in=(int)i<LIPI;for(int j=0;j<NT;j++){f32 u=(f32)j/NT,q=in?s:S0-s,x=q*cosf(j*dth),y=q*sinf(j*dth);u32 sd=in?0:500;f32 k=1-smooth(0,5,fabsf(s-sl));
      f32 v=.075f*fbm(x/15+30,y/15+30,0,0,3,.55f,31+sd)*(1-k)+.05f*fbm(u*9,s/9,9,0,2,.5f,35)*k;v+=.040f*gnoise(u*7,s/4.4f,7,0,32)+.022f*gnoise(u*13,s/1.9f,13,0,33);v+=.030f*gnoise(u*36,s/2.6f,36,0,34)*smooth(3,12,R[i]);
      AT(H,i,j)=(int)i<=LAST?COAT*(1+v*smooth(1,10,q)):0;AT(X,i,j)=s;}}END;smooth_theta_pole(H);
  f32*zs=NEW(NS);for(int i=0;i<NS-1;i++)zs[i]=-(Z[i+1]-Z[i])/ds;zs[NS-1]=0;
  lap(C,CL);lap(C,KT);PAR(i,NS){for(int j=0;j<NT;j++)AT(KT,i,j)=K0[i]-AT(KT,i,j);}END; // bending of the bare clay (convex = positive)
  char path[1024];int nr=LAST+1;double t=0,dt=2e-4;int step=0;double v0=0;for(int i=0;i<nr;i++)for(int j=0;j<NT;j++)v0+=AT(H,i,j)*fmaxf(R[i],ds/4);
  for(int m=0;m<NM;m++){
    while(t<MELTS[m]-1e-9){double h=fmin(dt,MELTS[m]-t);__block f32 worst=0;
      pad(H);lap(H,L);if(FL&2)PAR(i,NS){for(int j=0;j<NT;j++){f32 h_=AT(H,i,j);AT(KT,i,j)=K1[i]/(1+K1[i]*h_)+K2[i]/(1+K2[i]*h_)-AT(CL,i,j);}}END;
      // 1) along the section, all columns at once
      f32*N=W;__block int bad=0;
      PAR(j,NT){f32 A[NS][5],b[NS];memset(A,0,sizeof A);for(int i=0;i<nr;i++){A[i][2]=1;b[i]=AT(H,i,j);}
        for(int i=0;i<nr-1;i++){f32 h0=AT(H,i,j),h1=AT(H,i+1,j),hm=.5f*(h0+h1),m3=hm*h0*h1;
          f32 g=RF[i]*(zs[i]-CAP2*(AT(KT,i+1,j)-AT(KT,i,j))/ds); // gravity and the pull of curved clay
          // sideways bending from the last step
          f32 d0=AT(L,i,j),d1=AT(L,i+1,j);f32 s0=0,s1=0;{f32 r=fmaxf(R[i],ds*.5f);s0=((i<NS-1?RF[i]*(h1-h0):0)-(i?RF[i-1]*(h0-AT(H,i-1,j)):0))/(r*ds*ds);r=R[i+1];f32 h2=i+2<nr?AT(H,i+2,j):h1;s1=(RF[i+1]*(h2-h1)-RF[i]*(h1-h0))/(r*ds*ds);}
          f32 cross=(d1-s1)-(d0-s0);if(i+2>=nr||R[i]<1.5f)cross=0;g+=RF[i]*CAP2*cross/ds;
          f32 c0=0,c1=0;if(FL&1){c0=NZ[i];c1=NZ[i+1];g-=RF[i]*(NZ[i+1]*AT(C,i+1,j)-NZ[i]*AT(C,i,j))/ds;}if(FL&2){f32 a_=K1[i]/(1+K1[i]*h0),b_=K2[i]/(1+K2[i]*h0),e0=CAP2*(a_*a_+b_*b_);a_=K1[i+1]/(1+K1[i+1]*h1);b_=K2[i+1]/(1+K2[i+1]*h1);f32 e1=CAP2*(a_*a_+b_*b_);c0-=e0;c1-=e1;g-=RF[i]*(e1*h1-e0*h0)/ds;}int up=g>0?i:i+1;f32 gq=g*AT(H,up,j)*AT(H,up,j);f32 c=RF[i]*m3*CAP2/(ds*ds*ds);f32 q[5]={0};int base=i-1; // unknowns i-1..i+2
          q[up-base]+=gq;q[1]+=RF[i]*m3*c0/ds;q[2]-=RF[i]*m3*c1/ds;f32 w4[4]={-1,3,-3,1};f32 rhs=0;(void)rhs;
          for(int k=0;k<4;k++){int jj=i-1+k;if(jj<0)jj=-jj;if(jj>nr-1)jj=2*(nr-1)-jj;q[jj-base]+=c*w4[k];}
          f32 v_0=(i?fmaxf(R[i],ds/4):R[1]/4)*ds*(i?1:.5f),v_1=R[i+1]*ds*(i+1==nr-1?.5f:1);
          for(int k=0;k<4;k++){int jj=base+k;if(q[k]==0||jj<0||jj>=nr)continue;f32 e=(f32)h*q[k];A[i][2+jj-i]+=e/v_0;int o=2+jj-(i+1);if(o>=0&&o<5)A[i+1][o]-=e/v_1;}}
        for(int i=0;i<nr;i++){f32 p=A[i][2];for(int k=1;k<=2&&i+k<nr;k++){f32 mm=A[i+k][2-k]/p;if(mm!=0){for(int q=0;q<3;q++)A[i+k][2-k+q]-=mm*A[i][2+q];b[i+k]-=mm*b[i];}}}
        for(int i=nr-1;i>=0;i--){f32 x=b[i];for(int k=1;k<=2&&i+k<nr;k++)x-=A[i][2+k]*b[i+k];b[i]=x/A[i][2];}
        f32 w=0;int bd=0;for(int i=0;i<nr;i++){f32 d=fabsf(b[i]-AT(H,i,j))/fmaxf(AT(H,i,j),.05f);if(d>w&&R[i]>4)w=d;if(!(b[i]>0)&&R[i]>4)bd=1;AT(N,i,j)=b[i];}if(bd)bad=1;if(w>worst)worst=w;}END;
      if(bad||worst>.30f){dt=h*.5;if(dt<1e-9){for(int i=0;i<nr;i++)for(int j=0;j<NT;j++)if(fabsf(AT(N,i,j)-AT(H,i,j))/fmaxf(AT(H,i,j),.05f)>worst*.9f){printf("at row %d col %d r %.2f z %.2f: %f -> %f\n",i,j,R[i],Z[i],AT(H,i,j),AT(N,i,j));i=nr;break;}printf("stuck at %f bad %d worst %f\n",t,bad,worst);return 1;}continue;}
      if(0){for(int i=0;i<nr;i++)for(int j=0;j<NT;j++)if(fabsf(AT(N,i,j)-AT(H,i,j))/fmaxf(AT(H,i,j),.05f)>worst*.98f){printf("   worst at row %d (r %.2f z %.2f) col %d: %f -> %f, neighbours %f %f\n",i,R[i],Z[i],j,AT(H,i,j),AT(N,i,j),AT(H,i,(j+1)&(NT-1)),AT(H,i,(j-1)&(NT-1)));i=nr;break;}}
      // 2) round the bowl, by Fourier sums with the strongest mobility on each ring
      pad(N);lap(N,L);static cpx tw[NT/2];static int init=0;if(!init){for(int k=0;k<NT/2;k++)tw[k]=(cpx){cosf(2*PI*k/NT),-sinf(2*PI*k/NT)};init=1;}
      PAR(i,nr){f32 r=fmaxf(R[i],ds*.5f),k=1/(r*dth),mx=0,flux[NT];for(int j=0;j<NT;j++){f32 h0=AT(N,i,j),h1=AT(N,i,(j+1)&(NT-1)),m3=.5f*(h0+h1)*h0*h1;if(m3>mx)mx=m3;
          flux[j]=m3*CAP2*((AT(L,i,(j+1)&(NT-1))-AT(KT,i,(j+1)&(NT-1)))-(AT(L,i,j)-AT(KT,i,j)))*k;if(FL&1)flux[j]-=m3*NZ[i]*((h1+AT(C,i,(j+1)&(NT-1)))-(h0+AT(C,i,j)))*k;}
        // real part: the film, imaginary part: its change. Detail finer than 1.4 mm round the ring is dropped, which also keeps the crowded centre steady
        cpx c[NT];for(int j=0;j<NT;j++)c[j]=(cpx){AT(N,i,j),-(f32)h*(flux[j]-flux[(j-1)&(NT-1)])*k};fft1(c,NT,0,tw);cpx o[NT];f32 qm=2*PI*R[i]/1.4f;
        for(int q=0;q<NT;q++){int p=(NT-q)&(NT-1);cpx A_={.5f*(c[q].r+c[p].r),.5f*(c[q].i-c[p].i)},B_={.5f*(c[q].i+c[p].i),.5f*(c[p].r-c[q].r)};int m_=q<NT/2?q:NT-q;f32 l=2*(1-cosf(2*PI*q/NT))*k*k,g=1/(1+(f32)h*mx*(CAP2*l*l+((FL&1)&&NZ[i]>0?NZ[i]*l:0))),w=m_<=qm*.7f?1:sat((qm-m_)/(qm*.3f+.01f));o[q]=(cpx){(A_.r+B_.r*g)*w,(A_.i+B_.i*g)*w};}
        fft1(o,NT,1,tw);for(int j=0;j<NT;j++){f32 v=o[j].r/NT;AT(H,i,j)=v>1e-4f?v:1e-4f;}}END;
      {int c0=0;while(R[c0]<2.5f)c0++;f32 m_=0;for(int j=0;j<NT;j++)m_+=AT(H,c0,j)/NT;for(int i=0;i<c0;i++)for(int j=0;j<NT;j++)AT(H,i,j)=m_;}   // the middle 5 mm is flat and still
      if(FL&4){pad(H);lap(H,L);}
      memcpy(W,X,n*sizeof(f32));PAR(i,nr){for(int j=0;j<NT;j++){f32 h0=AT(H,i,j);int a=i?i-1:0,b=(int)i<nr-1?i+1:nr-1;f32 gg=-(Z[b]-Z[a])/((b-a)*ds)-CAP2*(AT(KT,b,j)-AT(KT,a,j))/((b-a)*ds);if(FL&4){gg+=CAP2*(AT(L,b,j)-AT(L,a,j))/((b-a)*ds);if(FL&1)gg-=(NZ[b]*(AT(H,b,j)+AT(C,b,j))-NZ[a]*(AT(H,a,j)+AT(C,a,j)))/((b-a)*ds);}
          f32 v=1.5f*h0*h0*gg,x=i-(f32)h*v/ds;x=clampf(x,0,nr-1.001f);int q=(int)x;AT(X,i,j)=mixf(AT(W,q,j),AT(W,q+1,j),x-q);}}END;
      t+=h;step++;if(step%200==0&&ac>3){f32 mw=0;int mi=0,mj=0;for(int i=0;i<nr;i++)for(int j=0;j<NT;j++){f32 e=fabsf(AT(N,i,j)-AT(H,i,j));(void)e;}printf("  step %d t %.5f dt %.2e worst %.3f\n",step,t,h,worst);fflush(stdout);if(step>=800)return 0;}if(worst<.10f)dt*=1.25;}
    double v=0;f32 lo=9,hi=0;for(int i=0;i<nr;i++)for(int j=0;j<NT;j++){f32 x=AT(H,i,j);v+=x*fmaxf(R[i],ds/4);if(x<lo)lo=x;if(x>hi)hi=x;}
    printf("melt %5.0f steps %5d kept %.4f thickness/coat %.2f..%.2f\n",MELTS[m],step,v/v0,lo/COAT,hi/COAT);fflush(stdout);
    snprintf(path,1024,"%s/film_%d.bin",av[2],m);for(int i=nr;i<NS;i++)memset(H+(size_t)i*NT,0,NT*4);FILE*o=fopen(path,"wb");fwrite(H,4,n,o);fwrite(X,4,n,o);fclose(o);}
  snprintf(path,1024,"%s/relief.bin",av[2]);FILE*o=fopen(path,"wb");fwrite(C,4,n,o);fclose(o);return 0;}
