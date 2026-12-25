from pathlib import Path
import base64,re
u=Path('UI')
def b64(data):return base64.b64encode(data).decode('ascii')
def script(data):return '<script src="data:text/javascript;base64,'+b64(data)+'"></script>'
s=(u/'index.html').read_text('utf-8')
s=s.replace("script-src 'self'", "script-src data: 'wasm-unsafe-eval'").replace('FakeLoc · iPhone','FakeLoc · 地图与运动演练')
s=s.replace('src="icon.png"','src="data:image/png;base64,'+b64((u/'icon.png').read_bytes())+'"')
s=re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:'<style>'+(u/m[1]).read_text('utf8')+'</style>',s)
s=re.sub(r'<script src="([^"]+)"></script>',lambda m:script((u/m[1]).read_bytes()),s)
p=Path('tools/preview.js').read_text('utf-8').replace('WASM_DATA',b64(Path('build/motion.wasm').read_bytes()))
s=s.replace('</body>',script(p.encode('utf8'))+'</body>')
Path('release/FakeLoc-Map-Preview.html').write_text(s,'utf-8')

