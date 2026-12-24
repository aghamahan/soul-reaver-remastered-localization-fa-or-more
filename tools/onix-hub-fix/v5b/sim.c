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
int main(void){
    int n=81988;
    unsigned char*disc=malloc(n),*force=malloc(n),*gaps=malloc(n),*in_gap=malloc(n);
    long fb,en,adj;
    // sweep A: seeds x gap_start offsets, disc pairs (re-encoded relocation:
    // discontinuity into appended area and back), appended/meta disc
    int badA=0,totA=0;
    for(int seed=0;seed<40;seed++){
        rngs=0x9e3779b97f4a7c15ULL+seed*0x100000001b3ULL;
        memset(disc,0,n);
        for(int k=0;k<77;k++){int i=1+rnd()%(n-700);disc[i]=1;if(i+1<n)disc[i+1]=1;}
        disc[n-599]=1;disc[n-95]=1;
        base_force(disc,n,force);
        for(int i=0;i<n;i++)gaps[i]=force[i]||disc[i];
        for(int gs=20000;gs<60000;gs+=997){
            memset(in_gap,0,n);
            for(int i=gs;i<gs+55;i++)in_gap[i]=1;
            totA++;
            long b=simulate(gaps,in_gap,n,4,&fb,&en,&adj);
            if(b||adj){badA++;printf("A seed=%d gap_start=%d bad16=%ld first=%ld adj=%ld entries=%ld\n",seed,gs,b,fb,adj,en);}
        }
    }
    printf("A disc-pairs v4 bad %d/%d\n",badA,totA);
    // sweep B: multiple gap segments totaling 55
    int badB=0,totB=0;
    for(int seed=0;seed<40;seed++){
        rngs=0x1234567ULL+seed*0x9e3779b97f4a7c15ULL;
        memset(disc,0,n);
        for(int k=0;k<77;k++){int i=1+rnd()%(n-700);disc[i]=1;if(i+1<n)disc[i+1]=1;}
        disc[n-599]=1;disc[n-95]=1;
        base_force(disc,n,force);
        for(int i=0;i<n;i++)gaps[i]=force[i]||disc[i];
        for(int nseg=2;nseg<=11;nseg++){
            memset(in_gap,0,n); int rem=55;
            for(int s=0;s<nseg;s++){
                int len=(s==nseg-1)?rem:1+rnd()%(rem-(nseg-s-1));
                if(len<1)len=1; if(len>rem-(nseg-s-1))len=rem-(nseg-s-1);
                rem-=len;
                int gs=5000+s*(60000/nseg)+(rnd()%3000);
                for(int i=gs;i<gs+len&&i<n;i++)in_gap[i]=1;
            }
            totB++;
            long b=simulate(gaps,in_gap,n,4,&fb,&en,&adj);
            long b3=simulate(gaps,in_gap,n,3,&fb,&en,&adj);
            if(b||adj){badB++;printf("B seed=%d nseg=%d v4 bad16=%ld first=%ld adj=%ld (v3 bad16=%ld)\n",seed,nseg,b,fb,adj,b3);}
        }
    }
    printf("B multi-gap v4 bad %d/%d\n",badB,totB);
    // sweep C: gap length / position fine sweep, one seed, disc pairs
    rngs=42; memset(disc,0,n);
    for(int k=0;k<77;k++){int i=1+rnd()%(n-700);disc[i]=1;disc[i+1]=1;}
    disc[n-599]=1;disc[n-95]=1; base_force(disc,n,force);
    for(int i=0;i<n;i++)gaps[i]=force[i]||disc[i];
    int badC=0,totC=0;
    for(int gs=1000;gs<n-1000;gs+=13){
        memset(in_gap,0,n); for(int i=gs;i<gs+55;i++)in_gap[i]=1;
        totC++; long b=simulate(gaps,in_gap,n,4,&fb,&en,&adj);
        if(b||adj){badC++; if(badC<=10)printf("C gap_start=%d bad16=%ld first=%ld adj=%ld\n",gs,b,fb,adj);}
    }
    printf("C fine gap_start v4 bad %d/%d\n",badC,totC);
    return 0;
}
// (extra sweep appended via main2 in sim2.c)
