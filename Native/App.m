#import "Store.h"
#include "Motion.h"
#include "Playback.h"

// The ObjC factory isn't present on every supported runtime. CLLocationManager
// remains responsible for standard updates if the optional session is unavailable.
@protocol FLActivity
+ (instancetype)backgroundActivitySession;
- (void)invalidate;
@end

static double now(void) {return NSProcessInfo.processInfo.systemUptime;}
static NSString *home(void) {return [NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"UI"];}
static NSString *page(void) {return [home() stringByAppendingPathComponent:@"index.html"];}
static NSUserDefaults *prefs(void) {return NSUserDefaults.standardUserDefaults;}
static NSString *explain(Result r,int code) {
    NSString *reason=@"连接失败";
    switch(r) {
        case KEY_READ:
            reason=code==-25300?@"未找到配对。请确认使用原签名账号，再检查 USB 配置":
                   code==-25308?@"钥匙串暂不可用，请解锁再检查":
                   code==-34018?@"签名无权访问钥匙串，请检查签名并覆盖安装":
                   code==-67001?@"钥匙串未返回数据，请解锁后重新检查":@"读取配对失败，请先重新检查";
            break;
        case PAIR_FORMAT:reason=@"已读到配对，格式检查未通过。请保留原记录并核对版本";break;
        case INVALID_PAIR:reason=@"连接时无法解析配对，请重新检查";break;
        case LOCAL_LINK:reason=@"本机隧道未接通。请检查 Wi-Fi、本地网络权限及所选隧道是否已开启";break;
        case NO_PROFILE:reason=@"请在「连接与设置」生成 WireGuard 配置并导入";break;
        case INACTIVE_LINK:reason=@"未检测到对应隧道。请先准备连接，再开启 FakeLoc5，或检查所选回环工具";break;
        case BIND_FAILED:reason=@"启动本机连接失败。请检查端口 51838 是否已占用";break;
        case IMAGE_SERVICE:reason=@"无法访问开发映像服务，请检查开发者模式";break;
        case MOUNT:reason=@"映像挂载失败。检查网络和映像版本，若已挂载，请直接连接";break;
        case DVT:reason=@"开发服务未就绪。解锁手机，开启开发者模式，必要时挂载映像";break;
        case SIM_SERVICE:reason=@"无法启动位置模拟服务，请检查系统兼容性";break;
        case BAD_POINT:reason=@"坐标不在有效范围";break;
        case SEND:reason=@"发送失败，位置状态未知，请检查 VPN 后恢复原位";break;
        case CLEAR:reason=@"恢复未确认。重新连接并再次恢复，必要时重启手机";break;
        default:break;
    }
    return code ? [NSString stringWithFormat:@"%@（%d）",reason,code] : reason;
}
static NSString *endpointSummary(LinkReport r){
    if(!r.endpoint)return @"";
    NSString *mode=r.network&1?@"有 Wi-Fi 接口":r.network&2?@"仅见蜂窝接口":@"未见 Wi-Fi 或蜂窝接口";
    if(r.availability==1)return [NSString stringWithFormat:@"%@ · 本机公布端口 %u",mode,r.endpoint];
    if(r.availability==2)return [NSString stringWithFormat:@"%@ · 手动端口 %u",mode,r.endpoint];
    if(!r.availability)return [NSString stringWithFormat:@"%@ · 未发现本机公告，默认端口 %u",mode,r.endpoint];
    return [NSString stringWithFormat:@"%@ · 查询错误 %d，默认端口 %u",mode,r.availability,r.endpoint];
}
static NSString *linkFailure(LinkReport r,int code,unsigned port){
    if(r.endpoint)port=r.endpoint;
    NSString *why;
    if(r.step==NO_ROUTE)why=r.osError==-1?@"系统未选择本机隧道，已停止连接。请改用 FakeLoc5":@"系统无法选路，请检查 Wi-Fi 与本地网络权限";
    else if(r.step==PAIR_REJECTED)why=@"设备拒绝配对验证。请确认配对来自本机";
    else if(r.step==PAIR_PROTOCOL)why=@"手机配对服务交互失败，请保留配对";
    else if(r.step==SYSTEM_CHANNEL)why=@"开发服务的安全连接未完成";
    else if(r.step==SERVICE_TCP)why=@"配对服务已响应，后续开发通道未打开";
    else if(r.step==DEV_DISCOVERY)why=@"已进入开发服务发现阶段，服务未就绪";
    else if(r.osError==1 || r.osError==13)why=@"系统限制访问，请检查本地网络权限";
    else if(r.step==PAIR_TCP && r.osError==60 && !r.tcpFlags && r.profile)
        why=@"本次在隧道内未观察到连接请求。保持蜂窝数据开启，检查隧道开关与握手";
    else if(r.step==PAIR_TCP && r.network==2 && (r.osError==61 || ((r.tcpFlags&4)&&!(r.tcpFlags&2))))
        why=[NSString stringWithFormat:@"仅见蜂窝接口，端口 %u 拒绝连接。当前网络下手机可能未开放配对服务，无需删除配对",port];
    else if(r.step==PAIR_TCP && (r.osError==61 || ((r.tcpFlags&4)&&!(r.tcpFlags&2))))
        why=[NSString stringWithFormat:@"手机配对服务拒绝连接，端口 %u。请检查开发者模式与 Wi-Fi",port];
    else if(r.step==PAIR_TCP && r.osError==60)why=@"连接手机配对服务超时，请检查 Wi-Fi 和隧道";
    else if(r.step==PAIR_TCP)why=[NSString stringWithFormat:@"无法连接手机配对服务，端口 %u",port];
    else if(r.tcpFlags&2)why=@"本机已应答，开发会话未建立。请保留配对";
    else why=@"未能连接开发服务，请保留配对和下方诊断码";
    return [NSString stringWithFormat:@"%@（%d.%d / S%d E%d T%d V%d）",why,code,r.subCode,r.step,r.osError,r.tcpFlags,r.profile];
}
static BOOL numeric(id v){return [v isKindOfClass:NSNumber.class] && isfinite([v doubleValue]);}
static BOOL flag(id v){return numeric(v)&&[v boolValue];}

