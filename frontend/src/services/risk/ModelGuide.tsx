import { useEffect } from "react";
import Flag from "../../Flag";
import Icon from "../../Icon";
import { bandRange, conditionText } from "./logic";
import type { Catalog, ModelDef } from "./types";

function Status({ model }: { model: ModelDef }) {
  return model.available ? <Flag kind="ready" label="사용 가능" /> : <Flag kind="soon" label="준비 중" />;
}

export default function ModelGuide({ catalog, focus }: { catalog: Catalog; focus: string }) {
  const labels = new Map(catalog.fields.map((f) => [f.id, f.label]));
  const models = catalog.models;
  const availableCount = models.filter((m) => m.available).length;

  useEffect(() => {
    const target = focus ? document.getElementById(focus) : null;
    if (target) target.scrollIntoView({ block: "start" });
    else window.scrollTo(0, 0);
  }, [focus]);

  return (
    <div className="guide">
      <div className="pagehead">
        <h1>모델 안내</h1>
        <p>
          전체 {models.length}개 · 사용 가능 {availableCount}개
        </p>
      </div>

      <div className="tablewrap">
        <table className="index">
          <thead>
            <tr>
              <th scope="col">모델</th>
              <th scope="col">예측 사건</th>
              <th scope="col">기간</th>
              <th scope="col">적용 조건</th>
              <th scope="col">상태</th>
            </tr>
          </thead>
          <tbody>
            {models.map((m) => (
              <tr key={m.id}>
                <th scope="row">
                  <a href={`#model-${m.id}`}>{m.title}</a>
                </th>
                <td>{m.outcome}</td>
                <td>{m.horizon}</td>
                <td>{conditionText(m)}</td>
                <td>
                  <Status model={m} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {models.map((m) => (
        <article key={m.id} id={`model-${m.id}`} className="entry" aria-labelledby={`model-${m.id}-title`}>
          <header className="entry__head">
            <h2 id={`model-${m.id}-title`}>{m.title}</h2>
            <Status model={m} />
          </header>
          {!m.available && (
            <p className="entry__pending">
              <Icon name="info" size={15} />
              <span>{m.unavailable_reason}</span>
            </p>
          )}
          <dl className="spec">
            <div>
              <dt>예측 사건</dt>
              <dd>{m.outcome}</dd>
            </div>
            <div>
              <dt>예측 기간</dt>
              <dd>{m.horizon}</dd>
            </div>
            <div>
              <dt>개발 대상</dt>
              <dd>{m.population}</dd>
            </div>
            <div>
              <dt>적용 조건</dt>
              <dd>{conditionText(m)}</dd>
            </div>
            <div>
              <dt>결과 형태</dt>
              <dd>{m.output === "score" ? "점수와 위험군" : "예측 확률"}</dd>
            </div>
            {m.bands.length > 0 && (
              <div>
                <dt>위험군 기준</dt>
                <dd>
                  <ul className="bands">
                    {m.bands.map((b, i) => (
                      <li key={b.level}>
                        <Flag kind={b.level} label={b.label} />
                        <span>
                          <strong>{bandRange(b, i)}</strong>
                          {b.detail && ` · ${b.detail}`}
                        </span>
                      </li>
                    ))}
                  </ul>
                </dd>
              </div>
            )}
            <div>
              <dt>방법</dt>
              <dd>{m.method}</dd>
            </div>
            <div>
              <dt>성능</dt>
              <dd>{m.performance}</dd>
            </div>
            {m.fields.length > 0 && (
              <div>
                <dt>입력 항목</dt>
                <dd>{m.fields.map((id) => labels.get(id) ?? id).join(", ")}</dd>
              </div>
            )}
            {m.caveats.length > 0 && (
              <div>
                <dt>주의사항</dt>
                <dd>
                  <ul className="notes">
                    {m.caveats.map((c) => (
                      <li key={c}>{c}</li>
                    ))}
                  </ul>
                </dd>
              </div>
            )}
            <div>
              <dt>출처</dt>
              <dd>
                {m.citation}{" "}
                <a href={`https://doi.org/${m.doi}`} target="_blank" rel="noreferrer">
                  doi:{m.doi}
                  <Icon name="external" size={12} />
                </a>
              </dd>
            </div>
          </dl>
        </article>
      ))}
    </div>
  );
}
