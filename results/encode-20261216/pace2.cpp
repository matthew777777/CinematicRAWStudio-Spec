// SPDX-License-Identifier: Apache-2.0
// Does the MP/s measurement predict a paced recording? N workers, a queue of six
// frames that drops when full, and a source at a fixed frame rate (a recorder's arrangement).
// args: frame.raw width height workers seconds
#include <craw/AutoCodec.h>
#include <craw/Encoder.h>
#define CRAW_CFA_DEFINED
#include <craw/Decoder.h>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <thread>
#include <vector>
using C=std::chrono::steady_clock;
// args: payload.bin workers seconds (the frame comes from a CRAW payload)
int main(int c,char**v){ unsigned n=atoi(v[2]); double sec=atof(v[3]);
 FILE*f=fopen(v[1],"rb"); fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET); std::vector<uint8_t> p(sz); fread(p.data(),1,sz,f); fclose(f);
 std::vector<uint16_t> r; auto fi=craw::decodeFrame(p.data(),p.size(),r,4); unsigned w=fi.width,h=fi.height; const double mp=w*double(h)/1e6;
 for(int k=0;k<8;k++){ std::this_thread::sleep_for(std::chrono::seconds(k%4));auto s=craw::measureCodecSpeeds(n); printf("measured: Live %.0f MP/s, Dense %.0f MP/s\n",s[0].mpPerSecond,s[1].mpPerSecond);} 
 auto sp=craw::measureCodecSpeeds(n);
 for(auto&s:sp){ printf("codec %d: %.0f MP/s, so %.1f fps expected at %.1f MP\n",s.id,s.mpPerSecond,s.mpPerSecond/mp,mp);
  for(double load: {0.5,0.6,0.7,0.8,0.9,1.0,1.1,1.25}){ double fps=s.mpPerSecond*load/mp; std::mutex m; std::condition_variable cv; int q=0,maxq=0,drop=0,done=0; bool end=false; double busy=0; std::vector<std::thread> T;
   for(unsigned i=0;i<n;i++)T.emplace_back([&]{auto in=r; std::vector<uint8_t> o(in.size()*2+(1<<20)); craw::FrameDesc d; d.width=w;d.height=h;d.codec=s.id;d.frameCrc=false;d.cfa=(craw::Cfa)fi.cfa; d.bitDepth=fi.bitDepth;
     for(;;){ {std::unique_lock<std::mutex> l(m); cv.wait(l,[&]{return q||end;}); if(!q)return; q--; } auto a=C::now(); craw::encodeFrame(in.data(),w,d,o.data(),o.size()); double b=std::chrono::duration<double>(C::now()-a).count(); std::lock_guard<std::mutex> l(m); done++; busy+=b; }});
   int total=int(sec*fps); auto t0=C::now(); for(int i=0;i<total;i++){ std::this_thread::sleep_until(t0+std::chrono::duration_cast<C::duration>(std::chrono::duration<double>(i/fps))); std::lock_guard<std::mutex> l(m); if(q>=6)drop++; else q++; if(q>maxq)maxq=q; cv.notify_one(); }
   {std::lock_guard<std::mutex> l(m); end=true;} cv.notify_all(); for(auto&x:T)x.join();
   printf("  load %.2f = %5.1f fps: %3d of %3d dropped, queue max %d, encode %.1f ms (predicted %.1f)\n",load,fps,drop,total,maxq,busy/done*1e3,n*mp/s.mpPerSecond*1e3); fflush(stdout);} }
}