static BOOL optionsFrom(NSDictionary *m,Options *o){
    if(!numeric(m[@"speed"])||!numeric(m[@"cadence"])||!numeric(m[@"drift"])||
        !numeric(m[@"offset"])||!numeric(m[@"rounds"])||!numeric(m[@"mode"]))return NO;
    *o=(Options){[m[@"mode"] intValue],[m[@"rounds"] intValue],flag(m[@"fixed"]),flag(m[@"jitter"]),
        flag(m[@"loop"]),[m[@"speed"] doubleValue],[m[@"cadence"] doubleValue],[m[@"drift"] doubleValue],[m[@"offset"] doubleValue]};
    return validOptions(*o) && o->rounds==[m[@"rounds"] doubleValue] && o->mode==[m[@"mode"] doubleValue];
}
@interface Panel : UIViewController <WKScriptMessageHandler,WKNavigationDelegate,CLLocationManagerDelegate> {
    WKWebView *web;
    NSOperationQueue *worker,*storage;
    Device device; // Only touched by the serial operation queue
    CLLocationManager *monitor;
    id<FLActivity> locationSession;
    BOOL allowBackground,monitoring,continuous,requesting,clearing,locationPaused;
    BackgroundRun recent;
    CGRect reportedBounds;
    UIEdgeInsets reportedInsets;
    NSString *notice,*code,*source;
    BOOL connected,configured,working,sending,pendingClear,active,uncertain;
    BOOL playing,paused,preview,autoClear,observe,background;
    Motion motion,proposed;
    unsigned port;
    Point route[20001],latest;
    size_t count;
    double last,deadline;
    BOOL hasPoint,hasProfile,hasExport;
    BOOL keepPeer,wgReady,linkUp;
    double checkPeerAfter,prepareUntil;
    UIBackgroundTaskIdentifier handoff;
    int keyStatus,linkProfile;
    NSString *diagnostic,*endpointNote;
}
- (void)publish;
- (void)clear;
- (void)tick;
- (void)stopPeer;
- (void)probePeer;
- (void)finishHandoff;
- (void)activeScene:(BOOL)foreground;
- (void)updateMonitor;
- (void)fitScreen;
@end

