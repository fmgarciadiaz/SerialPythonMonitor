"""Private packed ADC8 queue; leave every established profile unchanged."""
from pathlib import Path
from experiments.v20.adc8_poll250.stage import candidate as poll_candidate

def once(data,old,new):
    if data.count(old)!=1:raise ValueError('Packed queue anchor drift/reapplication')
    return data.replace(old,new,1)

def candidate(sketch,relay):
    if 'packed8_queue.h' in sketch:raise ValueError('Packed queue already present')
    result,paired=poll_candidate(sketch,relay)
    source=result['acquisition.h']
    source=once(source,b'#include "high_rate_profile.h"',b'#include "high_rate_profile.h"\n#include "packed8_queue.h"')
    old=b'            if(scope_high_rate(bits,single()?1U:2U,period,node_pairs())) valid=reserved'
    new=b'''            if(scope_packed8_queue::active(bits,single()?1U:2U,period,node_pairs())) valid=reserved
                ? scope_packed8_queue::validate<true>(adc,timestamps,node_pairs(),period,have_timestamp,previous_timestamp,reinterpret_cast<uint8_t *>(slot.single_samples))
                : scope_packed8_queue::validate<false>(adc,timestamps,node_pairs(),period,have_timestamp,previous_timestamp,nullptr);
            else if(scope_high_rate(bits,single()?1U:2U,period,node_pairs())) valid=reserved'''
    result['acquisition.h']=once(source,old,new)
    old=b'        if(acquisition::single()) maxfreq_packing::pack(frame+116,node->single_samples+offset,count,acquisition::bits);'
    new=b'''        if(scope_packed8_queue::active(acquisition::bits,acquisition::single()?1U:2U,acquisition::period,acquisition::node_pairs()))
            memcpy(frame+116,reinterpret_cast<const uint8_t *>(node->single_samples)+offset,count);
        else if(acquisition::single()) maxfreq_packing::pack(frame+116,node->single_samples+offset,count,acquisition::bits);'''
    result['sketch.ino']=once(result['sketch.ino'],old,new)
    result['packed8_queue.h']=Path(__file__).with_name('packed8_queue.h').read_bytes()
    return result,paired
