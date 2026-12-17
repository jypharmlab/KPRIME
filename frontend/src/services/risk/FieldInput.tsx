import Icon from "../../Icon";
import { cls } from "./logic";
import type { FieldDef, Value } from "./types";

interface Common {
  field: FieldDef;
  value: Value;
  onChange: (value: Value) => void;
  flash?: boolean;
  usedBy?: string;
}

interface CheckProps extends Common {
  lockedBy?: string[];
  reveals?: string;
}

export function CheckItem({ field, value, onChange, flash, usedBy, lockedBy, reveals }: CheckProps) {
  const locked = Boolean(lockedBy?.length);
  const on = locked || value === true;
  return (
    <label
      id={`field-${field.id}`}
      className={cls("check", on && "is-on", locked && "is-locked", flash && "is-flash")}
      title={usedBy}
    >
      <input
        type="checkbox"
        checked={on}
        disabled={locked}
        aria-controls={reveals}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="check__box" aria-hidden="true">
        <Icon name="check" size={13} weight={3.4} />
      </span>
      <span className="check__text">
        <span className="check__label">{field.label}</span>
        {locked ? (
          <small className="check__auto">{lockedBy!.join(", ")} 선택 시 포함</small>
        ) : (
          field.help && <small>{field.help}</small>
        )}
      </span>
    </label>
  );
}

interface ControlProps extends Common {
  required?: boolean;
  error?: string;
  layout?: "row" | "stack";
  disabled?: boolean;
}

export function Control(props: ControlProps) {
  const { field, value, onChange, flash, usedBy, required, error, layout = "stack", disabled = false } = props;
  const inputId = `input-${field.id}`;
  const wrap = cls("control", `control--${layout}`, error && "is-invalid", flash && "is-flash");
  const label = (
    <>
      {field.label}
      {required && <em>필수</em>}
    </>
  );
  const help = disabled ? (
    <small className="control__help">환자 정보 기준</small>
  ) : (
    field.help && <small className="control__help">{field.help}</small>
  );

  if (field.type === "enum" && field.options.length <= 3) {
    return (
      <div id={`field-${field.id}`} className={wrap} role="radiogroup" aria-labelledby={`${inputId}-label`} title={usedBy}>
        <span id={`${inputId}-label`} className="control__label">
          {label}
        </span>
        <div className="control__input">
          <div className={cls("seg", disabled && "is-disabled")}>
            {field.options.map((o) => (
              <label key={o.value} className={cls(value === o.value && "is-on")}>
                <input
                  type="radio"
                  name={field.id}
                  checked={value === o.value}
                  disabled={disabled}
                  onChange={() => onChange(o.value)}
                />
                <span>{o.label}</span>
              </label>
            ))}
          </div>
          {help}
        </div>
      </div>
    );
  }

  if (field.type === "enum") {
    return (
      <div id={`field-${field.id}`} className={wrap} title={usedBy}>
        <label className="control__label" htmlFor={inputId}>
          {label}
        </label>
        <div className="control__input">
          <select
            id={inputId}
            className={cls(!value && "is-empty")}
            value={typeof value === "string" ? value : ""}
            onChange={(e) => onChange(e.target.value || undefined)}
          >
            <option value="">선택</option>
            {field.options.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
          {help}
        </div>
      </div>
    );
  }

  const isInt = field.type === "int";
  return (
    <div id={`field-${field.id}`} className={wrap} title={usedBy}>
      <label className="control__label" htmlFor={inputId}>
        {label}
      </label>
      <div className="control__input">
        <span className="num">
          <input
            id={inputId}
            type="text"
            inputMode={isInt ? "numeric" : "decimal"}
            autoComplete="off"
            value={typeof value === "string" ? value : ""}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? `${inputId}-error` : undefined}
            onChange={(e) => onChange(e.target.value.replace(isInt ? /[^\d]/g : /[^\d.]/g, ""))}
          />
          {field.unit && <span>{field.unit}</span>}
        </span>
        {help}
        {error && (
          <small className="control__error" id={`${inputId}-error`}>
            {error}
          </small>
        )}
      </div>
    </div>
  );
}
