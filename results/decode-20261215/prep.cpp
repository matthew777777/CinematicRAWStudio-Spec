// Extract frames from takes, re-encode as codec 3 and 5, write payloads + raw hash.
#include <craw/Encoder.h>
#define CRAW_CFA_DEFINED
#include <craw/Reader.h>
#include <cstdio>
#include <string>
#include <vector>
static uint64_t fnv(const std::vector<uint16_t>& v){uint64_t h=1469598103934665603ull;for(auto s:v){h^=s;h*=1099511628211ull;}return h;}
int main(int c,char**v){ // prep outdir take...
  std::string out=v[1]; int id=0; FILE* list=fopen((out+"/list.txt").c_str(),"w");
  for(int a=2;a<c;a++){ craw::Reader r(v[a]); size_t n=r.frameCount();
    for(size_t fi: {size_t(0), n/2}){ auto fr=r.frame(fi); std::vector<uint16_t> raw; auto info=craw::decodeFrame(fr.payload,fr.payloadSize,raw,8);
      for(int codec: {3,5}){ craw::FrameDesc d; d.width=info.width; d.height=info.height; d.bitDepth=info.bitDepth; d.cfa=(craw::Cfa)info.cfa; d.tile=128; d.codec=codec; d.frameCrc=false;
        std::vector<uint8_t> enc; craw::encodeFrame(raw.data(),d.width,d,enc,8);
        char name[64]; snprintf(name,64,"f%02d_c%d.bin",id,codec); FILE*f=fopen((out+"/"+name).c_str(),"wb"); fwrite(enc.data(),1,enc.size(),f); fclose(f);
        fprintf(list,"%s %016llx %ux%u b%d\n",name,(unsigned long long)fnv(raw),info.width,info.height,info.bitDepth); }
      id++; } }
  fclose(list); }
