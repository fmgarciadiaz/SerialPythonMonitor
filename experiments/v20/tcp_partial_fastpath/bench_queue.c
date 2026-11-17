#define _GNU_SOURCE
#define _DARWIN_C_SOURCE
#include <sys/socket.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include <stdio.h>
#include <time.h>
#ifndef QUEUE_HEADER
#define QUEUE_HEADER "frame_send_queue.h"
#endif
#include QUEUE_HEADER
static volatile uint64_t checksum;
__attribute__((noinline)) static ssize_t sink(int fd,const void *data,size_t size,int flags) {
    (void)fd;(void)flags;const uint8_t *p=data;checksum+=p[0]+p[size-1];return (ssize_t)size;
}
static double now(void) {struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(void) {
    struct ScopeSendQueue q;uint8_t frame[992];memset(frame,42,sizeof frame);scope_send_reset(&q);
    for(unsigned round=0;round<5;round++) {
        double start=now();
        for(unsigned i=0;i<1000000;i++)if(scope_send_frame(&q,0,frame,sink)!=0)return 1;
        printf("round=%u ns_per_frame=%.3f checksum=%llu\n",round,(now()-start)*1e3,(unsigned long long)checksum);
    }
    return 0;
}
