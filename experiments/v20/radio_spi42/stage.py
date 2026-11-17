"""Requested-clock experiment only; never weaken wire integrity checks."""
OLD=b'            hz=40000000U;'
NEW=b'            hz=42000000U;'

def candidate(relay):
    result=dict(relay)
    text=result['unoq_config_stream.c']
    if text.count(OLD)!=1 or NEW in text:raise ValueError('SPI clock baseline drift or reapplication')
    result['unoq_config_stream.c']=text.replace(OLD,NEW,1)
    return result
