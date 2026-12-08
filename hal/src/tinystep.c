/* SPDX-License-Identifier: Apache-2.0 */

#include <stddef.h>
#include <stdint.h>

#include "tinystep.h"
#include "tinystep_assert.h"

/****** PRIVATE CONSTANTS *******/
#define TINYSTEP_PLATFORM_ATTEMPTS 3

/****** PRIVATE FUNCTIONS ********/
/* Snapshot layout in src/stepper_spi.v; all other bits are reserved zero. */
#define STATUS_BUSY       0x4000u
#define STATUS_AT_TARGET  0x2000u
#define STATUS_RANGE      0x0002u
#define STATUS_ENCODER    0x0001u
#define STATUS_MASK       0x6003u

static int tinystep_xfer(tinystep *ts, uint16_t tx, uint16_t *rx) {
  int error;
  unsigned attempts = TINYSTEP_PLATFORM_ATTEMPTS;
  do {
    error = tinystep_platform_xfer16(ts->spi, tx, rx);
  } while (error > 0 && --attempts > 0);
  return error;
}

static tinystep_status tinystep_decode_status(uint16_t rx) {
  if (rx & ~STATUS_MASK) return TINYSTEP_STATUS_INVALID;
  if (rx & STATUS_RANGE) return TINYSTEP_STATUS_RANGE_FAULT;
  if (rx & STATUS_ENCODER) return TINYSTEP_STATUS_ENCODER_FAULT;
  if (rx & STATUS_BUSY) return TINYSTEP_STATUS_BUSY;
  if (rx & STATUS_AT_TARGET) return TINYSTEP_STATUS_DONE;
  return TINYSTEP_STATUS_IDLE;
}

static void tinystep_isr_callback(tinystep *ts) {
  // Explicitly don't assert in the ISR.

  if (ts != NULL && ts->is_configured)
    tinystep_platform_post_event(ts->event);
}

static int tinystep_set_enable(tinystep *ts, bool value) {
  TINYSTEP_ASSERT(ts != NULL);
  TINYSTEP_ASSERT(ts -> is_configured);

  uint32_t retry_budget = TINYSTEP_PLATFORM_ATTEMPTS;
  int result = 0;
  do {
    result = tinystep_platform_write_gpio(ts->motor_enable, value);
  } while (result > 0 && (--retry_budget) > 0);

  return result;
}

static bool tinystep_accel_is_valid(tinystep_accel max_accel) {
  return max_accel == TINYSTEP_ACCEL_488
    || max_accel == TINYSTEP_ACCEL_977
    || max_accel == TINYSTEP_ACCEL_1953
    || max_accel == TINYSTEP_ACCEL_4883
    || max_accel == TINYSTEP_ACCEL_9766
    || max_accel == TINYSTEP_ACCEL_20020
    || max_accel == TINYSTEP_ACCEL_49805
    || max_accel == TINYSTEP_ACCEL_100098;
}

/****** PUBLIC FUNCTIONS ********/

tinystep tinystep_init(
  tinystep_platform_spi *spi,
  tinystep_platform_isr_init *isr_init,
  tinystep_platform_gpio *motor_enable,
  tinystep_platform_event *event,
  tinystep_accel max_accel
) {
  TINYSTEP_ASSERT(spi != NULL);
  TINYSTEP_ASSERT(isr_init != NULL);
  TINYSTEP_ASSERT(motor_enable != NULL);
  TINYSTEP_ASSERT(event != NULL);
  TINYSTEP_ASSERT(tinystep_accel_is_valid(max_accel));

  return (tinystep) {
    .spi = spi,
    .isr_init = isr_init,
    .motor_enable = motor_enable,
    .event = event,
    .max_accel = max_accel,
    .is_configured = false
  };
}

int tinystep_config(tinystep *ts) {
  TINYSTEP_ASSERT(ts != NULL);

  if (ts->is_configured) return 0;

  // The write's own snapshot is the RTL acceptance verdict. Never acknowledge
  // faults until we know PLAN was accepted; a BUSY write has no side effects.
  uint16_t rx = 0;
  uint16_t tx = 0xC000u | (ts->max_accel & 0x7u);
  int result = tinystep_xfer(ts, tx, &rx);
  if (result != 0) return result;
  if (tinystep_decode_status(rx) == TINYSTEP_STATUS_INVALID)
    return TINYSTEP_ERROR_INVALID_STATUS;
  if (rx & STATUS_BUSY) return TINYSTEP_ERROR_BUSY;

  // Complete reads acknowledge sticky faults and INT. The returned snapshot
  // predates that acknowledgement, so pre-existing faults are expected here.
  result = tinystep_xfer(ts, 0, &rx);
  if (result != 0) return result;
  if (tinystep_decode_status(rx) == TINYSTEP_STATUS_INVALID)
    return TINYSTEP_ERROR_INVALID_STATUS;

  // Register interrupt
  uint32_t retry_budget = TINYSTEP_PLATFORM_ATTEMPTS;
  do {
    result = tinystep_platform_register_isr(ts->isr_init, ts, tinystep_isr_callback);
  } while (result > 0 && (--retry_budget) > 0);

  if (result == 0) ts->is_configured = true;

  return result;
}

