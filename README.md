# 강동아파트랩 (gdaptlab)

강동구 19개 대표단지의 실거래가(10년치)와 관심 키워드를 자동으로 모아 보여주는 사이트입니다.

## 자동으로 하는 일
- **매일 아침 6시 7분** `collect.py`: 국토부 실거래가에서 강동구 **전체** 아파트 매매·전월세를 월별로 받아 `data/raw/`에 영구 보관합니다. 처음 한 번은 2017년 1월부터 10년치를 받습니다. 지난 자료는 지우지 않습니다.
- 이어서 `make_data.py`: 19개 대표단지를 골라 사이트용 `docs/data.json`을 만들고, 단지 이름 확인용 `docs/check.txt`, 강동구 전체 단지 목록 `data/names.txt`를 만듭니다.
- **매주 월요일 아침 9시 13분** `keywords.py`: 네이버 검색광고 키워드 도구에서 관심 키워드 검색수를 받아 `data/keywords/`에 쌓고 `docs/trend.json`을 만듭니다.

## 처음 한 번 설정
1. Settings → Secrets and variables → Actions 에 비밀값 등록
   - `DATA_KEY`: 공공데이터포털 인증키 (sise 저장소와 같은 키)
   - `NAVER_CUSTOMER_ID`, `NAVER_ACCESS_LICENSE`, `NAVER_SECRET_KEY`: 네이버 검색광고 API 키
2. Settings → Pages → Source: `Deploy from a branch`, Branch: `main` / `/docs`
3. Actions → 시세 갱신 → Run workflow (처음 10년치 수집)

## 고칠 수 있는 곳
- 단지 추가·이름 수정: `complexes.json` (강동구 전체 자료를 보관하므로 다시 받을 필요 없음)
- 기준 키워드: `keywords.json` (한 번 정하면 되도록 바꾸지 않기)

## 시황브리핑 영상 넣기
`docs/videos.json`에 한 줄씩 추가하면 메인·메뉴·해당 단지 페이지에 자동으로 나타납니다. 비어 있으면(`[]`) 시황브리핑은 화면에 보이지 않습니다.
```json
[{"apt":"kolon","url":"https://youtube.com/shorts/영상ID","title":"코오롱1차 1월 시황브리핑","date":"2027-01-12"}]
```
`apt`는 `complexes.json`의 id입니다.
