import { Link } from "react-router-dom";
import Flag from "../../Flag";
import Icon from "../../Icon";
import { cls, conditionText, formatPercent, formatSigned, naturalFrequency, type SheetRow } from "./logic";
import RiskMeter from "./RiskMeter";
import type { Factor } from "./types";

function Ledger({ factors, isScore, total }: { factors: Factor[]; isScore: boolean; total: number | null }) {
  if (factors.length === 0) {
    return <p className="row__text">해당 요인 없음</p>;
  }
  const rows = [...factors].sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
  const caption = isScore ? "점수 구성" : "기여 요인";
  return (
    <div className="ledger" role="group" aria-label={caption}>
      <div className="ledger__cap">
        {caption}
        {!isScore && <span>로짓 단위 · ＋ 위험 증가, − 위험 감소</span>}
      </div>
      <ul>
        {rows.map((f) => (
          <li key={f.label}>
            <span className="ledger__label">{f.label}</span>
            <span className="ledger__dots" aria-hidden="true" />
            <span className={cls("ledger__value", f.value < 0 && "is-negative")}>
              {formatSigned(f.value, isScore ? 0 : 3)}
            </span>
          </li>
        ))}
      </ul>
      {isScore && total !== null && (
        <div className="ledger__total">
          <span>합계</span>
          <span>{total}점</span>
        </div>
      )}
    </div>
  );
}

export function OkRow({ row, collapsed, onToggle }: { row: SheetRow; collapsed: boolean; onToggle: () => void }) {
  const { model } = row;
  const result = row.result!;
  const isScore = model.output === "score";
  const level = result.risk_level;
  const bodyId = `result-${model.id}`;
  const probability = result.probability;
  const percent = probability === null ? "—" : formatPercent(probability);

  return (
    <article className={cls("row", "row--ok", level && `row--${level}`, collapsed && "is-collapsed")}>
      <h4 className="row__heading">
        <button type="button" className="row__head" aria-expanded={!collapsed} aria-controls={bodyId} onClick={onToggle}>
          <span className="row__titles">
            <span className="row__title">{model.title}</span>
            <span className="row__sub">
              {model.horizon} · {model.outcome}
            </span>
          </span>
          <span className="row__result">
            <span className="row__value">
              {isScore ? result.score : percent}
              <small>{isScore ? "점" : probability === null ? "" : "%"}</small>
            </span>
            {level && result.risk_label && <Flag kind={level} label={result.risk_label} />}
          </span>
          <Icon name="chevron" size={18} className="row__chevron" />
        </button>
      </h4>

      {!collapsed && (
        <div className="row__body" id={bodyId}>
          {isScore
            ? result.score !== null && model.bands.length > 0 && <RiskMeter model={model} score={result.score} />
            : probability !== null &&
              !level && (
                <p className="row__text">
                  {naturalFrequency(probability)} · 위험군 기준 없음
                </p>
              )}
          {result.risk_detail && <p className="row__text">{result.risk_detail}</p>}

          <Ledger factors={result.factors} isScore={isScore} total={result.score} />

          {result.notes.map((note) => (
            <p key={note} className="row__note">
              <Icon name="info" size={15} />
              <span>{note}</span>
            </p>
          ))}

          <details className="more">
            <summary>
              <Icon name="chevron" size={15} className="more__chevron" />
              모델 정보
            </summary>
            <dl className="spec spec--brief">
              <div>
                <dt>개발 대상</dt>
                <dd>{model.population}</dd>
              </div>
              <div>
                <dt>방법</dt>
                <dd>{model.method}</dd>
              </div>
              <div>
                <dt>성능</dt>
                <dd>{model.performance}</dd>
              </div>
              <div>
                <dt>출처</dt>
                <dd>
                  {model.citation}{" "}
                  <a href={`https://doi.org/${model.doi}`} target="_blank" rel="noreferrer">
                    doi:{model.doi}
                    <Icon name="external" size={12} />
                  </a>
                </dd>
              </div>
            </dl>
            {model.caveats.length > 0 && (
              <ul className="more__caveats">
                {model.caveats.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            )}
          </details>
        </div>
      )}
    </article>
  );
}

interface JumpProps {
  row: SheetRow;
  fieldLabel: (id: string) => string;
  onJump?: (fieldId: string) => void;
}

export function MissingRow({ row, fieldLabel, onJump }: JumpProps) {
  const { model } = row;
  return (
    <article className="row row--missing">
      <div className="row__head row__head--static">
        <h4 className="row__titles">
          <span className="row__title">{model.title}</span>
          <span className="row__sub">
            {model.horizon} · {model.outcome}
          </span>
        </h4>
        <Flag kind="todo" label="입력 필요" />
      </div>
      <div className="row__todo">
        {onJump ? (
          <>
            <span>미입력</span>
            {(row.result?.missing ?? []).map((id) => (
              <button key={id} type="button" className="jump" onClick={() => onJump(id)}>
                {fieldLabel(id)}
                <Icon name="arrowRight" size={13} weight={2.4} />
              </button>
            ))}
          </>
        ) : (
          <span>미입력: {(row.result?.missing ?? []).map(fieldLabel).join(", ")}</span>
        )}
      </div>
    </article>
  );
}

export function IdleRow({ row, fieldLabel, onJump }: JumpProps) {
  const { model, result } = row;
  const pending = row.kind === "pending";
  const why =
    !pending && result && result.reasons.length > 0 ? result.reasons.join(" · ") : `적용 조건: ${conditionText(model)}`;
  const target = !pending ? result?.unmet[0] : undefined;

  return (
    <details className={cls("row", "row--idle", pending && "row--pending")}>
      <summary className="row__head">
        <span className="row__titles">
          <span className="row__title">{model.title}</span>
          <span className="row__sub">{why}</span>
        </span>
        {pending ? <Flag kind="soon" label="준비 중" /> : <span />}
        <Icon name="chevron" size={18} className="row__chevron" />
      </summary>
      <div className="row__body">
        {pending && <p className="row__text">{model.unavailable_reason}</p>}
        <dl className="spec spec--brief">
          <div>
            <dt>예측 사건</dt>
            <dd>
              {model.outcome} ({model.horizon})
            </dd>
          </div>
          <div>
            <dt>개발 대상</dt>
            <dd>{model.population}</dd>
          </div>
          <div>
            <dt>적용 조건</dt>
            <dd>{conditionText(model)}</dd>
          </div>
        </dl>
        <div className="row__actions">
          {target && onJump && (
            <button type="button" className="jump" onClick={() => onJump(target)}>
              {fieldLabel(target)} 입력
              <Icon name="arrowRight" size={13} weight={2.4} />
            </button>
          )}
          <Link className="link" to={`/risk/models#model-${model.id}`}>
            모델 안내
          </Link>
        </div>
      </div>
    </details>
  );
}
