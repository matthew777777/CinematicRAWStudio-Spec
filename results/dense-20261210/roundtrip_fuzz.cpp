// SPDX-License-Identifier: Apache-2.0
#include <craw/Encoder.h>
#define CRAW_CFA_DEFINED
#include <craw/Decoder.h>
#include <cstdio>
#include <random>
#include <cmath>
int main(int c,char**v){ int N=atoi(v[1]); bool fuzz=c>2; std::mt19937 g(7); uint64_t hash=1469598103934665603ull; int rejected=0,accepted=0;
 auto R=[&](int a,int b){return int(g()%unsigned(b-a+1))+a;};
 for(int t=0;t<N;t++){ craw::FrameDesc d; d.codec=5; d.width=2*R(1,t%5?90:300); d.height=2*R(1,t%5?60:200); d.bitDepth=R(1,16); d.cfa=(craw::Cfa)R(0,4); int ts[]={1,2,7,8,9,16,17,31,64,100,128,255}; d.tile=ts[R(0,11)]; if(d.tile<7){d.width=2*R(1,20);d.height=2*R(1,20);} d.frameCrc=R(0,1); d.riceInit=R(0,3)?0:R(1,65535);
  std::vector<uint16_t> r(size_t(d.width)*d.height),o; int mx=(1<<d.bitDepth)-1,kind=R(0,5); int amp=std::max(1,mx>>R(0,10));
  for(uint32_t y=0;y<d.height;y++)for(uint32_t x=0;x<d.width;x++){ int z=0; switch(kind){case 0:z=g()&mx;break;case 1:z=mx;break;case 2:z=0;break;case 3:z=(g()%50==0)?mx:R(0,amp);break;case 4:z=(int(x*3+y*5+(x&1)*40+(y&1)*70)*(mx+1)/2000+R(0,amp))&mx;break;case 5:z=((x/6+y/4)&1)?mx:0;break;} 
     if(d.cfa==craw::Cfa::RGB&&(x&1)&&(y&1)&&kind!=3)z=0; r[size_t(y)*d.width+x]=z; }
  std::vector<uint8_t> p; craw::encodeFrame(r.data(),d.width,d,p,1+t%3); for(auto b:p){hash^=b;hash*=1099511628211ull;}
  craw::decodeFrame(p.data(),p.size(),o,1+t%2); if(o!=r){printf("MISMATCH t=%d %ux%u b%d cfa%d tile%d kind%d\n",t,d.width,d.height,d.bitDepth,(int)d.cfa,d.tile,kind);return 1;}
  if(fuzz)for(int i=0;i<12;i++){auto q=p; int n=R(1,4); for(int j=0;j<n;j++)q[24+g()%(q.size()-24)]^=1<<(g()%8); if(i%3==0)q.resize(g()%q.size()+1); try{craw::decodeFrame(q.data(),q.size(),o,1);accepted++;}catch(craw::DecodeError&){rejected++;}} }
 printf("ok %d cases hash %016llx rej %d acc %d\n",N,(unsigned long long)hash,rejected,accepted); }
