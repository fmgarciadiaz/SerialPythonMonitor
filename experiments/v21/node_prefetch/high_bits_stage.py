"""Private scratch/EOT split for exact high-bit single-channel profiles."""

def candidate(files):
    result=dict(files);s=result['sketch.ino']
    def replace(old,new):
        nonlocal s
        old,new=old.encode(),new.encode()
        if s.count(old)!=1:raise ValueError('Firmware anchor changed: '+old[:60].decode())
        s=s.replace(old,new,1)
    replace('#include "wav.h"', '''#include "wav.h"
static bool high_bits_trial() {
    return acquisition::native() && acquisition::single() &&
        ((acquisition::bits==10 && (acquisition::period==116U || acquisition::period==112U) && acquisition::node_pairs()==5568U) ||
         (acquisition::bits==12 && (acquisition::period==140U || acquisition::period==142U) && acquisition::node_pairs()==7488U) ||
         (acquisition::bits==14 && acquisition::period==156U && acquisition::node_pairs()==5952U));
}''')
    replace('} else if(word_transport()) {', '} else if(word_transport() || high_bits_trial()) {')
    replace('const unsigned capacity=acquisition::node_pairs()==3488?872U:864U;',
            'const unsigned capacity=high_bits_trial()?(acquisition::bits==10?696U:acquisition::bits==12?576U:496U):acquisition::node_pairs()==3488?872U:864U;')
    replace('    const bool word=batch_dma_word;', '    const bool word=batch_dma_word || high_bits_trial();')
    replace('if(acquisition::bits==8 && acquisition::single() &&\n                   (acquisition::period==67U || acquisition::period==66U) && acquisition::node_pairs()==3488U)',
            'if((acquisition::bits==8 && acquisition::single() &&\n                   (acquisition::period==67U || acquisition::period==66U) && acquisition::node_pairs()==3488U) || high_bits_trial())')
    # SPI physical mode remains unchanged: high_bits_trial only alters scratch
    # ownership; final-node credit still follows validated physical completion.
    result['sketch.ino']=s
    return result
