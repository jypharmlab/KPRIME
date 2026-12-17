import { useEffect, type ReactNode } from "react";
import { useAuth } from "./auth";
import Flag from "./Flag";
import { cls } from "./format";
import type { Choice, RecordSummary } from "./types";

export function Notice({ kind = "error", messages }: { kind?: "error" | "info" | "done"; messages: string[] }) {
  if (messages.length === 0) return null;
  return (
    <ul className={cls("notice-box", `notice-box--${kind}`)} role={kind === "error" ? "alert" : "status"}>
      {messages.map((m) => (
        <li key={m}>{m}</li>
      ))}
    </ul>
  );
}

interface TextFieldProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "password";
  help?: string;
  autoComplete?: string;
  inputMode?: "numeric" | "text" | "tel";
  maxLength?: number;
  autoFocus?: boolean;
  placeholder?: string;
  width?: "short" | "full";
}

export function TextField(props: TextFieldProps) {
  const { id, label, value, onChange, type = "text", help, width = "full", ...rest } = props;
  return (
    <div className={cls("field", `field--${width}`)}>
      <label htmlFor={id}>{label}</label>
      <input id={id} type={type} value={value} onChange={(e) => onChange(e.target.value)} spellCheck={false} {...rest} />
      {help && <small>{help}</small>}
    </div>
  );
}

interface TextAreaProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  maxLength: number;
  rows?: number;
  help?: string;
}

export function TextArea({ id, label, value, onChange, maxLength, rows = 4, help }: TextAreaProps) {
  return (
    <div className="field field--full">
      <label htmlFor={id}>{label}</label>
      <textarea id={id} value={value} rows={rows} maxLength={maxLength} onChange={(e) => onChange(e.target.value)} />
      <small>
        {help && `${help} · `}
        {value.length}/{maxLength}
      </small>
    </div>
  );
}

interface SegProps<T extends string> {
  name: string;
  label: string;
  value: T | "";
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}

export function Seg<T extends string>({ name, label, value, options, onChange }: SegProps<T>) {
  return (
    <div className="field" role="radiogroup" aria-labelledby={`${name}-label`}>
      <span id={`${name}-label`} className="field__label">
        {label}
      </span>
      <div className="seg">
        {options.map((o) => (
          <label key={o.value} className={cls(value === o.value && "is-on")}>
            <input type="radio" name={name} checked={value === o.value} onChange={() => onChange(o.value)} />
            <span>{o.label}</span>
          </label>
        ))}
      </div>
    </div>
  );
}

interface PicksProps {
  name: string;
  label: string;
  values: string[];
  options: Choice[];
  onChange: (values: string[]) => void;
}

export function Picks({ name, label, values, options, onChange }: PicksProps) {
  const toggle = (value: string) =>
    onChange(values.includes(value) ? values.filter((v) => v !== value) : [...values, value]);
  return (
    <div className="field field--full" role="group" aria-labelledby={`${name}-label`}>
      <span id={`${name}-label`} className="field__label">
        {label}
      </span>
      <div className="picks">
        {options.map((o) => (
          <label key={o.value} className={cls(values.includes(o.value) && "is-on")}>
            <input type="checkbox" checked={values.includes(o.value)} onChange={() => toggle(o.value)} />
            {o.label}
          </label>
        ))}
      </div>
    </div>
  );
}

export function SummaryList({ summary, limit }: { summary: RecordSummary; limit?: number }) {
  const items = limit ? summary.items.slice(0, limit) : summary.items;
  const hidden = summary.items.length - items.length;
  return (
    <ul className="sumlist">
      {items.map((item) => (
        <li key={item.id}>
          <span className="sumlist__title">{item.title}</span>
          <span className={cls("sumlist__value", item.level === "high" && "is-high")}>{item.value}</span>
          {item.level && item.label && <Flag kind={item.level} label={item.label} />}
        </li>
      ))}
      {hidden > 0 && <li className="sumlist__more">외 {hidden}건</li>}
    </ul>
  );
}

export function PageHead({ title, children, lead }: { title: string; lead?: ReactNode; children?: ReactNode }) {
  return (
    <div className="pagehead">
      <h1>{title}</h1>
      {lead && <p>{lead}</p>}
      {children && <div className="pagehead__side">{children}</div>}
    </div>
  );
}

export function Loading() {
  return <p className="loading">불러오는 중</p>;
}

export function useTitle(title: string): void {
  const site = useAuth().me?.site_name || "통합약물관리";
  useEffect(() => {
    document.title = title ? `${title} | ${site}` : site;
  }, [title, site]);
}
