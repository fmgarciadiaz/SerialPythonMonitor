#pragma once
#include <cstdint>

namespace scope_pipelined_trial {
// Only the copied scratch frame may be reused early. The ADC node remains
// owned until every submitted frame's physical transfer has succeeded.
class Ownership {
    unsigned scratch_=0, physical_=0;
    bool sealed_=false, failed_=false;
public:
    bool submit() {
        if(sealed_ || failed_ || scratch_==3) return false;
        ++scratch_; ++physical_; return true;
    }
    bool copied() {
        if(failed_ || !scratch_) return false;
        --scratch_; return true;
    }
    bool complete(bool success) {
        if(failed_ || !physical_ || physical_<=scratch_) return false;
        if(!success) { failed_=true; return false; }
        --physical_; return true;
    }
    void seal() { sealed_=true; }
    bool node_releasable() const { return sealed_ && !failed_ && !physical_ && !scratch_; }
};
}
