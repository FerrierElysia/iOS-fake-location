#import "Store.h"
#include "LocalService.h"
#include <arpa/inet.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>

// Only inspect local interface metadata. No LAN probing.
static int findInterface(BOOL external) {
    struct ifaddrs *list=NULL;
    if(getifaddrs(&list)!=0)return NO;
    int found=0;
    struct in_addr expected,updated;
    inet_pton(AF_INET,"10.7.0.2",&updated);
    inet_pton(AF_INET,"10.7.1.1",&expected);
    for(struct ifaddrs *a=list; a; a=a->ifa_next){
        if(!a->ifa_name || !a->ifa_addr || a->ifa_addr->sa_family!=AF_INET ||
           !(a->ifa_flags & IFF_UP) || strncmp(a->ifa_name,"utun",4)!=0)continue;
        struct sockaddr_in *v4=(struct sockaddr_in*)a->ifa_addr;
        if(v4->sin_addr.s_addr==updated.s_addr){found=5;break;}
        if(v4->sin_addr.s_addr==expected.s_addr)found=4;
        else if(external&&!found)found=1;
    }
    freeifaddrs(list);
    return found;
}
BOOL localInterfaceUp(BOOL external){return findInterface(external)!=0;}
int interfaceProfile(void){return findInterface(NO);}
static NSString *path(NSString *file) { return [NSHomeDirectory() stringByAppendingPathComponent:file]; }
static NSString *doc(NSString *file) { return [path(@"Documents") stringByAppendingPathComponent:file]; }
static NSString *ddiPath(void){return path(@"Library/fakeloc-image.bin");}
static NSDictionary *query(NSString *account) {
    return @{(__bridge id)kSecClass:(__bridge id)kSecClassGenericPassword,
             (__bridge id)kSecAttrService:@"FakeLoc.RemotePair.3",
             (__bridge id)kSecAttrAccount:account};
}
static NSData *copyRecord(NSString *account, int *status) {
    NSDictionary *q=@{(__bridge id)kSecClass:(__bridge id)kSecClassGenericPassword,
                      (__bridge id)kSecAttrService:@"FakeLoc.RemotePair.3",
                      (__bridge id)kSecAttrAccount:account,(__bridge id)kSecReturnData:(__bridge id)kCFBooleanTrue};
    CFTypeRef res=NULL;
    *status=SecItemCopyMatching((__bridge CFDictionaryRef)q,&res);
    if(*status!=0) return nil;
    id result=(__bridge_transfer id)res;
    if(![result isKindOfClass:NSData.class] || ![(NSData*)result length]){*status=-67001;return nil;}
    return result;
}
static NSData *readKey(NSString *account) {
    int status=0;
    return copyRecord(account,&status);
}
int pairStatus(void) {
    int status=0;
    __attribute__((objc_precise_lifetime)) NSData *raw=copyRecord(@"phone",&status);
    if(!raw)return status;
    return validateRecord(buffer(raw))?0:-67002;
}
static BOOL removeFile(NSString *p) {
    NSFileManager *fm=NSFileManager.defaultManager;
    return ![fm fileExistsAtPath:p] || [fm removeItemAtPath:p error:NULL];
}
extern int FLNewKeys(void *dst);
extern int FLProfile(const void *keys,void *dst);
extern int FLStart(const void *keys);
NSData *getPair(void) { return readKey(@"phone"); }
static NSString *profilePath(void) { return doc(@"FakeLoc5.conf"); }
BOOL hasLocalProfile(void) { return readKey(@"localLink").length==64; }
BOOL profileFileExists(void) { return [NSFileManager.defaultManager fileExistsAtPath:profilePath()] || [NSFileManager.defaultManager fileExistsAtPath:doc(@"FakeLoc4.conf")] || [NSFileManager.defaultManager fileExistsAtPath:doc(@"FakeLoc.conf")]; }
BOOL discardLocalProfileFile(void) { BOOL done=removeFile(profilePath()); done=removeFile(doc(@"FakeLoc4.conf"))&&done;return removeFile(doc(@"FakeLoc.conf"))&&done; }
static void wipe(unsigned char *p,size_t n){
    volatile unsigned char *b=p;
    while(n--)*b++=0;
}
NSString *makeLocalProfile(void) {
    int status=0;
    __attribute__((objc_precise_lifetime)) NSData *keys=copyRecord(@"localLink",&status);
    if(!keys && status!=errSecItemNotFound)return [NSString stringWithFormat:@"读取本机隧道记录失败（%d），请解锁重试。",status];
    if(!keys){
        unsigned char fresh[64]={0};
        if(!FLNewKeys(fresh))return @"本机配置生成失败，请重试。";
        keys=[NSData dataWithBytes:fresh length:sizeof(fresh)];
        wipe(fresh,sizeof(fresh));
        NSDictionary *record=@{(__bridge id)kSecClass:(__bridge id)kSecClassGenericPassword,
            (__bridge id)kSecAttrService:@"FakeLoc.RemotePair.3",
            (__bridge id)kSecAttrAccount:@"localLink",
            (__bridge id)kSecAttrAccessible:(__bridge id)kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
            (__bridge id)kSecValueData:keys};
        if(SecItemAdd((__bridge CFDictionaryRef)record,NULL)!=0)return @"保存失败，请检查手机钥匙串和签名。";
    }
    if(keys.length!=64 || ![keys isEqualToData:readKey(@"localLink")])return @"未能读回隧道配置，请解锁并重试。";
    unsigned char file[512]={0};
    int n=FLProfile(keys.bytes,file);
    if(n<1||n>512){wipe(file,sizeof(file));return @"未生成 WireGuard 配置。";}
    NSData *data=[NSData dataWithBytes:file length:(NSUInteger)n];
    wipe(file,sizeof(file));
    if(![data writeToFile:profilePath() options:NSDataWritingAtomic|NSDataWritingFileProtectionComplete error:NULL])return @"文件创建失败，请解锁手机并检查空间。";
    if(![[NSURL fileURLWithPath:profilePath()] setResourceValue:@YES forKey:NSURLIsExcludedFromBackupKey error:NULL]){
        discardLocalProfileFile();return @"无法保护临时文件，请重试并检查「文件」中的配置。";
    }
    return @"请在 AmneziaWG 或 WireGuard 导入「我的 iPhone → FakeLoc → FakeLoc5.conf」。完成后回到这里删除临时文件。";
}
BOOL erasePair(void) {
    OSStatus status=SecItemDelete((__bridge CFDictionaryRef)query(@"phone"));
    OSStatus network=SecItemDelete((__bridge CFDictionaryRef)query(@"localLink"));
    BOOL ok=removeFile(doc(@"FakeLoc.pair"));
    ok=removeFile(doc(@"FakeLoc.pair.part")) && ok;
    ok=removeFile(doc(@"FakeLoc.request")) && ok;
    ok=removeFile(doc(@"FakeLoc.ddi")) && ok;
    ok=removeFile(ddiPath()) && ok;
    ok=discardLocalProfileFile() && ok && (network==0 || network==errSecItemNotFound);
    return ok && (status==0 || status==errSecItemNotFound);
}
NSString *createRequest(void) {
    NSString *s=[NSString stringWithFormat:@"%06u",arc4random_uniform(1000000)];
    if(![s writeToFile:doc(@"FakeLoc.request") atomically:YES encoding:NSUTF8StringEncoding error:NULL]) return nil;
    return s;
}
static NSData *bounded(NSString *p,NSUInteger limit) {
    NSDictionary *attr=[NSFileManager.defaultManager attributesOfItemAtPath:p error:NULL];
    NSNumber *n=attr[NSFileSize];
    if(!n || n.unsignedLongLongValue>limit) return nil;
    NSData *data=[NSData dataWithContentsOfFile:p];
    return data.length<=limit ? data : nil;
}
NSString *pendingRequest(void) {
    NSData *data=bounded(doc(@"FakeLoc.request"),6);
    if(data.length!=6) return nil;
    return [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding];
}
static NSDictionary *plist(NSData *data) {
    if(!data.length) return nil;
    id obj=[NSPropertyListSerialization propertyListWithData:data options:0 format:NULL error:NULL];
    return [obj isKindOfClass:NSDictionary.class] ? obj : nil;
}
static BOOL validDDI(NSDictionary *v) {
    return [v[@"image"] isKindOfClass:NSData.class] && [(NSData*)v[@"image"] length]>1024 &&
           [v[@"trust"] isKindOfClass:NSData.class] && [(NSData*)v[@"trust"] length]>0 &&
           [v[@"manifest"] isKindOfClass:NSData.class] && [(NSData*)v[@"manifest"] length]>0 &&
           [v[@"chip"] isKindOfClass:NSNumber.class] && [v[@"chip"] unsignedLongLongValue]!=0;
}
NSString *importPair(NSString *code,BOOL *done) {
    *done=NO;
    if(getPair()) return @"已有配对。更换前请先恢复原位并移除旧配对。";
    NSData *data=bounded(doc(@"FakeLoc.pair"),65536);
    NSDictionary *file=plist(data);
    if(!file) return @"还没有收到配对文件，请先运行电脑上的首次配置工具。";
    if(!code.length || ![file[@"code"] isKindOfClass:NSString.class] || ![file[@"code"] isEqualToString:code])
        return @"确认码已变化，请按当前确认码重新配置。";
    NSData *raw=file[@"record"];
    if(![raw isKindOfClass:NSData.class] || !validateRecord(buffer(raw))) return @"配对格式无效，请重新配置。";
    NSData *ddi=bounded(doc(@"FakeLoc.ddi"),64*1024*1024);
    if(!validDDI(plist(ddi)) || ![ddi writeToFile:ddiPath() options:NSDataWritingAtomic|NSDataWritingFileProtectionCompleteUntilFirstUserAuthentication error:NULL])
        return @"开发映像缺失或空间不足，配对未导入。";
    [[NSURL fileURLWithPath:ddiPath()] setResourceValue:@YES forKey:NSURLIsExcludedFromBackupKey error:NULL];
    NSDictionary *q=@{(__bridge id)kSecClass:(__bridge id)kSecClassGenericPassword,
                      (__bridge id)kSecAttrService:@"FakeLoc.RemotePair.3",
                      (__bridge id)kSecAttrAccount:@"phone",
                      (__bridge id)kSecAttrAccessible:(__bridge id)kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
                      (__bridge id)kSecValueData:raw};
    if(SecItemAdd((__bridge CFDictionaryRef)q,NULL)!=0) return @"无法保存到本机钥匙串，请检查应用签名并重试。";
    if(![raw isEqualToData:getPair()])return @"写入后无法读回，已保留待导入文件。请解锁手机后重新打开应用。";
    *done=YES;
    removeFile(doc(@"FakeLoc.request")); removeFile(doc(@"FakeLoc.ddi"));
    if(!removeFile(doc(@"FakeLoc.pair"))) return @"配对已保存，请在文件 App 中删除 FakeLoc.pair 临时文件。";
    return @"配对已存入本机钥匙串。请在下方配置本机隧道。";
}
Result prepareLocalPeer(int *code) {
    *code=pairStatus();
    if(*code==-67002)return PAIR_FORMAT;
    if(*code)return KEY_READ;
    __attribute__((objc_precise_lifetime)) NSData *keys=copyRecord(@"localLink",code);
    if(keys.length!=64)return NO_PROFILE;
    return FLStart(keys.bytes)?OK:BIND_FAILED;
}
// Only IP interface presence is used. Do not retain SSIDs, addresses or host names.
static int transportFlags(void){
    struct ifaddrs *list=NULL;
    if(getifaddrs(&list)!=0)return 0;
    int bits=0;
    for(struct ifaddrs *a=list;a;a=a->ifa_next){
        if(!a->ifa_name || !a->ifa_addr || !(a->ifa_flags&IFF_UP))continue;
        if(a->ifa_addr->sa_family==AF_INET6){
            const struct in6_addr *addr=&((struct sockaddr_in6*)a->ifa_addr)->sin6_addr;
            if(IN6_IS_ADDR_LINKLOCAL(addr))continue;
        } else if(a->ifa_addr->sa_family!=AF_INET)continue;
        if(strcmp(a->ifa_name,"en0")==0)bits|=1;
        if(strncmp(a->ifa_name,"pdp_ip",6)==0)bits|=2;
    }
    freeifaddrs(list);
    return bits;
}
LinkReport serviceReport(unsigned port) {
    LinkReport report={0};
    report.network=transportFlags();
    if(port){report.availability=2;report.endpoint=port;return report;}
    ServiceResult info=pairingService();
    report.availability=info.status;
    report.endpoint=info.status==1?info.port:49152;
    return report;
}
// Ask the system for the local source address. A UDP connect without a send
// selects the route without transmitting application data to the destination.
static int routeCheck(unsigned port) {
    struct sockaddr_in target={0},source={0};
    target.sin_len=sizeof(target);target.sin_family=AF_INET;target.sin_port=htons(port);
    inet_pton(AF_INET,"10.7.0.1",&target.sin_addr);
    int fd=socket(AF_INET,SOCK_DGRAM,0);
    if(fd<0)return errno;
    socklen_t len=sizeof(source);
    int status=0;
    if(connect(fd,(struct sockaddr*)&target,sizeof(target))<0 ||
        getsockname(fd,(struct sockaddr*)&source,&len)<0)status=errno;
    else {
        struct in_addr a,b;
        inet_pton(AF_INET,"10.7.0.2",&a);inet_pton(AF_INET,"10.7.1.1",&b);
        if(source.sin_addr.s_addr!=a.s_addr&&source.sin_addr.s_addr!=b.s_addr)status=-1;
    }
    close(fd);
    return status;
}
static Result openSession(Device *device,unsigned port,BOOL mount,BOOL external) {
    __attribute__((objc_precise_lifetime)) NSData *record=copyRecord(@"phone",&device->code);
    if(!record.length)return KEY_READ;
    device->report=(LinkReport){0};
    if(!external) {
        Result result=prepareLocalPeer(&device->code);
        if(result!=OK)return result;
        if(!localInterfaceUp(NO))return INACTIVE_LINK;
        int route=routeCheck(port);
        if(route!=0){
            device->report.step=NO_ROUTE;device->report.osError=route;
            return LOCAL_LINK;
        }
    }
    if(external && !localInterfaceUp(YES))return INACTIVE_LINK;
    if(!mount) return connectPhone(device,buffer(record),port,NULL);
    __attribute__((objc_precise_lifetime)) NSDictionary *v=plist(bounded(ddiPath(),64*1024*1024));
    if(!validDDI(v)) return MOUNT;
    DeveloperImage image={buffer(v[@"image"]),buffer(v[@"trust"]),buffer(v[@"manifest"]),[v[@"chip"] unsignedLongLongValue]};
    Result result=connectPhone(device,buffer(record),port,&image);
    return result;
}
Result openPhone(Device *device,unsigned port,BOOL mount) {
    BOOL external=[NSUserDefaults.standardUserDefaults boolForKey:@"externalTunnel"];
    LinkReport endpoint=serviceReport(port);
    if(!external)FLBeginStatus();
    Result r=openSession(device,endpoint.endpoint,mount,external);
    device->report.network=endpoint.network;device->report.availability=endpoint.availability;
    device->report.endpoint=endpoint.endpoint;
    if(!external){
        device->report.tcpFlags=FLFinishStatus();
        device->report.profile=interfaceProfile();
    }
    return r;
}
