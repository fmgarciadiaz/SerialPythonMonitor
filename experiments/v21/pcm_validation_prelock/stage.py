"""Stage PCM sample validation before entering the DAC queue critical section."""

def candidate(files):
    result = dict(files)
    source = result['wav.h']
    old = b'''SCOPE_WAV_FAST static scope_wav::Reply submit(const scope_wav::Request &r) {
    const unsigned key=irq_lock();'''
    new = b'''SCOPE_WAV_FAST static scope_wav::Reply submit(const scope_wav::Request &r) {
    // The decoded SPI input remains owned by this thread until submit returns.
    const bool samples_valid=!r.chunk || scope_wav_copy::valid_codes(r.samples,r.count);
    const unsigned key=irq_lock();'''
    check = b'if(!scope_wav_copy::valid_codes(r.samples,r.count)) reason=scope_control::UNSUPPORTED;'
    if source.count(old)!=1 or source.count(check)!=1:
        raise ValueError('V21 WAV implementation changed')
    source = source.replace(old,new,1).replace(check,b'if(!samples_valid) reason=scope_control::UNSUPPORTED;',1)
    result['wav.h'] = source
    return result
