# Mirror of serializer 0x6fb30 entry generation + v3/v4 gap marking.
# ser span: gap(0/1), terminal, in_gap_segment
def simulate(gaps, in_gap, mode):
    # gaps includes terminal span at end (gap=1, terminal=1, in_gap=False)
    n=len(gaps); gaps=list(gaps); entries=[]  # (is_run, span_idx, kind)
    for i in range(n):
        terminal = (i==n-1)
        if mode in ('v3','v4') and in_gap[i] and not terminal:
            if mode=='v3':
                if i+1<n: gaps[i+1]=1
            else: # v4: only if next span not in gap segment
                if i+1<n and not in_gap[i+1]: gaps[i+1]=1
        insert=False; kind=None
        if gaps[i]!=0:
            insert=True; kind='gap'
        else:
            r13=len(entries)
            if r13%16==0:
                insert=True; kind='align0'
            else:
                r14=r13; rbx=i+1; j=i
                while True:
                    if gaps[j]>=1: r14+=1
                    if r14%16==0:
                        insert=True; kind='align-lookahead'; break
                    if rbx>=n: break
                    r14+=1; rbx+=1; j+=1
                    if r14%16==0: break
        if insert: entries.append((1,i,kind))
        entries.append((0,i,'terminal' if terminal else 'normal'))
    return entries

def checks(entries):
    bad16=[k for k in range(0,len(entries),16) if not entries[k][0]]
    adj=[k for k in range(len(entries)-1) if entries[k][0] and entries[k+1][0]]
    return bad16,adj

if __name__=='__main__':
    import random
    for trial in range(5):
        rng=random.Random(trial)
        N=42761; gap_start=20000+trial; gap_len=55
        gaps=[0]*N; in_gap=[False]*N
        for i in range(gap_start,gap_start+gap_len): in_gap[i]=True
        # 77 re-encoded discontinuities + appended start + metadata tail start
        disc=set(rng.sample(range(1,N-600),77))|{N-504,N-95}
        for i in disc: gaps[i]=1
        gaps_all=gaps+[1]; in_gap_all=in_gap+[False]
        for mode in ('orig','v3','v4'):
            e=simulate(gaps_all,in_gap_all,mode); b,a=checks(e)
            print(trial,mode,'entries',len(e),'RUN',sum(x[0] for x in e),'bad16',len(b),b[:5],'adjRUN',len(a),a[:5])

def trial_force():
    import random
    for period in (7,8,15,16,31):
        for gap_start in range(20000,20032):
            N=42761; gap_len=55
            gaps=[1 if i%period==0 else 0 for i in range(N)]
            in_gap=[gap_start<=i<gap_start+gap_len for i in range(N)]
            for mode in ('orig','v3','v4'):
                e=simulate(gaps+[1],in_gap+[False],mode); b,a=checks(e)
                if b or a: print('force',period,gap_start,mode,'bad16',b[:3],'adj',a[:3],'entries',len(e))
    print('force sweep done')
    # random force density
    for density in (0.05,0.1,0.25,0.5,0.9):
        bad=0
        for seed in range(20):
            rng=random.Random(seed)
            N=20000; gap_start=10000; gap_len=55
            gaps=[1 if rng.random()<density else 0 for i in range(N)]
            in_gap=[gap_start<=i<gap_start+gap_len for i in range(N)]
            for mode in ('v3','v4'):
                e=simulate(gaps+[1],in_gap+[False],mode); b,a=checks(e)
                if b or a: bad+=1; print('rand',density,seed,mode,b[:3],a[:3])
        print('density',density,'bad',bad)
