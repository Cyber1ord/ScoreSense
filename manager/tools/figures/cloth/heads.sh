#!/bin/bash
# pictures and shapes of the heads: heads.sh [0|1 pictures] [0|1 shapes]
cd /tmp/cloth
if [ "$1" = 1 ]; then python3 faces1.py > faces1.log 2>&1 || tail -3 faces1.log; cd /home/claude/sports-prediction-app/manager/tools/figures && python3 pack_pictures.py $(for i in $(seq 0 23); do printf "h%02d_c " $i; done) | tail -1; cd /tmp/cloth; fi
if [ "$2" = 1 ]; then (cd /tmp/cloth && /tmp/bl/bin/python /home/claude/sports-prediction-app/manager/tools/figures/people.py $(seq 0 23) > people.log 2>&1 || tail -3 people.log); fi
python3 finish.py out2.bin heads > heads.log 2>&1 || tail -3 heads.log
cd /home/claude/sports-prediction-app/manager && timeout 280 /tmp/gd/bin/Godot_v4.7.2-stable_linux.x86_64 --headless --path . --script res://tools/make_people.gd 2>&1 | grep "all together\|ERROR"
/tmp/gd/imp.sh
