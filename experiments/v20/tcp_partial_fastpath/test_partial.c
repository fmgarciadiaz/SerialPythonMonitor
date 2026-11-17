#include <sys/socket.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include <assert.h>
#include "frame_send_queue.h"
static unsigned calls,mode;
static size_t used;
static uint8_t seen[4096];
static ssize_t sender(int fd,const void *data,size_t n,int flags) {
    (void)fd;(void)flags;++calls;
    if(mode==1){errno=EAGAIN;return -1;}
    if(mode==2){errno=EINTR;return -1;}
    if(mode==3){errno=EPIPE;return -1;}
    if(mode==4)return 0;
    if(mode==5 && calls==1)n=576;
    else if(mode==5){errno=EAGAIN;return -1;}
    memcpy(seen+used,data,n);used+=n;return (ssize_t)n;
}
int main(void) {
    struct ScopeSendQueue q;uint8_t a[992],b[992],c[992];
    memset(a,0x11,sizeof a);memset(b,0x22,sizeof b);memset(c,0x33,sizeof c);
    scope_send_reset(&q);mode=0;calls=0;
    assert(scope_send_frame(&q,0,a,sender)==0 && q.count==0 && calls==1);
    used=0;calls=0;mode=5;
    assert(scope_send_frame(&q,0,a,sender)==0 && calls==2 && q.count==1 && q.offset==576);
    memset(a,0xee,sizeof a); // No retained pointers into the caller's buffer.
    calls=0;mode=0;
    assert(scope_send_frame(&q,0,b,sender)==0 && calls==2 && !q.count);
    assert(used==1984);
    for(unsigned j=0;j<992;j++)assert(seen[j]==0x11 && seen[992+j]==0x22);
    scope_send_reset(&q);used=0;calls=0;mode=1;
    assert(scope_send_frame(&q,0,a,sender)==0 && calls==1 && q.count==1 && !q.offset);
    memset(a,0x44,sizeof a);calls=0;mode=2;
    assert(scope_send_frame(&q,0,b,sender)==0 && calls==1 && q.count==2);
    calls=0;mode=0;
    assert(scope_send_frame(&q,0,c,sender)==0 && calls==2 && q.count==1);
    unsigned budget=2;calls=0;assert(scope_send_drain(&q,0,sender,&budget)==0 && !q.count);
    assert(used==2976);
    for(unsigned j=0;j<992;j++)assert(seen[j]==0xee && seen[992+j]==0x22 && seen[1984+j]==0x33);
    for(mode=3;mode<=4;mode++) {
        scope_send_reset(&q);calls=0;assert(scope_send_frame(&q,0,a,sender)==-1);
        assert(errno==(mode==3?EPIPE:EIO) && calls==1 && !q.count);
    }
    return 0;
}
