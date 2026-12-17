import { useState, type ReactNode, type Ref } from "react";
import Icon from "../../Icon";
import { cls, type Sheet } from "./logic";
import { IdleRow, MissingRow, OkRow } from "./ResultRow";

interface Props {
  sheet: Sheet;
  stale?: boolean;
  failed?: boolean;
  onRetry?: () => void;
  problems?: string[];
  fieldLabel: (id: string) => string;
  onJump?: (fieldId: string) => void;
  panelRef?: Ref<HTMLElement>;
  action?: ReactNode;
  extra?: ReactNode;
  title?: string;
}

export default function ResultsPanel(props: Props) {
  const { sheet, stale = false, failed = false, onRetry, problems = [], fieldLabel, onJump, panelRef, action } = props;
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());

  const okIds = sheet.ok.map((row) => row.model.id);
  const allCollapsed = okIds.length > 0 && okIds.every((id) => collapsed.has(id));
  const toggle = (id: string) =>
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  const nothingApplies = sheet.computed && sheet.ok.length === 0 && sheet.missing.length === 0;

  return (
    <aside
      className={cls("sheet", stale && sheet.computed && "is-stale")}
      ref={panelRef}
      aria-label="예측 결과"
      aria-busy={stale}
    >
      <header className="sheet__head">
        <h2>{props.title ?? "결과"}</h2>
        {okIds.length > 1 && (
          <button type="button" className="link" onClick={() => setCollapsed(allCollapsed ? new Set() : new Set(okIds))}>
            {allCollapsed ? "모두 펼치기" : "모두 접기"}
          </button>
        )}
      </header>

      {problems.length > 0 && (
        <ul className="alert" role="alert">
          {problems.map((p) => (
            <li key={p}>
              <Icon name="alert" size={15} />
              {p}
            </li>
          ))}
          {failed && (
            <li className="alert__action">
              {sheet.computed && "표시된 결과는 최신 입력 기준이 아닙니다. "}
              자동 재시도 중
              <button type="button" onClick={onRetry}>
                재시도
              </button>
            </li>
          )}
        </ul>
      )}

      {sheet.computed ? (
        <dl className="tally" aria-live="polite">
          <div>
            <dt>계산</dt>
            <dd>{sheet.ok.length}</dd>
          </div>
          <div className={cls(sheet.high > 0 && "is-high")}>
            <dt>고위험</dt>
            <dd>{sheet.high}</dd>
          </div>
          <div className={cls(sheet.missing.length > 0 && "is-todo")}>
            <dt>입력 필요</dt>
            <dd>{sheet.missing.length}</dd>
          </div>
        </dl>
      ) : (
        <p className="sheet__lead">
          나이·성별 입력 후 계산됩니다.
        </p>
      )}

      {action}

      {nothingApplies && (
        <p className="sheet__lead">적용되는 모델 없음</p>
      )}

      {sheet.ok.length > 0 && (
        <section className="sheet__group" aria-label="계산 결과">
          <h3>
            계산 결과 <span>{sheet.ok.length}</span>
          </h3>
          {sheet.ok.map((row) => (
            <OkRow
              key={row.model.id}
              row={row}
              collapsed={collapsed.has(row.model.id)}
              onToggle={() => toggle(row.model.id)}
            />
          ))}
        </section>
      )}

      {props.extra}

      {sheet.missing.length > 0 && (
        <section className="sheet__group" aria-label="입력 필요">
          <h3>
            입력 필요 <span>{sheet.missing.length}</span>
          </h3>
          {sheet.missing.map((row) => (
            <MissingRow key={row.model.id} row={row} fieldLabel={fieldLabel} onJump={onJump} />
          ))}
        </section>
      )}

      {sheet.idle.length > 0 && (
        <section className="sheet__group" aria-label="해당 없음">
          <h3>
            {sheet.computed ? "해당 없음" : "사용 가능"} <span>{sheet.idle.length}</span>
          </h3>
          {sheet.idle.map((row) => (
            <IdleRow key={row.model.id} row={row} fieldLabel={fieldLabel} onJump={onJump} />
          ))}
        </section>
      )}

      {sheet.pending.length > 0 && (
        <details className="sheet__group sheet__group--fold">
          <summary>
            <h3>
              준비 중 <span>{sheet.pending.length}</span>
            </h3>
            <Icon name="chevron" size={16} className="sheet__chevron" />
          </summary>
          {sheet.pending.map((row) => (
            <IdleRow key={row.model.id} row={row} fieldLabel={fieldLabel} onJump={onJump} />
          ))}
        </details>
      )}

    </aside>
  );
}
