# Full Orbit 제출 체크리스트 (2026-12-15 01:00 KST 이후 실행)

DoraHacks: https://dorahacks.io/hackathon/stellar-hacks-full-orbit/detail
계정: `@gyubinh001` (등록 완료, 2026-12-13 13:0x KST에 "Congratulations!" 확인)
일정(UTC+9): 제출 시작 **2026-12-15 01:00** / 마감 **2026-12-30 05:00**
상금: $10,000을 XLM으로 1~10위(1위 $3,000 / 2위 $2,000 / 3위 $1,250 / 4위 $1,000 / 5위 $750 / 6~10위 $400)

## 0. 선행 조건 — GitHub 저장소 접근

`https://github.com/gyubinh001/orbit-invoice` 는 **public으로 생성돼 있으나 비어 있습니다.**
Pickle이 쓰는 fine-grained 토큰(`tavern-tab-push`, 만료 2027-01-10)의 저장소 목록에 이 저장소가 없어 `git push`가 403입니다.

해결(택1):
- GitHub → Settings → Developer settings → **Fine-grained tokens** → `tavern-tab-push` → Repository access에 `orbit-invoice` 추가 (sudo 모드 이메일 코드 1회)
- 또는 Pickle 앱의 GitHub 연결 화면에서 이 저장소 접근 추가
- 또는 규빈님이 `downloads/orbit-invoice.zip`(107KB, 저장소 HEAD 기준)을 직접 업로드

## 1. 제출 실행 (권한 열린 뒤, 01:00 KST 이후)

```bash
cd projects/stellar-full-orbit/orbit-invoice
./scripts/finalize_submission.sh
```

이 스크립트가 하는 일:
1. `.orbit` 초기화 → `orbit demo` 실행(새 계정·새 인보이스 번호 0001~0003)
2. 그 실행의 트랜잭션으로 README 증거 표 재생성
3. 테스트 84개 재실행
4. 커밋·푸시
5. 제출 체크리스트 출력

## 2. BUIDL 작성 (Dorahacks "Submit Build")

| 필드 | 값 |
| --- | --- |
| Name | Orbit Invoice |
| Tagline | Invoice in the asset you think in, get paid in the asset your client holds — with receipts anyone can verify on Stellar. |
| Logo | `docs/logo.png` (512×512 PNG) |
| GitHub | `https://github.com/gyubinh001/orbit-invoice` |
| Description | `docs/submission.md`의 "What it does" ~ "Team" 섹션 |
| Demo video | 선택 사항 — 없으면 비워 둠 (`docs/demo-script.md` 참고) |
| Team | Solo (Gyubin Hwang) |

## 3. 제출 직후 확인 (2026-12-15 07:55 KST 완료)

- [x] BUIDL 페이지 URL 저장 → <https://dorahacks.io/build/54546> (상태: under review)
- [x] 제출 완료 화면 스크린샷 → `docs/submission-proof-2026-12-15.png`
- [x] 로그아웃 상태에서 저장소·README 렌더 확인(raw README 200, stellar.expert 트랜잭션 링크 200)
- [x] `orbit verify .orbit/receipts/INV-2026-0001.receipt.json` → `VERIFIED` 재확인

이번 제출 실행: `2026-12-14T22:40:54Z` 시작, 대표 해시
`d8b00b121c4d86bf8f2ac7991ae006fc69a5dcc51d4a2961a5e612de0cc48a43`
(ledger 6252886, Horizon `successful: true`). 커밋 `e0046d8`.
테스트는 85개 통과 — `test_overdue`가 로컬 날짜를 쓰던 시간대 의존 결함을 UTC 기준으로 고쳤다.

## 4. 수상 시 필요 (미리 준비할 것)

- **XLM 지갑 주소** — 아직 없음. 수상 전 공개 주소를 만들어야 함(Freighter/Varial 등, 초기비용 0원).
- **Didit 신분증 + 셀카 인증** (수상자 심사)
- **W-8BEN** (한미 조세조약, 14일 내 제출)

## 5. 이번 제출의 정직한 범위

- 개발은 2026-12-13에 시작했고, 제출 창(12-14 16:00 UTC)이 열린 뒤 `finalize_submission.sh`가
  **새 계정·새 트랜잭션으로 데모를 다시 실행**해 README의 증거를 그 실행으로 교체합니다.
  프로젝트는 이 해커톤을 위해 새로 만든 것이며 다른 데에 제출한 적이 없습니다.
- 데모 비디오는 만들지 않았습니다(선택 사항).
- README "Limitations"에 미완성 부분(부분 결제, 다중 서명, KRW 오라클)을 그대로 적었습니다.
