const pad = (n: number) => String(n).padStart(2, "0");

export function formatDate(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}`;
}

export function formatDateTime(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return `${formatDate(iso)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function sexLabel(sex: string): string {
  return sex === "M" ? "남성" : sex === "F" ? "여성" : "";
}

export function patientLine(patient: { sex: string; age: number | null; ward?: string }): string {
  const parts = [sexLabel(patient.sex)];
  if (patient.age !== null) parts.push(`${patient.age}세`);
  if (patient.ward) parts.push(patient.ward);
  return parts.join(" · ");
}

export function cls(...names: (string | false | null | undefined)[]): string {
  return names.filter(Boolean).join(" ");
}
