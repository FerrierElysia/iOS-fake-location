#pragma once
#include <stdbool.h>
#include <math.h>

// Background updates are bound to an actual device session. Local previews and
// route editing never need the user's location. Authorization values are CLAuthorizationStatus.
typedef struct {
    bool request,start,continuous;
} LocationPlan;
static inline LocationPlan locationPlan(int authorization,bool enabled,bool inspect,
        bool deviceSession,bool background,bool currentlyUpdating) {
    bool granted=authorization==3 || authorization==4;
    bool autoSession=enabled && deviceSession;
    bool wanted=autoSession || (inspect && !background);
    bool eligible=wanted && granted && (!background || currentlyUpdating);
    return (LocationPlan){
        .request=wanted && !background && authorization==0,
        .start=eligible,
        .continuous=eligible && autoSession
    };
}
typedef struct {
    double start,lastAck,maxGap,duration,meters;
    unsigned writes,observations,simulated;
    bool recording,routeMoving,interrupted,failed;
} BackgroundRun;
static inline void beginRun(BackgroundRun *r,double t,bool moving) {
    *r=(BackgroundRun){.start=t,.lastAck=t,.recording=true,.routeMoving=moving};
}
static inline void recordObservation(BackgroundRun *r,bool simulated) {
    if(!r->recording)return;
    r->observations++;
    if(simulated)r->simulated++;
}
static inline void checkGap(BackgroundRun *r,double t) {
    if(!r->recording || !r->routeMoving)return;
    double gap=fmax(0,t-r->lastAck);
    r->maxGap=fmax(r->maxGap,gap);
    if(gap>2)r->interrupted=true;
}
static inline void recordWrite(BackgroundRun *r,double t,double advanced,bool finalPoint) {
    if(!r->recording)return;
    checkGap(r,t);
    r->lastAck=t;r->writes++;
    r->meters+=fmax(0,advanced);
    if(finalPoint)r->routeMoving=false;
}
static inline void finishRun(BackgroundRun *r,double t,bool failed) {
    if(!r->recording)return;
    checkGap(r,t);
    r->duration=fmax(0,t-r->start);
    r->recording=false;r->failed=failed;
}
// A suspended process can't write samples. Resume at the last point rather than
// synthesizing a burst of old writes or skipping across the route.
static inline double playbackInterval(double t,double last) {
    if(t-last<.40)return 0;
    return t-last>2?.5:fmin(1,t-last);
}
