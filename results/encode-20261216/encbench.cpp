// encbench dir threads reps: decode each payload to RAW, re-encode it, keep the
// fastest wall time and require the bytes to equal the stored payload.
#include <craw/Encoder.h>
#define CRAW_CFA_DEFINED
#include <craw/Decoder.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
int main(int c,char**v){
  std::string dir=v[1]; unsigned th=atoi(v[2]); int reps=atoi(v[3]);
  FILE* l=fopen((dir+"/list.txt").c_str(),"r"); char name[64],hash[32],dim[32],bd[8]; double sum[7]={},mp[7]={}; int cnt[7]={}; bool ok=true;
  while(fscanf(l,"%63s %31s %31s %7s",name,hash,dim,bd)==4){
    FILE*f=fopen((dir+"/"+name).c_str(),"rb"); fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET); std::vector<uint8_t> p(sz); fread(p.data(),1,sz,f); fclose(f);
    std::vector<uint16_t> raw; auto fi=craw::decodeFrame(p.data(),p.size(),raw,4);
    craw::FrameDesc d; d.width=fi.width; d.height=fi.height; d.bitDepth=fi.bitDepth; d.cfa=(craw::Cfa)fi.cfa; d.tile=128; d.codec=fi.codec; d.frameCrc=false;
    std::vector<uint8_t> out; double best=1e9;
    for(int i=0;i<reps;i++){auto t=std::chrono::steady_clock::now(); craw::encodeFrame(raw.data(),d.width,d,out,th); best=std::min(best,std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t).count());}
    bool good=out==p; ok&=good;
    printf("%-12s %s %s %7.2f ms %6.0f MP/s%s\n",name,dim,bd,best,fi.width*fi.height/best/1000,good?"":"  BYTES DIFFER");
    sum[fi.codec]+=best; mp[fi.codec]+=fi.width*double(fi.height)/1e6; cnt[fi.codec]++; }
  for(int k=1;k<7;k++) if(cnt[k]) printf("codec %d mean %.2f ms, %.0f MP/s (threads %u, %d frames)\n",k,sum[k]/cnt[k],mp[k]/sum[k]*1000,th,cnt[k]);
  puts(ok?"ALL OK":"FAILURES"); return !ok; }
