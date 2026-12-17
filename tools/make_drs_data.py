"""약물위해점수표(xlsx) 변환

사용법: python tools/make_drs_data.py <점수표.xlsx> [--missing]

성분 이름은 backend/app/services/drs/data/ingredients.json 에,
점수는 private/parameters.json 의 drs 구획에 쓴다 (rules 는 건드리지 않는다).
"""
from __future__ import annotations

import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
NAMES = ROOT / "backend" / "app" / "services" / "drs" / "data" / "ingredients.json"
PRIVATE = ROOT / "private" / "parameters.json"
NAMES_KO = ROOT / "backend" / "app" / "services" / "drs" / "names_ko.txt"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/package/2006/relationships"}

# 같은 성분의 다른 표기 → 대표 표기
ALIAS = {
    "acetylsalicylic acid": "aspirin", "paracetamol": "acetaminophen", "aciclovir": "acyclovir", "valaciclovir": "valacyclovir",
    "trimeprazine": "alimemazine", "azilsartan medoxomil": "azilsartan", "belladone alkaloids": "belladonna",
    "belladonna alkaloid": "belladonna", "belladonna alkaloids": "belladonna", "bupropione": "bupropion",
    "hyoscine butylbromide": "butylscopolamine", "scopolamine butylbromide": "butylscopolamine", "carbegoline": "cabergoline",
    "carnitine": "levocarnitine", "chondroitin": "chondroitin sulfate", "ciclosporin": "cyclosporine", "cyclosporin": "cyclosporine",
    "d-mannitol": "mannitol", "dabigatran etexilate": "dabigatran", "dexvenlafaxine": "desvenlafaxine", "dicycloverine": "dicyclomine",
    "diphenylhydantoin": "phenytoin", "divalproex": "valproate", "valproic acid": "valproate", "dothiepin": "dosulepin",
    "eslicarbazepine acetate": "eslicarbazepine", "festerodine": "fesoterodine", "ginkgo folium": "ginkgo",
    "glyceryl trinitrate": "nitroglycerin", "glycopyrronium": "glycopyrrolate", "goserelin acetate": "goserelin",
    "hydroxycarbamide": "hydroxyurea", "hyperici herba": "st. john's wort", "st john's wort": "st. john's wort",
    "indometacin": "indomethacin", "ioxaglic acid": "ioxaglate", "isavuconazonium": "isavuconazole",
    "isosorbidemononitrate": "isosorbide mononitrate", "levothyroxine sodium": "levothyroxine", "lithium carbonate": "lithium",
    "mepyramine": "pyrilamine", "mepiramine": "pyrilamine", "methylprednisolone acetate": "methylprednisolone",
    "methylprednisolone succinate": "methylprednisolone", "miocamycin": "midecamycin", "octylonium bromide": "otilonium",
    "pamidronic acid": "pamidronate", "s-pantoprazole": "pantoprazole", "s-pantoprazole sodium": "pantoprazole",
    "pelibuprofen": "pelubiprofen", "succinylcholine": "suxamethonium", "tenofovir disoproxil": "tenofovir",
    "tiotixene": "thiothixene", "tiaprofenic": "tiaprofenic acid", "torsemide": "torasemide", "valethamate bromide": "valethamate",
    "s-amlodipine": "amlodipine", "chlorphenamine": "chlorpheniramine", "alendronic acid": "alendronate",
    "ibandronic acid": "ibandronate", "zoledronic acid": "zoledronate", "risedronic acid": "risedronate",
    "methotrimeprazine": "levomepromazine", "albuterol": "salbutamol", "meperidine": "pethidine", "rifampin": "rifampicin",
    "dicycloverine hydrochloride": "dicyclomine", "decarboxylase inhibitor": "", "enzyme inhibitor": "", "comt inhibitor": "",
    "combinations": "", "beta-lactamase inhibitor": "", "betalatamase inhibitor": "", "levamlodipine": "amlodipine",
    "ethinyl estradiol": "ethinylestradiol", "anhydrous caffeine": "caffeine", "levosulpride": "levosulpiride",
    "misiprostol": "misoprostol", "sildenafil citrate": "sildenafil",
}
WHOLE = {
    "immunoglobulins, normal human, for intravascular adm.": "immunoglobulins", "immunoglobulins, normal human": "immunoglobulins",
    "immunoglobulins, normal human, for extravascular administration": "immunoglobulins",
    "lidocaine, combinations": "lidocaine", "clidinium-chlordiazepoxide": "clidinium + chlordiazepoxide",
}
MASKS = ["레보설피리드", "levosulpiride", "아세틸카르니틴", "acetylcarnitine", "아세틸-l-카르니틴"]
SUFFIX = re.compile(r"_(n|sr|ir|ext|ns|oral|iv|l01|l04|lipo)$")
PAREN = re.compile(r"\s*\([^)]*\)")
SPLIT = re.compile(r"\s*/\s*|\s*\+\s*|\s+and\s+|\s*,\s*")
ROUTES = {"경구": "oral", "주사": "inj", "외용": "topical"}
BLEED_GROUPS = (("M01A", "NSAID"), ("N06AB", "SSRI"), ("J05AE", "단백분해효소 억제제"))
BLEED_SNRI = {"venlafaxine", "desvenlafaxine", "duloxetine", "milnacipran"}


