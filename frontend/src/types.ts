export type RiskLevel = "low" | "intermediate" | "high";
export type Role = "admin" | "manager" | "member";

export interface UserInfo {
  id: string;
  username: string;
  display_name: string;
  role: Role;
  role_label: string;
  org: { id: string; name: string };
  totp_enabled: boolean;
  license: string;
}

export interface Me {
  site_name: string;
  site_notice: string;
  require_2fa: boolean;
  public_site: boolean;
  allow_signup: boolean;
  public_apply: boolean;
  user: UserInfo | null;
  step: "totp" | null;
  csrf?: string;
  todo?: ("change_password" | "enroll_totp")[];
  idle_minutes?: number;
}

export interface ServiceInfo {
  id: string;
  title: string;
  description: string;
  path: string;
  status: "available" | "planned";
  external_url: string | null;
}

export interface SummaryItem {
  id: string;
  title: string;
  value: string;
  level: RiskLevel | null;
  label: string | null;
}

export interface RecordSummary {
  items: SummaryItem[];
  computed: number;
  high: number;
  top_level: RiskLevel | null;
  missing: string[];
  text?: string;
  problems?: string[];
  date?: string;
  next_date?: string;
}

export interface RecordBrief {
  id: string;
  patient_id: string;
  service: string;
  service_title: string;
  created_at: string;
  created_by: string;
  summary: RecordSummary;
  note: string;
  engine_version: string;
}

export interface PatientRow {
  id: string;
  code: string;
  sex: "M" | "F";
  birth_year: number | null;
  age: number | null;
  ward: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  record_count: number;
  latest: RecordBrief | null;
  risk?: RecordBrief | null;
}

export interface Medication {
  id: string;
  name: string;
  dose: string;
  frequency: string;
  purpose: string;
  prescriber: string;
  note: string;
  is_active: boolean;
  created_at: string;
  stopped_at: string | null;
}

export interface PatientDetail extends PatientRow {
  records: RecordBrief[];
  medications: Medication[];
}

export interface DisplayRow {
  id: string;
  label: string;
  value: string;
  section: string;
  parent: string;
}

export interface RecordFull extends RecordBrief {
  inputs: Record<string, boolean | number | string | string[]>;
  results: { results?: unknown[]; models?: unknown[]; mode_label?: string; problem_labels?: string[] };
  display: DisplayRow[];
  patient: PatientRow | null;
  can_delete: boolean;
}

export interface Dashboard {
  stats: { patients: number; records_7d: number; high_patients: number };
  recent: PatientRow[];
  upcoming: { date: string; patient_id: string; code: string; record_id: string }[];
  services: ServiceInfo[];
}

export interface NoticeBrief {
  id: string;
  title: string;
  is_public: boolean;
  pinned: boolean;
  created_at: string;
  updated_at: string;
}

export interface NoticeFull extends NoticeBrief {
  body: string;
}

export interface PublicHome {
  stats: { open: number; assigned: number; done: number; orgs: number; pharmacists: number };
  regions: RegionCount[];
  notices: NoticeBrief[];
  cases: CaseBrief[];
}

export interface TrackResult {
  receipt: string;
  status: "open" | "assigned" | "done" | "cancelled";
  status_label: string;
  region: string;
  created_at: string;
  assigned_at: string | null;
  assigned_org: string;
  closed_at: string | null;
  can_cancel: boolean;
}

export interface Stats {
  monthly: { month: string; applied: number; done: number }[];
  orgs: { id: string; name: string; users: number; patients: number; records: number; cases: number; assigned: number; done: number }[];
}

export interface AdminUser {
  id: string;
  username: string;
  display_name: string;
  role: Role;
  role_label: string;
  org: { id: string; name: string };
  is_active: boolean;
  must_change_password: boolean;
  totp_enabled: boolean;
  locked: boolean;
  last_login_at: string | null;
  created_at: string;
  license: string;
  temporary_password?: string;
}

export interface OrgRow {
  id: string;
  name: string;
  is_active: boolean;
  created_at: string;
  users: number;
}

export interface AuditRow {
  id: number;
  at: string;
  username: string;
  org: string;
  action: string;
  action_label: string;
  target_type: string;
  target_id: string;
  ip: string;
  detail: Record<string, unknown>;
}

export interface Choice {
  value: string;
  label: string;
}

export interface CareRequest {
  id: string;
  sido: string;
  sido_name: string;
  sigungu: string;
  applicant: string;
  sex: "M" | "F";
  age_band: string;
  med_band: string;
  reasons: string[];
  status: "open" | "assigned" | "done" | "cancelled";
  status_label: string;
  created_at: string;
  mine?: boolean;
  receipt?: string;
  name?: string;
  phone?: string;
  note?: string;
  assigned_to?: string;
  assigned_at?: string | null;
  closed_at?: string | null;
  close_note?: string;
  patient_id?: string | null;
}

export interface RegionCount {
  id: string;
  name: string;
  short: string;
  open: number;
  assigned: number;
  done: number;
  sigungu: { name: string; open: number }[];
}

export interface IntakeOverview {
  totals: { open: number; assigned: number; done: number };
  mine: number;
  regions: RegionCount[];
}

export interface IntakeOptions {
  open: boolean;
  regions: { id: string; name: string; short: string; sigungu: string[] }[];
  applicants: Choice[];
  age_bands: Choice[];
  med_bands: Choice[];
  reasons: Choice[];
}

export interface CaseBrief {
  id: string;
  title: string;
  setting: string;
  setting_label: string;
  age_band: string;
  age_label: string;
  sex: "M" | "F";
  problems: string[];
  problem_labels: string[];
  scope: "public" | "members" | "org";
  scope_label: string;
  author: string;
  org: string;
  med_before: number | null;
  med_after: number | null;
  created_at: string;
  updated_at: string;
  can_edit: boolean;
}

export type MedChange = "keep" | "stop" | "reduce" | "increase" | "switch" | "add" | "method";

export interface CaseMed {
  name: string;
  before: string;
  after: string;
  change: MedChange;
  change_label?: string;
}

export interface CaseLab {
  name: string;
  before: string;
  after: string;
}

export interface CaseEvent {
  when: string;
  text: string;
}

export interface CaseFull extends CaseBrief {
  situation: string;
  assessment: string;
  intervention: string;
  outcome: string;
  lesson: string;
  conditions: string[];
  meds: CaseMed[];
  labs: CaseLab[];
  course: CaseEvent[];
}

export interface SignupRow {
  id: string;
  username: string;
  display_name: string;
  affiliation: string;
  license: string;
  license_duplicate: boolean;
  created_at: string;
}
