"""Private candidate: validate while writing an unpublished PCM slot."""

def candidate(files):
    files = dict(files)
    header = files['pcm_copy.h']
    anchor = b'// Caller guarantees disjoint RX and inactive PCM buffers.'
    replacement = b'''// The destination is an inactive slot. Invalid contents are never published.
WAV_COPY_INLINE bool validate_and_copy(uint16_t *destination,const uint8_t *source,unsigned count) {
    for(unsigned i=0;i<count;++i) {
        const uint16_t value=uint16_t(source[2*i])|(uint16_t(source[2*i+1])<<8);
        if(value>4095) return false;
        destination[i]=value;
    }
    return true;
}

// Caller guarantees disjoint RX and inactive PCM buffers.'''
    dma = files['wav_dma.h']
    old = b'''SCOPE_WAV_FAST static void publish(unsigned slot,const uint8_t *p,unsigned count,bool final) {
    scope_wav_copy::copy_codes(data+slot*scope_wav::POINTS,p,count);'''
    new = b'''SCOPE_WAV_FAST static bool publish(unsigned slot,const uint8_t *p,unsigned count,bool final) {
    if(!scope_wav_copy::validate_and_copy(data+slot*scope_wav::POINTS,p,count)) return false;'''
    end = b'''    descriptor(slot,false,count,final);
    __DSB();
}'''
    end_new = b'''    descriptor(slot,false,count,final);
    __DSB();
    return true;
}'''
    wav = files['wav.h']
    old_wav = b'''            if(!scope_wav_copy::valid_codes(r.samples,r.count)) reason=scope_control::UNSUPPORTED;
            if(reason==scope_control::OK) {
                wav_hw::publish(queue.tail,r.samples,r.count,queue.accepted+r.count==queue.total);
                queue.publish(r.count);
            }'''
    new_wav = b'''            if(!wav_hw::publish(queue.tail,r.samples,r.count,queue.accepted+r.count==queue.total))
                reason=scope_control::UNSUPPORTED;
            else queue.publish(r.count);'''
    for source, anchor_bytes in ((header,anchor),(dma,old),(dma,end),(wav,old_wav)):
        if source.count(anchor_bytes) != 1:
            raise ValueError('V21 PCM candidate anchor changed')
    files['pcm_copy.h']=header.replace(anchor,replacement,1)
    files['wav_dma.h']=dma.replace(old,new,1).replace(end,end_new,1)
    files['wav.h']=wav.replace(old_wav,new_wav,1)
    return files
