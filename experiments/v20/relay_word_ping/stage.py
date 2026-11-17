"""Generate the identical PING bytes in four-byte groups; CRC is unchanged."""
OLD=b'    for (unsigned i=0; i<PAYLOAD; ++i) p[HEADER+i]=pattern(seq,i);'
MASKS=tuple(sum((((4*i+j)*17+0x5a)&255)<<(8*j) for j in range(4)) for i in range(64))
NEW=(b'    _Static_assert(PAYLOAD%4==0,"PING word groups");\n'
     b'    static const uint32_t masks[64]={'+','.join('0x%08xU'%x for x in MASKS).encode()+b'};\n'
     b'    const uint32_t seed=seq*UINT32_C(0x9e3779b1);\n'
     b'    for(unsigned i=0;i<PAYLOAD;i+=4) put32(p+HEADER+i,seed^masks[(i/4)&63U]);')
def candidate(relay):
    result=dict(relay);text=result['base_verifier.c']
    if text.count(OLD)!=1 or NEW in text:raise ValueError('PING generation drift/reapplication')
    result['base_verifier.c']=text.replace(OLD,NEW,1)
    return result
