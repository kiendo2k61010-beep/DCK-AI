/* Host test for ring_buffer.h: boundary tests + a two-thread producer/consumer stress test.
 * gcc -std=c11 -O2 -Wall -Wextra -pthread ring_buffer_test.c -o rb_test && ./rb_test
 */
#define RB_SIZE 64u
#define RB_BARRIER() __atomic_thread_fence(__ATOMIC_SEQ_CST) /* host threads may run on different cores */
#include "ring_buffer.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

#define CHECK(cond)                                                         \
    do {                                                                    \
        if (!(cond)) {                                                      \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            exit(1);                                                        \
        }                                                                   \
    } while (0)

#define N_STRESS 20000000u

static ring_buffer_t rb;

static void *producer(void *arg)
{
    (void)arg;
    for (uint32_t i = 0; i < N_STRESS; i++) {
        while (!rb_put(&rb, (uint8_t)(i * 31u))) {
            /* buffer full: spin */
        }
    }
    return NULL;
}

int main(void)
{
    uint8_t b = 0;

    /* boundaries */
    rb_init(&rb);
    CHECK(rb_is_empty(&rb) && !rb_get(&rb, &b));
    for (unsigned i = 0; i < RB_SIZE; i++) CHECK(rb_put(&rb, (uint8_t)i));
    CHECK(rb_is_full(&rb) && rb_count(&rb) == RB_SIZE);
    CHECK(!rb_put(&rb, 0xAA)); /* overflow is rejected */
    for (unsigned i = 0; i < RB_SIZE; i++) CHECK(rb_get(&rb, &b) && b == (uint8_t)i);
    CHECK(rb_is_empty(&rb));

    /* index wrap-around of the free-running counters */
    rb.head = rb.tail = (RB_INDEX_T)(~(RB_INDEX_T)0 - 3u);
    for (unsigned i = 0; i < 10; i++) CHECK(rb_put(&rb, (uint8_t)(100 + i)));
    CHECK(rb_count(&rb) == 10);
    for (unsigned i = 0; i < 10; i++) CHECK(rb_get(&rb, &b) && b == (uint8_t)(100 + i));
    CHECK(rb_is_empty(&rb));

    /* concurrent stress: order and content must be preserved */
    rb_init(&rb);
    pthread_t t;
    CHECK(pthread_create(&t, NULL, producer, NULL) == 0);
    for (uint32_t i = 0; i < N_STRESS; i++) {
        while (!rb_get(&rb, &b)) {
            /* empty: spin */
        }
        if (b != (uint8_t)(i * 31u)) {
            fprintf(stderr, "FAIL: item %u got %u expected %u\n", i, b, (uint8_t)(i * 31u));
            return 1;
        }
    }
    CHECK(pthread_join(t, NULL) == 0);

    printf("PASS: boundary, wrap-around and %u-item concurrent stress tests\n", N_STRESS);
    return 0;
}
