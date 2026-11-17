"""Stage an ADC8 rate candidate in memory; never write or deploy a pair."""

_NATIVE_ANCHOR = '    {8, 1, 80, 3488},\n'
_HIGH_ANCHOR = '    return channels==1 && ((bits==8 && ticks==80 && pairs==3488)'
_SPI_ANCHOR = '(ticks==170 || ticks==128 || ticks==104 || ticks==85'


def _replace_once(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError('Profile baseline drift: expected one exact anchor')
    return source.replace(anchor, replacement, 1)


def candidate(sketch_files, relay_files, ticks=72):
    """Return copied file maps with a private 72- or 73-tick profile staged.

    Maps use basename keys and string contents. The paired profile headers must
    match exactly; all other entries are preserved untouched.
    """
    if type(ticks) is not int or ticks not in (72, 73):
        raise ValueError('Only private ADC8 ticks 72 and 73 are supported')
    names = ('native_profiles.h', 'high_rate_profile.h')
    try:
        if any(sketch_files[name] != relay_files[name] for name in names):
            raise ValueError('Paired profile headers differ')
        native, high = (sketch_files[name] for name in names)
    except KeyError as exc:
        raise ValueError('Missing paired profile header') from exc
    # Refuse a partially or fully staged input, even for the other candidate.
    for existing in (72, 73):
        if (f'{{8, 1, {existing}, 3488}}' in native or
            f'ticks=={existing} && pairs==3488' in high or
            f'ticks=={existing} ||' in high):
            raise ValueError('Candidate already present or partially applied')
    native = _replace_once(native, _NATIVE_ANCHOR,
                           f'    {{8, 1, {ticks}, 3488}},\n' + _NATIVE_ANCHOR)
    high = _replace_once(high, _HIGH_ANCHOR,
                         f'    return channels==1 && ((bits==8 && ticks=={ticks} && pairs==3488) || (bits==8 && ticks==80 && pairs==3488)')
    high = _replace_once(high, _SPI_ANCHOR,
                         f'(ticks=={ticks} || ticks==170 || ticks==128 || ticks==104 || ticks==85')
    sketch, relay = dict(sketch_files), dict(relay_files)
    for files in (sketch, relay):
        files['native_profiles.h'] = native
        files['high_rate_profile.h'] = high
    return sketch, relay
