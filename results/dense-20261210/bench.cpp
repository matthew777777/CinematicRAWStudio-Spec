// SPDX-License-Identifier: Apache-2.0
#include <craw/Encoder.h>
#include <cstdio>
#include <string>
#include <cstring>
#include <chrono>
#include <algorithm>
#include <vector>
namespace craw{struct FrameInfo; }
#define CRAW_CFA_DEFINED
#include <craw/Decoder.h>
#include <time.h>
static double now(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec*1e3+t.tv_nsec*1e-6;}
int main(int c,char**v){ double tot[6]={},te[6]={},td[6]={},px=0; 
 printf("%-28s %26s | enc ms 1..5 | dec ms 1..5\n","frame","bpp 1..5");
 for(int a=1;a<c;a++){ std::string s=v[a]; auto p=s.rfind("_f0_"); unsigned w,h,b,cf; sscanf(v[a]+p,"_f0_%ux%u_b%u_c%u",&w,&h,&b,&cf);
  std::vector<uint16_t> r(size_t(w)*h),o; FILE*f=fopen(v[a],"rb"); fread(r.data(),2,r.size(),f); fclose(f); px+=r.size();
  auto q=s.rfind('/'); printf("%-28s",s.substr(q+1,p-q-1).c_str()); double E[6],D[6];
  for(int k=1;k<6;k++){ craw::FrameDesc d{w,h,(uint8_t)b,(craw::Cfa)cf,128,0}; d.codec=k; d.frameCrc=false; std::vector<uint8_t> out; E[k]=D[k]=1e9;
   for(int i=0;i<8;i++){double t=now(); craw::encodeFrame(r.data(),w,d,out,1); E[k]=std::min(E[k],now()-t);}
   for(int i=0;i<6;i++){double t=now(); craw::decodeFrame(out.data(),out.size(),o,1); D[k]=std::min(D[k],now()-t);} if(o!=r)puts("BAD");
   printf(" %6.3f",8.0*out.size()/r.size()); tot[k]+=out.size(); te[k]+=E[k]; td[k]+=D[k]; }
  printf(" |"); for(int k=1;k<6;k++)printf(" %5.1f",E[k]); printf(" |"); for(int k=1;k<6;k++)printf(" %5.1f",D[k]); puts(""); fflush(stdout);}
 printf("%-28s","TOTAL"); for(int k=1;k<6;k++)printf(" %6.3f",8*tot[k]/px); printf(" |"); for(int k=1;k<6;k++)printf(" %5.1f",te[k]/(c-1));printf(" |"); for(int k=1;k<6;k++)printf(" %5.1f",td[k]/(c-1)); puts(""); }
