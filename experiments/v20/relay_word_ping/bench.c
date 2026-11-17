#define _GNU_SOURCE
#define main unused_benchmark_main
#include "base_verifier.c"
#undef main
#include <sched.h>
/* FAST_GENERATOR */
typedef void (*Generator)(uint8_t *,uint32_t);
static Generator volatile generators[2]={ping,word_ping};
static double cpu_now(void){struct timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+t.tv_nsec/1e9;}
int main(void){
 cpu_set_t cpus;CPU_ZERO(&cpus);CPU_SET(2,&cpus);
 if(sched_setaffinity(0,sizeof cpus,&cpus)<0){perror("affinity");return 1;}
 init_crc();uint8_t out[BLOCK];volatile unsigned sink=0;
 for(unsigned k=0;k<2;++k)for(unsigned i=0;i<1000;++i)generators[k](out,i);
 printf("{\"samples\":[");
 for(unsigned trial=0;trial<4;++trial)for(unsigned order=0;order<2;++order){
  unsigned type=order^(trial&1);Generator g=generators[type];double begin=cpu_now(),wall=now();
  for(unsigned i=0;i<5000;++i){g(out,i+trial*5000);sink+=out[i%BLOCK];}
  double cpu=cpu_now()-begin;double elapsed=now()-wall;
  printf("%s{\"kind\":\"%s\",\"cpu_us_per_frame\":%.6f,\"wall_us_per_frame\":%.6f}",trial||order?",":"",type?"words":"reference",cpu*1e6/5000,elapsed*1e6/5000);
 }
 printf("],\"sink\":%u}\n",sink);return 0;
}
