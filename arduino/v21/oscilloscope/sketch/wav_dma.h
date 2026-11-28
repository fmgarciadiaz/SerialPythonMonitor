#pragma once
#include "wav_queue.h"
#include "wav_storage.h"
#include "pcm_copy.h"
#include "current_index.h"
#include "pcm12.h"
namespace wav_hw {
static LL_DMA_LinkNodeTypeDef nodes[scope_wav::SLOTS+1] __attribute__((aligned(1024)));
static_assert(sizeof(nodes)<=1024,"DAC linked-list nodes share a 64-KiB base");
static wav_storage::Memory memory __attribute__((aligned(32)));
static uint16_t *data=nullptr;
constexpr unsigned WAVEFORM_POINTS=wav_storage::WAVEFORM_POINTS;
static uint32_t *begin_waveform() {return wav_storage::begin_waveform(memory);}
static uint16_t neutral __attribute__((aligned(32)))=2048;
constexpr uint32_t updates=LL_DMA_UPDATE_CTR1|LL_DMA_UPDATE_CTR2|LL_DMA_UPDATE_CBR1|
    LL_DMA_UPDATE_CSAR|LL_DMA_UPDATE_CDAR|LL_DMA_UPDATE_CLLR;
SCOPE_WAV_FAST static void descriptor(unsigned slot,bool guard,unsigned count=1,bool final=false) {
    auto &r=nodes[slot].LinkRegisters;
    r[0]=LL_DMA_SRC_ALLOCATED_PORT1|(guard?LL_DMA_SRC_FIXED:LL_DMA_SRC_INCREMENT)|LL_DMA_SRC_DATAWIDTH_HALFWORD|
        LL_DMA_DEST_ALLOCATED_PORT0|LL_DMA_DEST_FIXED|LL_DMA_DEST_DATAWIDTH_WORD|LL_DMA_DATA_ALIGN_ZEROPADD;
    r[1]=LL_DMA_DIRECTION_MEMORY_TO_PERIPH|LL_DMA_HWREQUEST_SINGLEBURST|
        LL_DMA_TRIG_POLARITY_MASKED|LL_GPDMA1_REQUEST_DAC1_CH1|LL_DMA_TCEM_EACH_LLITEM_TRANSFER;
    r[2]=count*sizeof(uint16_t);
    r[3]=reinterpret_cast<uint32_t>(guard?&neutral:data+slot*scope_wav::POINTS);
    r[4]=reinterpret_cast<uint32_t>(&generator_hw::dac()->DHR12R1);
    const unsigned next=final?scope_wav::SLOTS:(slot+1)%scope_wav::SLOTS;
    r[5]=guard?0:updates|(reinterpret_cast<uint32_t>(&nodes[next])&DMA_CLLR_LA);
    r[6]=r[7]=0;
    cache_flush_invalidate(&nodes[slot],sizeof(nodes[slot]));
}
static bool prepare() {
    if(!generator_hw::stop_smooth(2048)) return false;
    const uintptr_t first=reinterpret_cast<uintptr_t>(&nodes[0]);
    const uintptr_t last=reinterpret_cast<uintptr_t>(&nodes[scope_wav::SLOTS]);
    // GPDMA linked-list addresses have one shared 64-KiB base.
    if((first&~uintptr_t(0xffff))!=(last&~uintptr_t(0xffff))) return false;
    data=wav_storage::begin_pcm(memory);
    cache_flush_invalidate(&neutral,sizeof(neutral));
    for(unsigned i=0;i<=scope_wav::SLOTS;++i) descriptor(i,true);
    return true;
}
SCOPE_WAV_FAST static void publish(unsigned slot,const uint8_t *p,unsigned count,bool final,bool packed12=false) {
    if(packed12) scope_pcm12::unpack(data+slot*scope_wav::POINTS,p,count,scope_pcm12::bytes(count));
    else scope_wav_copy::copy_codes(data+slot*scope_wav::POINTS,p,count);
    cache_flush_invalidate(data+slot*scope_wav::POINTS,scope_wav::POINTS*sizeof(uint16_t));
    descriptor(slot,false,count,final);
    __DSB();
}
static bool start(unsigned head,uint32_t rate=scope_wav::active_rate) {
    if(!generator_hw::stop(2048)) return false;
    GPDMA1_Channel4->CTR1=0;GPDMA1_Channel4->CTR2=0;GPDMA1_Channel4->CBR1=0;
    GPDMA1_Channel4->CSAR=0;GPDMA1_Channel4->CDAR=0;GPDMA1_Channel4->CLLR=0;
    LL_DMA_ConfigControl(GPDMA1,LL_DMA_CHANNEL_4,
        LL_DMA_LOW_PRIORITY_LOW_WEIGHT|LL_DMA_LINK_ALLOCATED_PORT1|LL_DMA_LSM_FULL_EXECUTION);
    LL_DMA_SetLinkedListBaseAddr(GPDMA1,LL_DMA_CHANNEL_4,reinterpret_cast<uint32_t>(&nodes[0]));
    LL_DMA_ConfigLinkUpdate(GPDMA1,LL_DMA_CHANNEL_4,updates,reinterpret_cast<uint32_t>(&nodes[head]));
    auto *dac=generator_hw::dac();
    TIM6->PSC=0;TIM6->ARR=generator::DAC_TIMER_HZ/rate-1;TIM6->CNT=0;
    TIM6->EGR=TIM_EGR_UG;TIM6->SR=0;dac->SR=DAC_SR_DMAUDR1;
    LL_DMA_EnableChannel(GPDMA1,LL_DMA_CHANNEL_4);
    dac->CR|=DAC_CR_DMAEN1|DAC_CR_TEN1;LL_TIM_EnableCounter(TIM6);
    return true;
}
// CSAR plus remaining byte count distinguish an actual transfer from the initial
// linked-list load and prove which buffer is still owned by DMA. Never infer it
// solely from a TC flag (the acquisition driver's shared IRQ may clear flags).
SCOPE_WAV_FAST static int current() {
    static_assert(scope_wav::SLOTS == wav_current_candidate::slots);
    static_assert(scope_wav::POINTS == wav_current_candidate::points);
    const uint32_t address=GPDMA1_Channel4->CSAR;
    const uint32_t remaining=GPDMA1_Channel4->CBR1 & DMA_CBR1_BNDT;
    return wav_current_candidate::current(
        address, remaining, reinterpret_cast<uint32_t>(data),
        reinterpret_cast<uint32_t>(&neutral),
        [](unsigned slot) -> uint32_t { return nodes[slot].LinkRegisters[2]; });
}
static void clear_underrun() { generator_hw::dac()->SR=DAC_SR_DMAUDR1; }
static bool errors() {
    return (GPDMA1_Channel4->CSR & (DMA_CSR_DTEF|DMA_CSR_ULEF|DMA_CSR_USEF|DMA_CSR_TOF))!=0;
}
}
