import { useState } from "react";
import { cls } from "../../format";
import type { RegionCount } from "../../types";
import { MAP_INSET, MAP_SHAPES, MAP_SIZE } from "./mapShapes";

function level(count: number, max: number): number {
  return count === 0 || max === 0 ? 0 : Math.max(1, Math.ceil((count / max) * 4));
}

interface Props {
  regions: RegionCount[];
  selected: string;
  onSelect: (id: string) => void;
}

export default function KoreaMap({ regions, selected, onSelect }: Props) {
  const [hover, setHover] = useState("");
  const byId = new Map(regions.map((r) => [r.id, r]));
  const max = Math.max(0, ...regions.map((r) => r.open));
  const shown = byId.get(hover) ?? byId.get(selected);
  const outlined = MAP_SHAPES.filter((s) => s.id === selected || s.id === hover);

  return (
    <div className="kmap">
      <svg viewBox={`0 0 ${MAP_SIZE.width} ${MAP_SIZE.height}`} aria-hidden="true" onMouseLeave={() => setHover("")}>
        {MAP_SHAPES.map((shape) => {
          const region = byId.get(shape.id);
          return (
            <path
              key={shape.id}
              d={shape.d}
              className={cls("kmap__area", `lv${level(region?.open ?? 0, max)}`)}
              onMouseEnter={() => setHover(shape.id)}
              onClick={() => region && onSelect(shape.id)}
            />
          );
        })}
        <rect className="kmap__inset" x={MAP_INSET.box[0]} y={MAP_INSET.box[1]} width={MAP_INSET.box[2]} height={MAP_INSET.box[3]} />
        <path
          d={MAP_INSET.d}
          className={cls("kmap__area", `lv${level(byId.get("gyeongbuk")?.open ?? 0, max)}`)}
          onMouseEnter={() => setHover("gyeongbuk")}
          onClick={() => byId.has("gyeongbuk") && onSelect("gyeongbuk")}
        />
        <text className="kmap__note" x={MAP_INSET.box[0] + MAP_INSET.box[2] / 2} y={MAP_INSET.box[1] + MAP_INSET.box[3] + 9}>
          울릉도·독도
        </text>

        {outlined.map((shape) => (
          <path key={shape.id} d={shape.d} className={cls("kmap__ring", shape.id === selected && "is-sel")} />
        ))}

        {MAP_SHAPES.map((shape) => {
          const region = byId.get(shape.id);
          if (!region) return null;
          const { x, y, side, line } = shape.label;
          if (side) {
            return (
              <g key={shape.id} className="kmap__label">
                {line && <line x1={line[0]} y1={line[1]} x2={line[2]} y2={line[3]} />}
                <text x={x} y={y} textAnchor={side}>
                  {region.short} <tspan className="kmap__n">{region.open}</tspan>
                </text>
              </g>
            );
          }
          return (
            <g key={shape.id} className={cls("kmap__label", level(region.open, max) >= 3 && "is-dark")}>
              <text x={x} y={y - 2} textAnchor="middle">
                {region.short}
              </text>
              <text className="kmap__n" x={x} y={y + 9} textAnchor="middle">
                {region.open}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="kmap__foot">
        <p className="kmap__read">
          {shown ? (
            <>
              <strong>{shown.name}</strong> 대기 {shown.open} · 담당 중 {shown.assigned} · 완료 {shown.done}
            </>
          ) : (
            "시·도 선택"
          )}
        </p>
        <p className="kmap__legend">
          대기 적음
          <i className="lv1" />
          <i className="lv2" />
          <i className="lv3" />
          <i className="lv4" />
          많음
        </p>
      </div>
    </div>
  );
}

export function RegionList({ regions, selected, onSelect }: Props) {
  const rows = [...regions].sort((a, b) => b.open - a.open || a.name.localeCompare(b.name, "ko"));
  const widest = Math.max(1, ...rows.map((r) => r.open));
  return (
    <div className="bars bars--sido" role="group" aria-label="시·도별 대기 신청 수">
      {rows.map((r) => (
        <button key={r.id} type="button" aria-pressed={r.id === selected} aria-label={`${r.name} 대기 ${r.open}건`} onClick={() => onSelect(r.id)}>
          {r.short}
          <span>
            <i style={{ display: "block", width: `${(r.open / widest) * 100}%` }} />
          </span>
          <b>{r.open}</b>
        </button>
      ))}
    </div>
  );
}
