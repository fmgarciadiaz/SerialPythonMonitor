"""Private SPI timings encoded in the two existing diagnostic words.

Each word carries two saturated uint16 values in microseconds. Use only
with the matching decoder. Wire encoding and checks remain identical.
"""


def candidate(source: bytes) -> bytes:
    edits = (
        (b'static int exchange() {', b'''static int exchange() {
    const uint32_t rearm_started = k_cycle_get_32();'''),
        (b'static uint32_t prepare_us = 0, check_us = 0;', b'''static uint32_t prepare_us = 0, check_us = 0;
static uint32_t rearm_us = 0;
static uint32_t timing_pair(uint32_t low, uint32_t high) {
    return (low < 65535U ? low : 65535U) |
           ((high < 65535U ? high : 65535U) << 16);
}'''),
        (b'    publish_ready(true);\n    int result', b'''    rearm_us = elapsed_us(rearm_started);
    publish_ready(true);
    int result'''),
        (b'last_result,last_error,prepare_us,check_us);',
         b'last_result,last_error,timing_pair(prepare_us,rearm_us),check_us);'),
        (b'    const uint32_t checked_at=k_cycle_get_32();', b'''    const uint32_t checked_at=k_cycle_get_32();
    uint32_t command_us = 0;'''),
        (b'        for(unsigned i=0;i<2 && ready;++i)\n            process_batch_command(commands[i]);', b'''        const uint32_t command_started = k_cycle_get_32();
        for(unsigned i=0;i<2 && ready;++i)
            process_batch_command(commands[i]);
        command_us = elapsed_us(command_started);'''),
        (b'    check_us=elapsed_us(checked_at);', b'''    const uint32_t total = elapsed_us(checked_at);
    check_us = timing_pair(total - command_us, command_us);'''),
    )
    for old, new in edits:
        if source.count(old) != 1 or new in source:
            raise ValueError(f'Unexpected V21 sketch near {old!r}')
        source = source.replace(old, new, 1)
    return source


def decode(prepare_word: int, check_word: int) -> dict[str, int]:
    return dict(frame_prepare_us=prepare_word & 65535,
                dma_rearm_us=prepare_word >> 16,
                check_overhead_us=check_word & 65535,
                command_us=check_word >> 16)
