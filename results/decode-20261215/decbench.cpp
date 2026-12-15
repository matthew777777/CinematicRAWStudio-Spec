#include <craw/Decoder.h>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <algorithm>
static uint64_t fnv(const std::vector<uint16_t>& v){uint64_t h=1469598103934665603ull;for(auto s:v){h^=s;h*=1099511628211ull;}return h;}
int main(int c,char**v){ // decbench dir threads reps
  std::string dir=v[1]; unsigned th=atoi(v[2]); int reps=atoi(v[3]);
  FILE* l=fopen((dir+"/list.txt").c_str(),"r"); char name[64],hash[32],dim[32],bd[8]; double sum[7]={}; int cnt[7]={}; bool ok=true;
  while(fscanf(l,"%63s %31s %31s %7s",name,hash,dim,bd)==4){
    FILE*f=fopen((dir+"/"+name).c_str(),"rb"); fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET); std::vector<uint8_t> p(sz); fread(p.data(),1,sz,f); fclose(f);
    std::vector<uint16_t> o; double best=1e9; craw::FrameInfo fi;
    for(int i=0;i<reps;i++){auto t=std::chrono::steady_clock::now(); fi=craw::decodeFrame(p.data(),p.size(),o,th); best=std::min(best,std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t).count());}
    char hx[32]; snprintf(hx,32,"%016llx",(unsigned long long)fnv(o)); bool good=!strcmp(hx,hash); ok&=good;
    printf("%-12s %s %s %7.2f ms%s\n",name,dim,bd,best,good?"":"  MISMATCH"); sum[fi.codec]+=best; cnt[fi.codec]++; }
  for(int k=1;k<7;k++) if(cnt[k]) printf("codec %d mean %.2f ms (threads %u, %d frames)\n",k,sum[k]/cnt[k],th,cnt[k]);
  puts(ok?"ALL OK":"FAILURES"); return !ok; }