int tinystep_enable(tinystep *ts) {
  TINYSTEP_ASSERT(ts != NULL);
  TINYSTEP_ASSERT(ts -> is_configured);

  return tinystep_set_enable(ts, true);
}

int tinystep_disable(tinystep *ts) {
  TINYSTEP_ASSERT(ts != NULL);

  return tinystep_set_enable(ts, false);
}

tinystep_result tinystep_async_move_start(
  tinystep *ts,
  int32_t pos,
  int *platform_error
) {
  TINYSTEP_ASSERT(ts != NULL);
  TINYSTEP_ASSERT(platform_error != NULL);
  TINYSTEP_ASSERT(ts -> is_configured);
  *platform_error = 0;
  if (pos > TINYSTEP_MAX_POS || pos < TINYSTEP_MIN_POS) return TINYSTEP_RESULT_BAD_ARG;

  uint16_t tx = 0x8000u | (pos & 0x1FFFu);
  uint16_t rx = 0;
  *platform_error = tinystep_xfer(ts, tx, &rx);
  if (*platform_error != 0) return TINYSTEP_RESULT_PLATFORM_ERR;
  if (tinystep_decode_status(rx) == TINYSTEP_STATUS_INVALID)
    return TINYSTEP_RESULT_INVALID_STATUS;
  // BUSY means this command was dropped; do not silently wait on an old move.
  if (rx & STATUS_BUSY) return TINYSTEP_RESULT_BUSY;
  if (rx & STATUS_RANGE) return TINYSTEP_RESULT_RANGE_FAULT;
  if (rx & STATUS_ENCODER) return TINYSTEP_RESULT_ENCODER_FAULT;
  return TINYSTEP_RESULT_OK;
}

tinystep_status tinystep_async_move_status(
  tinystep *ts,
  int *platform_error
) {
  TINYSTEP_ASSERT(ts != NULL);
  TINYSTEP_ASSERT(platform_error != NULL);
  TINYSTEP_ASSERT(ts -> is_configured);

  uint16_t rx = 0;
  *platform_error = tinystep_xfer(ts, 0, &rx);
  if (*platform_error != 0) return TINYSTEP_STATUS_PLATFORM_ERR;
  return tinystep_decode_status(rx);
}

tinystep_result tinystep_move(
  tinystep *ts,
  int32_t pos,
  uint32_t max_polls,
  int *platform_error
) {
  TINYSTEP_ASSERT(ts != NULL);
  TINYSTEP_ASSERT(platform_error != NULL);
  TINYSTEP_ASSERT(ts -> is_configured);

  tinystep_result result = tinystep_async_move_start(ts, pos, platform_error);
  if (result != TINYSTEP_RESULT_OK)  return result;

  for (uint32_t poll = 0; poll < max_polls; ++poll) {
    // Events are hints, not proof of completion. Poll even when no edge was
    // observed: events coalesce and registration can miss an already-high INT.
    *platform_error = tinystep_platform_wait_event(ts->event);
    if (*platform_error < 0) return TINYSTEP_RESULT_PLATFORM_ERR;
    tinystep_status status = tinystep_async_move_status(ts, platform_error);
    switch (status) {
      case TINYSTEP_STATUS_DONE: return TINYSTEP_RESULT_OK;
      case TINYSTEP_STATUS_ENCODER_FAULT: return TINYSTEP_RESULT_ENCODER_FAULT;
      case TINYSTEP_STATUS_RANGE_FAULT: return TINYSTEP_RESULT_RANGE_FAULT;
      case TINYSTEP_STATUS_PLATFORM_ERR: return TINYSTEP_RESULT_PLATFORM_ERR;
      case TINYSTEP_STATUS_INVALID: return TINYSTEP_RESULT_INVALID_STATUS;
      case TINYSTEP_STATUS_BUSY:
      case TINYSTEP_STATUS_IDLE: break;
      default:
        TINYSTEP_ASSERT(false);
        return TINYSTEP_RESULT_INVALID_STATUS;
    }
  }
  return TINYSTEP_RESULT_TIMEOUT;
}
