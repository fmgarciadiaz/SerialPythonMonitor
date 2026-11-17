"""Local fake-send tests; no relay or hardware access."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
C = r'''
#include <stdint.h>
#include <stddef.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <string.h>
#include <assert.h>
#include "experiments/v20/relay_batch_send/frame_send_batch.h"
#define AGAIN (-2)
#define INTR (-3)
#define PIPE (-4)
#define OVER (-5)
static int action=1984, calls;
static uint8_t output[200000]; static size_t used;
static ssize_t fake(int fd,const void *p,size_t len,int flags) {
    (void)fd; assert(flags==(MSG_DONTWAIT|MSG_NOSIGNAL)); calls++;
    if(action<0) {
        if(action==OVER) return (ssize_t)len+1;
        errno=action==AGAIN?EAGAIN:action==INTR?EINTR:EPIPE; return -1;
    }
    size_t n=(size_t)action<len?(size_t)action:len;
    assert(used+n<=sizeof output); memcpy(output+used,p,n); used+=n; return (ssize_t)n;
}
struct Guard { uint64_t a; struct ScopeSendQueue q; uint64_t b; };
static void init(struct Guard *g) { memset(g,0,sizeof *g);g->a=0x12345678;g->b=0x87654321;scope_send_reset(&g->q);used=0;calls=0; }
static void guards(struct Guard *g) {assert(g->a==0x12345678 && g->b==0x87654321);}
int main(void) {
    uint8_t input[1984]; for(unsigned i=0;i<sizeof input;i++) input[i]=(uint8_t)(i*17+i/992);
    const int partials[]={1,991,992,1000,1983,1984,AGAIN,INTR};
    for(unsigned k=0;k<sizeof partials/sizeof *partials;k++) {
        struct Guard g; init(&g); action=partials[k];
        assert(scope_send_batch(&g.q,0,input,fake)==0);assert(calls==1);
        if(action==1984) assert(g.q.count==0);
        action=1984;while(g.q.count) assert(scope_send_batch_drain(&g.q,0,fake)==0);
        assert(used==sizeof input && !memcmp(output,input,sizeof input)); guards(&g);
    }
    const int errors[]={0,PIPE,OVER};
    for(unsigned k=0;k<3;k++) {struct Guard g;init(&g);action=errors[k];assert(scope_send_batch(&g.q,0,input,fake)==-1);assert(!g.q.count);guards(&g);}
    // Wrap, existing partial, mixed legacy/new API, and ordering.
    struct Guard g;init(&g);g.q.head=63;action=1;
    assert(!scope_send_frame(&g.q,0,input,fake));assert(g.q.count==1);
    action=AGAIN;assert(!scope_send_batch(&g.q,0,input,fake));assert(g.q.count==3);
    action=1984;while(g.q.count)assert(!scope_send_batch_drain(&g.q,0,fake));
    assert(used==2976 && !memcmp(output,input,992) && !memcmp(output+992,input,1984));guards(&g);
    // At 63/64 slots, pre-drain must leave room for both or reject without enqueue.
    for(unsigned size=63;size<=64;size++) {
        init(&g);g.q.count=size;action=AGAIN;errno=0;
        assert(scope_send_batch(&g.q,0,input,fake)==-1 && errno==ENOBUFS);
        assert(g.q.count==size);guards(&g);
        action=1984;assert(!scope_send_batch(&g.q,0,input,fake));assert(g.q.count<=64);guards(&g);
    }
    // Drain failures have identical fatal semantics.
    for(unsigned k=0;k<3;k++){init(&g);g.q.count=1;action=errors[k];assert(scope_send_batch_drain(&g.q,0,fake)==-1);guards(&g);}
    return 0;
}
'''

class RelayBatchSendTest(unittest.TestCase):
    def test_original_prefix(self):
        old = (ROOT / 'arduino/v20/relay/frame_send_queue.h').read_bytes()
        new = (ROOT / 'experiments/v20/relay_batch_send/frame_send_batch.h').read_bytes()
        self.assertTrue(new.startswith(old))

    def test_fake_send_sanitized(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'test.c'
            src.write_text(C)
            exe = Path(d) / 'test'
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-I', str(ROOT), str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=20)

if __name__ == '__main__':
    unittest.main()
