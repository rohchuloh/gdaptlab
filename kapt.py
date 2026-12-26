"""국토부 공동주택관리정보시스템(K-apt) 공개 API로 19개 단지의 기본·상세 정보를 받아
data/kapt/ 에 원자료를, docs/info.json 에 사이트용 정보를 저장한다. 인증키는 DATA_KEY.
API 버전이 자주 바뀌어서 여러 주소를 차례로 시도하고, 성공한 주소를 기록한다."""
import os,sys,json,re,time,urllib.request,urllib.parse
from pathlib import Path
ROOT=Path(__file__).parent; RAW=ROOT/'data'/'kapt'; OUT=ROOT/'docs'
APTS=json.loads((ROOT/'complexes.json').read_text('utf-8'))
GU='11740'
LIST=[f'https://apis.data.go.kr/1613000/AptListService{v}/getSigunguAptList{v}' for v in ('4','3','5')]
BASS=[f'https://apis.data.go.kr/1613000/AptBasisInfoService{v}/getAphusBassInfo{v}' for v in ('V6','V5','V4','V3')]
DTL=[f'https://apis.data.go.kr/1613000/AptBasisInfoService{v}/getAphusDtlInfo{v}' for v in ('V6','V5','V4','V3')]
log=[]
def key(): return urllib.parse.unquote(os.environ['DATA_KEY'].strip())
def get(url,params):
    q=urllib.parse.urlencode(dict(params,serviceKey=key(),_type='json'))
    for t in range(3):
        try:
            raw=urllib.request.urlopen(url+'?'+q,timeout=40).read().decode('utf-8','replace')
            try: return json.loads(raw)
            except ValueError: return {'_raw':raw[:500]}
        except Exception as x:
            err=f'{type(x).__name__} {getattr(x,"code","")}'
            time.sleep([3,10,0][t])
    return {'_error':err}
def body(j):
    b=(j.get('response') or j).get('body') or {}
    return b
def items(j):
    it=body(j).get('items')
    if isinstance(it,dict): it=it.get('item',it)
    if isinstance(it,dict): it=[it]
    return it or []
def first_ok(urls,params,need):
    for u in urls:
        j=get(u,params)
        hdr=(j.get('response') or j).get('header') or {}
        ok=str(hdr.get('resultCode','')) in ('00','000') or need(j)
        log.append(f'{u} {params.get("kaptCode",params.get("sigunguCode",""))} -> {"성공" if ok else str(j)[:200]}')
        if ok: return u,j
    return None,None
clean=lambda x:re.sub(r'[\s()\-·]','',x or '')
def main():
    RAW.mkdir(parents=True,exist_ok=True)
    u,j=first_ok(LIST,{'sigunguCode':GU,'numOfRows':1000,'pageNo':1},lambda j:bool(items(j)))
    if not u: (RAW/'_log.txt').write_text('\n'.join(log),'utf-8'); print('\n'.join(log)); sys.exit(1)
    lst=items(j); (RAW/'list.json').write_text(json.dumps(lst,ensure_ascii=False,indent=0),'utf-8')
    log.append(f'강동구 단지 {len(lst)}개, 항목 이름: {sorted(lst[0].keys()) if lst else []}')
    def dong(r): return next((v for k,v in r.items() if isinstance(v,str) and v.endswith('동') and k.startswith('as')),'')
    pick={}
    for a in APTS:
        c=[r for r in lst if dong(r)==a['dong'] and all(w in clean(r.get('kaptName')) for w in a['kapt'])]
        if a['id']=='cheonhosamsung' or a['id']=='samsung': c=[r for r in c if '삼성' in clean(r.get('kaptName'))]
        log.append(f"{a['name']}: {[(r.get('kaptCode'),r.get('kaptName')) for r in c]}")
        if len(c)==1: pick[a['id']]=c[0]['kaptCode']
    info={}
    for a in APTS:
        code=pick.get(a['id'])
        if not code: continue
        ub,jb=first_ok(BASS,{'kaptCode':code},lambda j:bool(body(j).get('item')))
        ud,jd=first_ok(DTL,{'kaptCode':code},lambda j:bool(body(j).get('item')))
        b=(body(jb).get('item') if jb else None) or {}; d=(body(jd).get('item') if jd else None) or {}
        (RAW/f"{a['id']}.json").write_text(json.dumps({'code':code,'basic':b,'detail':d},ensure_ascii=False,indent=0),'utf-8')
        info[a['id']]={'code':code,'basic':b,'detail':d}
        time.sleep(0.3)
    (OUT/'info.json').write_text(json.dumps(info,ensure_ascii=False,separators=(',',':')),'utf-8')
    log.append(f'정보를 받은 단지 {len(info)}개: {list(info)}')
    if info: k=next(iter(info.values())); log.append(f"기본 항목: {sorted(k['basic'])}\n상세 항목: {sorted(k['detail'])}")
    (RAW/'_log.txt').write_text('\n'.join(log),'utf-8'); print('\n'.join(log))
if __name__=='__main__': main()
