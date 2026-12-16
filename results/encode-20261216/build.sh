# build.sh encoder_dir out : arm64 encbench against that encoder tree
E=$1; O=$2; D=/Users/monikamalinowska/CinematicRAWStudio-Decoder
CXX=~/Library/Android/sdk/ndk/27.0.12077973/toolchains/llvm/prebuilt/darwin-x86_64/bin/aarch64-linux-android29-clang++
F="-std=c++20 -O3 -march=armv8-a+crc -DNDEBUG -static-libstdc++"
cd $(dirname $0); mkdir -p obj/$O
$CXX $F -ffp-contract=off -I$E/include -I$E/src -c $E/src/Dense.cpp -o obj/$O/Dense.o &&
for s in AutoCodec Encoder Noise Writer; do $CXX $F -I$E/include -I$E/src -c $E/src/$s.cpp -o obj/$O/$s.o || exit 1; done &&
$CXX $F -I$E/include -I$D/include -I$D/src -c ${SRC:-encbench.cpp} -o obj/$O/main.o &&
$CXX $F -I$D/include -I$D/src $D/src/Decoder.cpp $D/src/Dense.cpp obj/$O/*.o -o ${BIN:-android}_$O
