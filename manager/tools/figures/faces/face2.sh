n=$1; b=$(printf %02d $2); cd /tmp/v2; export OMP_NUM_THREADS=1
[ -f f_${n}n.npz ] || python3 mpn30.py ${n}n f_${n}n.npz 2>&1 | grep -E "Error"
[ -f g_${n}n.npz ] || python3 nh2.py head$b f_${n}n.npz g_${n}n.npz | grep Error
python3 blend.py g_$n.npz g_${n}n.npz k_$n.npz && python3 mkhead.py k_$n.npz $2 $n | grep -i error; echo "== $n from $b"
