// SPDX-License-Identifier: Apache-2.0
// exact-integer prototype; env options
#include <cstdio>
#include <cstdint>
#include <cmath>
#include <cstdlib>
#include <vector>
#include <string>
#include <algorithm>
#include <bit>
using namespace std;
static int LAY[4][4]={{1,2,0,3},{0,3,1,2},{0,3,2,1},{1,2,3,0}};
int opt(const char*n,int d){auto e=getenv(n);return e?atoi(e):d;}
static bool solve(double*A,double*b,int n,double*w,double reg){ for(int i=0;i<n;i++)A[i*n+i]+=reg;
  for(int i=0;i<n;i++){ if(A[i*n+i]<=0)return false; for(int j=i+1;j<n;j++){double f=A[j*n+i]/A[i*n+i];for(int k=i;k<n;k++)A[j*n+k]-=f*A[i*n+k];b[j]-=f*b[i];}}
  for(int i=n-1;i>=0;i--){double s=b[i];for(int k=i+1;k<n;k++)s-=A[i*n+k]*w[k];w[i]=s/A[i*n+i];}return true;}
int main(int c,char**v){ const int T=opt("T",128),UU=opt("UU",0),LLf=opt("LL",0),GD=opt("GD",0),SY=opt("SY",16),LIM=opt("LIM",24),CW=opt("CW",0),MUL=opt("MUL",11),EDGE=opt("EDGE",0),ADD=opt("ADD",64),REG=opt("REG",16),SHORT=opt("SHORT",0);
 double tot=0;int nf=0; static double hist[1<<12][16]; vector<double> per;
 for(int a=1;a<c;a++){ string s=v[a]; auto p=s.rfind("_f0_"); unsigned w,h,b,cf; sscanf(v[a]+p,"_f0_%ux%u_b%u_c%u",&w,&h,&b,&cf);
  vector<uint16_t> r(size_t(w)*h); FILE*f=fopen(v[a],"rb"); fread(r.data(),2,r.size(),f); fclose(f); int PW=w/2,PH=h/2; double bits=0; int mask=(1<<b)-1;
  for(int Y=0;Y<PH;Y+=T)for(int X=0;X<PW;X+=T){ int tw=min(T,PW-X),th=min(T,PH-Y); vector<int> P[4],Gs[4],A[4],E[4];
   auto cx=[&](int i){return LAY[cf][i]&1;}; auto cy=[&](int i){return LAY[cf][i]>>1;};
   for(int i=0;i<4;i++){P[i].resize(tw*th);A[i].assign(tw*th,0);Gs[i].resize(tw*th);for(int y=0;y<th;y++)for(int x=0;x<tw;x++)P[i][y*tw+x]=r[(2*(Y+y)+cy(i))*w+2*(X+x)+cx(i)];}
   auto pt=[&](int i,int x,int y){return P[i][clamp(y,0,th-1)*tw+clamp(x,0,tw-1)];};
   for(int i=2;i<4;i++)for(int y=0;y<th;y++)for(int x=0;x<tw;x++){int s=0;for(int g=0;g<2;g++){ if(cy(g)==cy(i))s+=pt(g,x,y)+pt(g,x+(cx(g)>cx(i)?-1:1),y); else s+=pt(g,x,y)+pt(g,x,y+(cy(g)<cy(i)?1:-1));} Gs[i][y*tw+x]=(s+1)>>1;}
   double tb=8;
   for(int i=0;i<4;i++){ auto feats=[&](int x,int y,int*f){ int n=0;auto q=[&](int xx,int yy){return P[i][yy*tw+xx];}; int U=q(x,y-1),xr=min(x+1,tw-1); f[n++]=q(x-1,y)-U;f[n++]=q(x-1,y-1)-U;f[n++]=q(xr,y-1)-U; if(UU)f[n++]=q(x,max(y-2,0))-U; if(LLf)f[n++]=q(max(x-2,0),y)-U;
      if(i==1){int a=cx(0)==0?0:-1; for(int j=0;j<2;j++)for(int k=0;k<2;k++)f[n++]=pt(0,x+a+k,y+j)-U;}
      if(i>=2){auto&G=Gs[i];int g=G[y*tw+x];f[n++]=g-G[(y-1)*tw+x];f[n++]=g-G[y*tw+x-1];if(GD){f[n++]=g-G[(y-1)*tw+x-1];f[n++]=g-G[(y-1)*tw+xr];}} return n;};
     double M[256]={},B[16]={},W[16]={};int n=0,f[16]; for(int y=min(SY/2,th-1);y<th;y+=SY)if(y)for(int x=1;x<tw;x++){n=feats(x,y,f);int t=P[i][y*tw+x]-P[i][(y-1)*tw+x];for(int j=0;j<n;j++){for(int k=0;k<=j;k++)M[j*n+k]+=double(f[j])*f[k];B[j]+=double(f[j])*t;}}
     for(int j=0;j<n;j++)for(int k=0;k<j;k++)M[k*n+j]=M[j*n+k]; if(n)solve(M,B,n,W,REG); int wi[16];for(int j=0;j<n;j++)wi[j]=clamp((int)floor(W[j]*64+.5),-128,127); tb+=8*n;
     for(int y=0;y<th;y++)for(int x=0;x<tw;x++){ int pr; auto q=[&](int xx,int yy){return P[i][yy*tw+xx];};
        if(!y||!x){ if(!y&&!x)pr=1<<(b-1);else if(!y)pr=q(x-1,0);else pr=q(x,y-1); if(EDGE&&i>0){ if(i==1){ if(!x&&!y)pr=pt(0,0,0); else if(!y)pr+=(pt(0,x,0)-pt(0,x-1,0))*3/4;else pr+=(pt(0,x,y)-pt(0,x,y-1))*3/4; } else { auto&G=Gs[i]; if(!x&&!y)pr=P[0][0]; else if(!y)pr+=(G[x]-G[x-1])*3>>3; else pr+=(G[y*tw]-G[(y-1)*tw])*3>>3; }} }
        else { feats(x,y,f); int z=32;for(int j=0;j<n;j++)z+=wi[j]*f[j]; pr=q(x,y-1)+(z>>6);} 
        int e=(q(x,y)-pr)&mask; if(e>mask>>1)e-=mask+1; int u=e>=0?2*e:-2*e-1; 
        int xl=max(x-1,0),xr=min(x+1,tw-1); auto C=[&](int j,int yy){return 2*A[j][yy*tw+x]+A[j][yy*tw+xl]+A[j][yy*tw+xr];};
        int s; int own=y?C(i,y-1):-1, oth=i?C(i-1,y):-1; if(CW==1&&i&&y&&y+1<th)oth=(C(i-1,y)+C(i-1,y+1)+1)>>1; if(CW==2&&i>=2)oth=(C(i-1,y)+C(i-2,y)+1)>>1; if(CW==3&&i==0&&y>1)oth=C(i,y-2); if(CW==4){ if(i==0&&y>1)oth=C(i,y-2); if(i>=2)oth=(C(i-1,y)+C(i-2,y)+1)>>1;}
        if(CW>=5){ if(i==0){ oth=y>1?C(0,y-2):-1; } else if(i==1){ if(y+1<th)oth=(C(0,y)+C(0,y+1)+1)>>1; } else { int o2= CW==6? ((i==3?C(2,y):C(0,y))) : C(i-2,y); oth=(C(i-1,y)+o2+1)>>1; if(CW==7&&i==3)oth=(2*C(2,y)+C(0,y)+C(1,y)+2)>>2; if(CW==8)oth=(C(0,y)+C(1,y)+1)>>1; if(CW==9)oth=(C(i-1,y)+C(1,y)+1)>>1; } }
        s=own<0&&oth<0?(8<<max(0,(int)b-10)):own<0?2*oth:oth<0?2*own:own+oth;
        if(opt("DUMP",0)==0){ int k=bit_width((unsigned)((s*MUL+ADD)>>6))-0; k=max(k-1,0); if(((s*MUL+ADD)>>6)==0)k=0; int qq=u>>k; tb+= qq<LIM?qq+1+k:LIM+1+16; if(SHORT)for(int kk=0;kk<14;kk++){double cc=(u>>kk)<LIM?(u>>kk)+1+kk:LIM+17; hist[min(s,4095)][kk]+=cc;} }
        A[i][y*tw+x]=min(abs(e),8191); } }
   bits+=min(tb+96,8.0+64*tw*th); }
  per.push_back(bits/(double(w)*h)); tot+=per.back(); nf++; }
 printf("%.4f",tot/nf); if(getenv("V"))for(double z:per)printf(" %.3f",z); puts("");
 if(SHORT){int last=-1;for(int s=0;s<4096;s++){ // smoothed best k
   double h[16]={};int r=max(1,s/16);for(int j=max(0,s-r);j<=min(4095,s+r);j++)for(int k=0;k<14;k++)h[k]+=hist[j][k]; int bk=0;for(int k=1;k<14;k++)if(h[k]<h[bk])bk=k; if(bk!=last){printf("s>=%d k=%d\n",s,bk);last=bk;}}} }
