#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
typedef enum {
    UNDETERMINED, PAIR_TCP, SERVICE_TCP, PAIR_REJECTED, SYSTEM_CHANNEL,
    DEV_DISCOVERY, BAD_ADDRESS, IO_ERROR, NO_ROUTE, PAIR_PROTOCOL
} LinkStep;
typedef struct {
    LinkStep step;
    int osError,subCode,tcpFlags,profile,availability,network;
    unsigned endpoint;
} LinkReport;
typedef struct {
    struct AdapterHandle *adapter;
    struct RsdHandshakeHandle *handshake;
    struct RemoteServerHandle *server;
    struct LocationSimulationHandle *location;
    int code;
    LinkReport report;
} Device;
typedef struct { const void *ptr; size_t n; } Buffer;
typedef struct { Buffer image, trust, manifest; uint64_t chip; } DeveloperImage;
typedef enum { OK, INVALID_PAIR, LOCAL_LINK, IMAGE_SERVICE, MOUNT, DVT, SIM_SERVICE, BAD_POINT, SEND, CLEAR, NO_PROFILE, BIND_FAILED, INACTIVE_LINK, KEY_READ, PAIR_FORMAT } Result;
Result connectPhone(Device *, Buffer record, unsigned port, const DeveloperImage *);
void closePhone(Device *);
bool validateRecord(Buffer);
Result position(Device *, double lat, double lng, bool clear);
typedef struct { double lat, lng, meters; } Point;
double prepareRoute(Point *p, size_t n);
Point sample(const Point *p, size_t n, double meters);
bool validPoint(double lat, double lng);
