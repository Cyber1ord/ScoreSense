"""A few calm movements for the men in the menus: people/moves.bin -> data/idle.bin (half floats)"""
import json, struct, numpy as np
D = __file__.rsplit('/', 2)[0] + '/'
b = open(D + 'people/moves.bin', 'rb').read(); n = struct.unpack('<I', b[:4])[0]; h = json.loads(b[4:4 + n]); a = np.frombuffer(b[4 + n:], '<f4')
out, clips, at = [], {}, 0
for name, clip, *part in (('stand', 'm_idle_neutral_01'), ('wait', 'm_idle_neutral_02'), ('breathe', 'm_idle_breathe_01'), ('look', 'm_idle_look_around_01'), ('stretch', 'm_idle_stretch_arms_01'), ('clap', 'm_claphands_01'), ('cheer', 'm_cheer_03'), ('cross', 'm_idle_angry_01'),
                          ('joy', 'm_cheer_04', 20, 108)):  # joy: both arms stay up
    s, f, _ = h['clips'][clip]; x = a[s // 4:s // 4 + f * 91]
    if part: x = x[part[0] * 91:part[1] * 91]; f = part[1] - part[0]
    out.append(x); clips[name] = [at, f]; at += f * 91
j = json.dumps({'clips': clips}).encode(); j += b' ' * (-len(j) % 4)
open(D + 'data/idle.bin', 'wb').write(struct.pack('<I', len(j)) + j + np.concatenate(out).astype('<f2').tobytes()); print(clips, at * 2 // 1024, 'KB')
