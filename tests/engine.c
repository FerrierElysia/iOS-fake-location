#define MOCK_PHONE
#include "../Native/Engine.c"
#include <stdio.h>
int main(void){
 Device device={0}; Buffer record={"test",4}; DeveloperImage image={0};
 assert(validateRecord(record));assert(!handles);
 assert(connectPhone(&device,record,65536,NULL)==INVALID_PAIR);
 for(stage=1;stage<=6;stage++){
    assert(connectPhone(&device,record,49152,&image)==(Result)stage);
    assert(device.code==83 && !handles);
 }
 stage=2;mockError=(IdeviceFfiError){16,0,"InternalError(\"connect: Connection refused (os error 61)\")"};
 assert(connectPhone(&device,record,49152,NULL)==LOCAL_LINK);
 assert(device.code==16 && device.report.step==PAIR_TCP && device.report.osError==61 && !handles);
 mockError.message="InternalError(\"TLS tunnel: Operation Timeout\")";
 assert(connectPhone(&device,record,49152,NULL)==LOCAL_LINK);
 assert(device.report.step==SERVICE_TCP && device.report.osError==60 && !handles);
 mockError=(IdeviceFfiError){103,5,"PairVerifyFailed"};
 assert(connectPhone(&device,record,49152,NULL)==LOCAL_LINK);
 assert(device.report.step==PAIR_REJECTED && device.report.subCode==5 && !handles);
 mockError=(IdeviceFfiError){83,0,NULL};
 stage=0;connections=0;
 assert(connectPhone(&device,record,49152,&image)==OK);assert(connections==2 && handles==4 && !device.report.step && !device.report.osError);
 assert(position(&device,NAN,3,false)==BAD_POINT);
 assert(position(&device,20,190,false)==BAD_POINT);assert(!writes);
 assert(position(&device,31,121,false)==OK);assert(writes==1);
 assert(position(&device,0,0,true)==OK && clears==1);
 stage=7;assert(position(&device,31,121,false)==SEND);assert(!handles);
 stage=8;assert(connectPhone(&device,record,49152,NULL)==OK);
 assert(position(&device,0,0,true)==CLEAR && !handles);
 closePhone(&device);closePhone(&device);assert(!handles);
 Point pts[]={{0,179.9},{0,179.9},{0,-179.9}};
 double d=prepareRoute(pts,3);assert(d>22230 && d<22250);
 assert(fabs(fabs(sample(pts,3,d/2).lng)-180)<1e-6);
 assert(sample(pts,3,-1).lng==179.9 && sample(pts,3,d+1).lng==-179.9);
 pts[1].lat=120;assert(prepareRoute(pts,3)<0);
 puts("PASS engine resource ownership, 8 failure paths, DDI reconnect, clear, route sampling and antimeridian");
}
