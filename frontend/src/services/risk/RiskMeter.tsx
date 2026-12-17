import { bandRange, cls } from "./logic";
import type { ModelDef } from "./types";

export default function RiskMeter({ model, score }: { model: ModelDef; score: number }) {
  const bands = model.bands;
  const found = bands.findIndex((b) => score >= b.min && (b.max === null || score <= b.max));
  const index = found >= 0 ? found : score < bands[0].min ? 0 : bands.length - 1;
  const band = bands[index];

  const low = index === 0 ? Math.min(band.min, model.score_min ?? band.min, score) : band.min;
  const high = band.max ?? Math.max(model.score_max ?? band.min, score);
  const within = (score - low + 0.5) / (high - low + 1);
  const left = ((index + Math.min(0.94, Math.max(0.06, within))) / bands.length) * 100;

  return (
    <div className="meter" role="img" aria-label={`${score}점, ${band.label} 구간 (${bandRange(band, index)})`}>
      <div className="meter__track">
        {bands.map((b, i) => (
          <span key={b.level} className={cls("meter__seg", `meter__seg--${b.level}`, i === index && "is-active")} />
        ))}
        <span className="meter__mark" style={{ left: `${left}%` }} />
      </div>
      <div className="meter__legend" aria-hidden="true">
        {bands.map((b, i) => (
          <span key={b.level} className={cls(i === index && "is-active")}>
            <strong>{b.label}</strong>
            {bandRange(b, i)}
          </span>
        ))}
      </div>
    </div>
  );
}
