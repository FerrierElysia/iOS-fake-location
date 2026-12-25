#define MOCK_PHONE
#include "../Native/Engine.c"
#include "../Native/Motion.h"
#include <stdio.h>
int main(void){
    Point p[3]={{0,0},{0,.001},{0,0}};
    double total=prepareRoute(p,3);
    Options o={Run,2,true,true,true,10,170,6,1.2};
    assert(validOptions(o));
    Motion a=beginMotion(o,123),b=beginMotion(o,456);
    for(int i=0;i<400&&!a.done;i++){
        Point x=advanceMotion(&a,p,2,.1),y=advanceMotion(&b,p,2,.85);
        assert(x.lat==0 && x.lng==y.lng && a.along==b.along);
        assert(fabs(a.velocity-10)<1e-7&&fabs(a.spm-170)<1e-7);
    }
    assert(a.done&&a.laps==2&&fabs(a.travelled-2*total)<1e-7);
    assert(fabs(a.steps*a.stride-a.travelled)<1e-6);
    o.fixed=false;o.rounds=0;
    a=beginMotion(o,20);
    int variable=0;double top=0;
    for(int i=0;i<1200;i++){
        Point x=advanceMotion(&a,p,2,.5);
        assert(validPoint(x.lat,x.lng)&&fabs(x.lat)*111320<=3*o.offset);
        if(x.lat!=0)variable++;
        top=fmax(top,a.velocity);
        assert(fabs(a.stride*a.spm*.06-a.velocity)<1e-7);
    }
    assert(variable>1190&&top>10&&a.laps>4&&a.elapsed>599);
    while(a.along<=p[1].meters)advanceMotion(&a,p,2,.5);
    o.loop=false;changeOptions(&a,o,p,2);assert(a.closing);
    Point end={0};while(!a.done)end=advanceMotion(&a,p,2,.5);
    assert(end.lng==0&&end.lat==0);
    for(int k=0;k<=3;k++){
        o.mode=k;o.jitter=false;o.loop=false;
        a=beginMotion(o,14);
        for(int j=0;j<500&&!a.done;j++)end=advanceMotion(&a,p,2,.5);
        assert(a.done&&end.lng==p[1].lng && end.lat==0 && (k<2||!a.steps));
    }
    o.cadence=0;assert(!validOptions(o));o.cadence=240;o.offset=NAN;assert(!validOptions(o));
    puts("PASS deterministic, stride, pace, jitter bound, 4 modes, lap limits, closing and terminal positions");
}
