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
    } else if(patch_mode==3){
        // overlay chunk loop: skip continuation (gap) segments
        static const unsigned char cave[47]={
          0x4c,0x39,0xf6, 0x0f,0x86,0,0,0,0, 0x48,0x85,0xc9, 0x74,28,
          0x48,0x8b,0x7d,0x10, 0x48,0x8b,0x7f,0x10, 0x48,0x85,0xff, 0x74,15,
          0xf6,0x44,0x0f,0xff,0x40, 0x74,8, 0x49,0x89,0xf6, 0xe9,0,0,0,0, 0xe9,0,0,0,0};
        unsigned char c[47]; memcpy(c,cave,47);
        uint64_t C=0x193ed1;
        int32_t d;
        d=(int32_t)(0x8a268-(C+9)); memcpy(c+5,&d,4);
        d=(int32_t)(0x8a268-(C+42)); memcpy(c+38,&d,4);
        d=(int32_t)(0x8a290-(C+47)); memcpy(c+43,&d,4);
        memcpy(base+C,c,47);
        unsigned char site[9]={0xe9,0,0,0,0,0x90,0x90,0x90,0x90};
        d=(int32_t)(C-(0x8a287+5)); memcpy(site+1,&d,4);
        memcpy(base+0x8a287,site,9);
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

static uint64_t *edit_bounds=NULL;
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
    if(edit_bounds && !r){
        uint32_t *mm=(uint32_t*)model;
        unsigned char *bp=(unsigned char*)blob+mm[14];
        for(int i=0;i<nbounds;i++) for(int k=0;k<5;k++) bp[i*6+k]=(edit_bounds[i]>>(8*k))&0xff;
        memset(model,0,0x100);
        r=((parse_fn)(base+0x8ef20))(blob,size,model);
    }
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
typedef long (*overlay_fn)(void*,void*,void*,void*,uint64_t,uint32_t,void*,void*,char*,uint64_t);
static unsigned char base_data[0x40000];
static int read_cb(void *ctx,uint64_t logical,unsigned char *buf){
    (void)ctx; memcpy(buf,base_data+logical,0x40000); return 0;
}
int main(int argc,char**argv){
    int mode = argc>2 ? (!strcmp(argv[2],"v1")?1:!strcmp(argv[2],"v2")?2:!strcmp(argv[2],"overlay")?3:0) : 0;
    load_image(argv[1], mode);
    printf("mode=%s\n",argc>2?argv[2]:"original");
    memset(base_data,0x11,sizeof base_data);
    /* base model / plan struct 0x480 */
    char *model=calloc(1,0x480);
    struct span *bspans=calloc(4,sizeof(struct span));
    for(int i=0;i<4;i++) bspans[i]=(struct span){i,i*B,i*0x4000ULL,0x4000,B,0,0};
    /* span struct fields as overlay expects: +0 id,+4 entry,+8 comp,+0x10 complen,+0x18 logical,+0x20 len */
    for(int i=0;i<4;i++){
        char *s=(char*)bspans+i*0x30;
        *(uint32_t*)(s+0)=i; *(uint32_t*)(s+4)=i;
        *(uint64_t*)(s+8)=i*0x4000ULL; *(uint64_t*)(s+0x10)=0x4000;
        *(uint64_t*)(s+0x18)=i*B; *(uint32_t*)(s+0x20)=B;
    }
    uint64_t *bbounds=malloc(4*8); unsigned char *bflags=calloc(4,1);
    bbounds[0]=0; bbounds[1]=0; bbounds[2]=0; bbounds[3]=0x40000; bflags[3]=0x40;
    *(void**)model=bspans; *(uint64_t*)(model+8)=4;
    *(uint64_t*)(model+0x10)=0x10000; *(uint64_t*)(model+0x18)=0x40000;
    *(uint64_t**)(model+0x20)=bbounds; *(unsigned char**)(model+0x28)=bflags;
    *(uint32_t*)(model+0x30)=4;
    *(uint32_t*)(model+0xac)=0; *(uint32_t*)(model+0xb0)=3; *(uint32_t*)(model+0xb4)=3;
    /* patch files: [0,0x18000) and [0x30000,0x40000), gap between */
    static unsigned char pdata1[0x18000], pdata2[0x10000];
    memset(pdata1,0x22,sizeof pdata1); memset(pdata2,0x33,sizeof pdata2);
    struct { uint64_t off,size; void *data; } pfiles[2]={
        {0,0x18000,pdata1},{0x30000,0x10000,pdata2}};
    uint64_t bounds[]={0,0x18000,0x30000,0x40000};
    unsigned char flags[]={0,0x40,0,0x40};
    struct { uint64_t terminal; uint64_t *bounds; unsigned char *flags; uint64_t count; void *cb; void *ctx; } bs=
        {0x40000,bounds,flags,4,NULL,NULL};
    char *out=calloc(1,0x480); char err[0x190]={0};
    long r=((overlay_fn)(base+0x88790))(model,(void*)read_cb,NULL,pfiles,2,0,&bs,out,err,sizeof err);
    printf("overlay r=%ld err=%s\n",r,err);
    if(r) return 0;
    uint64_t nsp=*(uint64_t*)(model+8);
    printf("plan spans=%llu terminal=0x%llx nbounds=%u\n",(unsigned long long)nsp,
        (unsigned long long)*(uint64_t*)(model+0x18),*(uint32_t*)(model+0x30));
    struct span *sp=*(void**)model;
    for(uint64_t i=0;i<nsp;i++){
        char *s=(char*)sp+i*0x30;
        printf("  span %llu id=%u entry=%u comp=0x%llx complen=0x%llx logical=0x%llx len=0x%x\n",
          (unsigned long long)i,*(uint32_t*)s,*(uint32_t*)(s+4),
          (unsigned long long)*(uint64_t*)(s+8),(unsigned long long)*(uint64_t*)(s+0x10),
          (unsigned long long)*(uint64_t*)(s+0x18),*(uint32_t*)(s+0x20));
    }
    void *blob=NULL;
    long size=((gen_fn)(base+0x87d50))(model,&blob);
    printf("generate size=%ld\n",size);
    if(!blob||!size) return 0;
    char *m2=calloc(1,0x100);
    int pr=((parse_fn)(base+0x8ef20))(blob,size,m2);
    printf("parse r=%d\n",pr);
    void *gout=NULL; uint64_t gn=0;
    int gr=((graph_fn)(base+0x8f130))(m2,&gout,&gn);
    printf("span graph r=%d spans=%llu err=%s\n",gr,(unsigned long long)gn,((err_fn)(base+0x8e780))());
    if(!gr&&gout) for(uint64_t i=0;i<gn;i++){
        char *s=(char*)gout+i*0x30;
        printf("  graph span %llu logical=0x%llx len=0x%x comp=0x%llx\n",(unsigned long long)i,
          (unsigned long long)*(uint64_t*)(s+0x18),*(uint32_t*)(s+0x20),
          (unsigned long long)*(uint64_t*)(s+8));
    }
    return 0;
}
