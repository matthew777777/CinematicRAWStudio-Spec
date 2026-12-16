# ab.sh dir threads rounds bin... -> each bin's best per-codec mean (ms) over rounds
d=$1; t=$2; n=$3; shift 3
cd /data/local/tmp/crawdec
: > ab.txt; i=0
while [ $i -lt $n ]; do for b in "$@"; do ./android_$b $d $t 3 | grep -E "^codec|FAIL|DIFFER" | sed "s/^/$b /" >> ab.txt; done; i=$((i+1)); done
awk '/DIFFER|FAIL/{print "!!", $0; next} {k=$1" c"$3; v=$5; if(!(k in b)||v<b[k]){b[k]=v; m[k]=$7}} END{for(k in b) print k, b[k]" ms", m[k]" MP/s"}' ab.txt | sort
