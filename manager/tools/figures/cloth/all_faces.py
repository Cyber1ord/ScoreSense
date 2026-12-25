import sys, json; sys.path.insert(0, '/home/claude/sports-prediction-app/manager/tools/figures')
import textures as T
for j, (f, c) in enumerate(T.HEADS): print(j, c, *T.head(j, f, c))
json.dump(T.FACTS, open('/home/claude/sports-prediction-app/manager/people/heads.json', 'w'))
