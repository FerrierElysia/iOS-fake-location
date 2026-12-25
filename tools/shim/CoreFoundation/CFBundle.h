#pragma once
typedef unsigned char Boolean;
typedef const void *CFBundleRef, *CFURLRef, *CFStringRef;
#define CFSTR(s) ((CFStringRef)__builtin___CFStringMakeConstantString(s))
#define kCFStringEncodingUTF8 0x08000100
extern CFBundleRef CFBundleGetMainBundle(void);
extern CFURLRef CFBundleCopyResourceURL(CFBundleRef,CFStringRef,CFStringRef,CFStringRef);
extern CFStringRef CFURLGetString(CFURLRef);
extern const void *CFBundleGetValueForInfoDictionaryKey(CFBundleRef,CFStringRef);
extern unsigned char CFStringGetCString(CFStringRef,char*,long,unsigned);
extern void CFRelease(const void*);
