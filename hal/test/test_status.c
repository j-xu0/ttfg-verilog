/* SPDX-License-Identifier: Apache-2.0 */
#include <stdio.h>
#include "tinystep.h"

static int failures, transfers, waits, spi_error, wait_error;
static uint16_t response, tx_last;
static bool change_on_wait;
static uint16_t wait_response;
static int wait_spi_error;
#define CHECK(c) do { if (!(c)) { printf("FAIL %d: %s\n", __LINE__, #c); ++failures; } } while (0)

/* A scripted wire seam tests decoding independently of the host chip model. */
int tinystep_platform_xfer16(tinystep_platform_spi *spi, uint16_t tx, uint16_t *rx) {
    (void)spi;
    ++transfers;
    tx_last = tx;
    if (rx) *rx = response;
    return spi_error;
}
int tinystep_platform_register_isr(tinystep_platform_isr_init *ctx, tinystep *ts, tinystep_isr isr) {
    (void)ctx; (void)ts; (void)isr; return 0;
}
int tinystep_platform_write_gpio(tinystep_platform_gpio *ctx, bool value) {
    (void)ctx; (void)value; return 0;
}
int tinystep_platform_post_event(tinystep_platform_event *ctx) { (void)ctx; return 0; }
int tinystep_platform_wait_event(tinystep_platform_event *ctx) {
    (void)ctx; ++waits;
    if (change_on_wait) { response = wait_response; spi_error = wait_spi_error; }
    return wait_error;
}

int main(void) {
    /* The scripted seam never dereferences opaque handles. */
    int handle;
    tinystep dev = tinystep_init((tinystep_platform_spi *)&handle,
        (tinystep_platform_isr_init *)&handle, (tinystep_platform_gpio *)&handle,
        (tinystep_platform_event *)&handle, TINYSTEP_ACCEL_977);
    int err = 99;
    response = 0x4000;
    CHECK(tinystep_config(&dev) == TINYSTEP_ERROR_BUSY);
    CHECK(!dev.is_configured && transfers == 1);
    response = 0xFFFF;
    CHECK(tinystep_config(&dev) == TINYSTEP_ERROR_INVALID_STATUS);
    CHECK(!dev.is_configured);
    response = 3; /* Config intentionally acknowledges old faults. */
    CHECK(tinystep_config(&dev) == 0);

    const struct { uint16_t word; tinystep_status status; } cases[] = {
        {0, TINYSTEP_STATUS_IDLE}, {0x4000, TINYSTEP_STATUS_BUSY},
        {0x2000, TINYSTEP_STATUS_DONE}, {0x6000, TINYSTEP_STATUS_BUSY},
        {1, TINYSTEP_STATUS_ENCODER_FAULT}, {2, TINYSTEP_STATUS_RANGE_FAULT},
        {3, TINYSTEP_STATUS_RANGE_FAULT}, {0x6001, TINYSTEP_STATUS_ENCODER_FAULT},
        {0x6002, TINYSTEP_STATUS_RANGE_FAULT}, {0x1000, TINYSTEP_STATUS_INVALID},
        {0xFFFF, TINYSTEP_STATUS_INVALID}
    };
    for (unsigned i = 0; i < sizeof(cases)/sizeof(cases[0]); ++i) {
        response = cases[i].word;
        CHECK(tinystep_async_move_status(&dev, &err) == cases[i].status);
        CHECK(err == 0 && tx_last == 0);
    }

    response = 0x4000;
    CHECK(tinystep_async_move_start(&dev, 20, &err) == TINYSTEP_RESULT_BUSY);
    response = 1;
    CHECK(tinystep_async_move_start(&dev, 20, &err) == TINYSTEP_RESULT_ENCODER_FAULT);
    response = 2;
    CHECK(tinystep_async_move_start(&dev, 20, &err) == TINYSTEP_RESULT_RANGE_FAULT);
    response = 0xFFFF;
    CHECK(tinystep_async_move_start(&dev, 20, &err) == TINYSTEP_RESULT_INVALID_STATUS);
    response = 0;
    err = 99;
    CHECK(tinystep_async_move_start(&dev, 4096, &err) == TINYSTEP_RESULT_BAD_ARG);
    CHECK(err == 0);

    spi_error = -7;
    response = 0x2000; /* Even DONE is unusable when the transfer fails. */
    int before = transfers;
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_PLATFORM_ERR);
    CHECK(err == -7 && transfers == before + 1);
    spi_error = 7;
    before = transfers;
    CHECK(tinystep_async_move_start(&dev, 0, &err) == TINYSTEP_RESULT_PLATFORM_ERR);
    CHECK(err == 7 && transfers == before + 3);
    before = transfers;
    CHECK(tinystep_async_move_status(&dev, &err) == TINYSTEP_STATUS_PLATFORM_ERR);
    CHECK(err == 7 && transfers == before + 3);
    spi_error = 0;

    response = 0;
    before = transfers; waits = 0;
    CHECK(tinystep_move(&dev, 0, 0, &err) == TINYSTEP_RESULT_TIMEOUT);
    CHECK(transfers == before + 1 && waits == 0 && err == 0);
    before = transfers; waits = 0; wait_error = 1;
    CHECK(tinystep_move(&dev, 0, 3, &err) == TINYSTEP_RESULT_TIMEOUT);
    CHECK(transfers == before + 4 && waits == 3 && err == 0);
    /* Missed edge: still read AT_TARGET after the bounded wait expires. */
    response = 0; change_on_wait = true; wait_response = 0x2000;
    CHECK(tinystep_move(&dev, 0, 3, &err) == TINYSTEP_RESULT_OK);
    CHECK(err == 0);
    /* Full unsigned budget is valid; completion still returns on the first poll. */
    response = 0;
    CHECK(tinystep_move(&dev, 0, UINT32_MAX, &err) == TINYSTEP_RESULT_OK);
    wait_error = -8;
    CHECK(tinystep_move(&dev, 0, 3, &err) == TINYSTEP_RESULT_PLATFORM_ERR);
    CHECK(err == -8);
    /* Outcomes arriving after the command's successful write snapshot. */
    wait_error = 0;
    const struct { uint16_t word; tinystep_result result; } outcomes[] = {
        {0x2000, TINYSTEP_RESULT_OK}, {1, TINYSTEP_RESULT_ENCODER_FAULT},
        {2, TINYSTEP_RESULT_RANGE_FAULT}, {0xFFFF, TINYSTEP_RESULT_INVALID_STATUS},
        {0x4000, TINYSTEP_RESULT_TIMEOUT}, {0, TINYSTEP_RESULT_TIMEOUT}
    };
    for (unsigned i = 0; i < sizeof(outcomes)/sizeof(outcomes[0]); ++i) {
        response = 0;
        wait_response = outcomes[i].word;
        CHECK(tinystep_move(&dev, 10, 1, &err) == outcomes[i].result);
        CHECK(err == 0);
    }
    response = 0; wait_response = 0x2000; wait_spi_error = -9;
    CHECK(tinystep_move(&dev, 10, 1, &err) == TINYSTEP_RESULT_PLATFORM_ERR);
    CHECK(err == -9);
    if (!failures) puts("ok: status and error paths");
    return failures ? 1 : 0;
}
