#pragma once
#include <stdint.h>
typedef struct {int status; unsigned port;} ServiceResult;
// status 1 means a result, 0 no local result, negative means an API error.
ServiceResult pairingService(void);

