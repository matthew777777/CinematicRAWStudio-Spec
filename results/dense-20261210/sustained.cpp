// SPDX-License-Identifier: Apache-2.0
// N workers, each encoding its own frame repeatedly into a pooled buffer (a recorder's arrangement).
#include <craw/Encoder.h>
#include <cstdio>
#include <cstdlib>
#include <chrono>
#include <thread>
#include <atomic>
#include <vector>
int main(int c,char**v){ int codec=atoi(v[1]),n=atoi(v[2]),sec=atoi(v[3]),w=4080,h=3060,b=atoi(v[4]); std::vector<uint16_t> r(size_t(w)*h); FILE*f=fopen(v[5],"rb"); if(fread(r.data(),2,r.size(),f)!=r.size())return 1; fclose(f);
 std::vector<std::atomic<int>> bin(sec+1); using C=std::chrono::steady_clock; auto t0=C::now(); std::vector<std::thread> t; std::atomic<size_t> sz{0};
 for(int i=0;i<n;i++)t.emplace_back([&]{auto in=r; std::vector<uint8_t> o(in.size()*2+(1<<20)); craw::FrameDesc d{(unsigned)w,(unsigned)h,(uint8_t)b,craw::Cfa::GBRG,128,0}; d.codec=codec; d.frameCrc=false; for(;;){ sz=craw::encodeFrame(in.data(),w,d,o.data(),o.size(),1); int s=std::chrono::duration<double>(C::now()-t0).count(); if(s>=sec)break; bin[s]++; }});
 for(auto&x:t)x.join(); auto avg=[&](int a,int e){double q=0;for(int i=a;i<e;i++)q+=bin[i];return q/(e-a);}; printf("codec %d x%d: fps all %.1f first10 %.1f last10 %.1f  payload %.2f MB -> %.0f MB/s at 30 fps\n",codec,n,avg(1,sec),avg(1,11),avg(sec-10,sec),sz/1e6,sz*30/1e6); }
