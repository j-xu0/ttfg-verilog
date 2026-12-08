/* SPDX-License-Identifier: Apache-2.0 */
#include <stdio.h>

#include "tinystep.h"
#include "tinystep_platform_host.h"

static int failures;

#define CHECK(cond)                                                    \
    do {                                                               \
        if (!(cond)) {                                                 \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);     \
            failures++;                                                \
        }                                                              \
    } while (0)

/* {1'b1, addr[1:0], payload[12:0]} */
#define WRITE(addr, payload) \
    (uint16_t)(0x8000u | ((uint16_t)(addr) << 13) | ((uint16_t)(payload) & 0x1FFFu))

static void make(tinystep *dev) {
    tinystep_host_reset();
    *dev = tinystep_init(tinystep_host_spi(),
                                 tinystep_host_isr_init(),
                                 tinystep_host_enable(),
                                 tinystep_host_event(),
                                 TINYSTEP_ACCEL_977);
    CHECK(tinystep_config(dev) == 0);
}

int main(void) {
    int err = 0;
    int frames;

    /* Out of range is rejected before any frame is sent. */
    tinystep dev;
    make(&dev);
    frames = tinystep_host_transfers();

    CHECK(tinystep_async_move_start(&dev, TINYSTEP_MAX_POS + 1, &err) == TINYSTEP_RESULT_BAD_ARG);
    CHECK(tinystep_async_move_start(&dev, TINYSTEP_MIN_POS - 1, &err) == TINYSTEP_RESULT_BAD_ARG);
    CHECK(tinystep_host_transfers() == frames);

    /* Both limits encode as signed 13-bit. */
    CHECK(tinystep_async_move_start(&dev, TINYSTEP_MAX_POS, &err) == TINYSTEP_RESULT_OK);
    CHECK(tinystep_host_tx_at(frames) == WRITE(0, TINYSTEP_MAX_POS));
    CHECK(tinystep_host_target() == TINYSTEP_MAX_POS);

    CHECK(tinystep_async_move_start(&dev, TINYSTEP_MIN_POS, &err) == TINYSTEP_RESULT_OK);
    CHECK(tinystep_host_tx_at(frames + 1) == WRITE(0, TINYSTEP_MIN_POS));
    CHECK(tinystep_host_target() == TINYSTEP_MIN_POS);

    /* Enable launches the target queued while disabled. BUSY rejects writes. */
    CHECK(!tinystep_host_enable_level());
    CHECK(tinystep_enable(&dev) == 0);
    CHECK(tinystep_host_enable_level());

    CHECK(tinystep_async_move_start(&dev, 32, &err) == TINYSTEP_RESULT_BUSY);
    CHECK(tinystep_host_target() == TINYSTEP_MIN_POS);
    tinystep other = tinystep_init(tinystep_host_spi(), tinystep_host_isr_init(),
        tinystep_host_enable(), tinystep_host_event(), TINYSTEP_ACCEL_4883);
    CHECK(tinystep_config(&other) == TINYSTEP_ERROR_BUSY);
    CHECK(!other.is_configured);
    CHECK(tinystep_host_plan() == TINYSTEP_ACCEL_977);
    CHECK(tinystep_host_busy());
    CHECK(tinystep_disable(&dev) == 0);
    CHECK(!tinystep_host_enable_level());
    CHECK(!tinystep_host_busy());

    /* A stalled chip never signals, so the poll budget runs out. */
    make(&dev);
    CHECK(tinystep_enable(&dev) == 0);
    tinystep_host_set_stall(true);
    CHECK(tinystep_move(&dev, 64, 4, &err) == TINYSTEP_RESULT_TIMEOUT);
    CHECK(tinystep_host_busy());

    CHECK(err == 0);

    /* A real completion requires AT_TARGET, not simply !BUSY. */
    make(&dev);
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_IDLE);
    CHECK(tinystep_enable(&dev) == 0);
    CHECK(tinystep_move(&dev, 12, 8, &err) == TINYSTEP_RESULT_OK);
    CHECK(tinystep_host_position() == 12);
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_DONE);
    CHECK(tinystep_disable(&dev) == 0);
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_IDLE);

    /* Reads return the latched fault before acknowledging it. Writes do not ack. */
    tinystep_host_inject_fault(false, true);
    CHECK(tinystep_async_move_start(&dev, 10, &err) == TINYSTEP_RESULT_ENCODER_FAULT);
    CHECK(tinystep_host_fault_latched());
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_ENCODER_FAULT);
    CHECK(!tinystep_host_fault_latched());
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_IDLE);
    tinystep_host_inject_fault(true, false);
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_RANGE_FAULT);
    CHECK(!tinystep_host_fault_latched());
    tinystep_host_inject_fault(true, true);
    CHECK(tinystep_async_move_start(&dev, 10, &err) == TINYSTEP_RESULT_RANGE_FAULT);
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_RANGE_FAULT);

    if (failures == 0) printf("ok: move command\n");
    return failures == 0 ? 0 : 1;
}
