// Fast mirror of serializer 0x6fb30 entry generation + v3/v4 gap marking.
// Sweep: force pattern (base RUN positions), discontinuity pairs,
// gap segment count/positions, seeds. Reports bad16 (C1) / adjacent RUN (C2).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
static uint64_t rngs;
static uint64_t rnd(void){rngs^=rngs<<13;rngs^=rngs>>7;rngs^=rngs<<17;return rngs;}
// gaps/in_gap length n (plan spans); terminal appended inside.
// mode 0 orig 3 v3 4 v4. Returns bad16 count, firstbad via ptr, entries via ptr.
static long simulate(const unsigned char*gaps0,const unsigned char*in_gap,int n,
                     int mode,long*firstbad,long*entries_out,long*adj_out){
    int N=n+1;
    unsigned char*gaps=malloc(N); memcpy(gaps,gaps0,n); gaps[n]=1;
    long entries=0,bad16=0,adj=0; *firstbad=-1; int prevrun=0;
    for(int i=0;i<N;i++){
        int terminal=(i==n);
        if(mode==3&&i<n&&in_gap[i]&&i+1<N)gaps[i+1]=1;
        if(mode==4&&i<n&&in_gap[i]&&i+1<N&&!(i+1<n&&in_gap[i+1]))gaps[i+1]=1;
        int insert=0;
        if(gaps[i]!=0)insert=1;
        else if(entries%16==0)insert=1;
        else{
            long r14=entries; int rbx=i+1,j=i;
            for(;;){
                if(gaps[j]>=1)r14++;
                if(r14%16==0){insert=1;break;}
                if(rbx>=N)break;
                r14++;rbx++;j++;
                if(r14%16==0)break;
            }
        }
        if(insert){
            if(entries%16==0){/* RUN at boundary ok */}
            if(prevrun)adj++;
            prevrun=1;entries++;
        }
        if(entries%16==0){bad16++;if(*firstbad<0)*firstbad=entries;}
        prevrun=0;entries++;
        (void)terminal;
    }
    free(gaps);*entries_out=entries;*adj_out=adj;return bad16;
}
// base RUN span positions given discontinuity gaps (orig pass)
static void base_force(const unsigned char*disc,int n,unsigned char*force){
    int N=n+1; unsigned char*g=malloc(N);memcpy(g,disc,n);g[n]=1;
    long entries=0; memset(force,0,n);
    for(int i=0;i<N;i++){
        int insert=0;
        if(g[i]!=0)insert=1;
        else if(entries%16==0)insert=1;
        else{long r14=entries;int rbx=i+1,j=i;
            for(;;){if(g[j]>=1)r14++;if(r14%16==0){insert=1;break;}
                if(rbx>=N)break;r14++;rbx++;j++;if(r14%16==0)break;}}
        if(insert){if(i<n)force[i]=1;entries++;}
        entries++;
    }
    free(g);
}

int main(int argc,char**argv){
    int n=81988; int seed=atoi(argv[1]); int gs=atoi(argv[2]);
    unsigned char*disc=malloc(n),*force=malloc(n),*gaps=malloc(n),*in_gap=malloc(n);
    long fb,en,adj;
    rngs=0x9e3779b97f4a7c15ULL+seed*0x100000001b3ULL;
    memset(disc,0,n);
    for(int k=0;k<77;k++){int i=1+rnd()%(n-700);disc[i]=1;if(i+1<n)disc[i+1]=1;}
    disc[n-599]=1;disc[n-95]=1;
    base_force(disc,n,force);
    for(int i=0;i<n;i++)gaps[i]=force[i]||disc[i];
    memset(in_gap,0,n); for(int i=gs;i<gs+55;i++)in_gap[i]=1;
    for(int mode=0;mode<=4;mode+= (mode==0?3:1)){
        long b=simulate(gaps,in_gap,n,mode,&fb,&en,&adj);
        printf("mode=%d bad16=%ld first=%ld adj=%ld entries=%ld\n",mode,b,fb,adj,en);
    }
    FILE*f=fopen(argv[3],"wb");
    fwrite(disc,1,n,f);fwrite(force,1,n,f);fwrite(in_gap,1,n,f);fclose(f);
    printf("disc=%d force=%d\n",0,0);
    int dc=0,fc=0;for(int i=0;i<n;i++){dc+=disc[i];fc+=force[i];}
    printf("disc_count=%d force_count=%d gap_start=%d\n",dc,fc,gs);
    return 0;
}
