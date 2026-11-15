/*
 * Single-producer / single-consumer byte ring buffer.
 *
 * Safe between ONE interrupt handler and the main loop (or two RTOS tasks) without
 * disabling interrupts: the producer only writes `head`, the consumer only writes `tail`.
 *
 * Requirements
 *  - RB_SIZE is a power of two and <= half the range of RB_INDEX_T + 1
 *    (indices are free-running counters; count = head - tail).
 *  - RB_INDEX_T must be read/written atomically on the target:
 *      8-bit AVR  -> uint8_t  (RB_SIZE <= 128)
 *      32-bit MCU -> uint32_t (default)
 *  - Single core: the default compiler barrier is enough.
 *    Multi-core (ESP32 dual-core, RP2040, host threads): define RB_BARRIER() as a real
 *    memory fence, e.g. __atomic_thread_fence(__ATOMIC_SEQ_CST) or __DMB().
 *
 * Host test: gcc -std=c11 -O2 -Wall -Wextra -pthread ring_buffer_test.c -o rb_test && ./rb_test
 */
#ifndef RING_BUFFER_H
#define RING_BUFFER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifndef RB_SIZE
#define RB_SIZE 256u
#endif

#ifndef RB_INDEX_T
#define RB_INDEX_T uint32_t
#endif

#ifndef RB_BARRIER
#define RB_BARRIER() __asm__ volatile("" ::: "memory")
#endif

_Static_assert((RB_SIZE & (RB_SIZE - 1u)) == 0u, "RB_SIZE must be a power of two");
_Static_assert(RB_SIZE <= ((RB_INDEX_T)~(RB_INDEX_T)0 / 2u + 1u), "RB_SIZE too large for RB_INDEX_T");

typedef struct {
    uint8_t data[RB_SIZE];
    volatile RB_INDEX_T head; /* next write position, written only by the producer */
    volatile RB_INDEX_T tail; /* next read position, written only by the consumer  */
} ring_buffer_t;

static inline void rb_init(ring_buffer_t *rb)
{
    rb->head = 0u;
    rb->tail = 0u;
}

static inline size_t rb_count(const ring_buffer_t *rb)
{
    return (RB_INDEX_T)(rb->head - rb->tail);
}

static inline bool rb_is_empty(const ring_buffer_t *rb) { return rb->head == rb->tail; }
static inline bool rb_is_full(const ring_buffer_t *rb)  { return rb_count(rb) == RB_SIZE; }

/* Producer side (e.g. UART RX interrupt). Returns false and drops the byte when full;
 * the caller should count overflows so they are visible during debugging. */
static inline bool rb_put(ring_buffer_t *rb, uint8_t byte)
{
    RB_INDEX_T head = rb->head;
    if ((RB_INDEX_T)(head - rb->tail) == RB_SIZE) {
        return false;
    }
    rb->data[head & (RB_SIZE - 1u)] = byte;
    RB_BARRIER(); /* publish the data before the index */
    rb->head = (RB_INDEX_T)(head + 1u);
    return true;
}

/* Consumer side (e.g. main loop). Returns false when empty. */
static inline bool rb_get(ring_buffer_t *rb, uint8_t *out)
{
    RB_INDEX_T tail = rb->tail;
    if (rb->head == tail) {
        return false;
    }
    RB_BARRIER(); /* read the index before the data */
    *out = rb->data[tail & (RB_SIZE - 1u)];
    RB_BARRIER(); /* finish reading before releasing the slot */
    rb->tail = (RB_INDEX_T)(tail + 1u);
    return true;
}

#endif /* RING_BUFFER_H */
