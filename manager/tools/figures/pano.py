# the whole ground around the centre spot as one round picture: six views from the 3D match, put together
import sys, base64, hashlib, numpy as np, cv2
sys.path.insert(0, '/tmp/vis')
from playwright.sync_api import sync_playwright
teams = 'home=Arsenal&away=Chelsea'; N = 1536; H = 1.62
src = open('/tmp/vis/stills.py').read(); ns = {'seed': 21}; a = src.index('INIT='); exec(src[a:src.index('\n', a)], ns)
html = open('/tmp/vis/page2_%s.html' % hashlib.md5(teams.encode()).hexdigest()[:8], encoding='utf-8').read()
JS = """([n,h,dx,dy,dz,ux,uy,uz])=>{const V=SIM.V,C=V.C;V.R.setPixelRatio(1);V.R.setSize(n,n,false);C.aspect=1;C.fov=90;C.near=.3;C.up.set(ux,uy,uz);C.position.set(0,h,0);C.lookAt(dx,h+dy,dz);C.updateProjectionMatrix();C.updateMatrixWorld();V.men.forEach(m=>m.mesh.visible=false);V.ring.visible=false;V.S.traverse(o=>{if(o.type=='Mesh'&&o.geometry.type=='SphereGeometry')o.visible=false;if(o.half)o.visible=true});V.draw();return V.R.domElement.toDataURL('image/png')}"""
F = {'px': (1, 0, 0, 0, 1, 0), 'nx': (-1, 0, 0, 0, 1, 0), 'pz': (0, 0, 1, 0, 1, 0), 'nz': (0, 0, -1, 0, 1, 0), 'py': (0, 1, 0, 0, 0, 1), 'ny': (0, -1, 0, 0, 0, -1)}
im = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']); c = b.new_context(viewport={'width': 850, 'height': 392}, device_scale_factor=1); g = c.new_page(); g.add_init_script(ns['INIT']); g.on('pageerror', lambda e: print('ERR', str(e)[:300]))
    g.route('**/sim?*', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=html)); g.goto(f'http://127.0.0.1:8792/sim?{teams}&test=1'); g.evaluate("document.getElementById('ms-go').click()"); g.wait_for_function('!!window.SIM_go', timeout=120000); g.evaluate('window.__t+=33;SIM_film()')
    g.evaluate("()=>{const V=SIM.V;V.lush=false;V.S.children.forEach(o=>{if(o.geometry&&o.geometry.attributes&&o.geometry.attributes.tuft)o.visible=false})}")
    for k, d in F.items(): im[k] = cv2.imdecode(np.frombuffer(base64.b64decode(g.evaluate(JS, [N, H, *d]).split(',')[1]), np.uint8), 1); cv2.imwrite(f'/tmp/gd/cube_{k}.png', im[k])
    b.close()
# round picture, 4096 x 2048. In the middle of it is -z, as the engine wants it
W, Hh = 4096, 2048; lon = (np.arange(W) + .5) / W * 2 * np.pi - np.pi; lat = np.pi / 2 - (np.arange(Hh) + .5) / Hh * np.pi; lo, la = np.meshgrid(lon, lat); x = np.sin(lo) * np.cos(la); y = np.sin(la); z = -np.cos(lo) * np.cos(la)
out = np.zeros((Hh, W, 3), np.uint8)
def face(k, m, sx, sy, d):
    mx = ((sx / d + 1) / 2 * N - .5).astype(np.float32); my = ((sy / d + 1) / 2 * N - .5).astype(np.float32); r = cv2.remap(im[k], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); out[m] = r[m]
ax, ay, az = abs(x), abs(y), abs(z); e = 1e-9
face('px', (ax >= ay) & (ax >= az) & (x > 0), z, -y, ax + e); face('nx', (ax >= ay) & (ax >= az) & (x <= 0), -z, -y, ax + e)
face('pz', (az > ax) & (az >= ay) & (z > 0), -x, -y, az + e); face('nz', (az > ax) & (az >= ay) & (z <= 0), x, -y, az + e)
face('py', (ay > ax) & (ay > az) & (y > 0), -x, -z, ay + e); face('ny', (ay > ax) & (ay > az) & (y <= 0), x, -z, ay + e)
cv2.imwrite('/tmp/gd/pano.png', out); cv2.imwrite('/tmp/gd/pano_small.jpg', cv2.resize(out, (1800, 900)))
