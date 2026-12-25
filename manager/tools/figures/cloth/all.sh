#!/bin/bash
# from the fallen cloth to the engine
cd /tmp/cloth && python3 togame.py ${1:-out2.bin} > /tmp/cloth/all.log 2>&1 && python3 compose.py ${1:-out2.bin} >> /tmp/cloth/all.log 2>&1 && python3 finish.py ${1:-out2.bin} body >> /tmp/cloth/all.log 2>&1 || tail -4 /tmp/cloth/all.log
python3 -c "
from PIL import Image
Image.open('/tmp/cloth/kit_n.png').convert('RGB').save('/home/claude/sports-prediction-app/manager/people/kit_n.webp','WEBP',quality=95,method=5)"
cd /home/claude/sports-prediction-app/manager && timeout 200 /tmp/gd/bin/Godot_v4.7.2-stable_linux.x86_64 --headless --path . --script res://tools/make_people.gd -- kit skin boots 2>&1 | grep -v "^$\|Godot Engine" | tail -5
/tmp/gd/imp.sh
