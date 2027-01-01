// Sends what the Mac is playing to cc-notch, as 16-bit mono at 8000 Hz, over the socket named by the first argument.
// It's an app of its own because macOS gives permission to hear other apps only to a bundle that says why. Ends when cc-notch hangs up.
#import <Foundation/Foundation.h>
#import <CoreAudio/CoreAudio.h>
#import <CoreAudio/AudioHardwareTapping.h>
#import <CoreAudio/CATapDescription.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

static void check(OSStatus s, const char *what) { if (s != noErr) { NSLog(@"cc-notch listener: %s failed (%d)", what, (int)s); exit(1); } }

int main(int argc, const char *argv[]) { @autoreleasepool {
    struct sockaddr_un to = { .sun_family = AF_UNIX };
    if (argc < 2 || strlen(argv[1]) >= sizeof to.sun_path) return 2;
    strcpy(to.sun_path, argv[1]); signal(SIGPIPE, SIG_IGN);
    int line = socket(AF_UNIX, SOCK_STREAM, 0);
    if (line < 0 || connect(line, (struct sockaddr *)&to, sizeof to) != 0) return 3;

    CATapDescription *all = [[CATapDescription alloc] initStereoGlobalTapButExcludeProcesses:@[]];
    [all setName:@"cc-notch"]; [all setPrivate:YES]; [all setMuteBehavior:CATapUnmuted];
    AudioObjectID tap = kAudioObjectUnknown, device = kAudioObjectUnknown;
    check(AudioHardwareCreateProcessTap(all, &tap), "tap");

    AudioStreamBasicDescription form = {0}; UInt32 size = sizeof form;
    AudioObjectPropertyAddress at = { kAudioTapPropertyFormat, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain };
    check(AudioObjectGetPropertyData(tap, &at, 0, NULL, &size, &form), "format");

    NSDictionary *plan = @{ @kAudioAggregateDeviceNameKey: @"cc-notch", @kAudioAggregateDeviceUIDKey: NSUUID.UUID.UUIDString, @kAudioAggregateDeviceIsPrivateKey: @YES,
                            @kAudioAggregateDeviceTapListKey: @[@{ @kAudioSubTapUIDKey: all.UUID.UUIDString, @kAudioSubTapDriftCompensationKey: @YES }] };
    check(AudioHardwareCreateAggregateDevice((__bridge CFDictionaryRef)plan, &device), "device");

    dispatch_queue_t queue = dispatch_queue_create("sound", DISPATCH_QUEUE_SERIAL);
    __block double phase = 0, sum = 0; __block int count = 0;
    double rate = form.mSampleRate > 8000 ? form.mSampleRate : 48000;
    AudioDeviceIOProcID proc = NULL;
    check(AudioDeviceCreateIOProcIDWithBlock(&proc, device, queue, ^(const AudioTimeStamp *now, const AudioBufferList *got, const AudioTimeStamp *inTime, AudioBufferList *sent, const AudioTimeStamp *outTime) {
        if (!got || got->mNumberBuffers < 1 || !got->mBuffers[0].mData) return;
        const float *data = got->mBuffers[0].mData; UInt32 wide = MAX(got->mBuffers[0].mNumberChannels, 1u), frames = got->mBuffers[0].mDataByteSize / sizeof(float) / wide;
        int16_t small[512]; int n = 0;
        for (UInt32 f = 0; f < frames; f++) {  // averages each run of samples into one
            for (UInt32 c = 0; c < wide; c++) sum += data[f * wide + c] / wide;
            count++; phase += 8000;
            if (phase < rate) continue;
            phase -= rate; small[n++] = (int16_t)(MAX(-1, MIN(1, sum / count)) * 32767); sum = 0; count = 0;
            if (n == 512 || f == frames - 1) { if (write(line, small, n * 2) < 0) exit(0); n = 0; }
        }
        if (n && write(line, small, n * 2) < 0) exit(0);
    }), "listening");
    // New headphones or speakers: end, and cc-notch starts a fresh one
    AudioObjectPropertyAddress speakers = { kAudioHardwarePropertyDefaultOutputDevice, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain };
    AudioObjectAddPropertyListenerBlock(kAudioObjectSystemObject, &speakers, queue, ^(UInt32 n, const AudioObjectPropertyAddress *which) { exit(0); });
    check(AudioDeviceStart(device, proc), "start"); // macOS asks for permission here; until then it's all silence

    char c; while (read(line, &c, 1) > 0) {}
    AudioDeviceStop(device, proc); AudioDeviceDestroyIOProcID(device, proc); AudioHardwareDestroyAggregateDevice(device); AudioHardwareDestroyProcessTap(tap);
} return 0; }
