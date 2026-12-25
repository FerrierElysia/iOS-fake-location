// Resolve only registrations managed by this phone's own Bonjour daemon.
// Do not browse interfaces on the LAN or connect to Bonjour-supplied hostnames.
#include "LocalService.h"
#include <stdbool.h>
#include <string.h>
#if defined(MOCK_SERVICE) || !__has_include(<dns_sd.h>)
typedef struct _DNSServiceRef_t *DNSServiceRef;
typedef uint32_t DNSServiceFlags;
typedef int32_t DNSServiceErrorType;
#define kDNSServiceFlagsAdd 2u
#define kDNSServiceInterfaceIndexLocalOnly UINT32_MAX
typedef void (*BrowseReply)(DNSServiceRef,uint32_t,uint32_t,int32_t,const char*,const char*,const char*,void*);
typedef void (*ResolveReply)(DNSServiceRef,uint32_t,uint32_t,int32_t,const char*,const char*,uint16_t,uint16_t,const unsigned char*,void*);
extern int32_t DNSServiceBrowse(DNSServiceRef*,uint32_t,uint32_t,const char*,const char*,BrowseReply,void*);
extern int32_t DNSServiceResolve(DNSServiceRef*,uint32_t,uint32_t,const char*,const char*,const char*,ResolveReply,void*);
extern int DNSServiceRefSockFD(DNSServiceRef);
extern int32_t DNSServiceProcessResult(DNSServiceRef);
extern void DNSServiceRefDeallocate(DNSServiceRef);
#else
#include <dns_sd.h>
#endif
#ifndef MOCK_SERVICE
#include <poll.h>
#include <arpa/inet.h>
static int waitReply(DNSServiceRef ref){
    struct pollfd fd={DNSServiceRefSockFD(ref),POLLIN,0};
    if(fd.fd<0)return -1;
    int n=poll(&fd,1,650);
    if(n<=0)return n;
    return (fd.revents&POLLIN)?1:-1;
}
#endif
typedef struct {char name[256];ServiceResult found;} Lookup;
static const char type[]="_remotepairing._tcp";
static void onBrowse(DNSServiceRef ref,DNSServiceFlags flags,uint32_t index,DNSServiceErrorType error,
    const char *name,const char *kind,const char *domain,void *ctx){
    Lookup *l=ctx;
    if(error){l->found.status=error;return;}
    if(!(flags&kDNSServiceFlagsAdd)||!name||!*name||strlen(name)>=sizeof(l->name))return;
    if(!domain||strcmp(domain,"local.")!=0)return;
    if(!kind||(strcmp(kind,type)&&strcmp(kind,"_remotepairing._tcp.")))return;
    // The request is scoped to local registrations regardless of the callback index.
    if(l->name[0]&&strcmp(l->name,name)){l->found.status=-2;return;}
    memcpy(l->name,name,strlen(name)+1);
}
static void onResolve(DNSServiceRef ref,DNSServiceFlags flags,uint32_t index,DNSServiceErrorType error,
    const char *full,const char *host,uint16_t port,uint16_t length,const unsigned char *txt,void *ctx){
    Lookup *l=ctx;
    if(error){l->found.status=error;return;}
    unsigned n=ntohs(port);
    if(n<1024 || (l->found.port && l->found.port!=n)){l->found.status=-2;return;}
    if(l->found.status>=0)l->found=(ServiceResult){1,n};
}
static void consume(DNSServiceRef ref,Lookup *l){
    int ready=waitReply(ref);
    int err=ready>0?DNSServiceProcessResult(ref):ready;
    if(err)l->found.status=err;
    DNSServiceRefDeallocate(ref);
}
ServiceResult pairingService(void){
    DNSServiceRef ref=NULL;
    Lookup l={0};
    int err=DNSServiceBrowse(&ref,0,kDNSServiceInterfaceIndexLocalOnly,type,"local.",onBrowse,&l);
    if(err)return (ServiceResult){err,0};
    consume(ref,&l);
    if(l.found.status<0||!l.name[0])return l.found;
    ref=NULL;
    err=DNSServiceResolve(&ref,0,kDNSServiceInterfaceIndexLocalOnly,l.name,type,"local.",onResolve,&l);
    if(err)return (ServiceResult){err,0};
    consume(ref,&l);
    return l.found;
}

