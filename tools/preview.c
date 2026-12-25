// Browser-only preview. No device services are linked to WebAssembly.
#define MOCK_PHONE
#include "../Native/Engine.c"
#include "../Native/Motion.h"
#define EXPORT(name) __attribute__((export_name(name)))
static Point path[20001];
static size_t n;
static Motion m;
static double status[13];
EXPORT("add") void add(int i,double a,double b){if(i>=0&&i<20000)path[i]=(Point){a,b,0};}
EXPORT("options") int options(int mode,int rounds,int fixed,int jitter,int loop,double speed,double cadence,double drift,double offset,int count){
    Options o={mode,rounds,fixed,jitter,loop,speed,cadence,drift,offset};
    if(!validOptions(o))return 0;
    if(count){
        if(count<2||count>20000)return 0;
        n=count;path[n]=path[0];
        if(prepareRoute(path,n+1)<.5||path[n-1].meters<.5)return 0;
        m=beginMotion(o,30007);
    }else if(n)changeOptions(&m,o,path,n);else return 0;
    return 1;
}
EXPORT("step") double *step(double dt){
    Point p=advanceMotion(&m,path,n,dt);
    double out[]={p.lat,p.lng,m.elapsed,m.velocity,m.steps,m.spm,m.stride,m.laps,m.travelled,m.along,trackLength(m,path,n),m.done,m.closing};
    for(int i=0;i<13;i++)status[i]=out[i];
    return status;
}
