# Simulate serializer entry generation (dis 6fc89-6fe65) + v4 cave mutation.
def entries(gap_orig, is_gapseg, mode='v4'):
    # spans incl terminal last (gap=1, is_gapseg False, terminal True)
    gap=list(gap_orig); n=len(gap); ent=[]  # (type, span) type 1=RUN 0=normal
    if mode=='preset':
        for i in range(n-1):
            if is_gapseg[i] and not is_gapseg[i+1]: gap[i+1]=1
    for i in range(n):
        idx=len(ent)
        if gap[i]==0:
            if idx%16==0:
                ent.append((1,i))
            else:
                sim=idx; j=i; k=i+1
                while True:
                    sim += 1 if gap[j]!=0 else 0
                    if sim%16==0:
                        ent.append((1,i)); break
                    if k>=n: break
                    sim+=1; k+=1; j+=1
                    if sim%16==0: break
        else:
            ent.append((1,i))
        if mode=='v4' and i<n-1 and is_gapseg[i] and not is_gapseg[i+1]:
            gap[i+1]=1
        if mode=='v3' and i<n-1 and is_gapseg[i]:
            gap[i+1]=1
        ent.append((0,i))
    return ent,gap

def check(ent):
    bad16=[k for k in range(0,len(ent),16) if ent[k][0]==0]
    # consecutive RUN pairs i<last_normal_idx
    last_norm=max(k for k,e in enumerate(ent) if e[0]==0)
    consec=[k for k in range(last_norm) if ent[k][0]!=0 and ent[k+1][0]!=0]
    return bad16,consec

# sanity: preset / original random
import random, itertools
random.seed(1)
for mode in ['orig','preset']:
    fails=0
    for t in range(2000):
        n=random.randint(2,80)
        gap=[random.choice([0,0,0,1]) for _ in range(n-1)]+[1]
        seg=[False]*n
        if mode=='preset':
            # random gap stretches
            i=1
            while i<n-1:
                if random.random()<0.2:
                    L=random.randint(1,10)
                    for j in range(i,min(n-1,i+L)): seg[j]=True
                    i+=L+random.randint(1,5)
                else: i+=1
        ent,_=entries(gap,seg,mode if mode=='preset' else 'orig')
        b,c=check(ent)
        if b or c: fails+=1
    print(mode,'fails',fails,'/2000')

# search v4 single gap stretch, all gap_before=0 except first & terminal
print('--- v4 single stretch search (gap_before all 0 except span0,terminal)')
found=[]
for pre in range(0,40):
  for L in range(1,40):
    for post in range(1,40):
        n=pre+L+post+1  # +terminal; span0 present if pre>0 else gap starts at 0?
        seg=[False]*n
        for j in range(pre,pre+L): seg[j]=True
        gap=[0]*n; gap[0]=1; gap[-1]=1
        ent,g=entries(gap,seg,'v4')
        b,c=check(ent)
        if b or c:
            found.append((pre,L,post,b,c,len(ent)))
print('found',len(found))
for f in found[:30]: print(f)

print('--- v4 two stretches')
found2=[]
for pre in range(0,20):
 for L1 in range(1,12):
  for mid in range(1,20):
   for L2 in range(1,12):
    for post in range(1,20):
        n=pre+L1+mid+L2+post+1
        seg=[False]*n
        for j in range(pre,pre+L1): seg[j]=True
        s2=pre+L1+mid
        for j in range(s2,s2+L2): seg[j]=True
        gap=[0]*n; gap[0]=1; gap[-1]=1
        ent,g=entries(gap,seg,'v4')
        b,c=check(ent)
        if b: found2.append((pre,L1,mid,L2,post,b,len(ent)))
print('found2',len(found2))
for f in found2[:30]: print(f)

# --- v4 as-built: eax bug (loop bound = next span index, not nbounds-1) ---
def entries_v4_asbuilt(gap_orig, seg_of_span, is_gapseg, nbounds):
    gap=list(gap_orig); n=len(gap); ent=[]
    for i in range(n):
        idx=len(ent)
        if gap[i]==0:
            if idx%16==0: ent.append((1,i))
            else:
                sim=idx; j=i; k=i+1
                while True:
                    sim += 1 if gap[j]!=0 else 0
                    if sim%16==0: ent.append((1,i)); break
                    if k>=n: break
                    sim+=1; k+=1; j+=1
                    if sim%16==0: break
        else: ent.append((1,i))
        if i<n-1 and is_gapseg[i]:
            # v4 next-segment search: edx advances 0..seg_next, loop continues
            # only while edx < eax where eax=i+1 (clobbered), not nbounds-1.
            s=seg_of_span[i+1]
            if (i+1)>s and not is_gapseg[i+1]:
                gap[i+1]=1
        ent.append((0,i))
    return ent,gap
