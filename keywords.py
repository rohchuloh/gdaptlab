"""네이버 검색광고 키워드 도구로 강동 아파트 관련 키워드의 최근 한 달 검색수를 받아
data/keywords/YYYY-MM-DD.json 에 쌓고, 사이트용 docs/trend.json 을 만든다. 매주 월요일 실행.
급상승은 2주 전(12일 이상 지난 자료 중 14일에 가장 가까운 것)과 비교한다.
키는 환경변수 NAVER_CUSTOMER_ID, NAVER_ACCESS_LICENSE, NAVER_SECRET_KEY 로만 받는다."""
import os,sys,json,time,hmac,hashlib,base64,urllib.request,urllib.parse
from datetime import date,datetime,timezone,timedelta
from pathlib import Path
ROOT=Path(__file__).parent; KW=ROOT/'data'/'keywords'; OUT=ROOT/'docs'; NOW=datetime.now(timezone(timedelta(hours=9)))
CFG=json.loads((ROOT/'keywords.json').read_text('utf-8'))
GROUPS=['지역','동네','단지','거래','이슈']

def call(hints):
    ts=str(int(time.time()*1000)); uri='/keywordstool'
    sig=base64.b64encode(hmac.new(os.environ['NAVER_SECRET_KEY'].encode(),f'{ts}.GET.{uri}'.encode(),hashlib.sha256).digest()).decode()
    q=urllib.parse.urlencode({'hintKeywords':','.join(hints),'showDetail':1})
    req=urllib.request.Request(f'https://api.searchad.naver.com{uri}?{q}',headers={'X-Timestamp':ts,
        'X-API-KEY':os.environ['NAVER_ACCESS_LICENSE'],'X-Customer':os.environ['NAVER_CUSTOMER_ID'],'X-Signature':sig})
    for t in range(4):
        try: return json.loads(urllib.request.urlopen(req,timeout=30).read())['keywordList']
        except Exception as x:
            print(f'{hints} {t+1}번째 실패: {x}',flush=True); time.sleep([2,10,30,0][t])
    print('::error::네이버 검색광고 자료를 받지 못했습니다'); sys.exit(1)

cnt=lambda v:5 if isinstance(v,str) else int(v)  # "< 10" 은 5로 본다

def group(k,seeds):
    if k in seeds: return seeds[k]
    if any(w in k for w in ('매매','전세','월세','시세','급매','실거래','분양','청약','경매')): return '거래'
    if any(w in k for w in ('재건축','재개발','호선','GTX','역세권','학군','비즈밸리','개발')): return '이슈'
    if any(k.startswith(d) for d in ('성내','천호','둔촌','암사','고덕동','명일','상일','길동')) and k.endswith(('동','아파트','동아파트')): return '동네'
    if k.startswith('강동구') and not any(w in k for w in ('자이','캐슬','클래스','팰리스','푸르지오','힐스','아이파크','래미안')): return '지역'
    return '단지'

def collect():
    seeds={s:g for g in GROUPS for s in CFG[g]}; got={}
    hints=list(seeds)
    for i in range(0,len(hints),5):  # 한 번에 5개까지
        for r in call(hints[i:i+5]):
            k=r['relKeyword'].replace(' ','')
            pc,mo=cnt(r['monthlyPcQcCnt']),cnt(r['monthlyMobileQcCnt'])
            got[k]={'pc':pc,'mo':mo,'n':pc+mo,'seed':k in seeds}
        time.sleep(0.5)
    return got

def keep(d):
    """강동과 관련된 키워드만 남기고 묶음을 붙인다"""
    seeds={x:g for g in GROUPS for x in CFG[g]}; out={}
    for k,v in d.items():
        if k in seeds or (any(w in k for w in CFG['남길단어']) and not any(w in k for w in CFG['뺄단어'])):
            out[k]=dict(v,g=group(k,seeds))
    return out

def trend():
    snaps=sorted(((date.fromisoformat(j['collected']),j['keywords']) for j in (json.loads(f.read_text('utf-8')) for f in KW.glob('*.json'))),key=lambda x:x[0])
    day,kws=snaps[-1]; cur=keep(kws)
    old=[x for x in snaps if 12<=(day-x[0]).days<=24]  # 너무 가깝거나 오래된 자료와는 비교하지 않는다
    pday,prev=None,None
    if old: pday,p0=min(old,key=lambda x:abs((day-x[0]).days-14)); prev=keep(p0)
    rank=sorted(cur.items(),key=lambda x:-x[1]['n'])
    rise=[]
    if prev:
        for k,v in cur.items():
            p=prev.get(k,{}).get('n',0)
            if p>=CFG['급상승_최소검색수']: rise.append((k,round((v['n']-p)/p*100)))
        rise=[x for x in sorted(rise,key=lambda x:-x[1]) if x[1]>0][:5]
    deal={w:sum(v['n'] for k,v in cur.items() if w in k) for w in ('매매','전세','월세')}
    tot=sum(deal.values()) or 1
    return {'month':f'{day:%Y-%m}','date':day.isoformat(),'prevDate':pday.isoformat() if pday else None,'cloud':[[k,v['n'],v['g']] for k,v in rank[:30]],'top':[[k,v['n']] for k,v in rank[:5]],
            'rise':rise,'deal':{w:round(n/tot*100) for w,n in deal.items()},'hasPrev':bool(prev)}

def main():
    today=f'{NOW:%Y-%m-%d}'; KW.mkdir(parents=True,exist_ok=True)
    if '--only-trend' not in sys.argv:
        got=collect()
        (KW/f'{today}.json').write_text(json.dumps({'collected':today,'keywords':got},ensure_ascii=False,indent=0),'utf-8')
        print(f'{len(got)}개 키워드 저장')
    t=trend(); OUT.mkdir(exist_ok=True)
    (OUT/'trend.json').write_text(json.dumps(t,ensure_ascii=False,separators=(',',':')),'utf-8'); print(json.dumps(t,ensure_ascii=False)[:600])
if __name__=='__main__': main()
