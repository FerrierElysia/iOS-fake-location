#define MOCK_PHONE
#include "../Native/Engine.c"
#include "../Native/Motion.h"
#include "../Native/Playback.h"
#include <stdio.h>

int main(void){
    // Permission prompts require a foreground action. Editing and local rehearsal
    // must never start a location session or request background access.
    LocationPlan p=locationPlan(0,true,false,true,false,false);
    assert(p.request&&!p.start&&!p.continuous);
    assert(!locationPlan(0,true,false,true,true,false).request);
    assert(!locationPlan(0,true,false,false,false,false).request);
    for(int i=0;i<=4;i++){
        p=locationPlan(i,true,false,true,false,false);
        assert(p.start==(i>=3) && p.continuous==p.start);
        assert(!locationPlan(i,true,false,true,true,false).start);
        assert(locationPlan(i,true,false,true,true,true).continuous==(i>=3));
        assert(!locationPlan(i,false,true,true,true,true).start);
        assert(!locationPlan(i,true,false,false,false,true).start);
        p=locationPlan(i,false,true,false,false,false);
        assert(p.start==(i>=3)&&!p.continuous);
    }
    BackgroundRun b={0};
    Point line[3]={{31.23,121.47},{31.231,121.4704},{31.23,121.47}};
    assert(prepareRoute(line,3)>0);
    Options o={Run,0,true,true,true,10,170,6,1.2};
    Motion m=beginMotion(o,1234);
    double last=10;
    recordObservation(&b,true);assert(!b.observations);
    beginRun(&b,last,true);
    for(int i=1;i<=3600;i++){
        double t=10+.5*i,dt=playbackInterval(t,last);
        assert(dt==.5);
        last=t;
        // The timer and source callback may fire in the same run loop.
        assert(playbackInterval(t+.06,last)==0);
        double start=m.travelled;
        Point x=advanceMotion(&m,line,2,dt);
        assert(validPoint(x.lat,x.lng)&&!m.done);
        recordWrite(&b,t,m.travelled-start,false);
        if(i%2==0)recordObservation(&b,i>2);
    }
    finishRun(&b,last,false);
    assert(b.simulated==1799&&b.observations==1800);
    assert(b.duration==1800&&b.writes==3600&&fabs(b.meters-5000)<.01);
    assert(!b.interrupted&&!b.failed&&b.maxGap==.5&&m.laps>15);
    assert(playbackInterval(last+37,last)==.5);
    beginRun(&b,0,true);recordWrite(&b,.5,2,false);
    recordWrite(&b,37.5,1,true);finishRun(&b,100,false);
    assert(b.interrupted&&b.maxGap==37&&b.meters==3&&b.writes==2&&!b.failed);
    beginRun(&b,5,false);finishRun(&b,95,false);
    assert(!b.observations&&!b.simulated);
    assert(!b.interrupted&&!b.writes&&b.duration==90&&b.meters==0);
    beginRun(&b,0,true);finishRun(&b,15,true);
    recordWrite(&b,20,10,false);finishRun(&b,100,false);
    assert(!b.writes&&b.failed&&b.interrupted&&b.maxGap==15&&b.duration==15);
    puts("PASS permission gates, 1800 simulated seconds / 3600 writes / 5 km, duplicate callbacks, gaps, terminal, fixed, link error");
}

