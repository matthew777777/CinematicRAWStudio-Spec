# usage: ab.sh dir threads rounds bin...   -> best mean per bin across rounds
d=$1; t=$2; n=$3; shift 3
cd /data/local/tmp/crawdec
for b in "$@"; do echo "$b 999" ; done > /data/local/tmp/crawdec/best.txt
i=0; while [ $i -lt $n ]; do
  for b in "$@"; do
    m=$(./android_$b $d $t 6 | grep mean | awk '{print $4}')
    awk -v b=$b -v m=$m '$1==b && m<$2 {$2=m} {print}' best.txt > best.tmp && mv best.tmp best.txt
  done; i=$((i+1)); done
cat best.txt