def read_xlsx(path: str) -> dict[str, list[list[str]]]:
    z = zipfile.ZipFile(path)
    shared: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).findall("p:Relationship", NS)}

    def col(ref: str) -> int:
        n = 0
        for ch in re.match(r"[A-Z]+", ref).group():
            n = n * 26 + ord(ch) - 64
        return n - 1

    sheets: dict[str, list[list[str]]] = {}
    for sh in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", NS):
        target = rels[sh.get("{%s}id" % NS["r"])].lstrip("/")
        root = ET.fromstring(z.read(target if target.startswith("xl/") else "xl/" + target))
        rows = []
        for row in root.iter("{%s}row" % NS["m"]):
            cells: dict[int, str] = {}
            for c in row.findall("m:c", NS):
                kind, v = c.get("t"), c.find("m:v", NS)
                if kind == "s" and v is not None:
                    value = shared[int(v.text)]
                elif kind == "inlineStr":
                    value = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                else:
                    value = v.text if v is not None else ""
                cells[col(c.get("r"))] = (value or "").strip()
            if cells:
                rows.append([cells.get(k, "") for k in range(max(cells) + 1)])
        sheets[sh.get("name")] = rows
    return sheets


def parts(raw: str) -> tuple[list[str], str]:
    text = raw.strip().lower().replace("’", "'").replace("α", "alpha")
    text = WHOLE.get(text, text)
    text = PAREN.sub("", text).replace("(", "").replace(")", "")
    if ";" in text:
        first, *others = [t.strip() for t in text.split(";") if t.strip()]
        first = ALIAS.get(first, first)
        for other in others:
            if other != first and ALIAS.get(other, other) == other:
                ALIAS[other] = first
        text = first
    out: list[str] = []
    tag = ""
    for piece in SPLIT.split(text):
        piece = piece.strip()
        m = SUFFIX.search(piece)
        if m:
            tag = tag or m.group(1)
            piece = SUFFIX.sub("", piece)
        piece = re.sub(r"\s*함유제제$", "", piece).strip()
        piece = ALIAS.get(piece, piece)
        if piece and piece not in out:
            out.append(piece)
    return out, tag


def num(text: str) -> float:
    value = float(text)
    return int(value) if value == int(value) else round(value, 4)


