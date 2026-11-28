"""Private paired profiles, extending the existing high-bit scratch candidate."""
from experiments.v21.node_prefetch.high_bits_stage import candidate as split

def candidate(sketch,relay):
    sketch,relay=split(sketch),dict(relay)
    for files in (sketch,relay):
        s=files['native_profiles.h'];anchor=b'    {10, 1, 116, 5568},'
        if s.count(anchor)!=1:raise ValueError('native profiles changed')
        files['native_profiles.h']=s.replace(anchor,anchor+b'\n    {10, 1, 112, 5568},\n    {14, 1, 156, 5952},',1)
        s=files['high_rate_profile.h'];anchor=b'(bits==10 && ticks==116 && pairs==5568)'
        if s.count(anchor)!=1:raise ValueError('transport profiles changed')
        files['high_rate_profile.h']=s.replace(anchor,anchor+b' || (bits==10 && ticks==112 && pairs==5568) || (bits==14 && ticks==156 && pairs==5952)',1)
    return sketch,relay
