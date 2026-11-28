"""Private V21 diagnostic: encode WAV CRC duration in check_us high word."""

def candidate(files):
    files=dict(files)
    protocol=files['wav_protocol.h']
    sketch=files['sketch.ino']
    a=b'namespace scope_wav {\n'
    b=b'    if(size!=scope_control::BLOCK || memcmp(p,"SCP1",4)'
    c=b'!scope_control::pc_id(scope_control::get32(p+8)) || scope_control::get32(p+988)!=scope_control::crc(p,988)) return false;'
    if protocol.count(a)!=1 or protocol.count(b)!=1 or protocol.count(c)!=1:
        raise ValueError('Unexpected V21 WAV decoder')
    protocol=protocol.replace(a,a+b'static uint32_t diagnostic_crc_us=0;\n',1)
    protocol=protocol.replace(b,b'''    const uint32_t crc_started=k_cycle_get_32();
    const uint32_t actual_crc=scope_control::crc(p,988);
    diagnostic_crc_us=k_cyc_to_us_floor32(uint32_t(k_cycle_get_32()-crc_started));
    if(size!=scope_control::BLOCK || memcmp(p,"SCP1",4)''',1)
    protocol=protocol.replace(c,b'!scope_control::pc_id(scope_control::get32(p+8)) || scope_control::get32(p+988)!=actual_crc) return false;',1)
    old=b'    check_us=elapsed_us(checked_at);'
    if sketch.count(old)!=1:raise ValueError('Unexpected V21 timing')
    sketch=sketch.replace(old,b'''    const uint32_t total_check=elapsed_us(checked_at);
    const uint32_t crc_time=(commands[0].kind==scope_batch_command::Kind::Wav || commands[1].kind==scope_batch_command::Kind::Wav) ? scope_wav::diagnostic_crc_us : 0;
    check_us=(total_check & 65535U) | ((crc_time < 65535U ? crc_time : 65535U) << 16);''',1)
    files['wav_protocol.h']=protocol;files['sketch.ino']=sketch
    return files
