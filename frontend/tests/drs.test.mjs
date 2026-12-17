import assert from "node:assert/strict";
import test from "node:test";
import { dailyDose, scanMeds, toRequest } from "../src/services/drs/scan.ts";

const item = (key, label, ...terms) => ({ key, label, terms: [label, key, ...terms] });
const BOOK = {
  ingredients: [
    item("zopiclone", "조피클론"), item("eszopiclone", "에스조피클론"), item("lorazepam", "로라제팜", "아티반"),
    item("quetiapine", "쿠에티아핀"), item("losartan", "로사르탄", "코자플러스"), item("hydrochlorothiazide", "히드로클로로티아지드", "코자플러스"),
    item("sulpiride", "설피리드"), item("lidocaine", "리도카인"), item("furosemide", "푸로세미드"), item("warfarin", "와파린"),
    item("heparin", "헤파린"), item("alendronate", "알렌드론산"), item("levothyroxine", "레보티록신"),
  ],
  masks: ["레보설피리드", "levosulpiride"],
  route_words: { inj: ["주사", "inj", "앰플"], topical: ["점안", "연고", "겔", "크림"] },
  min_age: 65,
};
const keys = (text) => scanMeds(text, BOOK).lines.map((l) => l.keys.join("+"));

test("긴 이름을 먼저 맞추고, 복합제는 성분을 모두 찾는다", () => {
  assert.deepEqual(keys("에스조피클론 1mg\n조피클론 7.5mg"), ["eszopiclone", "zopiclone"]);
  assert.deepEqual(keys("코자플러스정"), ["losartan+hydrochlorothiazide"]);
  assert.deepEqual(keys("로사르탄 50 mg, 아티반정 0.5mg"), ["losartan", "lorazepam"]);
});

test("사전에 없는 약을 다른 성분으로 잘못 알아보지 않는다", () => {
  const scan = scanMeds("레보설피리드 25mg\nlevosulpiride 25mg\nunwarfarinized\n타이레놀 500mg", BOOK);
  assert.deepEqual(scan.lines, []);
  assert.equal(scan.unknown.length, 4);
  assert.deepEqual(keys("Warfarin 2mg tab 1T qd"), ["warfarin"]);
});

test("투여경로를 줄의 말로 고른다", () => {
  const routes = scanMeds("푸로세미드주사 20mg\n리도카인 겔\n푸로세미드 40mg", BOOK).lines.map((l) => l.route);
  assert.deepEqual(routes, ["inj", "topical", "oral"]);
});

test("1일 용량은 함량과 하루 횟수가 모두 있을 때만 읽는다", () => {
  assert.equal(dailyDose("쿠에티아핀 25 mg 1일 2회"), 50);
  assert.equal(dailyDose("Lorazepam 0.5mg tab 1T bid"), 1);
  assert.equal(dailyDose("로라제팜 0.5 mg 2정 취침 전"), 1);
  assert.equal(dailyDose("쿠에티아핀 12.5mg 아침, 저녁"), 25);
  assert.equal(dailyDose("알렌드론산 70 mg 주 1회"), 10);
  assert.equal(dailyDose("레보티록신 100 mcg 1일 1회"), 0.1);
  assert.equal(dailyDose("쿠에티아핀 25 mg"), null);
  assert.equal(dailyDose("쿠에티아핀 1일 2회"), null);
  const [single, combo] = scanMeds("로라제팜 1 mg 1일 2회\n코자플러스정 50mg 1일 1회", BOOK).lines;
  assert.equal(single.daily, "2");
  assert.equal(combo.daily, "");
});

test("서버에는 성분, 경로, 1일 용량만 보낸다", () => {
  const { lines } = scanMeds("로라제팜 1 mg 1일 2회 (가상 환자 메모)\n헤파린 주사", BOOK);
  assert.deepEqual(toRequest(lines), [
    { keys: ["lorazepam"], route: "oral", daily_mg: 2, label: "로라제팜" },
    { keys: ["heparin"], route: "inj", label: "헤파린" },
  ]);
  assert.deepEqual(toRequest([{ ...lines[0], daily: "abc" }])[0], { keys: ["lorazepam"], route: "oral", label: "로라제팜" });
});
