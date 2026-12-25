#pragma once
#include "Engine.h"
#include <math.h>
typedef enum {Run,Walk,Cycle,Drive} TravelMode;
typedef struct {
    int mode,rounds;
    bool fixed,jitter,loop;
    double speed,cadence,drift,offset;
} Options;
typedef struct {
    Options opt;
    uint32_t seed;
    double elapsed,along,travelled,velocity,steps,spm,stride,phase,wander,dx,dy,nextStop,until;
    unsigned laps;
    bool done,closing;
} Motion;
static inline bool validOptions(Options o){
    return o.mode>=Run && o.mode<=Drive && o.rounds>=0 && o.rounds<=999 &&
        o.speed>=0.1 && o.speed<=300 && o.cadence>=40 && o.cadence<=240 &&
        o.drift>=0 && o.drift<=30 && o.offset>=0 && o.offset<=30;
}
// Small reproducible generator for motion noise only.
static inline double uniformMotion(Motion *m){
    uint32_t x=m->seed;
    x^=x<<13;x^=x>>17;x^=x<<5;m->seed=x;
    return x/4294967296.;
}
static inline double noise(Motion *m){
    double a=-6;
    for(int i=0;i<12;i++)a+=uniformMotion(m);
    return a;
}
static inline Motion beginMotion(Options o,uint32_t seed){
    Motion m={.opt=o,.seed=seed?seed:1};
    m.phase=uniformMotion(&m)*6.28318530718;
    m.nextStop=20+25*uniformMotion(&m);
    return m;
}
static inline double paceFactor(Motion *m,double dt){
    Options o=m->opt;
    if(o.fixed)return 1;
    double t=m->elapsed;
    if(o.mode==Run||o.mode==Walk){
        double drift=o.drift/100.;
        m->wander=fmax(-drift,fmin(drift,m->wander+noise(m)*.1*drift*dt));
        double fatigue=1-(o.mode==Run?.03:.01)*fmin(1,t/1800);
        double warm=fmin(1,.25+t/(o.mode==Run?10.:4.));
        // Smooth gait oscillation integrated below at 40 Hz, independent of device write frequency.
        double wave=sin(m->phase+6.28318530718*m->steps);
        return warm*fatigue*(1+m->wander)*(1+drift*(.75*wave+.25*(2*uniformMotion(m)-1)));
    }
    if(o.mode==Cycle)return (1+.05*sin(6.28318530718*t/25))*(.97+.06*uniformMotion(m));
    if(t>=m->nextStop){
        m->until=t+6+12*uniformMotion(m);
        m->nextStop=m->until+25+45*uniformMotion(m);
    }
    return t<m->until?0:1+.08*sin(6.28318530718*t/40);
}
static inline double trackLength(Motion m,const Point *p,size_t n){
    return p[n-1+(m.opt.loop||m.closing)].meters;
}
static inline void changeOptions(Motion *m,Options o,const Point *p,size_t n){
    if(o.mode!=m->opt.mode){
        m->wander=0;m->until=0;m->nextStop=m->elapsed+20+25*uniformMotion(m);
    }
    if(!o.jitter||o.fixed){m->dx=0;m->dy=0;}
    m->closing=!o.loop && m->along>p[n-1].meters;
    m->opt=o;
}
// p[n] is the explicit return to the first coordinate. A one-way path ends at p[n-1].
static inline Point advanceMotion(Motion *m,const Point *p,size_t n,double delta){
    Options o=m->opt;
    double total=trackLength(*m,p,n);
    if(m->done || delta<=0 || total<.5)return sample(p,n+(o.loop||m->closing),m->along);
    double dt=o.fixed?.5:fmin(1,delta);
    double each=dt/20,advance=0,stepsBefore=m->steps;
    bool foot=o.mode==Run||o.mode==Walk;
    for(int i=0;i<20;i++){
        m->elapsed+=each;
        double factor=paceFactor(m,each);
        double stepSpeed=o.speed/3.6*factor;
        if(foot){
            double targetStride=o.speed*1000/(60*o.cadence);
            double stepsPerSec=o.cadence/60*sqrt(factor);
            m->steps+=stepsPerSec*each;
            stepSpeed=stepsPerSec*targetStride*sqrt(factor);
        }
        advance+=stepSpeed*each;
    }
    double cap=total-m->along;
    if(o.loop)cap=o.rounds?cap+fmax(0,(double)o.rounds-m->laps-1)*total:INFINITY;
    double moved=fmin(advance,cap);
    if(advance>0 && moved<advance){
        double part=moved/advance;
        m->elapsed-=dt*(1-part);
        m->steps=stepsBefore+(m->steps-stepsBefore)*part;
    }
    m->velocity=advance*3.6/dt;
    m->spm=foot?(m->steps-stepsBefore)*60/dt*(moved>0?advance/moved:1):0;
    m->stride=m->spm>0?m->velocity*1000/(60*m->spm):0;
    m->travelled+=moved;
    m->along+=moved;
    m->done=advance>=cap;
    if(o.loop){
        if(m->done){m->laps=o.rounds;m->along=total;}
        else if(m->along>=total){m->laps+=(unsigned)(m->along/total);m->along=fmod(m->along,total);}
    } else if(m->done && m->closing)m->laps++;
    Point result=sample(p,n+(o.loop||m->closing),m->along);
    if(!o.fixed && o.jitter && o.offset>0 && !m->done && m->along>0 && moved>0){
        double a=pow(.85,dt/.5),sigma=o.offset*sqrt(1-a*a);
        m->dx=a*m->dx+sigma*noise(m);m->dy=a*m->dy+sigma*noise(m);
        double scale=fmax(1,sqrt(m->dx*m->dx+m->dy*m->dy)/(3*o.offset));
        m->dx/=scale;m->dy/=scale;
        result.lat=fmax(-90,fmin(90,result.lat+m->dx/111320));
        result.lng=remainder(result.lng+m->dy/(111320*fmax(.2,cos(result.lat*.0174532925199433))),360);
    }
    return result;
}
