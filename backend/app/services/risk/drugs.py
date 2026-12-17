"""약 이름 사전"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .fields import FIELDS


@dataclass(frozen=True)
class Drug:
    name: str
    terms: tuple[str, ...]
    sets: tuple[tuple[str, Any], ...] = ()
    counts: tuple[str, ...] = ()
    systemic: bool = False


_REGISTRY: list[Drug] = []


def _add(text: str, *, sets: tuple[tuple[str, Any], ...] = (), counts: tuple[str, ...] = (), systemic: bool = False,
         each: dict[str, tuple[tuple[str, Any], ...]] | None = None) -> None:
    for line in text.strip().splitlines():
        head, _, rest = line.partition("=")
        name = head.strip()
        names = [name, *[t.strip() for t in rest.split(",") if t.strip()]]
        extra = (each or {}).get(name, ())
        _REGISTRY.append(Drug(name, tuple(dict.fromkeys(t.lower() for t in names)), sets + extra, counts, systemic))


# 심혈관계
_add("""
아테놀롤 = atenolol, 테놀민
비소프롤롤 = bisoprolol, 콩코르
카르베딜롤 = carvedilol, 딜라트렌
메토프롤롤 = metoprolol, 베타록
네비볼롤 = nebivolol, 네비레트
프로프라놀롤 = propranolol, 인데놀
베탁솔롤 = betaxolol
라베탈롤 = labetalol
소탈롤 = sotalol
""", sets=(("beta_blocker", True),), systemic=True)

_add("""
에날라프릴 = enalapril
라미프릴 = ramipril, 트리테이스
페린도프릴 = perindopril, 아서틸
캡토프릴 = captopril
리시노프릴 = lisinopril
이미다프릴 = imidapril
실라자프릴 = cilazapril
로사르탄 = losartan, 코자정, 코자플러스, 아모잘탄
발사르탄 = valsartan, 디오반, 엑스포지, 엔트레스토
텔미사르탄 = telmisartan, 미카르디스, 트윈스타
칸데사르탄 = candesartan, 아타칸
올메사르탄 = olmesartan, 올메텍, 세비카
이르베사르탄 = irbesartan, 아프로벨
피마사르탄 = fimasartan, 카나브
아질사르탄 = azilsartan, 이달비
에프로사르탄 = eprosartan
알리스키렌 = aliskiren
""", sets=(("raasi", True),))

_add("""
푸로세미드 = 후로세미드, furosemide, 라식스
토르세미드 = 토라세미드, torsemide, torasemide
아조세미드 = azosemide
부메타니드 = bumetanide
""", sets=(("diuretic_loop", True),))

_add("""
히드로클로로티아지드 = 하이드로클로로티아지드, 히드로클로로치아짓, hydrochlorothiazide, 다이크로짇, 코자플러스
클로르탈리돈 = chlorthalidone, chlortalidone
인다파미드 = indapamide, 후루덱스, 나트릭스
메톨라존 = metolazone
""", sets=(("diuretic_thiazide", True),))

_add("""
스피로노락톤 = spironolactone, 알닥톤
에플레레논 = eplerenone, 인스프라
아밀로라이드 = 아밀로리드, amiloride
트리암테렌 = triamterene
""", sets=(("diuretic_k_sparing", True),))

_add("""
아토르바스타틴 = atorvastatin, 리피토, 아토젯, 카듀엣
로수바스타틴 = rosuvastatin, 크레스토, 로수젯
심바스타틴 = simvastatin, 바이토린
프라바스타틴 = pravastatin, 메바로친
피타바스타틴 = pitavastatin, 리바로
플루바스타틴 = fluvastatin, 레스콜
로바스타틴 = lovastatin
""", sets=(("statin", True),))

# 항혈전제
_add("""
와파린 = 와르파린, warfarin, 쿠마딘
아픽사반 = apixaban, 엘리퀴스
다비가트란 = dabigatran, 프라닥사
에독사반 = edoxaban, 릭시아나
리바록사반 = rivaroxaban, 자렐토
""", sets=(("oral_anticoagulant", True),), each={
    "와파린": (("oac_type", "warfarin"),),
    "아픽사반": (("oac_type", "apixaban"),),
    "다비가트란": (("oac_type", "dabigatran"),),
    "에독사반": (("oac_type", "edoxaban"),),
    "리바록사반": (("oac_type", "rivaroxaban"),),
})

_add("""
에녹사파린 = enoxaparin, 크렉산
달테파린 = dalteparin, 프라그민
나드로파린 = nadroparin, 프락시파린
""", sets=(("lmwh", True),))

_add("""
아스피린 = aspirin, 아세틸살리실산, 아스트릭스, 플라빅스에이
클로피도그렐 = clopidogrel, 플라빅스, 플래리스, 플라빅스에이
프라수그렐 = prasugrel, 에피언트
티카그렐러 = 티카그렐로, ticagrelor, 브릴린타
실로스타졸 = cilostazol, 프레탈
티클로피딘 = ticlopidine
사포그렐레이트 = sarpogrelate, 안플라그
트리플루살 = triflusal, 디스그렌
디피리다몰 = dipyridamole
""", counts=("antiplatelet",))

# 소화기계
_add("""
오메프라졸 = omeprazole
에스오메프라졸 = 에소메프라졸, esomeprazole, 넥시움, 에소메졸
란소프라졸 = lansoprazole, 란스톤
덱스란소프라졸 = dexlansoprazole, 덱실란트
판토프라졸 = pantoprazole, 판토록
라베프라졸 = rabeprazole, 파리에트
일라프라졸 = ilaprazole, 놀텍정
""", sets=(("ppi", True),))

_add("""
파모티딘 = famotidine, 가스터
니자티딘 = nizatidine
라푸티딘 = lafutidine
시메티딘 = cimetidine
록사티딘 = roxatidine
라니티딘 = ranitidine
""", sets=(("h2ra", True),))

_add("""
락툴로오스 = 락툴로스, 락툴로즈, lactulose, 듀파락
비사코딜 = bisacodyl, 둘코락스
센노사이드 = 센노시드, sennoside, 센나
산화마그네슘 = magnesium oxide
수산화마그네슘 = magnesium hydroxide, 마그밀
폴리에틸렌글리콜 = 마크로골, macrogol, polyethylene glycol, 폴락스
차전자피 = psyllium, 무타실
도큐세이트 = docusate
루비프로스톤 = lubiprostone
프루칼로프라이드 = prucalopride, 레졸로
""", sets=(("laxative", True),))

# 진통·소염·신경계
_add("""
나프록센 = naproxen, 낙센, 탁센
이부프로펜 = ibuprofen, 부루펜, 애드빌
덱시부프로펜 = dexibuprofen
디클로페낙 = diclofenac, 볼타렌
아세클로페낙 = aceclofenac, 에어탈
록소프로펜 = loxoprofen, 록소닌
멜록시캄 = meloxicam, 모빅캡슐, 모빅정
케토프로펜 = ketoprofen
덱스케토프로펜 = dexketoprofen
케토롤락 = ketorolac
피록시캄 = piroxicam
인도메타신 = indomethacin, indometacin
에토돌락 = etodolac
나부메톤 = nabumetone
잘토프로펜 = zaltoprofen
펠루비프로펜 = pelubiprofen, 펠루비
탈니플루메이트 = talniflumate
설린닥 = sulindac
플루르비프로펜 = flurbiprofen
로녹시캄 = lornoxicam
메페남산 = mefenamic acid
""", sets=(("nsaid", True), ("nsaid_type", "nonselective")), counts=("nsaid",), systemic=True)

_add("""
세레콕시브 = 쎄레콕시브, celecoxib, 쎄레브렉스
에토리콕시브 = etoricoxib, 알콕시아
폴마콕시브 = polmacoxib, 아셀렉스
""", sets=(("nsaid", True), ("nsaid_type", "cox2")), counts=("nsaid",), systemic=True)

_add("""
옥시코돈 = oxycodone, 옥시콘틴
모르핀 = morphine
펜타닐 = fentanyl, 듀로제식
히드로모르폰 = 하이드로모르폰, hydromorphone, 저니스타
타펜타돌 = tapentadol, 뉴신타
히드로코돈 = 하이드로코돈, hydrocodone
코데인 = codeine
부프레노르핀 = buprenorphine, 노스판
페티딘 = pethidine, meperidine
""", sets=(("opioid_regular", True),), counts=("n_cns_drugs",))

_add("""
프레드니솔론 = prednisolone, 소론도
메틸프레드니솔론 = methylprednisolone, 메드롤
프레드니손 = prednisone
덱사메타손 = dexamethasone
히드로코르티손 = 하이드로코르티손, hydrocortisone
데플라자코트 = deflazacort, 캘코트
트리암시놀론 = triamcinolone
베타메타손 = betamethasone
""", sets=(("glucocorticoid", True),), systemic=True)

_add("""
가바펜틴 = gabapentin, 뉴론틴
프레가발린 = pregabalin, 리리카
""", sets=(("gabapentinoid", True),), counts=("n_cns_drugs",))

_add("""
에스시탈로프람 = escitalopram, 렉사프로
시탈로프람 = citalopram
플루옥세틴 = fluoxetine, 푸로작
파록세틴 = paroxetine, 세로자트
설트랄린 = 서트랄린, sertraline, 졸로푸트
플루복사민 = fluvoxamine, 듀미록스
""", sets=(("ssri", True),), counts=("n_cns_drugs",))

_add("""
알프라졸람 = alprazolam, 자낙스
로라제팜 = lorazepam, 아티반
디아제팜 = diazepam
클로나제팜 = clonazepam, 리보트릴
에티졸람 = etizolam, 데파스
브로마제팜 = bromazepam
클로르디아제폭시드 = chlordiazepoxide
트리아졸람 = triazolam, 할시온
플루니트라제팜 = flunitrazepam
클로티아제팜 = clotiazepam
클로바잠 = clobazam
졸피뎀 = zolpidem, 스틸녹스
에스조피클론 = eszopiclone
쿠에티아핀 = quetiapine, 쎄로켈
리스페리돈 = risperidone, 리스페달
올란자핀 = olanzapine, 자이프렉사
아리피프라졸 = aripiprazole, 아빌리파이
할로페리돌 = haloperidol
클로자핀 = clozapine
팔리페리돈 = paliperidone
지프라시돈 = ziprasidone
아미설프리드 = amisulpride
블로난세린 = blonanserin
클로르프로마진 = chlorpromazine
발프로산 = 발프로에이트, 디발프로엑스, valproate, valproic acid, divalproex, 데파코트
카르바마제핀 = carbamazepine, 테그레톨
옥스카르바제핀 = oxcarbazepine, 트리렙탈
라모트리진 = lamotrigine, 라믹탈
레비티라세탐 = levetiracetam, 케프라
토피라메이트 = topiramate, 토파맥스
페니토인 = phenytoin
페노바르비탈 = phenobarbital
조니사미드 = zonisamide
라코사미드 = lacosamide
페람파넬 = perampanel
아미트립틸린 = amitriptyline, 에트라빌
노르트립틸린 = nortriptyline
이미프라민 = imipramine
클로미프라민 = clomipramine
독세핀 = doxepin
둘록세틴 = duloxetine, 심발타
벤라팍신 = venlafaxine, 이팩사
데스벤라팍신 = desvenlafaxine, 프리스틱
밀나시프란 = milnacipran
""", counts=("n_cns_drugs",))

# 항감염제
_add("""
겐타마이신 = gentamicin
아미카신 = amikacin
토브라마이신 = tobramycin
스트렙토마이신 = streptomycin
네틸마이신 = netilmicin
이세파마이신 = isepamicin
""", sets=(("aminoglycoside", True), ("antibiotic", True)), systemic=True)

_add("""
아목시실린 = amoxicillin, 오구멘틴, 아모크라
암피실린 = ampicillin
피페라실린 = piperacillin, 타조신
세파클러 = cefaclor
세파드록실 = cefadroxil
세팔렉신 = cephalexin, cefalexin
세푸록심 = cefuroxime
세픽심 = cefixime
세프포독심 = cefpodoxime
세프디니르 = cefdinir
세프디토렌 = cefditoren
세프트리악손 = ceftriaxone
세포탁심 = cefotaxime
세페핌 = cefepime
세프타지딤 = ceftazidime
세파졸린 = cefazolin
레보플록사신 = levofloxacin, 크라비트
시프로플록사신 = ciprofloxacin, 씨프로바이
목시플록사신 = moxifloxacin, 아벨록스
오플록사신 = ofloxacin
아지스로마이신 = 아지트로마이신, azithromycin, 지스로맥스
클래리스로마이신 = 클라리스로마이신, clarithromycin, 클래리시드
록시스로마이신 = roxithromycin
독시사이클린 = doxycycline
미노사이클린 = minocycline
설파메톡사졸 = sulfamethoxazole, 트리메토프림, trimethoprim, 셉트린
메트로니다졸 = metronidazole, 후라시닐
클린다마이신 = clindamycin
반코마이신 = vancomycin
테이코플라닌 = teicoplanin
리네졸리드 = linezolid
메로페넴 = meropenem
이미페넴 = imipenem
에르타페넴 = ertapenem
니트로푸란토인 = nitrofurantoin
포스포마이신 = fosfomycin
""", sets=(("antibiotic", True),), systemic=True)

# 항암제
_add("""
시스플라틴 = cisplatin
카보플라틴 = carboplatin
옥살리플라틴 = oxaliplatin
파클리탁셀 = paclitaxel
도세탁셀 = docetaxel
젬시타빈 = gemcitabine
페메트렉시드 = pemetrexed, 알림타
플루오로우라실 = fluorouracil
카페시타빈 = capecitabine, 젤로다
테가푸르 = tegafur, 티에스원
이리노테칸 = irinotecan
에토포시드 = etoposide
독소루비신 = doxorubicin
사이클로포스파미드 = 시클로포스파미드, cyclophosphamide
빈크리스틴 = vincristine
비노렐빈 = vinorelbine
테모졸로미드 = temozolomide
""", sets=(("antineoplastic", True), ("antineoplastic_cytotoxic", True)))

_add("""
이마티닙 = imatinib, 글리벡
게피티닙 = gefitinib, 이레사
엘로티닙 = erlotinib, 타쎄바
오시머티닙 = osimertinib, 타그리소
아파티닙 = afatinib, 지오트립
레이저티닙 = lazertinib, 렉라자
수니티닙 = sunitinib
소라페닙 = sorafenib, 넥사바
렌바티닙 = lenvatinib, 렌비마
팔보시클립 = palbociclib, 입랜스
올라파립 = olaparib, 린파자
베바시주맙 = bevacizumab, 아바스틴
트라스투주맙 = trastuzumab, 허셉틴
세툭시맙 = cetuximab, 얼비툭스
펨브롤리주맙 = pembrolizumab, 키트루다
니볼루맙 = nivolumab, 옵디보
아테졸리주맙 = atezolizumab, 티쎈트릭
""", sets=(("antineoplastic", True),))

_add("""
타목시펜 = tamoxifen, 놀바덱스
토레미펜 = toremifene
레트로졸 = letrozole, 페마라
아나스트로졸 = anastrozole, 아리미덱스
엑스메스탄 = exemestane, 아로마신
풀베스트란트 = fulvestrant, 파슬로덱스
류프로렐린 = leuprorelin, leuprolide, 루프린
고세렐린 = goserelin, 졸라덱스
트립토렐린 = triptorelin
비칼루타미드 = bicalutamide, 카소덱스
엔잘루타미드 = enzalutamide, 엑스탄디
아비라테론 = abiraterone, 자이티가
아팔루타미드 = apalutamide, 얼리다
""", sets=(("antineoplastic", True), ("hormonal_chemo", True)))

# 그 외
_add("메게스트롤 = megestrol, 메게이스", sets=(("megestrol", True),))

_add("""
알렌드론산 = 알렌드로네이트, alendronate, alendronic acid, 포사맥스
리세드론산 = 리세드로네이트, risedronate, risedronic acid, 악토넬
이반드론산 = 이반드로네이트, ibandronate, ibandronic acid, 본비바
졸레드론산 = 졸레드로네이트, zoledronate, zoledronic acid, 조메타, 아클라스타
파미드론산 = 파미드로네이트, pamidronate
""", sets=(("bisphosphonate", True),))

DRUGS: tuple[Drug, ...] = tuple(_REGISTRY)

MASKS: tuple[str, ...] = ("디히드로코데인", "dihydrocodeine")

LOCAL_ROUTES: tuple[str, ...] = (
    "점안", "안약", "안연고", "연고", "크림", "겔", "로션", "외용", "패취", "패치", "플라스타", "카타플라스마",
    "흡입", "비강", "나잘", "스프레이", "점이", "가글",
    "ophthalmic", "eye drop", "ointment", "cream", "topical", "patch", "inhal", "nasal",
)

# 서로 다른 약의 수 → 항목의 값
COUNT_RULES: dict[str, dict[str, Any]] = {
    "antiplatelet": {"kind": "enum", "values": ["single", "dual"]},
    "n_cns_drugs": {"kind": "number"},
    "nsaid": {"kind": "flag", "field": "nsaid_high_dose", "at_least": 2},
}


def catalog() -> dict[str, Any]:
    return {
        "drugs": [
            {"name": d.name, "terms": list(d.terms), "sets": [[k, v] for k, v in d.sets], "counts": list(d.counts), "systemic": d.systemic}
            for d in DRUGS
        ],
        "masks": list(MASKS),
        "local_routes": list(LOCAL_ROUTES),
        "count_rules": COUNT_RULES,
    }


def problems() -> list[str]:
    found: list[str] = []
    for drug in DRUGS:
        if not drug.sets and not drug.counts:
            found.append(f"{drug.name}: 이어지는 항목이 없습니다.")
        for term in drug.terms:
            if len(term) < 3 and not term.isascii() and term not in ("낙센", "탁센", "센나"):
                found.append(f"{drug.name}: '{term}' 은(는) 너무 짧아 다른 말과 겹칠 수 있습니다.")
            if term != term.lower() or term != term.strip() or not term:
                found.append(f"{drug.name}: '{term}' 의 표기를 확인하세요.")
        for key, value in drug.sets:
            f = FIELDS.get(key)
            if f is None:
                found.append(f"{drug.name}: 없는 항목 {key}")
            elif f.type == "bool" and value is not True:
                found.append(f"{drug.name}: {key} 는 참이어야 합니다.")
            elif f.type == "enum" and value not in {v for v, _ in f.options}:
                found.append(f"{drug.name}: {key} 에 없는 값 {value}")
        for key in drug.counts:
            if key not in COUNT_RULES:
                found.append(f"{drug.name}: 세는 규칙이 없는 항목 {key}")
    for key, rule in COUNT_RULES.items():
        target = rule.get("field", key)
        f = FIELDS.get(target)
        if f is None:
            found.append(f"세는 규칙 {key}: 없는 항목 {target}")
        elif rule["kind"] == "enum" and not set(rule["values"]) <= {v for v, _ in f.options}:
            found.append(f"세는 규칙 {key}: 항목에 없는 값이 있습니다.")
    owners: dict[str, list[str]] = {}
    for drug in DRUGS:
        for term in drug.terms:
            owners.setdefault(term, []).append(drug.name)
    allowed = {"플라빅스에이", "코자플러스"}
    for term, names in owners.items():
        if len(names) > 1 and term not in allowed:
            found.append(f"'{term}' 이(가) 여러 약에 있습니다: {', '.join(names)}")
    return found
