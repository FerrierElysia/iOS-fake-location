#include <assert.h>
#include <stdio.h>
#define MOCK_SERVICE
#define ntohs(x) ((uint16_t)(((x)<<8)|((x)>>8)))
static int mode=0,alive=0;
static int waitReply(void *ref){return mode!=1;}
#include "../Native/LocalService.c"
static BrowseReply browse;
static ResolveReply resolve;
static void *context;
int32_t DNSServiceBrowse(DNSServiceRef *r,uint32_t f,uint32_t i,const char *t,const char *d,BrowseReply cb,void *ctx){
    assert(f==0 && i==UINT32_MAX && strcmp(t,"_remotepairing._tcp")==0 && !strcmp(d,"local."));
    if(mode==2)return -65570;
    *r=(DNSServiceRef)1;alive++;context=ctx;browse=cb;return 0;
}
int32_t DNSServiceResolve(DNSServiceRef *r,uint32_t f,uint32_t i,const char *n,const char *t,const char *d,ResolveReply cb,void *ctx){
    assert(f==0 && i==UINT32_MAX && !strcmp(n,"device") && !strcmp(t,"_remotepairing._tcp") && !strcmp(d,"local."));
    if(mode==3)return -65537;
    *r=(DNSServiceRef)2;alive++;context=ctx;resolve=cb;return 0;
}
void DNSServiceRefDeallocate(DNSServiceRef r){alive--;}
int32_t DNSServiceProcessResult(DNSServiceRef r){
    if(mode==4)return -65569;
    if(r==(DNSServiceRef)1){
        browse(r,2,0,0,"device",mode==5?"_http._tcp.":"_remotepairing._tcp.","local.",context);
        if(mode==7)browse(r,2,0,0,"other","_remotepairing._tcp.","local.",context);
    } else {
        uint16_t p=mode==6?80:51723;
        resolve(r,2,0,0,"x","unused",ntohs(p),0,NULL,context);
    }
    return 0;
}
int main(void){
    int expected[]={1,0,-65570,-65537,-65569,0,-2,-2};
    for(mode=0;mode<8;mode++){
        ServiceResult got=pairingService();
        assert(got.status==expected[mode] && got.port==(mode?0:51723) && !alive);
    }
    puts("PASS local-only Bonjour, dynamic port, 7 timeout/invalid/error cases, released handles");
}
