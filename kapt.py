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
    for t in range(5):
        try:
            raw=urllib.request.urlopen(url+'?'+q,timeout=40).read().decode('utf-8','replace')
            try: return json.loads(raw)
            except ValueError: return {'_raw':raw[:500]}
        except Exception as x:
            err=f'{type(x).__name__} {getattr(x,"code","")}'
            time.sleep([3,10,20,30,0][t])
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
def num(x):
    try: return int(float(str(x).replace(',','')))
    except (TypeError,ValueError): return 0
def summary(v):
    """사이트 단지 정보 카드에 쓸 값만 뽑는다. 자료끼리 맞지 않는 값은 넣지 않는다"""
    b,d=v['basic'],v['detail']; o={}
    h=num(b.get('hoCnt'))
    if h: o['h']=h
    if num(b.get('kaptDongCnt')): o['d']=num(b.get('kaptDongCnt'))
    u=str(b.get('kaptUsedate') or '')
    if len(u)>=6: o['y']=f'{u[:4]}.{u[4:6]}'
    c=re.sub(r'\(주\)|주식회사|\s','',b.get('kaptBcompany') or '')
    if c: o['c']=re.sub(r'[,.]','·',c)
    if (b.get('codeHeatNm') or '').strip(): o['t']=b['codeHeatNm'].strip()
    if (b.get('codeHallNm') or '').strip(): o['co']=b['codeHallNm'].strip()
    pk=num(d.get('kaptdPcnt'))+num(d.get('kaptdPcntu'))
    if h and pk: o['p']=f'{pk/h:.2f}'.rstrip('0').rstrip('.')
    line=(d.get('subwayLine') or '').strip(); st=(d.get('subwayStation') or '').strip(); tm=(d.get('kaptdWtimesub') or '').strip()
    if line:
        st=', '.join(x.strip()+('' if x.strip().endswith('역') else '역') for x in st.split(',') if x.strip() and '지하철' not in x)
        o['tr']=' '.join(x for x in (line,st,('도보 '+tm.replace('이내',' 이내')) if tm else '') if x)
    # 전용면적 구간별 세대수. 네 구간 합이 세대수와 맞거나, 마지막 두 구간이 같은 숫자로 중복 기록된 경우만 쓴다
    m60,m85,m135,m136=(num(b.get(k)) for k in ('kaptMparea60','kaptMparea85','kaptMparea135','kaptMparea136'))
    parts=None
    if h and m60+m85+m135+m136==h: parts=[('60㎡ 이하',m60),('60~85㎡',m85),('85~135㎡',m135),('135㎡ 초과',m136)]
    elif h and m135==m136 and m60+m85+m135==h: parts=[('60㎡ 이하',m60),('60~85㎡',m85),('85㎡ 초과',m135)]
    if parts and v.get('id') not in NOPZ: o['pz']=' / '.join(f'{k} {n:,}' for k,n in parts if n)
    o['code']=v['code']
    return o
NOPZ={'millennial'}  # 실거래 면적과 맞지 않아 확인이 필요한 단지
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
        c=[r for r in c if '임대' not in clean(r.get('kaptName'))]  # 같은 단지의 임대동은 따로 등록돼 있어 뺀다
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
        info[a['id']]={'id':a['id'],'code':code,'basic':b,'detail':d}
        time.sleep(0.3)
    (OUT/'info.json').write_text(json.dumps({k:summary(v) for k,v in info.items()},ensure_ascii=False,separators=(',',':')),'utf-8')
    log.append(f'정보를 받은 단지 {len(info)}개: {list(info)}')
    if info: k=next(iter(info.values())); log.append(f"기본 항목: {sorted(k['basic'])}\n상세 항목: {sorted(k['detail'])}")
    (RAW/'_log.txt').write_text('\n'.join(log),'utf-8'); print('\n'.join(log))
if __name__=='__main__': main()
