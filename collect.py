"""국토부 실거래가에서 강동구 아파트 매매·전월세를 월별로 받아 data/raw/ 에 영구 보관한다.
지운 자료는 없다. 처음 실행하면 10년치(120개월)를 받고, 그다음부터는 최근 4개월을 매일 다시 받는다.
인증키는 환경변수 DATA_KEY 로만 받는다."""
import os,sys,json,time,socket,urllib.request,urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime,timezone,timedelta
from pathlib import Path
RAW=Path(__file__).parent/'data'/'raw'; NOW=datetime.now(timezone(timedelta(hours=9)))
GU='11740'  # 강동구
START=os.environ.get('START','201701')  # 10년치 시작 월
API={'trade':'https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev',
     'rent':'https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent'}
KEEP=('aptSeq','umdNm','aptNm','jibun','buildYear','excluUseAr','floor','dealYear','dealMonth','dealDay',
      'dealAmount','cdealType','dealingGbn','deposit','monthlyRent','contractType')
RECENT=4   # 신고가 늦게 들어오므로 최근 4개월은 매일 다시 받는다
RECHECK=6  # 그 전 달은 하루 6개씩 돌아가며 다시 확인한다
LIMIT=int(os.environ.get('LIMIT','400'))  # 한 번 실행에 받을 최대 개월·종류 수 (못 받은 건 다음 실행이 이어받음)
BUDGET=int(os.environ.get('BUDGET','1500'))  # 한 번 실행에 쓸 최대 시간(초). 넘으면 받은 데까지 저장하고 끝낸다
WAITS=[5,20,60,0]
class Miss(Exception): pass

def months():
    y,m=NOW.year,NOW.month; out=[]
    while f'{y}{m:02d}'>=START:
        out.append(f'{y}{m:02d}'); m-=1
        if m==0: y,m=y-1,12
    return out  # 최근 달부터

def fetch(kind,ym,waits=WAITS):
    key=urllib.parse.unquote(os.environ['DATA_KEY'].strip()); rows=[]; page=1
    while True:
        q=urllib.parse.urlencode({'serviceKey':key,'LAWD_CD':GU,'DEAL_YMD':ym,'pageNo':page,'numOfRows':1000})
        for t,wait in enumerate(waits):
            try:
                root=ET.fromstring(urllib.request.urlopen(API[kind]+'?'+q,timeout=60).read())
                code=(root.findtext('.//resultCode') or '').strip()
                if code in('00','000'): break
                why=f'국토부 응답 오류 {code} {root.findtext(".//returnAuthMsg") or root.findtext(".//resultMsg") or ""}'
            except Exception as x: why=f'{type(x).__name__} {getattr(x,"code","")}'
            print(f'{kind} {ym} {t+1}번째 실패: {why}',flush=True)
            if t==len(waits)-1: raise Miss(f'{kind} {ym}: {why}')
            time.sleep(wait)
        items=[{c.tag:(c.text or '').strip() for c in i} for i in root.iter('item')]
        rows+=[{k:r[k] for k in KEEP if r.get(k)} for r in items]
        if not items or len(rows)>=int(root.findtext('.//totalCount') or 0): return rows
        page+=1

def probe():
    for _ in range(3):
        try: socket.create_connection(('apis.data.go.kr',443),timeout=10).close(); return
        except OSError as x: why=type(x).__name__
        time.sleep(3)
    print(f'::warning::이 컴퓨터에서는 국토부 서버에 연결되지 않습니다({why}). 다른 컴퓨터로 넘깁니다.'); sys.exit(1)

def main():
    probe(); RAW.mkdir(parents=True,exist_ok=True)
    ms=months(); recent=set(ms[:RECENT]); today=f'{NOW:%Y-%m-%d}'
    log=RAW/'_checked.json'; checked=json.loads(log.read_text()) if log.exists() else {}
    todo=[]
    for ym in ms:
        for kind in API:
            f=RAW/f'{kind}-{ym}.json'
            if ym in recent or not f.exists(): todo.append((kind,ym,True))
    old=sorted(((k,y) for y in ms if y not in recent for k in API if (RAW/f'{k}-{y}.json').exists()),key=lambda i:checked.get('-'.join(i),''))
    todo+=[(k,y,False) for k,y in old[:RECHECK]]
    done=miss=0; t0=time.time()
    for kind,ym,must in todo[:LIMIT]:
        if time.time()-t0>BUDGET and ym not in recent:
            print('정해진 시간이 지나 받은 데까지 저장합니다. 나머지는 다음 실행에서 이어 받습니다.'); break
        try: rows=fetch(kind,ym,WAITS if ym in recent else [5,0] if must else [0])
        except Miss as x:
            print(f'::warning::{x}'); miss+=1
            if must and ym in recent: sys.exit(1)  # 최근 자료를 못 받으면 다른 컴퓨터가 다시 시도
            continue
        (RAW/f'{kind}-{ym}.json').write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')),'utf-8')
        checked[f'{kind}-{ym}']=today; done+=1
        print(f'{kind} {ym} {len(rows)}건',flush=True)
    log.write_text(json.dumps(checked,ensure_ascii=False,indent=0),'utf-8')
    left=sum(1 for ym in ms for k in API if not (RAW/f'{k}-{ym}.json').exists())
    print(f'{done}개 받음, {miss}개 실패, 아직 안 받은 {left}개 (다음 실행에서 이어서 받습니다)')
if __name__=='__main__': main()
