"""Private V21 combination: batch TCP plus bounded extra-client checks."""
from experiments.v20.relay_batch_send.stage import candidate as batch_candidate
from experiments.v20.accept_throttle.stage import OLD,NEW

def candidate(relay):
    result=batch_candidate(relay)
    source=result['unoq_config_stream.c']
    if source.count(OLD)!=1:raise ValueError('Accept anchor drift')
    # Trial only the 67-tick profile; every other profile remains unchanged.
    replacement=NEW.replace(b'66U',b'67U').replace(b'2.424 MS/s',b'2.388 MS/s').replace(b'66 ticks',b'67 ticks')
    result['unoq_config_stream.c']=source.replace(OLD,replacement,1)
    return result
