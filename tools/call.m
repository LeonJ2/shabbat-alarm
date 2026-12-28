// A phone call for the simulated iPhone, which has none: loaded into every process, it acts only in Safari's sound process.
// notify "test.call.begin": the sound session is interrupted, and refuses to start again unless it shares with others.
// notify "test.call.end": the call is over, and the app is told so, like on a real phone.
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <objc/message.h>
#import <notify.h>
#import <dlfcn.h>
typedef BOOL (*Set)(id, SEL, BOOL, NSUInteger, NSError **);
static Set old; static BOOL busy = NO, was = NO, active = NO; static NSUInteger refused = 0;
static id session(void) { return ((id (*)(id, SEL))objc_msgSend)(objc_getClass("AVAudioSession"), sel_registerName("sharedInstance")); }
static NSString *kind(id s) { return ((NSString *(*)(id, SEL))objc_msgSend)(s, sel_registerName("category")); }
static BOOL shares(id s) { NSUInteger o = ((NSUInteger (*)(id, SEL))objc_msgSend)(s, sel_registerName("categoryOptions")); return [kind(s) hasSuffix:@"Ambient"] || (o & 1); }
static BOOL set(id s, SEL c, BOOL on, NSUInteger o, NSError **e) {
    if (on && busy && !shares(s)) { refused++; NSLog(@"CALL refuses the sound (%lu) %@", (unsigned long)refused, kind(s)); if (e) *e = [NSError errorWithDomain:NSOSStatusErrorDomain code:561017449 userInfo:nil]; return NO; }
    BOOL ok = old(s, c, on, o, e); if (ok) active = on; NSLog(@"CALL session active=%d %@ ok=%d", on, kind(s), ok); return ok;
}
static void tell(NSUInteger type) {
    NSDictionary *i = type ? @{ @"AVAudioSessionInterruptionTypeKey": @1 } : @{ @"AVAudioSessionInterruptionTypeKey": @0, @"AVAudioSessionInterruptionOptionKey": @1 };
    [NSNotificationCenter.defaultCenter postNotificationName:@"AVAudioSessionInterruptionNotification" object:session() userInfo:i];
}
__attribute__((constructor)) static void begin(void) {
    NSString *me = NSProcessInfo.processInfo.processName; if (![me containsString:@"WebKit.GPU"]) return;
    dlopen("/System/Library/Frameworks/AVFAudio.framework/AVFAudio", RTLD_NOW); dlopen("/System/Library/Frameworks/AVFoundation.framework/AVFoundation", RTLD_NOW);
    Method m = class_getInstanceMethod(objc_getClass("AVAudioSession"), sel_registerName("setActive:withOptions:error:"));
    NSLog(@"CALL is loaded in %@ method=%d", me, m != NULL); if (!m) return;
    old = (Set)method_setImplementation(m, (IMP)set); int t;
    notify_register_dispatch("test.call.begin", &t, dispatch_get_main_queue(), ^(int x) { if (busy) return; busy = YES; was = active && !shares(session()); NSLog(@"CALL begins, took the sound=%d %@", was, kind(session())); if (was) tell(1); });
    notify_register_dispatch("test.call.end", &t, dispatch_get_main_queue(), ^(int x) { if (!busy) return; busy = NO; NSLog(@"CALL is over, tells the app=%d", was); if (was) tell(0); });
}
