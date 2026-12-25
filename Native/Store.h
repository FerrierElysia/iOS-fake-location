#pragma once
#if __has_include(<UIKit/UIKit.h>)
#import <UIKit/UIKit.h>
#import <WebKit/WebKit.h>
#import <Security/Security.h>
#import <CoreLocation/CoreLocation.h>
#else
#import "IOSDecl.h"
#endif
#include "Engine.h"
#include <stdlib.h>
#include <math.h>
static inline Buffer buffer(NSData *d) { return (Buffer){d.bytes,d.length}; }
NSData *getPair(void);
int pairStatus(void);
int FLReady(void);
void FLBeginStatus(void);
int FLFinishStatus(void);
int interfaceProfile(void);
LinkReport serviceReport(unsigned port);
Result prepareLocalPeer(int *code);
NSString *makeLocalProfile(void);
BOOL hasLocalProfile(void);
BOOL localInterfaceUp(BOOL external);
BOOL profileFileExists(void);
BOOL discardLocalProfileFile(void);
void FLStop(void);
NSString *createRequest(void);
NSString *pendingRequest(void);
NSString *importPair(NSString *code, BOOL *done);
BOOL erasePair(void);
Result openPhone(Device *device, unsigned port, BOOL mount);
