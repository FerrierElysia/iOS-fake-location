#include <stdlib.h>
#include <assert.h>
struct sockaddr_in {unsigned short sin_family,sin_port; unsigned sin_addr;};
struct sockaddr;
#define AF_INET 2
#define htons(x) (x)
#define inet_pton(a,b,c) ((void)0)
typedef struct RpPairingFileHandle {int v;} RpPairingFileHandle;
typedef struct ImageMounterHandle {int v;} ImageMounterHandle;
typedef struct {int code,sub_code;const char *message;} IdeviceFfiError;
int handles=0,stage=0,writes=0,clears=0,connections=0;
IdeviceFfiError mockError={83,0,NULL};
#define make(ptr,num) do{ if(stage==num)return &mockError;*(ptr)=malloc(1);handles++;return NULL;}while(0)
void drop(void *p){assert(p!=NULL);free(p);handles--;}
#define location_simulation_free drop
#define remote_server_free drop
#define rsd_handshake_free drop
#define adapter_free drop
#define rp_pairing_file_free drop
#define image_mounter_free drop
#define idevice_set_global_timeout(t) ((void)0)
#define idevice_error_free(e) assert(e==&mockError)
IdeviceFfiError *rp_pairing_file_from_bytes(const void *p,size_t n,RpPairingFileHandle **h){make(h,1);}
IdeviceFfiError *tunnel_create_rppairing(struct sockaddr *a,size_t n,const char *host,void *pair,void *pin,void *ctx,struct AdapterHandle **ad,struct RsdHandshakeHandle **h){
    assert(((struct sockaddr_in *)a)->sin_port==49152);connections++;*ad=malloc(1);handles++;make(h,2);
}
IdeviceFfiError *image_mounter_connect_rsd(void *a,void *b,ImageMounterHandle **m){make(m,3);}
IdeviceFfiError *image_mounter_mount_personalized_rsd(void *m,void *a,void *b,const void *i,size_t n,const void *t,size_t z,const void *p,size_t l,void *info,uint64_t chip){return stage==4?&mockError:NULL;}
IdeviceFfiError *remote_server_connect_rsd(void *a,void *b,struct RemoteServerHandle **s){make(s,5);}
IdeviceFfiError *location_simulation_new(void *s,struct LocationSimulationHandle **l){make(l,6);}
IdeviceFfiError *location_simulation_set(void *l,double a,double b){writes++;return stage==7?&mockError:NULL;}
IdeviceFfiError *location_simulation_clear(void *l){clears++;return stage==8?&mockError:NULL;}
