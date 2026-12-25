from pathlib import Path
import re,html,hashlib,base64,zipfile,shutil
release=Path('release')
base='FakeLoc-3.0.0-beta8'
def emb(f):return "data:image/png;base64,"+base64.b64encode(Path(f).read_bytes()).decode()
def inline(s):
    t=html.escape(s.strip())
    t=re.sub(r'\[([^\]]+)\]\((https://[^)]+)\)',r'<a href="\2">\1</a>',t)
    t=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',t)
    return re.sub(chr(96)+'([^'+chr(96)+']+)'+chr(96),r'<code>\1</code>',t)
text=Path('Guide.md').read_text('utf8')
style="""*{box-sizing:border-box}body{margin:0;background:#eef4f5;color:#173340;font:16px/1.72 system-ui,'Microsoft YaHei',sans-serif;overflow-wrap:anywhere}article{max-width:930px;margin:22px auto;padding:3vw 5vw;border-radius:22px;background:white}header{display:flex;align-items:center;gap:14px}header img{width:64px}h1{font-size:clamp(22px,3vw,30px);line-height:1.35}h2{margin:36px 0 14px;font-size:22px}a{color:#007560}p,li{margin:10px 0}code{font-size:.9em;background:#e8f5f1;padding:2px 4px;border-radius:6px}section{background:#f0f6f6;border-radius:20px;text-align:center;color:#40636a;padding:18px 0 5px;font-size:14px}section img{width:38%;max-width:265px;border:1px solid #d1e3e1;border-radius:18px;margin:0 2%}table{border-collapse:collapse;width:100%;font-size:15px}td,th{text-align:left;padding:10px;border-bottom:1px solid #dce5eb}th{background:#eaf6f4}td:first-child{width:24%;font-weight:bold}tr{break-inside:avoid}@media(max-width:640px){article{margin:0;padding:18px}td,th{padding:6px;font-size:13px}section img{width:44%}}"""
items=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FakeLoc 3 · iPhone</title><style>'+style+'</style><article>']
block=''
for line in text.splitlines():
    line=line.strip()
    tag='table' if line.startswith('|') else 'ol' if re.match(r'^\d+\. ',line) else 'ul' if line.startswith('- ') else ''
    if tag!=block:
        if block:items.append('</'+block+'>')
        if tag:items.append('<'+tag+'>')
        block=tag
    if not line:continue
    if line.startswith('# '):
        items.append('<header><img src="'+emb('UI/icon.png')+'"><h1>'+inline(line[2:])+'</h1></header>')
    elif line.startswith('## '):
        if '中国大陆商店' in line:
            items.append('<section><a href="https://apps.apple.com/cn/app/amneziawg/id6478942365"><img style="width:184px;border-radius:8px" src="'+emb('tools/store-6478942365.png')+'" alt="中国大陆 App Store 链接"></a><p>用 iPhone 相机扫码打开 AmneziaWG 商店页<br>二维码只包含商店网址，没有密钥或配置资料</p></section>')
        if '先画一条路线' in line:
            items.append('<section><img alt="运行状态条" src="'+emb('build/map-active.png')+'"><img alt="后台报告" src="'+emb('build/map-report.png')+'"><p>底部绿色状态条与后台报告 · 模拟数据示例</p></section>')
        if '先画一条路线' in line:
            items.append('<section><img alt="高德底图" src="'+emb('build/home.png')+'"><img alt="路线工具" src="'+emb('build/route.png')+'"><p>地图设点与路线编辑 · 浏览器触控预览</p></section>')
        if '运动参数' == line[3:]:
            items.append('<section><img alt="设置运动" src="'+emb('build/options.png')+'"><img alt="播放数据" src="'+emb('build/live.png')+'"><p>跑步设置与本地演练</p></section>')
        if '日常操作' in line:
            items.append('<section><img alt="连接与设置" src="'+emb('build/setup.png')+'"><img alt="功能侧栏" src="'+emb('build/drawer.png')+'"><p>连接与功能侧栏 · 图片来自模拟测试</p></section>')
        items.append('<h2>'+inline(line[3:])+'</h2>')
    elif tag=='table':
        if line.startswith('| ---'):continue
        cell='th' if items[-1]=='<table>' else 'td'
        items.append('<tr>'+''.join('<'+cell+'>'+inline(s)+'</'+cell+'>' for s in line.strip('|').split('|'))+'</tr>')
    elif tag:items.append('<li>'+inline(line.split(' ',1)[1])+'</li>')
    else:items.append('<p>'+inline(line)+'</p>')
items.append('</article></html>')
(release/'FakeLoc-3-iPhone-Guide.html').write_text('\n'.join(items),'utf-8')
shutil.copy('build/route.png',release/'Preview.png')
with zipfile.ZipFile(release/(base+'-Source.zip'),'w',compression=zipfile.ZIP_DEFLATED) as z:
    for folder in ('Native','Setup','UI','tests','tools','Link'):
        for p in sorted(Path(folder).rglob('*')):
            if p.is_file() and p.suffix not in {'.pyc','.obj','.a','.exe','.conf'} and '__pycache__' not in p.parts:z.write(p,'FakeLoc-3/'+p.as_posix())
    for name in ['Guide.md','BUILD.md']:z.write(name,'FakeLoc-3/'+name)
with zipfile.ZipFile(release/(base+'-Source.zip')) as z:
    assert not z.testzip()
    print('Source archive checked',len(z.namelist()))
with (release/'SHA256SUMS.txt').open('w',encoding='ascii') as hashes:
    for f in sorted(release.iterdir()):
        if f.name=='SHA256SUMS.txt':continue
        print(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name,file=hashes)
        print(f.name,f.stat().st_size)


