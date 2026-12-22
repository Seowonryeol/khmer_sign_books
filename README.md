# Khmer Sign Language Illustrated Books (សៀវភៅភាសាសញ្ញាខ្មែរ)

캄보디아 독자를 위한 **크메르어 우선(Khmer-first)** 수화 정리 책 자동 제작 파이프라인 및 마스터 데이터베이스입니다.  
공식 KSD(Khmer Sign Discovery) 수화 이미지, AI 시각 분석 기반 크메르어·영어 동작 줄글 설명, 그리고 유튜브 수화 영상 링크·QR 코드를 결합하여 **인쇄·전자책 겸용 PDF 5권**과 **편집용 네이티브 Word(`.docx`) 14개 파일**을 생성합니다.

---

## 1. 제작 도서 구성 (점진적 재활용 · 중복 작업 0%)

| 권수 | 수록 단어 | 챕터 구성 | 페이지 밀도 | 총 페이지 (PDF) | 유튜브 QR | Word(`.docx`) 분할 |
|---|---:|---|---|---:|---:|---|
| **1권 (`Vol1_Khmer_Sign_500`)** | 500 | 10챕터 (주제별) | 3단어/p (QR 24.5mm) | 200p | 498건 | 단일 파일 (1개) |
| **2권 (`Vol2_Khmer_Sign_1000`)** | 1,000 | 10챕터 (1권 포함) | 3단어/p (QR 24.5mm) | 387p | 998건 | 단일 파일 (1개) |
| **3권 (`Vol3_Khmer_Sign_2000`)** | 2,000 | 20챕터 (2권 포함) | 3단어/p (QR 24.5mm) | 769p | 1,998건 | 2분할 (Part 1–2) |
| **4,000단어 책 (`Vol_Khmer_Sign_4000`)** | 4,000 | 26챕터 (3권 포함, <300/ch) | 3단어/p (QR 24.5mm) | 1,542p | 3,700건 | 4분할 (Part 1–4) |
| **4권 대사전 (`Vol4_Khmer_Sign_Full`)** | 7,840 | 42챕터 (전량, 최대 288/ch) | 4단어/p (QR 20.5mm) | 2,344p | 6,173건 | 6분할 (Part 1–6) |

> **참고**: 생성된 대용량 산출물(`output/`, `output_docx/`, `img_cache/`, `qr_cache/`, `tmp_build/`, `*.pdf`, `*.docx`, `*.html`)은 `.gitignore`로 Git 추적에서 제외되어 있습니다.

---

## 2. 주요 레이아웃 및 디자인 규칙

- **크메르어 우선(Khmer-first)**: 표지, 전체 목차, 챕터 구분 페이지, 단어 카드, 색인 모두 크메르어를 가장 먼저 배치하고 영어·한국어를 병기합니다.
- **단어 카드 2단 레이아웃**: 좌측 `1/3` 수화 일러스트 / 우측 `2/3` 단일 행 표제어(`#번호 크메르어 | 영어 · 한국어`), `ខ្មែរ`·`EN` 동작 줄글 설명(각 2.5~3줄), 유튜브 URL 및 대형 QR 코드.
- **10페이지 묶음 목차**: 전체 목차와 각 챕터 구분 페이지에 10페이지 단위로 `크메르어 - (영어, 한국어)` 단어 목록을 수록하여 빠른 검색을 지원합니다.
- **꼬리글(2p~)**: 표지(1p)를 제외한 모든 페이지 하단 중앙에 KOICA 캄보디아 로고, 하단 우측에 연속 페이지 번호를 출력합니다.

---

## 3. 폴더 및 스크립트 구조

| 파일 | 역할 |
|---|---|
| `taxonomy.py` | 3단계 계층형 주제 분류 체계 (`CAT_10` / `CAT_20` / `CAT_35`) 및 자동 매핑 |
| `stage1_inventory.py` | 로컬 수화 이미지(`D:\discovery_all_sign_lang_images`)와 구글 시트 유튜브 링크 매칭 및 빈출 순위 산정 → `raw_inventory.json` |
| `wf_analyze_tier.py` | 병렬 시각 분석 워크플로우 (웨이브 단위 원자적 체크포인트 저장 및 `HTTP 429` 조기 안전 중단) → `descriptions_db.json` |
| `build_book.py` | 1~5권 공용 PDF 조판 엔진 (2-Pass 정밀 페이지 계산, JPEG/QR 캐싱, 4병렬 Chrome 헤드리스 렌더링, `pypdf` 병합 및 연속 페이지 번호 오버레이) |
| `build_docx.py` | `python-docx` 기반 네이티브 Word(`.docx`) 조판 엔진 (대용량 권수 챕터 경계 기준 약 350~420p 단위 자동 분할 및 연속 시작 페이지 번호) |
| `install_fonts.py` | Google Fonts 공식 `Noto Sans Khmer` 4종(Regular/Medium/SemiBold/Bold) Windows 자동 설치·등록 스크립트 |
| `build_sample_10.py` / `build_sample_20.py` | 본 제작 전 레이아웃·폰트·QR 크기 검증용 샘플 생성기 |
| `raw_inventory.json` | 검증된 7,840개 크메르어 수화 마스터 목록 (순위·티어·이미지 경로·유튜브 URL) |
| `descriptions_db.json` | 7,840단어 전량에 대한 크메르어/영어 동작 설명, 영/한 뜻, 35분류 태그 마스터 DB |

---

## 4. 수정 및 재생성 방법

### ① Windows 폰트 설치 (Word 편집 시 PDF와 동일한 크메르어 폰트 적용)
```powershell
python install_fonts.py
```

### ② PDF 재생성 (`output/` 폴더로 출력)
`descriptions_db.json`의 번역이나 동작 설명을 수정한 뒤 원하는 권수만 몇 분 만에 다시 생성할 수 있습니다.
```powershell
python build_book.py --vol 1   # 1권 (500단어)
python build_book.py --vol 2   # 2권 (1,000단어)
python build_book.py --vol 3   # 3권 (2,000단어)
python build_book.py --vol 5   # 4,000단어 책
python build_book.py --vol 4   # 4권 전체 대사전 (7,840단어)
```

### ③ 편집용 Word(`.docx`) 재생성 (`output_docx/` 폴더로 출력)
```powershell
python build_docx.py --vols 1 2 3 5 4
```

---

## 5. 실행 환경 요구사항
- Python 3.10+ (`Pillow`, `qrcode`, `pypdf`, `python-docx`, `gspread`, `requests`)
- Google Chrome 또는 Microsoft Edge (PDF 헤드리스 렌더링용)
- `Noto Sans Khmer` 폰트 (`install_fonts.py`로 자동 설치 가능)
