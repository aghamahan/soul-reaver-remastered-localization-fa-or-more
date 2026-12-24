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

// appended after loader_head.c (from naps_native_v3.c) by build.sh
struct pspan { uint64_t logical,len,comp,complen; int32_t uncomplen;
               uint32_t type,force,present; };
static void nop_at(uint64_t va,int n,const unsigned char*expect){
    if(memcmp(base+va,expect,n)){fprintf(stderr,"nop site %llx mismatch %02x\n",
        (unsigned long long)va,(unsigned char)base[va]);exit(2);}
    memset(base+va,0x90,n);
}
int main(int argc,char**argv){
    // argv: elf model nopmask label
    load_image(argv[1],0);
    int mask=atoi(argv[3]);
    // check separation: NOP individual serializer reject paths
    if(mask&1){ static const unsigned char e[]={0x0f,0x84,0x30,0x06,0x00,0x00};
        nop_at(0x6fe83,6,e); }              // C1 entry[16k] must be RUN
    if(mask&2){ static const unsigned char e[]={0xe9,0xf0,0x05,0x00,0x00};
        nop_at(0x6fec4,5,e); }              // C2 adjacent RUN
    if(mask&4){ if((unsigned char)base[0x704b7]!=0x74){fprintf(stderr,"window site\n");return 2;}
        base[0x704b7]=(char)0xeb; }         // C5 window delta >=0x100
    if(mask&8){ static const unsigned char e[]={0x0f,0x87,0x4f,0x05,0x00,0x00};
        nop_at(0x6ff64,6,e); }              // C4 capacity
    if(mask&16){ static const unsigned char e[]={0x0f,0x87,0xb9,0x05,0x00,0x00};
        nop_at(0x6fefa,6,e);
        static const unsigned char e2[]={0x0f,0x84,0xa9,0x05,0x00,0x00};
        nop_at(0x6ff0a,6,e2); }             // C3 plan_ac>15 / null ptr
    FILE*f=fopen(argv[2],"rb"); if(!f){perror("model");return 2;}
    uint64_t hdr[4]; if(fread(hdr,8,4,f)!=4)return 2;
    uint64_t nsp=hdr[0],nb=hdr[1],tlog=hdr[2],tcomp=hdr[3];
    struct pspan*sp=malloc(nsp*sizeof(*sp));
    if(fread(sp,sizeof(*sp),nsp,f)!=nsp)return 2;
    uint64_t*bounds=malloc(nb*8); unsigned char*flags=malloc(nb);
    for(uint64_t i=0;i<nb;i++){ unsigned char rec[16];
        if(fread(rec,1,16,f)!=16)return 2;
        memcpy(&bounds[i],rec,8); flags[i]=rec[8]; }
    fclose(f);
    char*plan=calloc(1,0x480);
    *(void**)plan=sp; *(uint64_t*)(plan+8)=nsp;
    *(uint64_t*)(plan+0x10)=tcomp; *(uint64_t*)(plan+0x18)=tlog;
    *(uint64_t**)(plan+0x20)=bounds; *(unsigned char**)(plan+0x28)=flags;
    *(uint32_t*)(plan+0x30)=nb;
    *(uint32_t*)(plan+0xac)=0;
    *(uint32_t*)(plan+0xb0)=tlog/0x40000+2;
    *(uint32_t*)(plan+0xb4)=tlog/0x40000+2;
    void*blob=NULL;
    long size=((gen_fn)(base+0x87d50))(plan,&blob);
    printf("%s mask=%d generate size=%ld %s\n",argv[4],mask,size,
           size?"OK":"REJECTED (generator rejected the model)");
    if(!size||!blob) return 0;
    char*model=calloc(1,0x100);
    int r=((parse_fn)(base+0x8ef20))(blob,size,model);
    printf("  parse r=%d err=%s\n",r,((err_fn)(base+0x8e780))());
    if(r) return 0;
    uint32_t*m=(uint32_t*)model;
    printf("  model nbounds=%u f1=%u f2=%u ac=%u b0=%u b4=%u entries=%u entoff=%u bndoff=%u\n",
           m[0],m[1],m[2],m[3],m[4],m[5],m[6],m[12],m[14]);
    typedef void (*dec_fn)(void*,void*);
    long run=0,normal=0,term=0,adj=0,bad16=0,firstbad=-1; int prevrun=0;
    for(uint32_t i=0;i<m[6];i++){ int32_t d[10]={0};
        ((dec_fn)(base+0x707f0))((char*)blob+m[12]+i*9,d);
        int isrun=d[0]!=0;
        if(isrun)run++; else normal++;
        if(!isrun&&d[1])term++;
        if(isrun&&prevrun)adj++;
        if(i%16==0&&!isrun){bad16++; if(firstbad<0)firstbad=i;}
        prevrun=isrun;
    }
    printf("  entries total=%u run=%ld normal=%ld terminal_like=%ld adjRUN=%ld bad16=%ld firstbad16=%ld\n",
           m[6],run,normal,term,adj,bad16,firstbad);
    void*out=NULL; uint64_t n=0;
    r=((graph_fn)(base+0x8f130))(model,&out,&n);
    printf("  graph r=%d spans=%llu err=%s\n",r,(unsigned long long)n,
           ((err_fn)(base+0x8e780))());
    if(!r&&out){
        // verify against present spans in order: logical/comp/len
        uint64_t gi=0,bad=0,firstbadspan=-1;
        for(uint64_t i=0;i<nsp;i++){ if(!sp[i].present)continue;
            if(gi>=n){bad++;break;}
            char*s=(char*)out+gi*0x30;
            uint64_t gl=*(uint64_t*)(s+0x18),gc=*(uint64_t*)(s+8);
            uint32_t glen=*(uint32_t*)(s+0x20);
            if(gl!=sp[i].logical||gc!=sp[i].comp||glen!=(uint32_t)sp[i].len){
                if(firstbadspan<0){firstbadspan=i;
                    printf("  first mismatch plan %llu graph %llu logical %llx/%llx comp %llx/%llx len %x/%llx\n",
                      (unsigned long long)i,(unsigned long long)gi,
                      (unsigned long long)gl,(unsigned long long)sp[i].logical,
                      (unsigned long long)gc,(unsigned long long)sp[i].comp,
                      glen,(unsigned long long)sp[i].len);}
                bad++;
            }
            gi++;
        }
        printf("  graph verify present=%llu mismatches=%llu\n",
               (unsigned long long)gi,(unsigned long long)bad);
    }
    return 0;
}
