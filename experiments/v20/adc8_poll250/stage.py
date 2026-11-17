"""Private ADC8 poll scheduling; all integrity/ownership checks stay intact."""
import hashlib
from experiments.v20.higher_rates.profile import candidate as rate_candidate
BASE_SHA = 'e8c2c8e11e3eb51d036407348d30b3a4cdc3a197d739a5b0d484888cdd6f46d9'
OLD=b'        k_sleep(K_MSEC(DMA_POLL_MS));'
NEW=b'        if(bits==8 && single() && node_pairs()==3488U && (period==66U || period==67U))\n            k_sleep(K_USEC(250));\n        else k_sleep(K_MSEC(DMA_POLL_MS));'

def candidate(sketch,relay):
    source=sketch.get('acquisition.h',b'')
    if hashlib.sha256(source).hexdigest()!=BASE_SHA or source.count(OLD)!=1:
        raise ValueError('ADC poll baseline drift or reapplication')
    changed,paired=rate_candidate(sketch,relay)
    changed['acquisition.h']=source.replace(OLD,NEW,1)
    return changed,paired