def main(path: str) -> None:
    sheets = read_xlsx(path)
    by_prefix = {name.split("_")[0]: rows for name, rows in sheets.items()}
    problems: list[str] = []
    atc: dict[str, set[str]] = defaultdict(set)
    listed: set[str] = set()

    def table(prefix: str) -> list[tuple[list[str], str, list[str]]]:
        rows = by_prefix[prefix][1:]
        out = []
        for r in rows:
            r = r + [""] * (6 - len(r))
            names, tag = parts(r[0])
            listed.update(names)
            if len(names) == 1:
                for code in re.split(r"\s*,\s*", r[1]):
                    if len(code) == 7:
                        atc[names[0]].add(code)
            out.append((names, tag, r))
        return out

    combos: dict[str, list] = defaultdict(list)

    def singles_then_combos(rows, value, label):
        scores: dict[str, float] = {}
        for names, _tag, r in rows:
            if len(names) == 1:
                scores[names[0]] = max(scores.get(names[0], 0), value(r))
        for names, _tag, r in rows:
            if len(names) > 1:
                rest = value(r) - sum(scores.get(n, 0) for n in names)
                free = [n for n in names if n not in scores]
                if rest > 1e-9 and free:
                    scores[free[0]] = rest
                elif abs(rest) > 1e-9:
                    entry = [sorted(names), value(r)]
                    if entry not in combos[label]:
                        combos[label].append(entry)
                    problems.append(f"{label}: 복합제 '{r[0]}' 의 점수({r[2]})가 성분 점수의 합과 달라 복합제 점수를 따로 적용함")
        return scores


    renal: dict[str, dict[str, float]] = defaultdict(dict)
    rows1 = table("1")
    for names, _tag, r in rows1:
        if len(names) == 1:
            route = ROUTES.get(r[3], "oral")
            renal[names[0]][route] = max(renal[names[0]].get(route, 0), num(r[2]))
    for names, _tag, r in rows1:
        if len(names) > 1:
            route = ROUTES.get(r[3], "oral")
            rest = num(r[2]) - sum(renal.get(n, {}).get(route, 0) for n in names)
            free = [n for n in names if route not in renal.get(n, {})]
            if rest > 1e-9 and free:
                renal[free[0]][route] = rest
            elif abs(rest) > 1e-9:
                entry = [sorted(names), num(r[2])]
                if entry not in combos["renal"]:
                    combos["renal"].append(entry)
                problems.append(f"renal: 복합제 '{r[0]}' ({r[3]}) 의 점수({r[2]})가 성분 점수의 합과 달라 복합제 점수를 따로 적용함")
    renal = {k: v for k, v in renal.items() if any(v.values())}

    hypona = {k: v for k, v in singles_then_combos(table("2"), lambda r: num(r[2]), "hypona").items() if v}

    bleed_base: dict[str, float] = {}
    bleed_ddi: dict[str, str] = {}
    topical: dict[str, set[str]] = {"bleed_ddi": set(), "fall": set()}
    rows3 = table("3")
    for names, tag, r in rows3:
        if tag in ("ext", "ns") and r[3] == "DDI":
            topical["bleed_ddi"] |= set(names)
    for names, _tag, r in rows3:
        if r[3] == "Base":
            bleed_base[names[0]] = num(r[2])
    for names, _tag, r in rows3:
        if r[3] == "DDI" and len(names) == 1:
            name = names[0]
            code = next(iter(sorted(atc.get(name, {r[1][:7]}))), r[1])
            group = next((label for prefix, label in BLEED_GROUPS if r[1].startswith(prefix) or code.startswith(prefix)), "")
            bleed_ddi[name] = "SNRI" if name in BLEED_SNRI else group
    for names, _tag, r in rows3:
        if r[3] == "DDI" and len(names) > 1 and not any(n in bleed_ddi for n in names):
            for n in names:
                bleed_ddi[n] = "묶음:" + "+".join(names)

    fall: dict[str, str] = {}
    fall_classes: dict[str, float] = {}
    for names, tag, r in table("4"):
        fall_classes[r[3]] = num(r[2])
        for n in names:
            fall[n] = r[3]
        if tag in ("ext", "ns"):
            topical["fall"] |= set(names)
    fall = {k: v for k, v in fall.items() if fall_classes[v]}
    fall_classes = {k: v for k, v in fall_classes.items() if v}

    cognition = {k: v for k, v in singles_then_combos(table("5"), lambda r: num(r[2]), "cognition").items() if v}
    kabs = {k: v for k, v in singles_then_combos(table("7"), lambda r: num(r[2]), "kabs").items() if v}

    delirium: dict[str, dict[str, float]] = {}
    for names, _tag, r in table("6"):
        if len(names) == 1 and num(r[2]):
            entry: dict[str, float] = {"score": num(r[2])}
            if r[3]:
                entry["dose"] = num(r[3])
            if r[4]:
                entry["dose_inj"] = num(r[4])
            delirium[names[0]] = entry

    ddi: list[list] = []
    seen: set[tuple] = set()
    for r in by_prefix["8"][1:]:
        r = r + [""] * (10 - len(r))
        if r[4] not in ("1", "2"):
            continue
        a, _ = parts(r[0])
        b, _ = parts(r[2])
        if not a or not b or set(a) == set(b):
            continue
        for side, code in ((a, r[1]), (b, r[3])):
            if len(side) == 1 and len(code) == 7:
                atc[side[0]].add(code)
        key = tuple(sorted(("+".join(sorted(a)), "+".join(sorted(b)))))
        if key in seen:
            continue
        seen.add(key)
        ddi.append([sorted(a), sorted(b), int(r[4]), r[5], r[9]])

    keys: set[str] = set(renal) | set(hypona) | set(bleed_base) | set(bleed_ddi) | set(fall) | set(cognition) | set(delirium) | set(kabs)
    scored = set(keys)
    for a, b, *_ in ddi:
        keys |= set(a) | set(b)
    keys |= {name for name in listed if len(name) > 2}
    ko: dict[str, list[str]] = defaultdict(list)
    if NAMES_KO.exists():
        for line in NAMES_KO.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if "=" not in line:
                continue
            en, _, rest = line.partition("=")
            en = ALIAS.get(en.strip().lower(), en.strip().lower())
            ko[en] += [t.strip().lower() for t in rest.split(",") if t.strip()]
    sys.path.insert(0, str(ROOT / "backend"))
    from app.services.risk.drugs import catalog

    for drug in catalog()["drugs"]:
        english = [ALIAS.get(t, t) for t in drug["terms"] if re.fullmatch(r"[a-z0-9 .'\-]+", t)]
        korean = [t for t in drug["terms"] if not re.fullmatch(r"[a-z0-9 .'\-]+", t)]
        for en in english:
            if en in keys:
                ko[en] = list(dict.fromkeys(korean + ko[en]))
                break
    extra_en = {target: [] for target in keys}
    for alias, target in ALIAS.items():
        if target in extra_en:
            extra_en[target].append(alias)

    ingredients = {}
    for key in sorted(keys):
        names_ko = list(dict.fromkeys(ko.get(key, [])))
        terms = list(dict.fromkeys([*names_ko, key, *extra_en[key]]))
        ingredients[key] = {"label": names_ko[0] if names_ko else key, "terms": terms}

    masks = [m for m in MASKS if m not in {t for item in ingredients.values() for t in item["terms"]}]
    scores = {
        "topical": {k: sorted(v) for k, v in topical.items()},
        "combos": dict(combos),
        "renal": dict(sorted(renal.items())), "hypona": dict(sorted(hypona.items())),
        "bleed_base": dict(sorted(bleed_base.items())), "bleed_ddi": dict(sorted(bleed_ddi.items())),
        "fall": dict(sorted(fall.items())), "fall_classes": dict(sorted(fall_classes.items())),
        "cognition": dict(sorted(cognition.items())), "delirium": dict(sorted(delirium.items())), "kabs": dict(sorted(kabs.items())),
        "ddi": sorted(ddi, key=lambda p: (p[0], p[1])),
    }
    NAMES.parent.mkdir(parents=True, exist_ok=True)
    NAMES.write_text(json.dumps({"ingredients": ingredients, "masks": masks}, ensure_ascii=False, separators=(",", ":")),
                     encoding="utf-8", newline="\n")
    private = json.loads(PRIVATE.read_text(encoding="utf-8")) if PRIVATE.exists() else {}
    rules = private.get("drs", {}).get("rules")
    private["drs"] = {"rules": rules or {}, **scores}
    PRIVATE.parent.mkdir(parents=True, exist_ok=True)
    PRIVATE.write_text(json.dumps(private, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    if not rules:
        print("확인 필요: private/parameters.json 의 drs.rules (가산점, 위험군 기준)가 비어 있음")

    no_ko = sorted(k for k in scored if not ko.get(k))
    print(f"성분 {len(ingredients)}개 (점수 있는 성분 {len(scored)}개), 상호작용 성분쌍 {len(ddi)}개")
    print(f"신기능 {len(renal)}, 저나트륨 {len(hypona)}, 출혈 Base {len(bleed_base)} / 병용 {len(bleed_ddi)}, 낙상 {len(fall)} (계열 {len(fall_classes)}), "
          f"인지 {len(cognition)}, 섬망 {len(delirium)}, 항콜린 {len(kabs)}")
    print(f"한글 이름이 없는 점수 성분: {len(no_ko)}개")
    if "--missing" in sys.argv:
        print("\n".join(no_ko))
    short = sorted(t for item in ingredients.values() for t in item["terms"] if len(t) <= 4 and t.isascii())
    if short:
        print("확인 필요: 4글자 이하의 영문 이름 (다른 말 안에서 잘못 맞을 수 있음):", ", ".join(short))
    for line in problems:
        print("확인 필요:", line)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
