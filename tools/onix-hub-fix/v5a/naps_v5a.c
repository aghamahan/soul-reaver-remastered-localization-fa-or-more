// Native offline harness: map Onix Hub ELF image, stub GOT with host libc,
// run generate(0x87d50) -> parse(0x8ef20) -> span-graph(0x8f130) on synthetic plans.
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <dlfcn.h>
#include <sys/mman.h>
#include <errno.h>

static char *base;
static long generic_stub(void){ return 0; }
static int dummy_int;
static void *dummy_ptr;
extern char **environ;

struct gotent { uint64_t off; const char *name; };
static struct gotent got[] = {
#include "got_init.h"
};

typedef long (*gen_fn)(void*, void**);
typedef int (*parse_fn)(void*, long, void*);
typedef int (*graph_fn)(void*, void**, uint64_t*);
typedef const char* (*err_fn)(void);

static void load_image(const char *path, int patch_mode){
    FILE *f=fopen(path,"rb"); fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
    char *buf=malloc(sz); if(fread(buf,1,sz,f)!=(size_t)sz){perror("read");exit(1);} fclose(f);
    base=mmap(NULL,0x1100000,PROT_READ|PROT_WRITE|PROT_EXEC,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(base==MAP_FAILED){perror("mmap");exit(1);}
    memcpy(base,buf+0x4000,sz-0x4000<0xc24000?sz-0x4000:0xc24000);
    // RELATIVE relocations: add base to stored addend
    // parse .rela.dyn at file offset 0xc06500, VA 0xc02500; entries 24 bytes
    // simpler: scan via known section from readelf is brittle; use ELF headers
    uint64_t phoff=*(uint64_t*)(buf+0x20); int phnum=*(uint16_t*)(buf+0x38);
    uint64_t dyn_va=0,dyn_sz=0;
    for(int i=0;i<phnum;i++){
        char *ph=buf+phoff+i*56;
        if(*(uint32_t*)ph==2){ dyn_va=*(uint64_t*)(ph+16); dyn_sz=*(uint64_t*)(ph+32); }
    }
    uint64_t rela=0,relasz=0;
    for(uint64_t o=0;o<dyn_sz;o+=16){
        int64_t tag=*(int64_t*)(base+dyn_va+o); uint64_t val=*(uint64_t*)(base+dyn_va+o+8);
        if(tag==7) rela=val; if(tag==8) relasz=val;
    }
    for(uint64_t o=0;o<relasz;o+=24){
        uint64_t off=*(uint64_t*)(base+rela+o);
        uint64_t info=*(uint64_t*)(base+rela+o+8);
        int64_t add=*(int64_t*)(base+rela+o+16);
        if((info&0xffffffff)==8) *(uint64_t*)(base+off)=(uint64_t)base+add; // RELATIVE
    }
    for(unsigned i=0;i<sizeof(got)/sizeof(got[0]);i++){
        void *p=NULL;
        if(!strcmp(got[i].name,"__error")) p=(void*)({ static int e; &e; });
        else if(!strcmp(got[i].name,"environ")) p=&environ;
        else if(!strcmp(got[i].name,"__stdoutp")||!strcmp(got[i].name,"__stderrp")) p=&dummy_ptr;
        else if(!strcmp(got[i].name,"__isthreaded")||!strcmp(got[i].name,"__mb_cur_max")) p=&dummy_int;
        else p=dlsym(RTLD_DEFAULT,got[i].name);
        if(!p) p=(void*)generic_stub;
        *(void**)(base+got[i].off)=p;
    }
    if(patch_mode==1){
        // v1: 0x8f2ae je 8f2e7 -> jmp 8f2e7 (always consume continuation)
        if((unsigned char)base[0x8f2ae]!=0x74){fprintf(stderr,"patch site byte %02x\n",(unsigned char)base[0x8f2ae]);exit(1);}
        base[0x8f2ae]=(char)0xeb;
    } else if(patch_mode==2){
        // v2: continuation consumed only if a CblockInfo starts exactly there;
        // otherwise skipped (base shared-block continuation). State [rbp-0x58]:
        // 0=no span yet, 1=seen, 3=inside continuation segment.
        static const struct { uint64_t va; unsigned char bytes[26]; int n; } patches[] = {
          {0x8f121, {0x80,0x7d,0xa8,0x03, 0x0f,0x84,0x76,0x05,0x00,0x00, 0xe9,0x9a,0x06,0x00,0x00}, 15},
          {0x8f2ae, {0x75,0x06, 0x80,0x65,0xa8,0x01, 0xeb,0x31, 0x80,0x7d,0xa8,0x00,
                     0x0f,0x84,0x67,0x05,0x00,0x00, 0xc6,0x45,0xa8,0x03, 0xeb,0x21, 0x90,0x90}, 26},
          {0x8f41e, {0x0f,0x85,0xfd,0xfc,0xff,0xff}, 6},
        };
        for(unsigned i=0;i<sizeof(patches)/sizeof(patches[0]);i++)
            memcpy(base+patches[i].va, patches[i].bytes, patches[i].n);
    }
}

struct span { uint64_t logical; uint64_t len; uint64_t comp; uint64_t complen; int32_t uncomplen; uint32_t f24; uint64_t f28; };


static long plan_ac=-1, plan_b0=-1, plan_b4=-1;
static int dump_blob=0;
static void run_case(const char *name, struct span *spans, int nspans,
                     uint64_t *bounds, unsigned char *flags, int nbounds){
    char *plan=calloc(1,0x100);
    *(void**)plan=spans; *(uint64_t*)(plan+8)=nspans;
    uint64_t term=nbounds?bounds[nbounds-1]:0;
    *(uint64_t*)(plan+0x10)=0x4000*(nspans); *(uint64_t*)(plan+0x18)=term;
    *(uint64_t**)(plan+0x20)=bounds; *(unsigned char**)(plan+0x28)=flags;
    *(uint32_t*)(plan+0x30)=nbounds;
    *(uint32_t*)(plan+0xac)= plan_ac>=0?(uint32_t)plan_ac:0;
    *(uint32_t*)(plan+0xb0)= plan_b0>=0?(uint32_t)plan_b0:(uint32_t)(term/0x40000+2);
    *(uint32_t*)(plan+0xb4)= plan_b4>=0?(uint32_t)plan_b4:(uint32_t)(term/0x40000+2);
    void *blob=NULL;
    long size=((gen_fn)(base+0x87d50))(plan,&blob);
    printf("[%s] generate size=%ld %s\n",name,size,(!blob||!size)?"REJECTED":"ok");
    if(!blob||!size) return;
    if(dump_blob){ unsigned char *b=blob; printf("  blob:"); for(long i=0;i<size;i++) printf(" %02x",b[i]); printf("\n"); }
    char *model=calloc(1,0x100);
    int r=((parse_fn)(base+0x8ef20))(blob,size,model);
    printf("  parse r=%d err=%s\n",r,((err_fn)(base+0x8e780))());
    if(r) return;
    { typedef void (*dec_fn)(void*,void*); uint32_t *m=(uint32_t*)model;
      printf("  model:"); for(int i=0;i<16;i++) printf(" %u",m[i]); printf("\n  entries(%u): ",m[6]);
      for(uint32_t i=0;i<m[6];i++){ int32_t d[10]={0};
        ((dec_fn)(base+0x707f0))((char*)blob+m[12]+i*9,d);
        printf("%c", d[0]?'R':(d[1]?'T':'.')); }
      printf("\n"); }
    void *out=NULL; uint64_t n=0;
    r=((graph_fn)(base+0x8f130))(model,&out,&n);
    printf("  graph r=%d spans=%llu err=%s\n",r,(unsigned long long)n,((err_fn)(base+0x8e780))());
    if(!r && out && n<=20) for(uint64_t i=0;i<n;i++){ char *s=(char*)out+i*0x30;
        printf("    span %llu logical=0x%llx len=0x%x comp=0x%llx\n",(unsigned long long)i,
          (unsigned long long)*(uint64_t*)(s+0x18),*(uint32_t*)(s+0x20),(unsigned long long)*(uint64_t*)(s+8)); }
}
/* contiguous spans step B, f28=0 (realistic: generate gap_before=0 except first) */
#define B 0x10000ULL
static struct span *mk(int n, uint64_t step, int f28all){
    struct span *sp=calloc(n,sizeof(*sp));
    for(int i=0;i<n;i++){ sp[i].logical=i*step; sp[i].len=step; sp[i].comp=i*0x4000ULL;
        sp[i].complen=0x4000; sp[i].uncomplen=(int32_t)step; sp[i].f28=f28all?1:0; }
    return sp;
}
/* pre present, L gap, post present; bounds 4 */
static void stretch(const char *name,int pre,int L,int post,int f28all,int post_f28){
    int n=pre+L+post; struct span *sp=mk(n,B,f28all);
    if(post_f28 && post) sp[pre+L].f28=1;
    uint64_t bd[4]={0,pre*B,(pre+L)*B,(uint64_t)n*B};
    unsigned char fl[4]={0,0x40,0,0x40};
    if(post==0){ bd[2]=bd[3]; fl[2]=0x40; }
    run_case(name,sp,n,bd,fl,4);
}
int main(int argc,char**argv){
    load_image(argv[1],0);
    printf("elf=%s\n",argv[1]);
    /* A: alignment / lookahead mutation */
    stretch("A1 pre1 gap11 post1 f28=0",1,11,1,0,0);
    stretch("A2 pre1 gap12 post1 f28=0",1,12,1,0,0);
    stretch("A3 pre1 gap14 post1 f28=0 (control)",1,14,1,0,0);
    stretch("A4 pre1 gap11 post1 post_f28=1",1,11,1,0,1);
    stretch("A5 pre1 gap11 post1 f28all=1 (old harness style)",1,11,1,1,0);
    stretch("A6 pre10 gap5 post10 f28=0",10,5,10,0,0);
    stretch("A7 pre1 gap55 post10 f28=0",1,55,10,0,0);
    /* B: natural RUN adjacent to forced RUN */
    stretch("B1 all f28=1 gap2 (RUN before every span)",3,2,3,1,0);
    { /* gap_before=1 on gap spans and post, contiguous otherwise */
      int n=20; struct span *sp=mk(n,B,0); sp[5].f28=1; sp[6].f28=1; sp[7].f28=1;
      uint64_t bd[4]={0,5*B,7*B,20*B}; unsigned char fl[4]={0,0x40,0,0x40};
      run_case("B2 natural RUN at gap+post",sp,n,bd,fl,4); }
    /* C: gap at end (next = terminal span) */
    stretch("C1 pre3 gap2 post0",3,2,0,0,0);
    stretch("C2 pre1 gap14 post0",1,14,0,0,0);
    stretch("C3 pre14 gap1 post0",14,1,0,0,0);
    /* D: multiple gaps */
    { int pre=1,L1=5,mid=3,L2=5,post=3,n=pre+L1+mid+L2+post;
      struct span *sp=mk(n,B,0);
      uint64_t bd[6]={0,pre*B,(pre+L1)*B,(pre+L1+mid)*B,(pre+L1+mid+L2)*B,(uint64_t)n*B};
      unsigned char fl[6]={0,0x40,0,0x40,0,0x40};
      run_case("D1 two gaps 1/5/3/5/3",sp,n,bd,fl,6); }
    { int pre=2,L1=10,mid=2,L2=10,post=2,n=pre+L1+mid+L2+post;
      struct span *sp=mk(n,B,0);
      uint64_t bd[6]={0,pre*B,(pre+L1)*B,(pre+L1+mid)*B,(pre+L1+mid+L2)*B,(uint64_t)n*B};
      unsigned char fl[6]={0,0x40,0,0x40,0,0x40};
      run_case("D2 two gaps 2/10/2/10/2",sp,n,bd,fl,6); }
    { int pre=1,L1=1,mid=1,L2=8,post=1,n=pre+L1+mid+L2+post;
      struct span *sp=mk(n,B,0);
      uint64_t bd[6]={0,pre*B,(pre+L1)*B,(pre+L1+mid)*B,(pre+L1+mid+L2)*B,(uint64_t)n*B};
      unsigned char fl[6]={0,0x40,0,0x40,0,0x40};
      run_case("D3 two gaps 1/1/1/8/1",sp,n,bd,fl,6); }
    { int pre=1,L1=1,mid=2,L2=7,post=1,n=pre+L1+mid+L2+post;
      struct span *sp=mk(n,B,0);
      uint64_t bd[6]={0,pre*B,(pre+L1)*B,(pre+L1+mid)*B,(pre+L1+mid+L2)*B,(uint64_t)n*B};
      unsigned char fl[6]={0,0x40,0,0x40,0,0x40};
      run_case("D4 two gaps 1/1/2/7/1",sp,n,bd,fl,6); }
    { int pre=2,L1=1,mid=1,L2=8,post=1,n=pre+L1+mid+L2+post;
      struct span *sp=mk(n,B,0);
      uint64_t bd[6]={0,pre*B,(pre+L1)*B,(pre+L1+mid)*B,(pre+L1+mid+L2)*B,(uint64_t)n*B};
      unsigned char fl[6]={0,0x40,0,0x40,0,0x40};
      run_case("D5 two gaps 2/1/1/8/1",sp,n,bd,fl,6); }
    { int pre=1,L1=2,mid=1,L2=8,post=1,n=pre+L1+mid+L2+post;
      struct span *sp=mk(n,B,0);
      uint64_t bd[6]={0,pre*B,(pre+L1)*B,(pre+L1+mid)*B,(pre+L1+mid+L2)*B,(uint64_t)n*B};
      unsigned char fl[6]={0,0x40,0,0x40,0,0x40};
      run_case("D6 two gaps 1/2/1/8/1",sp,n,bd,fl,6); }
    /* E: span crossing segment boundary */
    { /* span starting in gap, crossing into present; next present */
      struct span sp[]={{0,B,0,0x4000,B,0,0},{B,0x18000,0x4000,0x4000,0x18000,0,0},
                        {0x28000,B,0x8000,0x4000,B,0,0}};
      uint64_t bd[4]={0,B,2*B,0x38000}; unsigned char fl[4]={0,0x40,0,0x40};
      run_case("E1 span starts in gap crosses out",sp,3,bd,fl,4); }
    { /* span starting present, crossing into gap; next span in gap, then present */
      struct span sp[]={{0,0x18000,0,0x4000,0x18000,0,0},{0x18000,0x8000,0x4000,0x4000,0x8000,0,0},
                        {0x20000,B,0x8000,0x4000,B,0,0}};
      uint64_t bd[4]={0,B,2*B,3*B}; unsigned char fl[4]={0,0x40,0,0x40};
      run_case("E2 span starts present crosses into gap",sp,3,bd,fl,4); }
    { /* terminal-like span is last real span, logical inside gap, terminal bound beyond */
      struct span sp[]={{0,B,0,0x4000,B,0,0},{B,B,0x4000,0x4000,B,0,0}};
      uint64_t bd[4]={0,B,3*B,3*B}; unsigned char fl[4]={0,0x40,0x40,0x40};
      run_case("E3 last span inside gap, no post",sp,2,bd,fl,4); }
    /* F: rcx-clobber AFID probe: gap at 0x30000, post at window 0x40000 */
    dump_blob=1;
    stretch("F1 pre3 gap1 post1 window-cross",3,1,1,0,0);
    dump_blob=0;
    /* G: model-input checks */
    plan_ac=16; stretch("G1 plan_ac=16",2,1,2,0,0); plan_ac=-1;
    plan_ac=15; stretch("G2 plan_ac=15",2,1,2,0,0); plan_ac=-1;
    plan_b0=0;  stretch("G3 plan_b0=0",2,1,2,0,0);  plan_b0=-1;
    { struct span *sp=mk(3,B,0); uint64_t bd[1]={3*B}; unsigned char fl[1]={0x40};
      run_case("G4 nbounds=1",sp,3,bd,fl,1); }
    /* H: AFID delta density (no gap segment: bounds all present) */
    for(int t=0;t<5;t++){
        uint64_t step = t==0?0x8000:(t==1?0x2000:(t==2?0x1000:(t==3?0x1800:0x1400)));
        int n=400; struct span *sp=mk(n,step,0);
        uint64_t bd[2]={0,(uint64_t)n*step}; unsigned char fl[2]={0,0x40};
        char nm[64]; snprintf(nm,sizeof nm,"H%d dense step=0x%llx n=400 no-gap",t+1,(unsigned long long)step);
        run_case(nm,sp,n,bd,fl,2);
    }
    /* I: capacity stress: RUN before every span, 5000 spans */
    { int n=5000; struct span *sp=mk(n,B,1);
      uint64_t bd[2]={0,(uint64_t)n*B}; unsigned char fl[2]={0,0x40};
      run_case("I1 5000 spans f28all=1 no-gap",sp,n,bd,fl,2); }
    stretch("I2 pre100 gap100 post100 f28=0",100,100,100,0,0);
    return 0;
}
