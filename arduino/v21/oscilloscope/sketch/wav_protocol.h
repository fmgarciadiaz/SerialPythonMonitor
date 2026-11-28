#pragma once
#include "control_protocol.h"
#if defined(__GNUC__) && !defined(__clang__)
#define SCOPE_WAV_FAST __attribute__((optimize("O2")))
#else
#define SCOPE_WAV_FAST
#endif
namespace scope_wav {
constexpr uint8_t COMMAND=11, STATUS=12, CHUNK=13;
constexpr unsigned POINTS=640, SLOTS=22;
constexpr uint32_t RATE=20000;
static uint32_t active_rate=RATE;
inline bool valid_rate(uint32_t n) { return n==20000 || n==40000 || n==50000; }
enum Op : uint8_t { QUERY=0, BEGIN=1, PLAY=2, STOP=3 };
enum State : uint8_t { IDLE=0, BUFFERING=1, PLAYING=2, DONE=3, UNDERRUN=4, FAULT=5 };
struct Request { uint32_t id, session, offset, total, fingerprint; uint16_t count; uint8_t op; bool chunk; const uint8_t *samples; uint32_t rate; bool packed12; };
struct Reply { uint32_t id, session; uint8_t state, reason; uint16_t free; uint32_t accepted, played, total; };
SCOPE_WAV_FAST inline uint16_t get16(const uint8_t *p) { return uint16_t(p[0])|uint16_t(p[1])<<8; }
SCOPE_WAV_FAST inline bool decode(const uint8_t *p,size_t size,Request &r) {
    if(size!=scope_control::BLOCK || memcmp(p,"SCP1",4) || p[4]!=4 || p[5] || p[7] ||
       (p[6]!=COMMAND && p[6]!=CHUNK) || scope_control::get32(p+12)!=972 ||
       !scope_control::pc_id(scope_control::get32(p+8)) || scope_control::get32(p+988)!=scope_control::crc(p,988)) return false;
    const bool chunk=p[6]==CHUNK;
    const unsigned count=chunk?get16(p+24):0;
    const bool packed12=chunk && p[26]==1;
    if(chunk && (!count || p[26]>1 || p[27] || count>(packed12?POINTS:480U))) return false;
    const unsigned payload=packed12?(count*12+7)/8:count*2;
    if(packed12 && (count&1U) && (p[28+payload-1]&0xf0U)) return false;
    if(!chunk && (p[21] || p[22] || p[23])) return false;
    for(unsigned i=chunk?28+payload:(p[20]==BEGIN?32:28);i<988;++i) if(p[i]) return false;
    r={scope_control::get32(p+8),scope_control::get32(p+16),chunk?scope_control::get32(p+20):0,chunk?0:scope_control::get32(p+24),
       scope_control::get32(p+988),uint16_t(count),chunk?uint8_t(0):p[20],chunk,p+28,(!chunk && p[20]==BEGIN)?scope_control::get32(p+28):0,packed12};
    return true;
}
// memcpy keeps the interface valid for unaligned buffers and avoids aliasing UB.
// The protocol is little-endian, even on a big-endian host.
inline void put_word(uint8_t *p, uint32_t n) {
#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    memcpy(p, &n, sizeof(n));
#else
    scope_control::put32(p, n);
#endif
}
#if defined(__GNUC__) && !defined(__clang__)
#define SCOPE_WAV_WORD_ENCODE __attribute__((optimize("O2,no-tree-loop-distribute-patterns")))
#else
#define SCOPE_WAV_WORD_ENCODE
#endif
SCOPE_WAV_WORD_ENCODE inline void encode(uint8_t *p,uint32_t seq,const Reply &r) {
    put_word(p,0x31504353U); put_word(p+4,uint32_t(4)|(uint32_t(STATUS)<<16));
    put_word(p+8,seq); put_word(p+12,972); put_word(p+16,r.id); put_word(p+20,r.session);
    put_word(p+24,uint32_t(r.state)|(uint32_t(r.reason)<<8)|(uint32_t(r.free)<<16));
    put_word(p+28,r.accepted); put_word(p+32,r.played); put_word(p+36,r.total);
    put_word(p+40,active_rate); put_word(p+44,7); put_word(p+48,SLOTS);
    for (size_t i=52;i<988;i+=4) put_word(p+i,0);
    put_word(p+988,scope_control::crc(p,988));
}
#undef SCOPE_WAV_WORD_ENCODE
}
