#pragma once
/* Bounded TCP backlog. A partial frame always precedes later frames. */
#define SCOPE_SEND_SLOTS 64U
struct ScopeSendQueue {
    uint8_t frames[SCOPE_SEND_SLOTS][992];
    unsigned head,count,offset;
};
typedef ssize_t (*ScopeSendCall)(int,const void *,size_t,int);
static void scope_send_reset(struct ScopeSendQueue *q) { q->head=q->count=q->offset=0; }
static int scope_send_frame(struct ScopeSendQueue *q,int fd,const uint8_t *frame,ScopeSendCall call) {
    if(q->count==SCOPE_SEND_SLOTS) {errno=ENOBUFS;return -1;}
    memcpy(q->frames[(q->head+q->count)%SCOPE_SEND_SLOTS],frame,992);
    ++q->count;
    // One call normally; at most two to finish a partial frame and recover.
    for(unsigned attempts=0;q->count && attempts<2;++attempts) {
        size_t remaining=992U-q->offset;
        ssize_t n=call(fd,q->frames[q->head]+q->offset,remaining,MSG_DONTWAIT|MSG_NOSIGNAL);
        if(n<0) {
            if(errno==EAGAIN || errno==EWOULDBLOCK || errno==EINTR)return 0;
            return -1;
        }
        if(!n || (size_t)n>remaining) {errno=EIO;return -1;}
        q->offset+=(unsigned)n;
        if(q->offset==992) {q->offset=0;q->head=(q->head+1)%SCOPE_SEND_SLOTS;--q->count;}
    }
    return 0;
}

/* Drain contiguous bytes across frame boundaries, with at most two calls.
 * A wrap or a partial write may leave data for the next invocation. */
static int scope_send_batch_drain(struct ScopeSendQueue *q,int fd,ScopeSendCall call) {
    for(unsigned attempts=0;q->count && attempts<2;++attempts) {
        size_t frames_to_end=SCOPE_SEND_SLOTS-q->head;
        size_t frames=q->count<frames_to_end?q->count:frames_to_end;
        size_t remaining=frames*992U-q->offset;
        if(remaining>1984U) remaining=1984U;
        const uint8_t *bytes=(const uint8_t *)q->frames+q->head*992U+q->offset;
        ssize_t n=call(fd,bytes,remaining,MSG_DONTWAIT|MSG_NOSIGNAL);
        if(n<0) {
            if(errno==EAGAIN || errno==EWOULDBLOCK || errno==EINTR)return 0;
            return -1;
        }
        if(!n || (size_t)n>remaining) {errno=EIO;return -1;}
        unsigned consumed=q->offset+(unsigned)n;
        unsigned complete=consumed/992U;
        q->offset=consumed%992U;
        q->head=(q->head+complete)%SCOPE_SEND_SLOTS;
        q->count-=complete;
    }
    return 0;
}

/* Both frames have already passed validation before entry. */
static int scope_send_batch(struct ScopeSendQueue *q,int fd,const uint8_t *two_frames,ScopeSendCall call) {
    if(!q->count) {
        ssize_t n=call(fd,two_frames,1984U,MSG_DONTWAIT|MSG_NOSIGNAL);
        if(n<0) {
            if(errno!=EAGAIN && errno!=EWOULDBLOCK && errno!=EINTR)return -1;
            n=0;
        } else if(!n || (size_t)n>1984U) {errno=EIO;return -1;}
        if(n==1984) return 0;
        unsigned first=(unsigned)n/992U;
        q->offset=(unsigned)n%992U;
        for(unsigned i=first;i<2;++i) {
            memcpy(q->frames[(q->head+q->count)%SCOPE_SEND_SLOTS],two_frames+i*992U,992U);
            ++q->count;
        }
        return 0;
    }
    if(q->count>SCOPE_SEND_SLOTS-2U) {
        if(scope_send_batch_drain(q,fd,call)<0)return -1;
        if(q->count>SCOPE_SEND_SLOTS-2U) {errno=ENOBUFS;return -1;}
    }
    for(unsigned i=0;i<2;++i) {
        memcpy(q->frames[(q->head+q->count)%SCOPE_SEND_SLOTS],two_frames+i*992U,992U);
        ++q->count;
    }
    return scope_send_batch_drain(q,fd,call);
}