@implementation Panel
- (void)loadPanel {
    [web loadFileURL:[NSURL fileURLWithPath:page()] allowingReadAccessToURL:[NSURL fileURLWithPath:home()]];
}
- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor=UIColor.whiteColor;
    worker=[NSOperationQueue new]; worker.maxConcurrentOperationCount=1;
    storage=[NSOperationQueue new];storage.maxConcurrentOperationCount=1;
    monitor=[CLLocationManager new]; monitor.delegate=self;
    handoff=UIBackgroundTaskInvalid;
    port=0; source=@"未检测"; keyStatus=pairStatus(); configured=keyStatus==0;
    if(!configured) code=pendingRequest();
    hasProfile=hasLocalProfile();hasExport=profileFileExists();
    autoClear=[prefs() boolForKey:@"autoClear"];
    allowBackground=![prefs() boolForKey:@"foregroundOnly"];
    uncertain=[prefs() boolForKey:@"needsClear"];
    notice=uncertain?@"上次会话未确认恢复。请开启本机 VPN 后立即恢复原位。":@"点选地图或输入 WGS-84 坐标";
    if(keyStatus && keyStatus!=-25300 && !uncertain)notice=explain(keyStatus==-67002?PAIR_FORMAT:KEY_READ,keyStatus);
    WKWebViewConfiguration *cfg=[WKWebViewConfiguration new];
    cfg.applicationNameForUserAgent=@"FakeLoc/3.0";
    [cfg.userContentController addScriptMessageHandler:self name:@"phone"];
    web=[[WKWebView alloc] initWithFrame:self.view.bounds configuration:cfg];
    web.navigationDelegate=self;
    web.autoresizingMask=UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight;
    web.scrollView.contentInsetAdjustmentBehavior=UIScrollViewContentInsetAdjustmentNever;
    web.scrollView.automaticallyAdjustsScrollIndicatorInsets=NO;
    web.scrollView.contentInset=(UIEdgeInsets){0};web.scrollView.bounces=NO;
    [self.view addSubview:web];[self loadPanel];
    __weak Panel *weak=self;
    NSTimer *clock=[NSTimer timerWithTimeInterval:.5 repeats:YES block:^(NSTimer *t){[weak tick];}];
    clock.tolerance=.02;
    [NSRunLoop.mainRunLoop addTimer:clock forMode:NSRunLoopCommonModes];
}
- (void)fitScreen {
    if(!web)return;
    CGRect b=self.view.bounds;UIEdgeInsets inset=self.view.safeAreaInsets;
    if(b.size.width<=0||b.size.height<=0)return;
    CGRect old=web.frame;
    if(old.size.width!=b.size.width||old.size.height!=b.size.height||
        old.origin.x!=b.origin.x||old.origin.y!=b.origin.y)web.frame=b;
    if(reportedBounds.size.width==b.size.width&&reportedBounds.size.height==b.size.height&&
       reportedInsets.bottom==inset.bottom&&reportedInsets.top==inset.top&&
       reportedInsets.left==inset.left&&reportedInsets.right==inset.right)return;
    reportedBounds=b;reportedInsets=inset;
    [self publish];
}
- (void)viewDidLayoutSubviews { [super viewDidLayoutSubviews]; [self fitScreen]; }
- (void)viewSafeAreaInsetsDidChange { [super viewSafeAreaInsetsDidChange]; [self fitScreen]; }
- (void)webView:(WKWebView *)w decidePolicyForNavigationAction:(WKNavigationAction *)a decisionHandler:(void (^)(WKNavigationActionPolicy))decision {
    NSURL *url=a.request.URL;
    decision(url.isFileURL && [url.path isEqualToString:page()] ? WKNavigationActionPolicyAllow: WKNavigationActionPolicyCancel);
}
- (void)webViewWebContentProcessDidTerminate:(WKWebView *)w { [self loadPanel]; }
- (void)publish {
    if(background)return;
    UIApplication.sharedApplication.idleTimerDisabled=playing && !paused;
    UIEdgeInsets safe=self.view.safeAreaInsets;CGSize size=self.view.bounds.size;
    NSDictionary *state=@{@"libraryV1":@YES,@"connected":@(connected),@"configured":@(configured),
        @"screen":@[@(size.width),@(size.height),@(safe.top),@(safe.right),@(safe.bottom),@(safe.left)],
        @"allowBackground":@(allowBackground),@"tracking":@(monitoring),@"continuous":@(continuous && !locationPaused),
        @"permission":@(monitor.authorizationStatus),
        @"lastBackground":@{@"seconds":@(recent.duration),@"writes":@(recent.writes),
            @"meters":@(recent.meters),@"gap":@(recent.maxGap),@"checkins":@(recent.observations),@"simulated":@(recent.simulated),
            @"interrupted":@(recent.interrupted),@"failed":@(recent.failed)},
        @"external":@([prefs() boolForKey:@"externalTunnel"]),@"hasProfile":@(hasProfile),
        @"fileExists":@(hasExport),@"pairStatus":@(keyStatus),
        @"endpointNote":endpointNote?:@"",@"diagnostic":diagnostic?:@"",@"profileVersion":@(linkProfile),
        @"prepared":@(keepPeer),@"linkUp":@(linkUp),@"wgReady":@(wgReady),
        @"prepareSeconds":@(fmax(0,ceil(prepareUntil-now()))),
        @"working":@(working||pendingClear),@"active":@(active),@"uncertain":@(uncertain),
        @"playing":@(playing),@"paused":@(paused),@"auto":@(autoClear),@"observe":@(observe),
        @"notice":notice?:@"",@"code":code?:@"",@"source":source?:@"",
        @"point":hasPoint?@[@(latest.lat),@(latest.lng)]:[NSArray new],@"meters":@(motion.along),
        @"total":@(count?trackLength(motion,route,count):0),@"elapsed":@(motion.elapsed),
        @"travelled":@(motion.travelled),@"laps":@(motion.laps),@"steps":@(motion.steps),
        @"velocity":@(playing&&!paused?motion.velocity:0),@"spm":@(playing&&!paused?motion.spm:0),
        @"stride":@(motion.stride),@"preview":@(preview),@"sending":@(sending),
        @"closing":@(motion.closing),@"done":@(motion.done),@"seconds":@(deadline?fmax(0,ceil(deadline-now())):-1)};
    NSData *json=[NSJSONSerialization dataWithJSONObject:state options:0 error:NULL];
    NSString *s=[[NSString alloc] initWithData:json encoding:NSUTF8StringEncoding];
    if(s) [web evaluateJavaScript:[NSString stringWithFormat:@"window.onPhone && window.onPhone(%@)",s] completionHandler:nil];
}
- (void)note:(NSString*)s {notice=s;[self publish];}
- (void)resetDeadline { deadline=autoClear && active && (!playing || paused) ? now()+90 : 0; }
- (void)updateMonitor {
    int auth=monitor.authorizationStatus;
    if(auth!=0)requesting=NO;
    BOOL real=connected && !preview && (active||sending||playing||clearing);
    LocationPlan plan=locationPlan(auth,allowBackground,observe,real,background,monitoring);
    if(!plan.continuous && locationSession){
        [locationSession invalidate];locationSession=nil;
    }
    if(!plan.start){
        if(monitoring)[monitor stopUpdatingLocation];
        monitoring=continuous=locationPaused=NO;
        monitor.allowsBackgroundLocationUpdates=NO;
        if(auth==1||auth==2)source=@"定位权限已关闭";
        else source=plan.request?@"等待定位授权":@"未检测";
        if(plan.request&&!requesting){
            requesting=YES;[monitor requestWhenInUseAuthorization];
        }
        return;
    }
    if(monitoring && continuous==plan.continuous && !locationPaused)return;
    monitor.distanceFilter=-1;monitor.desiredAccuracy=10;
    monitor.pausesLocationUpdatesAutomatically=NO;
    monitor.showsBackgroundLocationIndicator=YES;
    monitor.allowsBackgroundLocationUpdates=plan.continuous;
    if(plan.continuous&&!background&&!locationSession){
        Class<FLActivity> type=(Class<FLActivity>)NSClassFromString(@"CLBackgroundActivitySession");
        if([(Class)type respondsToSelector:@selector(backgroundActivitySession)]){
            locationSession=[type backgroundActivitySession];
        }
    }
    if(!monitoring||locationPaused){source=@"正在检测";[monitor startUpdatingLocation];}
    locationPaused=NO;monitoring=YES;continuous=plan.continuous;
}
- (void)pauseForUnavailableBackground {
    if(background&&playing&&!paused&&(!continuous||preview)){
        paused=YES;[self resetDeadline];recent.routeMoving=false;
        notice=preview?@"本地演练已暂停":!allowBackground?@"仅前台模式，路线已暂停":@"后台定位未就绪，路线已暂停。请检查定位权限";
    }
}
- (void)locationManagerDidChangeAuthorization:(CLLocationManager*)m {
    [self updateMonitor];[self pauseForUnavailableBackground];[self publish];
}
- (void)locationManagerDidPauseLocationUpdates:(CLLocationManager*)m {
    if(!monitoring)return;
    locationPaused=YES;source=@"系统暂停了定位更新";
    if(!background)[self updateMonitor];
    [self pauseForUnavailableBackground];[self publish];
}
- (void)locationManagerDidResumeLocationUpdates:(CLLocationManager*)m {
    if(monitoring){locationPaused=NO;[self publish];}
}
- (void)locationManager:(CLLocationManager*)m didUpdateLocations:(NSArray*)locations {
    if(!monitoring||!locations.count)return;
    locationPaused=NO;
    CLLocation *location=locations.lastObject;
    CLLocationSourceInformation *info=location.sourceInformation;
    NSString *newSource=info?(info.isSimulatedBySoftware?@"系统标记为模拟":@"未见模拟标记"):@"来源未知";
    BOOL changed=source!=newSource;source=newSource;
    if(background)recordObservation(&recent,info&&info.isSimulatedBySoftware);
    // A delayed timer and a Core Location callback share the same serial write guard.
    if(background && continuous && playing && !paused && now()-last>=.95)[self tick];
    else if(changed)[self publish];
}
- (void)locationManager:(CLLocationManager*)m didFailWithError:(NSError*)err {
    if(!monitoring)return;
    source=@"暂未收到定位，检查系统定位服务";
    if(m.authorizationStatus==1||m.authorizationStatus==2){
        [self updateMonitor];[self pauseForUnavailableBackground];
    }
    [self publish];
}
- (void)activeScene:(BOOL)foreground {
    BOOL wasBackground=background;
    background=!foreground;
    if(background){
        UIApplication.sharedApplication.idleTimerDisabled=NO;
        if(!wasBackground && connected && !preview && (active||playing||sending)){
            beginRun(&recent,now(),playing&&!paused&&continuous);
        }
        [self updateMonitor];[self pauseForUnavailableBackground];
        return;
    }
    if(wasBackground)finishRun(&recent,now(),NO);
    [self fitScreen];[self updateMonitor];
    hasExport=profileFileExists();
    if(keepPeer && !working && !connected && !sending)[self probePeer];
    if(deadline && now()>=deadline){[self clear];return;}
    if(wasBackground&&playing&&!paused)[self tick];
    [self publish];
}
- (void)failed:(Result)result code:(int)n report:(LinkReport)report {
    finishRun(&recent,now(),YES);
    connected=NO;playing=paused=clearing=NO;deadline=0;
    observe=NO;[self updateMonitor];
    uncertain=[prefs() boolForKey:@"needsClear"]; active=NO;
    if(result==KEY_READ || result==PAIR_FORMAT){keyStatus=n;configured=NO;}
    diagnostic=result==LOCAL_LINK?linkFailure(report,n,port):nil;
    [self note:diagnostic?@"连接未完成，请查看「连接与设置」中的诊断码":explain(result,n)];
}
- (void)connect:(BOOL)mount {
    if(active || connected || working || sending || !configured) return;
    if(prepareUntil && !localInterfaceUp(NO)){
        [self note:@"请切到隧道客户端开启 FakeLoc5，再回到这里连接"];return;
    }
    [self finishHandoff];prepareUntil=0;
    working=YES;
    diagnostic=endpointNote=nil;
    [self note:mount?@"正在申请个性化映像并挂载…":@"正在连接本机隧道与开发服务…"];
    unsigned p=port;
    if(![prefs() boolForKey:@"externalTunnel"])keepPeer=YES;
    [worker addOperationWithBlock:^{
        Result r=openPhone(&self->device,p,mount); int n=self->device.code;
        LinkReport report=self->device.report;
        if(r==OK) discardLocalProfileFile();
        [NSOperationQueue.mainQueue addOperationWithBlock:^{
            self->working=NO;self->hasExport=profileFileExists();
            self->endpointNote=endpointSummary(report);
            if(r==OK) {self->connected=YES;[self note:self->uncertain?@"已连接，请先恢复原位":@"已连接本机，可以设点或播放路线"];}
            else [self failed:r code:n report:report];
            if(self->pendingClear) [self clear];
        }];
    }];
}
- (void)clear {
    playing=paused=NO;deadline=0;pendingClear=clearing=YES;
    if(sending || working) {[self note:@"等待当前操作完成，随后恢复原位…"];return;}
    pendingClear=NO; working=YES; [self finishHandoff];prepareUntil=0;
    [prefs() setBool:YES forKey:@"needsClear"];
    diagnostic=nil;
    [self note:@"正在请求恢复真实定位…"];
    if(![prefs() boolForKey:@"externalTunnel"])keepPeer=YES;
    unsigned p=port;
    [worker addOperationWithBlock:^{
        Device *d=&self->device;
        Result r=d->location?OK:openPhone(d,p,NO);
        if(r==OK) r=position(d,0,0,true);
        int n=d->code; LinkReport report=d->report;closePhone(d);
        [NSOperationQueue.mainQueue addOperationWithBlock:^{
            self->working=self->pendingClear=self->connected=NO;
            self->active=self->hasPoint=NO;
            self->clearing=self->observe=NO;
            finishRun(&self->recent,now(),r!=OK);
            [self updateMonitor];
            if(r==OK) {
                [prefs() setBool:NO forKey:@"needsClear"]; self->uncertain=NO;
                self->count=0;self->motion=(Motion){0};
                [self note:@"已清除并断开开发服务。请核实真实位置，再关闭隧道。"];
            } else [self failed:r code:n report:report];
        }];
    }];
}
- (void)sendPoint:(Point)point end:(BOOL)end {
    if(sending || working || pendingClear)return;
    if(preview){
        motion=proposed;latest=point;hasPoint=YES;
        if(end)playing=paused=NO;
        [self note:end?@"演练结束，未修改手机定位":paused?@"演练已暂停":@"本地演练中，未修改手机定位"];return;
    }
    if(!connected)return;
    sending=YES;
    if(!active)[self updateMonitor];
    if(!active) [prefs() setBool:YES forKey:@"needsClear"];
    [worker addOperationWithBlock:^{
        Result r=position(&self->device,point.lat,point.lng,false); int n=self->device.code;
        [NSOperationQueue.mainQueue addOperationWithBlock:^{
            self->sending=NO;
            if(self->pendingClear){[self clear];return;}
            if(r!=OK){[self failed:r code:n report:(LinkReport){0}];return;}
            if(self->background)recordWrite(&self->recent,now(),self->proposed.travelled-self->motion.travelled,end);
            self->motion=self->proposed;
            self->latest=point; self->active=self->hasPoint=YES;
            if(end) self->playing=self->paused=NO;
            if(!self->playing || self->paused) [self resetDeadline];
            [self note:end?@"路线结束，停在终点":self->paused?@"已暂停":self->playing?@"路线播放中":self->count?@"播放已停止，保留当前位置":@"固定位置指令已发送"];
        }];
    }];
}
- (void)finishHandoff {
    if(handoff!=UIBackgroundTaskInvalid){
        UIBackgroundTaskIdentifier token=handoff;handoff=UIBackgroundTaskInvalid;
        [UIApplication.sharedApplication endBackgroundTask:token];
    }
}
- (void)stopPeer {
    [self finishHandoff];
    linkProfile=0;keepPeer=wgReady=linkUp=NO;prepareUntil=checkPeerAfter=0;
    [worker addOperationWithBlock:^{FLStop();}];
}
- (void)prepare {
    if(!configured || connected || active || working || sending || [prefs() boolForKey:@"externalTunnel"])return;
    if(!hasProfile){[self note:@"请先生成并导入 FakeLoc5.conf"];return;}
    [self finishHandoff]; prepareUntil=0;
    diagnostic=endpointNote=nil;working=YES;wgReady=linkUp=NO;
    [self note:@"正在准备本机服务…"];
    [worker addOperationWithBlock:^{
        if(!localInterfaceUp(NO))FLStop();
        int n=0; Result r=prepareLocalPeer(&n);
        [NSOperationQueue.mainQueue addOperationWithBlock:^{
            self->working=NO;
            if(r!=OK){
                [self stopPeer];
                if(r==NO_PROFILE)self->hasProfile=NO;
                [self failed:r code:n report:(LinkReport){0}];
            } else {
                self->keepPeer=YES;self->checkPeerAfter=0;self->prepareUntil=now()+25;
                __weak Panel *weak=self;
                self->handoff=[UIApplication.sharedApplication beginBackgroundTaskWithName:@"FakeLoc link setup" expirationHandler:^{
                    Panel *owner=weak;
                    if(!owner)return;
                    [owner finishHandoff];
                    owner->prepareUntil=now();
                    if(!owner->working && !owner->connected && !owner->sending)[owner probePeer];
                }];
                [self note:self->handoff==UIBackgroundTaskInvalid?@"后台时间不足，开启隧道后请立即返回":@"本机服务已启动。现在切到隧道客户端开启 FakeLoc5，再返回。"];
                [self probePeer];
            }
            if(self->pendingClear)[self clear];
        }];
    }];
}
- (void)probePeer {
    BOOL wasWaiting=prepareUntil>0;
    linkProfile=interfaceProfile();linkUp=linkProfile!=0;
    if(!wgReady)wgReady=FLReady()!=0;
    if(wasWaiting && linkUp && wgReady && (!background || now()>=prepareUntil)){
        prepareUntil=0;[self finishHandoff];
        notice=@"已收到本机握手。请点「连接本机」。";
    } else if(wasWaiting && now()>=prepareUntil) {
        prepareUntil=0;[self finishHandoff];
        notice=linkUp?@"隧道接口已出现，但未收到握手。请核对导入的是 FakeLoc5.conf。":
            wgReady?@"收到过握手，但隧道已断开。请重新准备并开启 FakeLoc5。":@"未收到握手。请重新准备，并及时开启 FakeLoc5。";
    }
    if(!prepareUntil && !linkUp)[self stopPeer];
    checkPeerAfter=now()+(prepareUntil?0.75:4);
    [self publish];
}
- (void)tick {
    if(keepPeer && !connected && !working && !sending && now()>=checkPeerAfter)[self probePeer];
    if(deadline && now()>=deadline){[self clear];return;}
    if(deadline) [self publish];
    if(!playing || paused || sending || working) return;
    double t=now(),delta=playbackInterval(t,last);
    if(delta<=0)return;
    last=t;
    proposed=motion;
    Point p=advanceMotion(&proposed,route,count,delta);
    [self sendPoint:p end:proposed.done];
}
- (void)start:(NSDictionary*)m {
    NSArray *pts=m[@"points"];Options o;
    if(![pts isKindOfClass:NSArray.class] || pts.count<2 || pts.count>20000 || !optionsFrom(m,&o)){
        [self note:@"路线或运动参数无效"];return;
    }
    count=0;
    for(size_t i=0;i<pts.count;i++){
        NSArray *x=pts[i];
        if(![x isKindOfClass:NSArray.class]||x.count!=2||!numeric(x[0])||!numeric(x[1])){[self note:@"无效路线"];return;}
        route[i]=(Point){[x[0] doubleValue],[x[1] doubleValue],0};
    }
    route[pts.count]=route[0];
    if(prepareRoute(route,pts.count+1)<0 || route[pts.count-1].meters<.5){[self note:@"请设置至少两个不同的点"];return;}
    count=pts.count;preview=flag(m[@"preview"]);
    proposed=motion=beginMotion(o,arc4random_uniform(2147483647));
    recent=(BackgroundRun){0};last=now();deadline=0;playing=YES;paused=NO;
    [self sendPoint:route[0] end:NO];[self publish];
}
// Keep the library outside the shared Documents folder and separate from the device queue.
- (void)library:(NSDictionary*)m {
    id body=m[@"payload"];
    if(!numeric(m[@"seq"]) || (body && ![body isKindOfClass:NSString.class]))return;
    int serial=[m[@"seq"] intValue];
    [storage addOperationWithBlock:^{
        NSString *path=[NSHomeDirectory() stringByAppendingPathComponent:@"Library/FakeLoc-library.json"];
        NSFileManager *files=NSFileManager.defaultManager;
        NSUInteger limit=32*1024*1024;
        NSString *content=@"";
        BOOL ok=YES;
        if(body){
            NSData *data=[(NSString*)body dataUsingEncoding:NSUTF8StringEncoding];
            ok=data.length>0 && data.length<=limit &&
                [data writeToFile:path options:NSDataWritingAtomic|NSDataWritingFileProtectionComplete error:NULL];
        }else if([files fileExistsAtPath:path]){
            NSDictionary *attr=[files attributesOfItemAtPath:path error:NULL];
            NSNumber *size=attr[NSFileSize];
            if(!size || size.unsignedLongLongValue>limit)ok=NO;
            else{
                NSData *data=[NSData dataWithContentsOfFile:path];
                if(data.length && data.length<=limit)content=[[NSString alloc]initWithData:data encoding:NSUTF8StringEncoding];
                ok=content.length>0;
            }
        }
        NSDictionary *result=@{@"ok":@(ok),@"value":content?:@""};
        NSData *json=[NSJSONSerialization dataWithJSONObject:result options:0 error:NULL];
        NSString *encoded=[[NSString alloc]initWithData:json encoding:NSUTF8StringEncoding];
        if(encoded)[NSOperationQueue.mainQueue addOperationWithBlock:^{
            [self->web evaluateJavaScript:[NSString stringWithFormat:@"window.onLibrary && window.onLibrary(%d,%@)",serial,encoded] completionHandler:nil];
        }];
    }];
}
- (void)webViewMessage:(NSDictionary*)m {
    NSString *cmd=m[@"cmd"];
    if(![cmd isKindOfClass:NSString.class]) return;
    if([cmd isEqualToString:@"library"]){[self library:m];return;}
    if([cmd isEqualToString:@"state"]){[self publish];return;}
    if([cmd isEqualToString:@"clear"] && preview){
        playing=paused=preview=hasPoint=NO;count=0;motion=(Motion){0};
        [self note:@"已退出演练，未修改手机定位"];return;
    }
    if([cmd isEqualToString:@"clear"]){if(configured && (connected||uncertain||sending||active)) [self clear];return;}
    if([cmd isEqualToString:@"export"]) {
        NSString *s=m[@"data"];
        if(![s isKindOfClass:NSString.class] || !s.length || s.length>8000000){[self note:@"导出文件过大，请分批导出"];return;}
        BOOL zip=flag(m[@"zip"]);
        NSString *ext=zip?@"zip":flag(m[@"gpx"])?@"gpx":@"json";
        NSString *file=[NSString stringWithFormat:@"Documents/Route-%@.%@",NSUUID.UUID.UUIDString,ext];
        NSString *target=[NSHomeDirectory() stringByAppendingPathComponent:file];
        BOOL ok=zip?[[[NSData alloc] initWithBase64EncodedString:s options:0] writeToFile:target options:NSDataWritingAtomic|NSDataWritingFileProtectionComplete error:NULL]:
            [s writeToFile:target atomically:YES encoding:NSUTF8StringEncoding error:NULL];
        [self note:ok?@"已导出到「文件 → 我的 iPhone → FakeLoc」":@"导出失败，请检查剩余空间"];return;
    }
    if(working || pendingClear) return;
    if([cmd isEqualToString:@"auto"]){
        autoClear=flag(m[@"on"]); [prefs() setBool:autoClear forKey:@"autoClear"]; [self resetDeadline];[self publish];return;
    }
    if([cmd isEqualToString:@"background"]){
        allowBackground=flag(m[@"on"]);[prefs() setBool:!allowBackground forKey:@"foregroundOnly"];
        [self updateMonitor];[self pauseForUnavailableBackground];[self publish];return;
    }
    if([cmd isEqualToString:@"observe"]){observe=flag(m[@"on"]);[self updateMonitor];[self publish];return;}
    if([cmd isEqualToString:@"pause"] && playing){paused=!paused;last=now();[self resetDeadline];[self note:paused?@"路线已暂停":@"继续播放"];return;}
    if([cmd isEqualToString:@"stop"] && playing){
        playing=paused=NO;[self resetDeadline];[self note:preview?@"演练已停止":@"播放已停止。请按需恢复原位"];return;
    }
    if([cmd isEqualToString:@"configure"] && playing){
        Options o;
        if(!optionsFrom(m,&o)){[self note:@"运动参数超出范围"];return;}
        changeOptions(&motion,o,route,count);
        if(sending)changeOptions(&proposed,o,route,count);
        [self note:@"已更新播放设置"];return;
    }
    if(sending){[self note:@"正在发送，稍后再试"];return;}
    if([cmd isEqualToString:@"restart"] && playing && count){
        recent=(BackgroundRun){0};proposed=motion=beginMotion(motion.opt,arc4random_uniform(2147483647));last=now();deadline=0;
        [self sendPoint:route[0] end:NO];[self publish];return;
    }
    if([cmd isEqualToString:@"play"] && flag(m[@"preview"])){
        if(connected||active||uncertain||playing){[self note:@"请先结束当前会话"];return;}
        [self start:m];return;
    }
    if(preview){
        if(playing){[self note:@"请先退出演练"];return;}
        preview=hasPoint=NO;count=0;motion=(Motion){0};
    }
    if([cmd isEqualToString:@"recheck"] && !connected){
        keyStatus=pairStatus();configured=keyStatus==0;
        code=configured?nil:pendingRequest(); hasProfile=hasLocalProfile();
        [self note:configured?@"已读回并验证 USB 配对":explain(keyStatus==-67002?PAIR_FORMAT:KEY_READ,keyStatus)];return;
    }
    if([cmd isEqualToString:@"lookup"] && configured && !connected && !active){
        working=YES;diagnostic=nil;endpointNote=@"正在查询 iPhone 上的服务…";[self publish];
        [worker addOperationWithBlock:^{
            LinkReport found=serviceReport(0);
            [NSOperationQueue.mainQueue addOperationWithBlock:^{
                self->working=NO;self->endpointNote=endpointSummary(found);
                [self note:@"本机查询结束。未发送配对或定位指令。"];
                if(self->pendingClear)[self clear];
            }];
        }];
        return;
    }
    if([cmd isEqualToString:@"prepare"]){[self prepare];return;}
    if([cmd isEqualToString:@"discardProfile"]){
        BOOL removed=discardLocalProfileFile(); hasExport=profileFileExists();
        [self note:removed?@"临时文件已清除，WireGuard 已导入的隧道不受影响。":@"请在「文件」中手动删除临时配置。"];return;
    }
    if([cmd isEqualToString:@"profile"] && !connected && configured){
        NSString *status=makeLocalProfile();hasProfile=hasLocalProfile();hasExport=profileFileExists();
        [self note:status];return;
    }
    if([cmd isEqualToString:@"external"] && !connected && configured){
        if(flag(m[@"on"]))[self stopPeer];
        [prefs() setBool:flag(m[@"on"]) forKey:@"externalTunnel"];
        [self note:flag(m[@"on"])?@"已选兼容的外部回环隧道。":@"已选择 WireGuard 本机连接。"];return;
    }
    if([cmd isEqualToString:@"request"] && !configured && keyStatus==-25300){
        if(code.length){[self note:@"请使用当前确认码，或移除本机配对以重新开始。"];return;}
        code=createRequest(); [self note:code?@"请在首次配置工具中输入手机显示的六位码":@"不能创建配置请求"];return;
    }
    if([cmd isEqualToString:@"import"] && !configured && keyStatus==-25300 && code.length) {
        BOOL done=NO;NSString *s=importPair(code,&done);keyStatus=pairStatus();configured=keyStatus==0;
        if(done) code=nil;
        [self note:s];return;
    }
    if([cmd isEqualToString:@"erase"] && !connected && !active && !uncertain){
        [self stopPeer];BOOL ok=erasePair(); keyStatus=pairStatus();configured=keyStatus==0; code=nil;
        hasProfile=hasLocalProfile();hasExport=profileFileExists();
        [self note:ok?@"已移除本机配对与映像。请在隧道客户端中移除对应的配置。":@"未能完全清理，请检查钥匙串与临时文件"];return;
    }
    if(!configured){[self note:@"请先完成首次配置"];return;}
    if([cmd isEqualToString:@"connect"] || [cmd isEqualToString:@"mount"]){
        int p=numeric(m[@"port"])?[m[@"port"] intValue]:0;
        if(!numeric(m[@"port"]) || (p && p<1024) || p>65535 || [m[@"port"] doubleValue]!=p){[self note:@"请检查端口"];return;}
        port=(unsigned)p; [self connect:[cmd isEqualToString:@"mount"]];return;
    }
    if(!connected || uncertain){[self note:uncertain?@"请先恢复上一次会话":@"请先连接本机"];return;}
    if([cmd isEqualToString:@"set"] && !playing && numeric(m[@"lat"]) && numeric(m[@"lng"])) {
        Point p={[m[@"lat"] doubleValue],[m[@"lng"] doubleValue],0};
        if(!validPoint(p.lat,p.lng))return;
        recent=(BackgroundRun){0};playing=paused=NO;count=0;motion=proposed=(Motion){0};deadline=0; [self sendPoint:p end:NO];return;
    }
    if([cmd isEqualToString:@"play"] && !playing) [self start:m];
}
- (void)userContentController:(WKUserContentController *)user didReceiveScriptMessage:(WKScriptMessage *)message {
    if(!message.frameInfo.isMainFrame || !web.URL.isFileURL || ![web.URL.path isEqualToString:page()] ||
       ![message.body isKindOfClass:NSDictionary.class]) return;
    [self webViewMessage:message.body];
}
@end
@interface App : NSObject <UIApplicationDelegate> @end
@implementation App @end
@interface Scene : NSObject <UIWindowSceneDelegate>
@property (nonatomic,strong) UIWindow *window;
@end
@implementation Scene
- (void)scene:(UIScene*)scene willConnectToSession:(UISceneSession*)session options:(UISceneConnectionOptions*)options {
    self.window=[[UIWindow alloc] initWithWindowScene:(UIWindowScene*)scene];
    self.window.rootViewController=[Panel new];
    [self.window makeKeyAndVisible];
}
- (void)sceneDidEnterBackground:(UIScene*)scene {[(Panel*)self.window.rootViewController activeScene:NO];}
- (void)sceneDidBecomeActive:(UIScene*)scene {[(Panel*)self.window.rootViewController activeScene:YES];}
@end
int main(int argc,char** argv) {
    @autoreleasepool { return UIApplicationMain(argc,argv,nil,@"App"); }
}
