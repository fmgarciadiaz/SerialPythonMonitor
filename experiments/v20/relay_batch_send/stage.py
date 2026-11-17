"""Send an already validated physical batch with one TCP call, only ADC8/67."""
from pathlib import Path
OLD=b'''        if (client>=0) {
            // Validation of both halves already committed before either is sent.
            for (unsigned half=0;half<2;++half) {'''
NEW=b'''        if (client>=0 && profile && profile->bits==8 && profile->channels==1 &&
            profile->ticks==67 && profile->node_pairs==3488) {
            // Both halves already validated atomically; no extra batching wait.
            if(scope_send_batch(&send_queue,client,rx,send)<0) {
                fprintf(stderr,"PC disconnected or too slow; close batch session\\n");
                close(client);client=-1;
            }
        } else if (client>=0) {
            // Validation of both halves already committed before either is sent.
            for (unsigned half=0;half<2;++half) {'''
def candidate(relay):
    if 'frame_send_batch.h' in relay:raise ValueError('Batch sender already present')
    result=dict(relay);source=result['unoq_config_stream.c']
    include=b'#include "frame_send_queue.h"'
    if source.count(OLD)!=1 or source.count(include)!=1:raise ValueError('Batch sender source drift')
    result['unoq_config_stream.c']=source.replace(include,b'#include "frame_send_batch.h"',1).replace(OLD,NEW,1)
    header=Path(__file__).with_name('frame_send_batch.h').read_bytes()
    if not header.startswith(relay['frame_send_queue.h']):raise ValueError('Queue baseline drift')
    result['frame_send_batch.h']=header
    return result
