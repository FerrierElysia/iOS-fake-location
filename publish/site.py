from pack import DEST,PACK,PDF,sha
from manual import asset,img
page="""<!DOCTYPE html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'">
<link rel="icon" href="@icon@"><title>FakeLoc 3 · iPhone 版下载与配置</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#112f3b;background:#f7faf9;font:16px/1.72 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
a{text-decoration:none;color:#006f5e;font-weight:600}a:hover{text-decoration:underline}
header,main,footer{width:min(1120px,90%);margin:auto}
header,nav,.logo,.btns,footer{display:flex;align-items:center;justify-content:space-between}
header{padding:24px 0}.logo{font:bold 24px "Segoe UI",Arial;letter-spacing:-.8px;gap:10px}
.logo img{width:40px;border-radius:11px}nav{gap:28px;font-size:14px}
.hero{position:relative;isolation:isolate;overflow:hidden;background:linear-gradient(120deg,#eaf4f1 0%,#eaf6ee 46%,#bce9dc 100%);display:grid;grid-template-columns:57% 43%;align-items:center;border-radius:32px;padding:0 6%;height:580px}
.art{position:absolute;right:0;top:0;height:100%;width:53%;z-index:-1;opacity:.62}
.meta{font:bold 13px/1.6 "Segoe UI",Arial;color:#006d5a;letter-spacing:.6px;display:flex;align-items:center;gap:10px}
.meta:before{content:"";width:22px;height:4px;background:#00846e;border-radius:8px}
h1{font-size:clamp(38px,4.4vw,60px);line-height:1.2;letter-spacing:-1px;margin:17px 0 19px}h1 span{color:#007665}p{margin:0;color:#42606a}
.hero p{max-width:433px;margin:0 0 28px;font-size:17px}
.btns{justify-content:flex-start;gap:12px;flex-wrap:wrap}
.btns a{display:inline-flex;align-items:center;justify-content:center;gap:10px;height:56px;padding:0 20px;border-radius:14px;background:white;box-shadow:0 2px 8px #123d3610}
.btns a:first-child{background:#007663;color:white;box-shadow:0 5px 14px #08756c24}.btns a:hover{transform:translateY(-1px);text-decoration:none;box-shadow:0 8px 20px #0b64551c}
.btns svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
small{display:block;color:#41636a;font-size:13px;margin-top:13px}
.device{width:249px;justify-self:center;transform:rotate(5deg);margin-top:0;border:7px solid #123641;border-radius:39px;background:#0b2832;box-shadow:0 35px 44px -15px #00554262,0 1px 1px 2px #7c9e99;position:relative}
.device:before{content:"";position:absolute;top:6px;left:34%;height:16px;width:32%;border-radius:20px;background:#0b2330}.device img{width:100%;display:block;border-radius:32px}
h2{font-size:27px;margin:42px 0 18px}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:15px}
article{background:white;border:1px solid #dfece8;border-radius:20px;padding:24px}
article b{font:bold 15px Consolas,monospace;color:#00836c}h3{margin:5px 0 7px;font-size:19px}article p,.extra{font-size:15px}
.extra{margin-top:24px}.extra p{margin-bottom:10px}
details{padding:14px 0;border-block:1px solid #d9e6e3;margin-top:22px}
summary{font-weight:600;cursor:pointer;color:#007563}
code{font:14px/1.5 Consolas,monospace;overflow-wrap:anywhere;display:block;margin-top:12px;user-select:all}
footer{font-size:13px;color:#526c77;padding:25px 0 42px;gap:18px}
@media(max-width:940px){.hero{padding:0 4%;height:550px}.device{width:213px}.hero p{max-width:360px}.btns a{font-size:15px;padding:0 14px}.device img{border-radius:27px}}
@media(max-width:735px){header{padding:16px 0}.logo{font-size:21px}.logo img{width:34px}nav a:first-child{display:none}.hero{grid-template-columns:100%;padding:29px 22px 0;height:auto;border-radius:24px}.art{width:100%;bottom:0;top:auto;height:55%}.hero p{font-size:15px;margin-bottom:19px}.meta{font-size:12px}h1{font-size:clamp(30px,8.8vw,40px);margin:14px 0}.btns{display:grid;grid-template-columns:1.26fr 1fr;gap:8px}.btns a{height:48px;padding:0 4px;gap:6px;font-size:14px}.btns svg{width:17px}small{font-size:12px}.device{width:200px;height:auto;margin:26px 0 22px;align-self:start;transform:rotate(4deg)}.steps{grid-template-columns:1fr;gap:9px}article{padding:17px 20px}h2{margin-top:25px;font-size:23px}footer{align-items:flex-start;flex-direction:column;gap:7px}}
@media(max-width:360px){.btns{grid-template-columns:1fr}.hero{padding-inline:18px}}
</style></head>
<body><header><div class="logo"><img src="@icon@" alt="">FakeLoc</div><nav><a href="#first">首次使用</a><a href="@pdf@">图文手册 ↗</a></nav></header>
<main><section class="hero">
<svg class="art" viewBox="0 0 540 580" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><g fill="none" stroke="white" stroke-width="7">
<path d="M-20 85L325 253L593 202M-90 401L227 304L465 611M164 -20L109 171L240 319L399 -20M-45 465L355 342L487 61L644 125M516 630L442 368L520 -20M39 570L115 344M86 -10L414 136L567 90"/>
<path d="M-21 174L134 246L262 44L331 -15M160 613L110 484L200 459L286 488L612 415M552 270L332 290L278 162M456 0L540 60" stroke-width="3"/></g>
<path d="M75 424L131 278Q135 265 154 263L333 241Q365 236 372 213L410 147Q421 122 448 134L498 155" fill="none" stroke="#138876" stroke-width="6" stroke-dasharray="5 12" stroke-linecap="round"/>
<g stroke="white" stroke-width="5"><circle cx="75" cy="424" r="12" fill="#128d79"/><circle cx="498" cy="155" r="12" fill="#f77941"/></g></svg>
<div><div class="meta">iPhone　/　3.0.0 Beta 8　·　30008</div>
<h1>在 iPhone 上<br><span>测试位置与路线</span></h1>
<p>在地图上选点、画线，按指定速度循环播放。切到另一款地图查看位置变化，回到 FakeLoc 核对后台运行记录。</p>
<div class="btns"><a id="download" href="@zip@" download><svg viewBox="0 0 24 24"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg>下载完整包</a><a href="@pdf@">查看手册 ↗</a></div>
<small>ZIP · @size@ MB　含 IPA、Windows 配置工具和中​​文手册</small></div>
<div class="device"><img src="@shot@" alt="FakeLoc 环线播放界面示例"></div></section>
<h2 id="first">第一次使用</h2><div class="steps">
<article><b>01</b><h3>在电脑上安装</h3><p>使用 Windows 10 / 11 x64 下载并完整解压 ZIP。用数据线连接 iPhone，通过 iloader 用自己的 Apple 账户签名安装 IPA。</p></article>
<article><b>02</b><h3>用 USB 完成配对</h3><p>在手机上生成 FakeLoc 确认码，打开电脑端配置工具完成导入。确认「USB 配对已读回」后即可拔线。</p></article>
<article><b>03</b><h3>从手机连接本机</h3><p>首次导入 FakeLoc5 配置。先点「准备连接」，再开启隧道，返回连接本机。用完先恢复原位，再关闭隧道。</p></article></div>
<div class="extra"><p><b>兼容性</b>　需要 iOS 17.4 或更新版本。已在 iOS 18.7 和 Wi-Fi 环境验证，其他系统版本及仅蜂窝环境需另行确认。</p>
<p><b>签名与升级</b>　普通个人团队的描述文件有效期为 7 天。建议到期前用同一账号覆盖续签。旧用户请先备份个人路线，保留原应用。</p>
<p>包内图文手册提供 iloader、AmneziaWG 和 WireGuard 的官方下载入口，以及配对、后台播放和常见问题处理步骤。</p></div>
<details><summary>核对下载文件的 SHA-256</summary><code>@hash@</code><p>Windows 可用 PowerShell 在下载目录中运行以下命令，再比较输出与上方校验值。</p><code>Get-FileHash -Algorithm SHA256 -LiteralPath '.\\@zip@'</code></details>
</main><footer><span>FakeLoc　/　iPhone · Beta 8</span><span>仅用于本人或获授权设备的开发测试。界面使用演示数据。</span></footer></body></html>"""
for k,v in {'icon':asset('UI/icon.png'),'shot':img('map-active'),'pdf':PDF.name,'zip':PACK.name,'size':f'{PACK.stat().st_size/1000000:.1f}','hash':sha(PACK.read_bytes())}.items():
    page=page.replace('@'+k+'@',v)
(DEST/'index.html').write_text(page.replace(chr(8203),''),'utf-8')
