"""Private 16-node geometry for high-bit single-channel candidates."""
from experiments.v21.node_prefetch.new_high_stage import candidate as base

def candidate(sketch,relay):
    sketch,relay=base(sketch,relay)
    def replace(data,old,new):
        old,new=old.encode(),new.encode()
        if data.count(old)!=1:raise ValueError('Queue anchor changed: '+old[:55].decode())
        return data.replace(old,new,1)
    s=sketch['acquisition_storage.h']
    s=replace(s,'struct SingleMemory {','''struct HighSingleSamples {
    SingleSample samples[16U][SCOPE_NATIVE_MAX_SINGLE];
    Node nodes[16U];
};
struct SingleMemory {''')
    s=replace(s,'        FastSingleSamples fast;','        FastSingleSamples fast;\n        HighSingleSamples high;')
    s=replace(s,'        return queue[index];','        if(active_slots==16U) return memory.single.high.nodes[index];\n        return queue[index];')
    s=replace(s,'if(active_slots!=slots && active_slots!=max_slots) return false;',
              'if(active_slots!=slots && active_slots!=max_slots && active_slots!=16U) return false;')
    s=replace(s,'            } else {\n                // Taking pointers into an inactive', '''            } else if(active_slots==16U) {
                auto *high=new (&m->high) HighSingleSamples;
                for(unsigned i=0;i<16U;++i) {
                    high->nodes[i].single_samples=high->samples[i];
                    high->nodes[i].samples=nullptr;
                }
            } else {
                // Taking pointers into an inactive''')
    sketch['acquisition_storage.h']=s
    for files in (sketch,relay):
        s=files['high_rate_profile.h']
        s=replace(s,'    return scope_spi40(bits,channels,ticks,pairs)?40U:4U;',
                  '    return scope_spi40(bits,channels,ticks,pairs)?40U:(channels==1 && ((bits==10 && ticks==112 && pairs==5568) || (bits==14 && ticks==156 && pairs==5952)))?16U:4U;')
        files['high_rate_profile.h']=s
    # Both halves are validated before this path. Preserve partial sends in the
    # existing bounded TCP queue for these candidates, just as for ADC8.
    s=relay['unoq_config_stream.c']
    s=replace(s,'''profile->bits==8 && profile->channels==1 &&
            (profile->ticks==67 || profile->ticks==66) && profile->node_pairs==3488''',
              '''profile->channels==1 && ((profile->bits==8 &&
            (profile->ticks==67 || profile->ticks==66) && profile->node_pairs==3488) ||
            (profile->bits==10 && profile->ticks==112 && profile->node_pairs==5568) ||
            (profile->bits==14 && profile->ticks==156 && profile->node_pairs==5952))''')
    relay['unoq_config_stream.c']=s
    return sketch,relay


def faster_candidate(sketch, relay):
    """Extend the integrated queue16 path to the next ADC10/ADC12 steps."""
    sketch, relay = dict(sketch), dict(relay)

    def replace(files, name, anchor, replacement):
        if replacement in files[name]:
            return
        if files[name].count(anchor) != 1:
            raise ValueError(f'Unexpected anchor in {name}: {anchor!r}')
        files[name] = files[name].replace(anchor, replacement, 1)

    def extend(files, name, anchor, addition):
        replace(files, name, anchor, anchor + addition)

    for files in (sketch, relay):
        extend(files, 'native_profiles.h', b'{10, 1, 112, 5568},',
               b'\n    {10, 1, 110, 5568},\n    {10, 1, 108, 5568},')
        extend(files, 'native_profiles.h', b'{12, 1, 140, 7488},',
               b'\n    {12, 1, 132, 7488},\n    {12, 1, 136, 7488},')
        profile = b'(bits==10 && ticks==116 && pairs==5568)'
        extend(files, 'high_rate_profile.h', profile,
               b' || (bits==10 && (ticks==110 || ticks==108) && pairs==5568)')
        extend(files, 'high_rate_profile.h', b'(bits==12 && ticks==140 && pairs==7488)',
               b' || (bits==12 && (ticks==132 || ticks==136) && pairs==7488)')
        anchor = b'|| (bits==14 && ticks==156 && pairs==5952)))?16U:4U;'
        replace(files, 'high_rate_profile.h', anchor,
                b'|| (bits==10 && (ticks==110 || ticks==108) && pairs==5568) '
                b'|| (bits==12 && (ticks==142 || ticks==140 || ticks==132 || ticks==136) && pairs==7488) ' + anchor)
    extend(sketch, 'sketch.ino', b'acquisition::period==112U',
           b' || acquisition::period==110U || acquisition::period==108U')
    extend(sketch, 'sketch.ino', b'acquisition::period==142U',
           b' || acquisition::period==132U || acquisition::period==136U')
    extend(relay, 'unoq_config_stream.c',
           b'(profile->bits==10 && profile->ticks==112 && profile->node_pairs==5568) ||',
           b'\n            (profile->bits==10 && (profile->ticks==110 || profile->ticks==108) && profile->node_pairs==5568) ||'
           b'\n            (profile->bits==12 && (profile->ticks==142 || profile->ticks==140 || profile->ticks==132 || profile->ticks==136) && profile->node_pairs==7488) ||')
    return sketch, relay
