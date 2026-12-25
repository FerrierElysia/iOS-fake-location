#include "Engine.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>
#ifndef MOCK_PHONE
#include <arpa/inet.h>
#include "idevice.h"
#else
#include "../tests/Mock.h"
#endif
void closePhone(Device *d) {
    if (d->location) location_simulation_free(d->location);
    if (d->server) remote_server_free(d->server);
    if (d->handshake) rsd_handshake_free(d->handshake);
    if (d->adapter) adapter_free(d->adapter);
    d->adapter=NULL; d->handshake=NULL; d->server=NULL; d->location=NULL;
}
// Classify the SDK error before freeing it. Never retain, display or log the raw message.
static LinkReport describeLink(const IdeviceFfiError *e) {
    LinkReport r={0};
    if(!e)return r;
    r.subCode=e->sub_code;
    const char *s=e->message?e->message:"";
    const char *number=strstr(s,"os error ");
    if(number) {
        long n=strtol(number+9,NULL,10);
        if(n>0 && n<1000)r.osError=(int)n;
    }
    if(!r.osError){
        if(strstr(s,"refused"))r.osError=61;
        else if(strstr(s,"Timeout") || strstr(s,"timed out"))r.osError=60;
        else if(strstr(s,"No route"))r.osError=65;
        else if(strstr(s,"unreachable"))r.osError=51;
        else if(strstr(s,"Permission denied"))r.osError=13;
        else if(strstr(s,"Operation not permitted"))r.osError=1;
    }
    if(strstr(s,"TLS tunnel:"))r.step=SERVICE_TCP;
    else if(strstr(s,"connect: "))r.step=PAIR_TCP;
    else if(e->code==103 && (e->sub_code==3||e->sub_code==5))r.step=PAIR_REJECTED;
    else if(e->code==103)r.step=PAIR_PROTOCOL;
    else if(strstr(s,"TLS")||strstr(s,"Tls")||strstr(s,"tls"))r.step=SYSTEM_CHANNEL;
    else if(strstr(s,"RSD")||strstr(s,"Rsd")||strstr(s,"rsd"))r.step=DEV_DISCOVERY;
    else if(strstr(s,"IP address"))r.step=BAD_ADDRESS;
    else if(r.osError)r.step=IO_ERROR;
    return r;
}
static Result fail(Device *d, Result why, IdeviceFfiError *err) {
    if(why==LOCAL_LINK)d->report=describeLink(err);
    d->code=err ? err->code : 0;
    if (err) idevice_error_free(err);
    closePhone(d);
    return why;
}
bool validateRecord(Buffer data) {
    RpPairingFileHandle *pair=NULL;
    IdeviceFfiError *e=rp_pairing_file_from_bytes(data.ptr,data.n,&pair);
    bool valid=(!e && pair);
    if(e) idevice_error_free(e);
    if(pair) rp_pairing_file_free(pair);
    return valid;
}
Result connectPhone(Device *d, Buffer record, unsigned port, const DeveloperImage *ddi) {
    closePhone(d); d->code=0;d->report=(LinkReport){0};
    if (!record.ptr || !record.n || port<1 || port>65535) return INVALID_PAIR;
    idevice_set_global_timeout(12);
    RpPairingFileHandle *pair=NULL;
    IdeviceFfiError *e=rp_pairing_file_from_bytes(record.ptr,record.n,&pair);
    if(e || !pair) return fail(d, INVALID_PAIR, e);
    struct sockaddr_in endpoint={0};
#ifndef MOCK_PHONE
    endpoint.sin_len=sizeof(endpoint);
#endif
    endpoint.sin_family=AF_INET; endpoint.sin_port=htons(port);
    inet_pton(AF_INET,"10.7.0.1",&endpoint.sin_addr);
    e=tunnel_create_rppairing((struct sockaddr *)&endpoint,sizeof(endpoint),"FakeLoc",pair,
        NULL,NULL,&d->adapter,&d->handshake);
    rp_pairing_file_free(pair);
    if(e || !d->adapter || !d->handshake) return fail(d,LOCAL_LINK,e);
    if(ddi) {
        ImageMounterHandle *m=NULL;
        e=image_mounter_connect_rsd(d->adapter,d->handshake,&m);
        if(e || !m) return fail(d,IMAGE_SERVICE,e);
        idevice_set_global_timeout(90);
        e=image_mounter_mount_personalized_rsd(m,d->adapter,d->handshake,
            ddi->image.ptr,ddi->image.n,ddi->trust.ptr,ddi->trust.n,
            ddi->manifest.ptr,ddi->manifest.n,NULL,ddi->chip);
        image_mounter_free(m);
        idevice_set_global_timeout(12);
        if(e) return fail(d,MOUNT,e);
        // Re-open RSD to discover the newly published developer services.
        return connectPhone(d,record,port,NULL);
    }
    e=remote_server_connect_rsd(d->adapter,d->handshake,&d->server);
    if(e || !d->server) return fail(d,DVT,e);
    e=location_simulation_new(d->server,&d->location);
    if(e || !d->location) return fail(d,SIM_SERVICE,e);
    return OK;
}
bool validPoint(double a,double b) {
    return isfinite(a)&&isfinite(b)&&fabs(a)<=90&&fabs(b)<=180;
}
Result position(Device *d,double lat,double lng,bool clear) {
    if(!d->location) return DVT;
    if(!clear && !validPoint(lat,lng)) return BAD_POINT;
    IdeviceFfiError *e=clear ? location_simulation_clear(d->location):
                               location_simulation_set(d->location,lat,lng);
    return e ? fail(d,clear?CLEAR:SEND,e):OK;
}
#define RAD 0.017453292519943295
double prepareRoute(Point *p,size_t n) {
    double sum=0;
    for(size_t i=0;i<n;i++) {
        if(!validPoint(p[i].lat,p[i].lng)) return -1;
        if(i) {
            double a=sin((p[i].lat-p[i-1].lat)*RAD/2),b=sin((p[i].lng-p[i-1].lng)*RAD/2);
            double h=a*a+cos(p[i].lat*RAD)*cos(p[i-1].lat*RAD)*b*b;
            sum+=12742000*asin(sqrt(fmin(1,h)));
        }
        p[i].meters=sum;
    }
    return sum;
}
Point sample(const Point *p,size_t n,double meters) {
    if(meters<=0) return p[0];
    if(meters>=p[n-1].meters) return p[n-1];
    size_t l=0,r=n-1;
    while(l+1<r){size_t mid=l+(r-l)/2; if(p[mid].meters<=meters) l=mid; else r=mid;}
    double f=(meters-p[l].meters)/(p[r].meters-p[l].meters);
    double lng=p[l].lng+f*remainder(p[r].lng-p[l].lng,360);
    return (Point){p[l].lat+(p[r].lat-p[l].lat)*f,remainder(lng,360),meters};
}
