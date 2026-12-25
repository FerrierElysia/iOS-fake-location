// ABI declarations for the Windows cross-build. Apple builds import the SDK directly.
#include <stdbool.h>
#include <stdint.h>
typedef bool BOOL;
typedef unsigned long NSUInteger;
typedef long NSInteger;
typedef signed int OSStatus;
typedef const void *CFTypeRef, *CFDictionaryRef;
#define YES __objc_yes
#define NO __objc_no
#define nil ((id)0)
#define NULL ((void *)0)
typedef struct { double x,y; } CGPoint;
typedef struct { double width,height; } CGSize;
typedef struct { CGPoint origin; CGSize size; } CGRect;
typedef struct { double top,left,bottom,right; } UIEdgeInsets;
@protocol NSObject @end
@protocol UIApplicationDelegate <NSObject> @end
@protocol UIWindowSceneDelegate <NSObject> @end
@protocol WKScriptMessageHandler <NSObject> @end
@protocol CLLocationManagerDelegate <NSObject> @end
@protocol WKNavigationDelegate <NSObject> @end
@class NSDictionary, NSArray, NSData, NSURL, NSString, NSError, NSNumber;
__attribute__((objc_root_class)) @interface NSObject <NSObject> {
    // Darwin ABI: the first word of an Objective-C instance belongs to the runtime.
    @private Class isa;
}
+ (id)alloc;
+ (id)new;
+ (Class)class;
+ (BOOL)respondsToSelector:(SEL)selector;
- (id)init;
- (BOOL)isKindOfClass:(Class)c;
@end
@interface NSString : NSObject
+ (instancetype)stringWithFormat:(NSString*)fmt,...;
- (instancetype)initWithData:(NSData*)data encoding:(NSUInteger)e;
- (NSData*)dataUsingEncoding:(NSUInteger)e;
- (NSString*)stringByAppendingPathComponent:(NSString*)c;
- (BOOL)isEqualToString:(NSString*)s;
- (BOOL)writeToFile:(NSString*)f atomically:(BOOL)a encoding:(NSUInteger)e error:(NSError**)e2;
@property(readonly) NSUInteger length;
@end
@interface NSNumber : NSObject
+ (instancetype)numberWithDouble:(double)d;
+ (instancetype)numberWithInt:(int)i;
+ (instancetype)numberWithUnsignedInt:(unsigned)i;
+ (instancetype)numberWithBool:(BOOL)b;
+ (instancetype)numberWithLong:(long)value;
@property(readonly) BOOL boolValue;
@property(readonly) double doubleValue;
@property(readonly) int intValue;
@property(readonly) unsigned long long unsignedLongLongValue;
@end
@interface NSArray : NSObject
+ (instancetype)arrayWithObjects:(const id[])v count:(NSUInteger)n;
- (id)objectAtIndexedSubscript:(NSUInteger)i;
@property(readonly) NSUInteger count;
@property(readonly) id lastObject;
@end
@interface NSDictionary : NSObject
+ (instancetype)dictionaryWithObjects:(const id[])values forKeys:(const id[])keys count:(NSUInteger)n;
- (id)objectForKeyedSubscript:(id)key;
@end
@interface NSURL : NSObject
+ (NSURL*)fileURLWithPath:(NSString*)path;
@property(readonly) BOOL isFileURL;
@property(readonly) NSString *path;
- (BOOL)setResourceValue:(id)value forKey:(NSString*)key error:(NSError**)error;
@end
@interface NSData : NSObject
- (instancetype)initWithBase64EncodedString:(NSString*)s options:(NSUInteger)o;
- (BOOL)isEqualToData:(NSData*)other;
+ (instancetype)dataWithBytes:(const void*)bytes length:(NSUInteger)n;
+ (instancetype)dataWithContentsOfFile:(NSString*)path;
- (BOOL)writeToFile:(NSString*)path options:(NSUInteger)options error:(NSError**)err;
@property(readonly) const void *bytes;
@property(readonly) NSUInteger length;
@end
@interface NSFileManager : NSObject
+ (instancetype)defaultManager;
- (BOOL)removeItemAtPath:(NSString*)path error:(NSError**)err;
- (BOOL)fileExistsAtPath:(NSString*)path;
- (NSDictionary*)attributesOfItemAtPath:(NSString*)path error:(NSError**)err;
@end
@interface NSUUID:NSObject
+ (instancetype)UUID;
@property(readonly) NSString *UUIDString;
@end
@interface NSPropertyListSerialization : NSObject
+ (id)propertyListWithData:(NSData*)data options:(NSUInteger)opts format:(void*)fmt error:(NSError**)err;
+ (NSData*)dataWithPropertyList:(id)plist format:(NSUInteger)fmt options:(NSUInteger)opts error:(NSError**)err;
@end
@interface NSJSONSerialization : NSObject
+ (NSData*)dataWithJSONObject:(id)obj options:(NSUInteger)opts error:(NSError**)err;
@end
@interface NSBundle : NSObject
+ (instancetype)mainBundle;
@property(readonly) NSString *resourcePath;
@end
@interface NSUserDefaults : NSObject
+ (instancetype)standardUserDefaults;
- (BOOL)boolForKey:(NSString*)key;
- (void)setBool:(BOOL)b forKey:(NSString*)key;
@end
@interface NSProcessInfo : NSObject
+ (instancetype)processInfo;
@property(readonly) double systemUptime;
@end
@interface NSOperationQueue : NSObject
+ (instancetype)mainQueue;
@property NSInteger maxConcurrentOperationCount;
- (void)addOperationWithBlock:(void (^)(void))block;
@end
extern Class NSClassFromString(NSString *name);
@class NSTimer;
@interface NSRunLoop : NSObject
+ (instancetype)mainRunLoop;
- (void)addTimer:(NSTimer*)timer forMode:(NSString*)mode;
@end
extern NSString *const NSRunLoopCommonModes;
@interface NSTimer : NSObject
+ (NSTimer*)timerWithTimeInterval:(double)interval repeats:(BOOL)r block:(void (^)(NSTimer *))b;
@property double tolerance;
+ (NSTimer*)scheduledTimerWithTimeInterval:(double)interval repeats:(BOOL)r block:(void (^)(NSTimer *))b;
@end
extern NSString *NSHomeDirectory(void);
extern NSString *const NSURLIsExcludedFromBackupKey;
extern NSString *const NSFileSize;
#define NSUTF8StringEncoding 4
#define NSPropertyListBinaryFormat_v1_0 200
#define NSDataWritingAtomic 1
#define NSDataWritingFileProtectionComplete 0x10000000
#define NSDataWritingFileProtectionCompleteUntilFirstUserAuthentication 0x40000000
#define errSecItemNotFound -25300
extern const CFTypeRef kCFBooleanTrue;
extern const CFTypeRef kSecClass,kSecClassGenericPassword,kSecAttrService,kSecAttrAccount,kSecReturnData,kSecValueData,kSecAttrAccessible,kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly;
OSStatus SecItemCopyMatching(CFDictionaryRef,CFTypeRef*);
OSStatus SecItemAdd(CFDictionaryRef,CFTypeRef*);
OSStatus SecItemDelete(CFDictionaryRef);
@interface UIScene : NSObject @end
@interface UIWindowScene : UIScene @end
@class UISceneSession, UISceneConnectionOptions;
@interface UIColor : NSObject
+ (instancetype)whiteColor;
@end
@interface UIView : NSObject
@property CGRect frame;
@property(readonly) UIEdgeInsets safeAreaInsets;
@property NSUInteger autoresizingMask;
@property(readonly) CGRect bounds;
@property UIColor *backgroundColor;
- (void)addSubview:(UIView*)v;
@end
@interface UIViewController : NSObject
@property UIView *view;
- (void)viewDidLoad;
- (void)viewDidLayoutSubviews;
- (void)viewSafeAreaInsetsDidChange;
@end
@interface UIWindow : UIView
- (instancetype)initWithWindowScene:(UIWindowScene*)scene;
@property UIViewController *rootViewController;
- (void)makeKeyAndVisible;
@end
typedef NSUInteger UIBackgroundTaskIdentifier;
extern const UIBackgroundTaskIdentifier UIBackgroundTaskInvalid;
@interface UIApplication : NSObject
- (UIBackgroundTaskIdentifier)beginBackgroundTaskWithName:(NSString*)name expirationHandler:(void (^)(void))handler;
- (void)endBackgroundTask:(UIBackgroundTaskIdentifier)identifier;
+ (instancetype)sharedApplication;
@property BOOL idleTimerDisabled;
@end
extern int UIApplicationMain(int,char **,NSString*,NSString*);
@interface WKUserContentController : NSObject
- (void)addScriptMessageHandler:(id<WKScriptMessageHandler>)h name:(NSString*)n;
@end
@interface WKWebViewConfiguration : NSObject
@property WKUserContentController *userContentController;
@property NSString *applicationNameForUserAgent;
@end
@interface WKFrameInfo : NSObject
@property(readonly,getter=isMainFrame) BOOL mainFrame;
@end
@interface NSURLRequest : NSObject
@property(readonly) NSURL *URL;
@end
@interface WKNavigationAction : NSObject
@property(readonly) NSURLRequest *request;
@end
typedef NSInteger WKNavigationActionPolicy;
#define WKNavigationActionPolicyAllow 1
#define WKNavigationActionPolicyCancel 0
@interface WKScriptMessage : NSObject
@property(readonly) id body;
@property(readonly) WKFrameInfo *frameInfo;
@end
#define UIViewAutoresizingFlexibleWidth (1UL<<1)
#define UIViewAutoresizingFlexibleHeight (1UL<<4)
#define UIScrollViewContentInsetAdjustmentNever 2
@interface UIScrollView : UIView
@property NSInteger contentInsetAdjustmentBehavior;
@property UIEdgeInsets contentInset;
@property BOOL bounces,automaticallyAdjustsScrollIndicatorInsets;
@end
@interface WKWebView : UIView
@property(readonly) UIScrollView *scrollView;
@property(weak) id<WKNavigationDelegate> navigationDelegate;
@property(readonly) NSURL *URL;
- (instancetype)initWithFrame:(CGRect)frame configuration:(WKWebViewConfiguration*)cfg;
- (id)loadFileURL:(NSURL*)f allowingReadAccessToURL:(NSURL*)r;
- (void)evaluateJavaScript:(NSString*)script completionHandler:(void (^)(id,NSError*))handler;
@end
@interface CLLocationSourceInformation : NSObject
@property(readonly,getter=isSimulatedBySoftware) BOOL simulatedBySoftware;
@end
@interface CLLocation : NSObject
@property(readonly) CLLocationSourceInformation *sourceInformation;
@end
@interface CLLocationManager : NSObject
@property(weak) id<CLLocationManagerDelegate> delegate;
@property(readonly) int authorizationStatus;
@property double distanceFilter,desiredAccuracy;
@property BOOL allowsBackgroundLocationUpdates,showsBackgroundLocationIndicator,pausesLocationUpdatesAutomatically;
- (void)requestWhenInUseAuthorization;
- (void)startUpdatingLocation;
- (void)stopUpdatingLocation;
@end
