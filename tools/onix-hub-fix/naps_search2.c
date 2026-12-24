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

static void run_case(const char *name, struct span *spans, int nspans,
                     uint64_t *bounds, unsigned char *flags, int nbounds){
    char *plan=calloc(1,0x100);
    *(void**)plan=spans; *(uint64_t*)(plan+8)=nspans;
    uint64_t term=bounds[nbounds-1];
    *(uint64_t*)(plan+0x10)=0x4000*(nspans); *(uint64_t*)(plan+0x18)=term;
    *(uint64_t**)(plan+0x20)=bounds; *(unsigned char**)(plan+0x28)=flags;
    *(uint32_t*)(plan+0x30)=nbounds;
    *(uint32_t*)(plan+0xac)=0;
    *(uint32_t*)(plan+0xb0)=term/0x40000+2;
    *(uint32_t*)(plan+0xb4)=term/0x40000+2;
    void *blob=NULL;
    long size=((gen_fn)(base+0x87d50))(plan,&blob);
    printf("[%s] generate size=%ld blob=%p\n",name,size,blob);
    if(!blob||!size){ printf("  generator rejected\n"); return; }
    char *model=calloc(1,0x100);
    int r=((parse_fn)(base+0x8ef20))(blob,size,model);
    printf("  parse r=%d err=%s\n",r,((err_fn)(base+0x8e780))());
    { unsigned char *b=blob; printf("  blob:"); for(long i=0;i<size;i++) printf(" %02x",b[i]); printf("\n");
      uint32_t *m=(uint32_t*)model; printf("  model:"); for(int i=0;i<16;i++) printf(" %u",m[i]); printf("\n"); }
    if(r) return;
    { typedef void (*dec_fn)(void*,void*); uint32_t *m=(uint32_t*)model;
      for(uint32_t i=0;i<m[6];i++){ int32_t d[10]={0};
        ((dec_fn)(base+0x707f0))((char*)blob+m[12]+i*9,d);
        printf("  entry %u:",i); for(int k=0;k<10;k++) printf(" %d",d[k]); printf("\n"); } }
    void *out=NULL; uint64_t n=0;
    r=((graph_fn)(base+0x8f130))(model,&out,&n);
    printf("  span graph r=%d spans=%llu err=%s\n",r,(unsigned long long)n,((err_fn)(base+0x8e780))());
    if(!r && out){
        for(uint64_t i=0;i<n;i++){
            char *s=(char*)out+i*0x30;
            printf("    span %llu logical=0x%llx len=0x%x comp=0x%llx\n",
              (unsigned long long)i,(unsigned long long)*(uint64_t*)(s+0x18),
              *(uint32_t*)(s+0x20),(unsigned long long)*(uint64_t*)(s+8));
        }
    }
}


#define B 0x10000ULL
#define SP(i) {(i)*B,B,(i)*0x4000ULL,0x4000,B,0,1}
static int quiet_graph(struct span *spans,int nspans,uint64_t *bounds,unsigned char *flags,int nbounds,char *err,int errsz){
    char *plan=calloc(1,0x100);
    *(void**)plan=spans; *(uint64_t*)(plan+8)=nspans;
    uint64_t term=bounds[nbounds-1];
    *(uint64_t*)(plan+0x10)=0x4000*(nspans); *(uint64_t*)(plan+0x18)=term;
    /* dummy increasing bounds for generation; real bounds edited into blob */
    uint64_t *dummy=malloc(nbounds*8); unsigned char *dfl=calloc(nbounds,1);
    for(int i=0;i<nbounds;i++) dummy[i]=term*i/(nbounds-1);
    dfl[nbounds-1]=0x40;
    *(uint64_t**)(plan+0x20)=dummy; *(unsigned char**)(plan+0x28)=dfl;
    *(uint32_t*)(plan+0x30)=nbounds;
    *(uint32_t*)(plan+0xb0)=term/0x40000+2;
    *(uint32_t*)(plan+0xb4)=term/0x40000+2;
    void *blob=NULL;
    long size=((gen_fn)(base+0x87d50))(plan,&blob);
    if(!blob||!size){ snprintf(err,errsz,"genfail"); return -99; }
    char *model=calloc(1,0x100);
    int r=((parse_fn)(base+0x8ef20))(blob,size,model);
    if(r){ snprintf(err,errsz,"parsefail"); return -98; }
    uint32_t *m=(uint32_t*)model;
    unsigned char *bp=(unsigned char*)blob+m[14];
    for(int i=0;i<nbounds;i++){
        for(int k=0;k<5;k++) bp[i*6+k]=(bounds[i]>>(8*k))&0xff;
        bp[i*6+5]=flags[i];
    }
    memset(model,0,0x100);
    r=((parse_fn)(base+0x8ef20))(blob,size,model);
    if(r){ snprintf(err,errsz,"reparsefail"); return -97; }
    void *out=NULL; uint64_t n=0;
    r=((graph_fn)(base+0x8f130))(model,&out,&n);
    snprintf(err,errsz,"%s",((err_fn)(base+0x8e780))());
    return r;
}

static uint64_t rng_state=0x12345678abcdefULL;
static uint64_t rnd(void){ rng_state^=rng_state<<13; rng_state^=rng_state>>7; rng_state^=rng_state<<17; return rng_state; }
int main(int argc,char**argv){
    int mode = argc>2 ? (!strcmp(argv[2],"v1")?1:!strcmp(argv[2],"v2")?2:0) : 0;
    load_image(argv[1], mode);
    for(int trial=0;trial<200000;trial++){
        rng_state=0x12345678abcdefULL+trial*0x9e3779b97f4a7c15ULL;
        int nsp=1+rnd()%6;
        struct span sp[6]; uint64_t pos=0;
        for(int i=0;i<nsp;i++){
            uint64_t len=(1+rnd()%4)*0x8000ULL;
            sp[i]=(struct span){pos,len,pos/4,0x4000,len,0,1};
            pos+=len+(rnd()%3)*0x8000ULL; /* gap */
        }
        uint64_t term=pos+0x10000;
        int nb=3+rnd()%5;
        uint64_t bd[8]; unsigned char fl[8];
        bd[0]=0; bd[nb-1]=term;
        for(int i=1;i<nb-1;i++) bd[i]=(rnd()%(term/0x8000))*0x8000ULL;
        /* sort middle */
        for(int i=1;i<nb-1;i++) for(int j=i+1;j<nb-1;j++) if(bd[j]<bd[i]){uint64_t t=bd[i];bd[i]=bd[j];bd[j]=t;}
        int bad=0; for(int i=1;i<nb;i++) if(bd[i]<=bd[i-1]) bad=1;
        if(bad) continue;
        for(int i=0;i<nb-1;i++) fl[i]=(rnd()&1)?0x40:0;
        fl[nb-1]=0x40;
        char err[256];
        int r=quiet_graph(sp,nsp,bd,fl,nb,err,sizeof err);
        const char *cat = r==0?"OK":strstr(err,"No NAPS CblockInfo starts")?"NOENTRY":strstr(err,"used")?"USED":strstr(err,"crosses")?"CROSS":"OTHER";
        printf("%d %s %s\n",trial,cat,err);
    }
    return 0;
}
