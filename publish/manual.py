from pathlib import Path
from base64 import b64encode
from reportlab.graphics.barcode.qr import qrencoder
import html
TEMP=Path('tmp/pdfs')
OUT=Path('output/pdf')
OUT.mkdir(exist_ok=True,parents=True)
NAME='FakeLoc-3.0.0-Beta8-30008-iPhone-Win64'
APP='FakeLoc-3.0.0-beta8-iPhone.ipa'
URL={
'wg':'https://apps.apple.com/app/id1441195209',
'awg':'https://apps.apple.com/cn/app/amneziawg/id6478942365',
'it':'https://support.apple.com/zh-cn/118290',
'il':'https://github.com/nab138/iloader/releases/latest',
'ih':'https://github.com/nab138/iloader',
'dev':'https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device',
'cert':'https://developer.apple.com/help/account/basics/about-your-developer-account/',
'bg':'https://developer.apple.com/documentation/corelocation/clbackgroundactivitysession-4nl4y',
}
def asset(f):
    return 'data:image/png;base64,'+b64encode(Path(f).read_bytes()).decode()
def img(name):
    return asset('tmp/pdfs/'+name+'.png' if name in ['ready','paired','first'] else 'build/'+name+'.png')
def link(w,label):
    return f'<a href="{URL[w]}">{label} ↗</a>'
def qr(w):
    q=qrencoder.QRCode(6,qrencoder.QRErrorCorrectLevel.M)
    q.addData(URL[w]); q.make()
    d=q.getModuleCount()
    path=''.join(f'M{x+4},{y+4}h1v1h-1Z' for y in range(d) for x in range(d) if q.isDark(y,x))
    return f'<a href="{URL[w]}" aria-label="手机商店链接"><svg viewBox="0 0 {d+8} {d+8}" role="img" aria-label="App Store 二维码"><rect width="100%" height="100%" fill="white"/><path d="{path}" fill="#092b39"/></svg></a>'
def step(n,name,desc):
    return f'<div class="step"><i>{n}</i><div><h3>{name}</h3><p>{desc}</p></div></div>'
def note(t,d,alt=False):
    return f'<aside class="{"amber" if alt else ""}"><b>{t}</b><p>{d}</p></aside>'
def shot(name,caption):
    return f'<figure><img src="{img(name)}" alt="{caption}"><figcaption>{caption} · 界面示例</figcaption></figure>'
def cols(name,caption,content):
    return f'<div class="cols"><div>{content}</div>{shot(name,caption)}</div>'
