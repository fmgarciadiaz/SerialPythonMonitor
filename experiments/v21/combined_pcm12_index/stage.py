"""PCM12 combined pair plus constant-time lookup of the active DAC slot."""
from experiments.v21.combined_pcm12.stage import candidate as combined
from experiments.v21.wav_current_index.stage import candidate as index_candidate

def candidate(sketch,relay):
    sketch,relay=combined(sketch,relay)
    sketch=index_candidate(sketch)
    header=sketch['current_index.h']
    for old,new in ((b'constexpr std::uint32_t slots = 30;',b'constexpr std::uint32_t slots = 22;'),
                    (b'constexpr std::uint32_t points = 480;',b'constexpr std::uint32_t points = 640;')):
        if header.count(old)!=1:raise ValueError('DAC index geometry changed')
        header=header.replace(old,new,1)
    sketch['current_index.h']=header
    return sketch,relay
