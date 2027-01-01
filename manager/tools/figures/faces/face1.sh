# face1.sh NUMBER BASE
n=$1; b=$(printf %02d $2); cd /tmp/v2; export OMP_NUM_THREADS=1
[ -f tex$b.png ] || python3 -c "
from PIL import Image; a=Image.open('/home/claude/sports-prediction-app/manager/people/h${b}_c.webp').convert('RGBA'); Image.merge('RGB',a.split()[:3]).save('/tmp/v2/tex$b.png')"
python3 mpn30.py $n f_$n.npz 2>&1 | grep -E "saved|Error" | tail -1; python3 nh2.py head$b f_$n.npz g_$n.npz | grep -E "eyes deeper|mouth|Error" ; python3 mkhead.py g_$n.npz $2 $n | tail -1 | cut -c1-90; echo "== $n from $b"