def row(a,b):return f'<div class="row"><b>{a}</b><div>{b}</div></div>'
def page(n,tag,title,sub,body,foot):
    return f"""<article id="p{n}">
<header><span><img src="{asset('UI/icon.png')}" alt="">FakeLoc</span><small>iPhone　/　3.0.0 Beta 8　·　30008</small></header>
<div class="k"><s></s>{tag}</div><h1>{title}</h1><p class="sub">{sub}</p>
{body}
<footer><a href="#p1">返回目录</a><span>{foot}</span><b>0{n}　/　07</b></footer></article>"""
def create():
    pages=[]
    nav=''.join(f'<a href="#p{n}"><small>0{n}</small> {s}<em>›</em></a>' for n,s in enumerate(['下载工具与签名安装','USB 配对','导入隧道与日常连接','定点与路线播放','后台验证与恢复原位','升级续签与问题排查'],2))
    start=f"""<div class="intro">
<div><b>第一次安装</b><p>准备 Windows 10 / 11 x64 电脑、可传数据的 USB 线、自己的 Apple 账户和一台 iOS 17.4 或更高版本的 iPhone。建议使用稳定的 Wi-Fi。</p>
<b>已有 FakeLoc 3</b><p>先恢复原位并备份个人路线。用原账号覆盖安装，保留旧应用。配对仍可读、FakeLoc5 仍在时直接看第 4 页。</p>
</div></div><nav>{nav}</nav>"""
    pages.append(page(1,'开始之前','下载与配置手册','在 Windows 上完成首次签名和配对，之后在 iPhone 上连接、播放并核对位置。',cols('map-active','后台已启用',start)+note('下载后，请先完整解压',f'在电脑上下载 <code>{NAME}.zip</code>。右键选「全部解压」，建议解压到短路径。进入 FakeLoc-3.0-B8 文件夹。请勿直接在 ZIP 内启动程序，也不要解压里面的 IPA。')+'<p class="fine">仅用于本人或经明确授权的设备测试。已在 iOS 18.7 配合 Wi-Fi 跑通，其他系统版本需验证。签名到期、配对失效或映像变化时可能需要重新连接电脑。</p>','点击目录跳转'))
    body=f"""<div class="downloads"><div><h3>Windows 电脑</h3>
<p>{link('it','Apple 下载页')}<br>若电脑无法识别手机，按 iloader 的说明安装 Windows 版 iTunes，重启后再连接。</p>
<p>{link('il','iloader 官方发布页')}<br>在 Assets 中选择 Windows x64 安装程序。已验证 v2.4.5。{link('ih','查看项目说明')}</p></div>
<div><h3>iPhone 选装其中一个</h3><div class="qrs">
<div>{qr('awg')}{link('awg','AmneziaWG')}<small>中国大陆商店可优先试</small></div><div>{qr('wg')}{link('wg','WireGuard')}<small>在可用地区安装</small></div></div>
<p class="fine">扫码或点击进入 App Store，按实际地区供应选择。</p></div></div>"""
    body+=step(1,'用 USB 连接一台 iPhone','解锁手机，按提示信任这台电脑。打开 iloader 选择目标设备，本人登录 Apple 账户，按提示完成双重验证。只在可信工具中输入账户信息。')
    body+=step(2,'在 iloader 中导入 IPA',f'选择导入 IPA，打开解压目录中的 <code>01-iPhone/{APP}</code>，执行「签名并安装应用」。等手机桌面出现 FakeLoc。这个包需要本机签名，无法在 iPhone 的「文件」中直接点开安装。')
    body+=step(3,'在手机上允许启动',f'若提示未受信任，打开「设置 → 通用 → VPN 与设备管理」，核对并信任自己的开发者账号。前往「设置 → 隐私与安全性 → {link("dev","开发者模式")}」开启，按系统提示重启、解锁并确认。')
    body+=note('安装成功的标志','手机能进入 FakeLoc 地图。遇到撤销其他证书、移除应用或账号名额不足的提示时，先确认对现有应用的影响。',True)
    pages.append(page(2,'首次安装　/　01','下载工具，签名安装','包内提供 IPA 和 USB 配置工具。签名工具与隧道客户端请从下方官方渠道获取。',body,'安装与系统授权'))
    body=step(1,'在手机生成确认码','保持 USB 连接并解锁 iPhone。打开 FakeLoc，点右上角连接状态，进入「连接与设置 → 首次配置」，点「生成确认码」。保持这个界面在前台。')
    body+=step(2,'在电脑运行配置工具','打开 <code>02-USB-Win64</code>，双击 <code>Start.cmd</code>。不需要另装 Python。核对只连接一台手机，目标应用是 FakeLoc 3。')
    body+=step(3,'输入 FakeLoc 的六位数','在电脑窗口输入手机上 FakeLoc 显示的六位确认码，按回车。保留开头的 0。等到电脑显示「资料已传入」。')
    body+=step(4,'导入并确认读回','回到手机点「完成导入」，再点「重新检查」。看到绿色的「USB 配对已读回」，即可拔掉 USB 线。首次配对到此完成。')
    pages.append(page(3,'首次安装　/　02','用 USB 完成首次配对','已有配对且检查通过的用户，可直接跳到下一页。',cols('first','首次配置',body)+note('两种验证码用途不同','Apple 登录验证码只在登录时使用。USB 工具只接收 FakeLoc 自己生成的六位确认码。不要发送确认码、配对文件、证书或密钥。',True)+'<p class="fine">首次打开时显示「未找到配对（-25300）」属于预期情况。若提示未找到应用，请先打开已安装的 FakeLoc，并确认电脑上的 USB 工具已完整解压。</p>','读回成功后可以拔线'))
    body=step(1,'在 FakeLoc 生成配置','打开「连接与设置」，选择「WireGuard」，点「生成配置」。已经导入 FakeLoc5 的用户，直接从第 3 步开始。')
    body+=step(2,'在隧道客户端导入一次','在 AmneziaWG 或 WireGuard 点加号，从文件导入「我的 iPhone → FakeLoc → <b>FakeLoc5.conf</b>」。允许添加 VPN 配置，先保持开关关闭。回到 FakeLoc 点「删除临时文件」。')
    body+=step(3,'先准备，再开启','连上 Wi-Fi，确保 FakeLoc5 已关闭。在 FakeLoc 点「准备连接」。倒计时出现后，立即切到隧道客户端，开启 FakeLoc5，并在 25 秒内返回。')
    body+=step(4,'握手成功后连接本机','回到 FakeLoc，查看握手提示。点「连接本机」，按提示允许访问本地网络。看到「已连接」即可使用。若提示开发映像未就绪，解锁并联网，点「挂载映像」，再试连接。')
    pages.append(page(4,'本机隧道　/　日常操作','在手机上连接本机','保留客户端中的 FakeLoc5。日常重新连接只需第 3、4 步。',cols('ready','本机握手',body)+note('每天使用时记住这个顺序','准备连接　→　开启 FakeLoc5　→　返回 FakeLoc　→　连接本机')+'<p class="fine">FakeLoc5.conf 含本机密钥，请勿分享。它用于本机连接。已有其他 VPN 时，请先评估切换的影响。仅蜂窝网络可能找不到配对服务，优先使用 Wi-Fi。</p>','保持隧道开启，直到恢复原位'))
    body=step(1,'先试一个定点','点「定点」，轻触地图或拖动标记。也能在顶部搜索地点，或输入 WGS-84 纬度、经度。核对标记后点「设置位置」。仅浏览地图不会发送指令。')
    body+=step(2,'画线或载入路线','切到「路线 → 画线」。轻点添加节点，拖动连续画线。「编辑」中拖动节点调整，点节点删除。右侧书本图标打开路线库。点保存图标命名并复用。')
    body+=step(3,'调整循环和运动参数','点右侧滑杆，选跑步、步行、骑行或驾车。开启循环后，目标圈数填 0 表示持续循环。先检查终点到起点的闭合线。点「应用设置」保存。')
    body+=step(4,'播放并观察','点「开始播放」。点底部数字查看步频、步幅和估算步数。模型只控制路线位置，不向健康 App 或计步传感器写入步数。')
    pages.append(page(5,'地图与运动','定点、画线和循环播放','初次测试建议使用短路线、固定速度和一圈目标，便于对照地图检查。',cols('options','运动与循环',body)+note('不用改动手机也能练习','在电脑上打开解压目录里的 03-Map-Preview.html，或在未连接的手机上选择「本地演练」。演练仅在前台运行，其他地图 App 看不到变化。')+'<p class="fine">在线底图会向地图服务请求当前视野的图块。在线搜索经确认后会将关键词发往 Photon。需要离线使用时可选择离线网格并直接输入坐标。</p>','路线可先保存再播放'))
    body=step(1,'在前台开始播放','侧栏「后台持续运行」默认开启。首次设点或播放时，选择允许「使用 App 期间」定位。底部出现绿色「后台已启用」后再切到地图。')
    body+=step(2,'切到地图核对一分钟','保持 FakeLoc5 开启。切到系统地图或高德地图，点定位箭头跟随当前位置。固定速度 10 km/h 时，一分钟沿路线约走 167 米。请勿上划关闭 FakeLoc。')
    body+=step(3,'查看后台记录','回到 FakeLoc，点底部绿色状态条或侧栏「查看后台记录」。查看成功发送次数、推进距离、最长间隔及 iOS 返回的模拟标记。发送次数与系统回调次数可能不同。')
    body+=step(4,'按需启用 90 秒断连','默认关闭。开启后，仅在定点、暂停、停止或到达终点时计时，到时请求恢复并断开开发连接。正常播放不倒计时，系统挂起时可能延后。')
    pages.append(page(6,'后台播放　/　结束测试','在另一个地图 App 核验','后台定位会增加耗电。系统撤销权限、终止进程或隧道断开都可能中断更新。',cols('map-report','后台数据示例',body)+note('结束时，先点「恢复原位」','「停止」会保留最后位置。在 FakeLoc 点「恢复原位」，等成功提示并在地图上核实真实位置，再关掉 FakeLoc5。显示「待恢复」时按第 7 页处理。',True)+f'<p class="fine">{link("bg","Apple 后台定位说明")}　定位会话使用系统来源标记，不保存系统返回的真实轨迹。位置模拟会影响其他读取系统位置的应用。</p>','确认真实位置后再关闭隧道'))
    body=note('升级或续签时请保留原应用',f'先恢复原位，导出个人路线备份。普通个人团队的{link("cert","免费描述文件")}自签发起 7 天到期。建议第 6 天安排续签。用同一 Apple 账户和应用标识在 iloader 覆盖安装。配对可读且 FakeLoc5 仍在时，无需重新导入。')
    body+='<section>'+row('电脑找不到手机','只接一台已解锁的 iPhone，确认已信任电脑，换可传数据的线和 USB 口。按第 2 页检查 Apple 驱动。')
    body+=row('登录或签名失败','先确认账号可用。报 URL Bag、anisette 或 listDevices 连接错误时，检查网络与代理，换可信网络再试。不要连续提交密码，也不要把账号发给他人。')
    body+=row('手机无法打开','检查开发者信任、开发者模式与签名有效期。到期时用原账号续签覆盖，先别卸载。')
    body+=row('找不到配对','首次使用走第 3 页。升级用户先解锁并点「重新检查」。若资料刚传入，先点「完成导入」。确认配对确实丢失再重新配置。')
    body+=row('握手超时或 S1','关闭旧隧道，连接 Wi-Fi，按第 4 页重试。检查本地网络权限、开发者模式和「查本机端口」。保留自动端口。S1 不足以说明配对损坏。')
    body+=row('切到地图后停住','检查后台开关、定位权限和隧道。确认正在本机播放。若手动暂停或切换时未授权，回到前台后点「继续」。')
    body+=row('显示待恢复','保持隧道开启，重新连接并点「重试恢复」。仍未恢复时重启手机，并在系统地图中核实。核实前不要依赖手机位置进行导航。')
    body+=row('文件损坏或缺失','从原发布渠道重新下载整个 ZIP 并完整解压。运行 02-USB-Win64/Check.cmd 检查本地文件。它不登录 Apple，也不会更改手机定位。')+'</section>'
    body+='<p class="fine">反馈问题时提供版本号、iOS 版本、网络类型、出错步骤与文字错误码即可。请遮住账号、设备编号、确认码、地图位置和个人路线。</p>'
    pages.append(page(7,'维护与排障','升级、续签与常见问题','先检查失败发生的步骤。隧道握手、开发服务连接和位置发送各有独立的状态。',body,'FakeLoc 3.0.0 Beta 8'))
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FakeLoc 3 · 下载与配置手册</title><style>'+Path('publish/style.css').read_text('utf-8')+'</style><body>'+''.join(pages)+'</body></html>'
if __name__=='__main__':
    (OUT/'FakeLoc-Guide.html').write_text(create(),'utf-8')
