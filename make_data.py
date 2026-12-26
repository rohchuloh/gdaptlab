"""data/raw/ 의 강동구 전체 거래에서 19개 대표단지를 골라 사이트용 docs/data.json 을 만든다.
단지 이름이 맞는지 확인할 수 있도록 docs/check.txt 와 data/names.txt 도 함께 만든다."""
import json,re,sys
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).parent; RAW=ROOT/'data'/'raw'; OUT=ROOT/'docs'
APTS=json.loads((ROOT/'complexes.json').read_text('utf-8'))
clean=lambda x:re.sub(r'\s','',x or '')
num=lambda s:int((s or '0').replace(',','') or 0)

def match(r):
    u,n=r.get('umdNm'),clean(r.get('aptNm'))
    for a in APTS:
        if a['dong']!=u: continue
        if n in a.get('exact',[]) or any(all(w in n for w in ws) for ws in a.get('has',[])): return a['id']

def main():
    rows=[]
    for f in sorted(RAW.glob('*-*.json')):
        if f.name.startswith('_'): continue
        kind=f.stem.split('-')[0]; rows+=[(kind,r) for r in json.loads(f.read_text('utf-8'))]
    if not rows: print('::error::받아 둔 자료가 없습니다'); sys.exit(1)
    # 전월세 자료는 이름이 다르게 적히기도 해서, 매매에서 찾은 지번으로도 같은 단지를 찾는다
    lot={}; names=defaultdict(Counter)
    for kind,r in rows:
        k=match(r)
        if k:
            names[k][r['aptNm']]+=1
            if kind=='trade' and r.get('jibun'): lot[(r['umdNm'],r['jibun'])]=k
    out={a['id']:[] for a in APTS}; seen=set(); bylot=defaultdict(Counter)
    for kind,r in rows:
        k=match(r)
        if not k:
            k=lot.get((r.get('umdNm'),r.get('jibun')))
            if k: bylot[k][f"{kind}:{r.get('aptNm')}"]+=1
        if not k or r.get('cdealType')=='O': continue  # 해제된 거래 제외
        d=f"{r['dealYear']}-{int(r['dealMonth']):02d}-{int(r['dealDay']):02d}"
        a=round(float(r['excluUseAr']),2); fl=r.get('floor','')
        if kind=='trade':
            p=num(r.get('dealAmount')); key=(k,a,fl,p,d)
            if key in seen: continue
            seen.add(key); out[k].append(['S',d,a,fl,p,0,1 if r.get('dealingGbn')=='직거래' else 0])
        else:
            m=num(r.get('monthlyRent')); out[k].append(['M' if m else 'J',d,a,fl,num(r.get('deposit')),m,0])
    for k in out: out[k].sort(key=lambda x:x[1],reverse=True)
    allrows=[x for v in out.values() for x in v]
    asof=max((x[1] for x in allrows),default='')
    OUT.mkdir(exist_ok=True)
    # 강동 시장 흐름(연간): 19개 단지 59·84㎡ 매매 중간값 + 강동구 전체 아파트 매매 건수
    from statistics import median
    p59=defaultdict(list); p84=defaultdict(list); vol=Counter()
    for v in out.values():
        for x in v:
            if x[0]!='S': continue
            ar=int(x[2]); yy=x[1][:4]
            if 58<=ar<=61: p59[yy].append(x[4])
            if 83<=ar<=86: p84[yy].append(x[4])
    for kind,r in rows:
        if kind=='trade' and r.get('cdealType')!='O' and r.get('dealYear'): vol[r['dealYear']]+=1
    ys=sorted(vol)
    # 같은 단지끼리 비교한 시세 흐름(2017=100): 전년·올해 모두 거래된 단지만 골라 단지별 중간값의 변화율을 구하고,
    # 그 변화율들의 기하평균만큼 지수를 이어 붙인다. 새 단지가 들어와도 값이 튀지 않는다.
    from math import exp,log
    def chain(lo_a,hi_a):
        med=defaultdict(dict)
        for k,v in out.items():
            by=defaultdict(list)
            for x in v:
                if x[0]=='S' and lo_a<=int(x[2])<=hi_a: by[x[1][:4]].append(x[4])
            for yy,ps in by.items(): med[k][yy]=median(ps)
        idx=[];cnt=[];cur=100.0
        for i,yy in enumerate(ys):
            if i==0: idx.append(100.0);cnt.append(sum(1 for k in med if yy in med[k]));continue
            r=[med[k][yy]/med[k][ys[i-1]] for k in med if yy in med[k] and ys[i-1] in med[k]]
            if len(r)>=3: cur*=exp(sum(map(log,r))/len(r))
            idx.append(round(cur,1));cnt.append(len(r))
        return idx,cnt
    market={'years':ys,'vol':[vol[y] for y in ys],
            'p59':[round(median(p59[y])) if p59[y] else None for y in ys],'n59':[len(p59[y]) for y in ys],
            'p84':[round(median(p84[y])) if p84[y] else None for y in ys],'n84':[len(p84[y]) for y in ys]}
    market['i59'],market['c59']=chain(58,61); market['i84'],market['c84']=chain(83,86)
    (OUT/'data.json').write_text(json.dumps({'asof':asof,'market':market,'apts':out},ensure_ascii=False,separators=(',',':')),'utf-8')
    nm={a['id']:a['name'] for a in APTS}
    log=[f'자료 기준: {asof} 계약분까지',
         '단지별 건수 (매매/전세/월세, 가장 오래된 거래):']+[
         f"  {nm[k]}: {sum(x[0]=='S' for x in v)}/{sum(x[0]=='J' for x in v)}/{sum(x[0]=='M' for x in v)}, {min((x[1] for x in v),default='-')}" for k,v in out.items()]+[
         '국토부에 적힌 이름:']+[f"  {nm[k]}: {dict(names[k])}" for k in out]+[
         '지번으로 더 찾은 이름:']+[f"  {nm[k]}: {dict(c)}" for k,c in bylot.items()]
    (OUT/'check.txt').write_text('\n'.join(log),'utf-8'); print('\n'.join(log))
    # 단지 이름을 고를 때 참고할 강동구 전체 단지 목록
    every=Counter((r.get('umdNm'),r.get('aptNm'),r.get('jibun'),r.get('buildYear')) for kind,r in rows if kind=='trade')
    (ROOT/'data'/'names.txt').write_text('\n'.join(f'{u}\t{n}\t{j}\t{y}\t{c}' for (u,n,j,y),c in sorted(every.items(),key=lambda x:(x[0][0] or '',-x[1]))),'utf-8')
    bad=[nm[k] for k,v in out.items() if not v]
    if bad: print('::warning::거래를 찾지 못한 단지(이름 확인 필요): '+', '.join(bad))
if __name__=='__main__': main()
