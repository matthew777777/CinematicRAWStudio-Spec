// SPDX-License-Identifier: Apache-2.0
// All six codecs on one frame set, one thread, CPU time, minimum of repeats.
// args: name:file:w:h:bits:iso ...
#include <craw/Encoder.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <time.h>
#define CRAW_CFA_DEFINED
#include <craw/Decoder.h>
static double now(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec*1e3+t.tv_nsec*1e-6;}
int main(int c,char**v){
 double B[7]={},TE[7]={},TD[7]={},px=0;
 for(int a=1;a<c;a++){ char n[64],p[256]; unsigned w,h,b; double iso;
  if(sscanf(v[a],"%63[^:]:%255[^:]:%u:%u:%u:%lf",n,p,&w,&h,&b,&iso)!=6)return 2;
  std::vector<uint16_t> r(size_t(w)*h),o; FILE*f=fopen(p,"rb"); if(!f||fread(r.data(),2,r.size(),f)!=r.size()){puts("read");return 2;} fclose(f);
  unsigned mx=*std::max_element(r.begin(),r.end()); if(mx>>b){printf("%s: max %u over %u bits\n",n,mx,b);return 2;} px+=r.size();
  for(int k=1;k<7;k++){ craw::FrameDesc d; d.width=w;d.height=h;d.bitDepth=b;d.cfa=(craw::Cfa)2;d.codec=k;d.frameCrc=false;
   if(k==6){craw::NoiseModel m; const bool ok=craw::estimateNoise(r.data(),w,d,64.0*(1<<(b-10)),(1<<b)-1,m); if(ok)craw::setNoiseSteps(d,m,64.0*(1<<(b-10)),(1<<b)-1); printf("%s codec 6 steps: %d\n",n,d.stepCount);}
   std::vector<uint8_t> out; double E=1e9,D=1e9;
   for(int i=0;i<8;i++){double t=now();craw::encodeFrame(r.data(),w,d,out,1);E=std::min(E,now()-t);}
   for(int i=0;i<6;i++){double t=now();craw::decodeFrame(out.data(),out.size(),o,1);D=std::min(D,now()-t);}
   if(k<6&&o!=r)puts("BAD"); double mp=r.size()/1e6;
   printf("%-10s codec %d  %.3f bpp  enc %6.1f ms  dec %6.1f ms\n",n,k,8.0*out.size()/r.size(),E,D); fflush(stdout);
   B[k]+=out.size();TE[k]+=E;TD[k]+=D; } }
 for(int k=1;k<7;k++)printf("ALL codec %d  %.3f bpp  enc %.2f ms/MP  dec %.2f ms/MP\n",k,8*B[k]/px,TE[k]/px*1e6,TD[k]/px*1e6); }
