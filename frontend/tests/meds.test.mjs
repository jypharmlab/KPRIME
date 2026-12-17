import assert from "node:assert/strict";
import test from "node:test";
import { lastDates, propose, scan } from "../src/services/risk/meds.ts";

const drug = (name, terms, sets = [], counts = [], systemic = false) => ({ name, terms: [name, ...terms], sets, counts, systemic });
const BOOK = {
  drugs: [
    drug("오메프라졸", ["omeprazole"], [["ppi", true]]),
    drug("에스오메프라졸", ["esomeprazole", "넥시움"], [["ppi", true]]),
    drug("시탈로프람", [], [["ssri", true]], ["n_cns_drugs"]),
    drug("에스시탈로프람", ["렉사프로"], [["ssri", true]], ["n_cns_drugs"]),
    drug("졸피뎀", [], [], ["n_cns_drugs"]),
    drug("코데인", ["codeine"], [["opioid_regular", true]], ["n_cns_drugs"]),
    drug("펜타닐", [], [["opioid_regular", true]], ["n_cns_drugs"]),
    drug("나프록센", ["naproxen"], [["nsaid", true], ["nsaid_type", "nonselective"]], ["nsaid"], true),
    drug("케토프로펜", [], [["nsaid", true], ["nsaid_type", "nonselective"]], ["nsaid"], true),
    drug("세레콕시브", ["쎄레브렉스"], [["nsaid", true], ["nsaid_type", "cox2"]], ["nsaid"], true),
    drug("아픽사반", ["엘리퀴스"], [["oral_anticoagulant", true], ["oac_type", "apixaban"]]),
    drug("와파린", [], [["oral_anticoagulant", true], ["oac_type", "warfarin"]]),
    drug("아스피린", ["플라빅스에이"], [], ["antiplatelet"]),
    drug("클로피도그렐", ["플라빅스", "플라빅스에이"], [], ["antiplatelet"]),
    drug("시스플라틴", [], [["antineoplastic", true], ["antineoplastic_cytotoxic", true]]),
    drug("리바록사반", ["자렐토"], [["oral_anticoagulant", true], ["oac_type", "rivaroxaban"]]),
    drug("피타바스타틴", ["리바로"], [["statin", true]]),
  ],
  masks: ["디히드로코데인"],
  local_routes: ["겔", "점안", "패취"],
  count_rules: {
    antiplatelet: { kind: "enum", values: ["single", "dual"] },
    n_cns_drugs: { kind: "number" },
    nsaid: { kind: "flag", field: "nsaid_high_dose", at_least: 2 },
  },
};
const FIELDS = new Map(
  [
    ["oac_type", "oral_anticoagulant"], ["nsaid_type", "nsaid"], ["nsaid_high_dose", "nsaid"],
    ["antineoplastic_cytotoxic", "antineoplastic"], ["n_cns_drugs", "antineoplastic"],
  ].map(([id, parent]) => [id, { id, parent }]),
);
for (const id of ["ppi", "ssri", "opioid_regular", "nsaid", "oral_anticoagulant", "antiplatelet", "antineoplastic", "statin"]) {
  FIELDS.set(id, { id, parent: "" });
}
const NOW = new Date(2026, 11, 11);
const run = (text, on = []) => {
  const found = scan(text, BOOK, NOW);
  const proposals = propose(found, BOOK, FIELDS, (f) => on.includes(f));
  return { found, proposals, by: Object.fromEntries(proposals.map((p) => [p.field, p])) };
};

test("긴 이름을 먼저 맞추고 같은 자리를 두 번 세지 않는다", () => {
  const { found, by } = run("에스오메프라졸마그네슘 20mg\n에스시탈로프람 10mg\n리바록사반 15mg", ["antineoplastic"]);
  assert.deepEqual(found.hits.map((h) => h.drug.name), ["에스오메프라졸", "에스시탈로프람", "리바록사반"]);
  assert.equal(by.n_cns_drugs.value, "1");
  assert.equal(by.statin, undefined);
  assert.deepEqual(by.oral_anticoagulant.extras, [["oac_type", "rivaroxaban"]]);
});

test("이름이 비슷한 다른 약과 사전에 없는 약은 '알아보지 못한 줄'로 남긴다", () => {
  const { found, proposals } = run("디히드로코데인 복합 시럽\n메트포르민 500mg\n조제일자\t약품명");
  assert.equal(proposals.length, 0);
  assert.deepEqual(found.unknown, ["디히드로코데인 복합 시럽", "메트포르민 500mg"]);
});

test("외용제는 전신 약에서 빼고, 붙이는 마약성 진통제는 남긴다", () => {
  const { found, by } = run("케토프로펜 겔\n펜타닐 패취 12mcg");
  assert.deepEqual(found.skipped, [{ name: "케토프로펜", line: "케토프로펜 겔" }]);
  assert.equal(by.nsaid, undefined);
  assert.equal(by.opioid_regular.value, true);
});

test("쉼표로 이어 적은 목록과 복합제", () => {
  const { by } = run("플라빅스에이, 나프록센; 쎄레브렉스");
  assert.equal(by.antiplatelet.value, "dual");
  assert.deepEqual(by.antiplatelet.drugs, ["아스피린", "클로피도그렐"]);
  assert.deepEqual(by.nsaid.extras, [["nsaid_high_dose", true]]);
});

test("표의 한 줄은 그대로 읽고, 오래된 조제는 따로 묶는다", () => {
  const text = [
    "2026-11-20\t가나약국\t엘리퀴스정5밀리그램\t아픽사반\t1\t2\t30",
    "2026.02.03\t가나약국\t나프록센정\t나프록센\t1\t2\t7",
    "20260110,다라의원,와파린나트륨정,1,1,30",
    "2026-12-01\t가나약국\t아스피린프로텍트정\t1\t1\t30",
  ].join("\n");
  const { found, by } = run(text);
  assert.equal(by.oral_anticoagulant.old, false);
  assert.deepEqual(by.oral_anticoagulant.drugs, ["아픽사반"]);
  assert.deepEqual(by.oral_anticoagulant.extras, [["oac_type", "apixaban"]]);
  assert.equal(by.nsaid.old, true);
  assert.equal(by.antiplatelet.value, "single");
  assert.equal(lastDates(found).get("나프록센"), "2026-02-03");
  assert.equal(lastDates(found).get("와파린"), "2026-01-10");
});

test("부모 항목이 없는 후속 질문은 제안하지 않는다", () => {
  assert.equal(run("졸피뎀 10mg").proposals.length, 0);
  assert.equal(run("졸피뎀 10mg", ["antineoplastic"]).by.n_cns_drugs.value, "1");
  const { by } = run("졸피뎀, 코데인, 시스플라틴");
  assert.deepEqual(by.antineoplastic.extras, [["antineoplastic_cytotoxic", true], ["n_cns_drugs", "2"]]);
});
