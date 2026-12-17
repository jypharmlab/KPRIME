import { Fragment } from "react";
import Icon from "../Icon";
import { CASCADE, CHECKS, DOES, SOURCES, STEPS } from "./content";

export function HeroArt() {
  const rows = [70, 100, 130, 160];
  return (
    <svg className="heroart" viewBox="0 0 300 230" aria-hidden="true" focusable="false">
      <rect className="art-paper" x="20" y="120" width="44" height="70" rx="7" />
      <rect className="art-tint" x="20.75" y="141" width="42.5" height="27" />
      <rect className="art-white" x="28" y="149" width="22" height="4" rx="2" />
      <rect className="art-white" x="28" y="157" width="14" height="4" rx="2" />
      <rect className="art-brand" x="24" y="106" width="36" height="16" rx="4" />
      <rect className="art-paper" x="70" y="22" width="150" height="186" rx="10" />
      <rect className="art-brand" x="118" y="13" width="54" height="17" rx="5" />
      <rect className="art-brand" x="88" y="46" width="60" height="7" rx="3.5" />
      <rect className="art-pale" x="80" y="124" width="130" height="30" rx="6" />
      {rows.map((y, index) => (
        <Fragment key={y}>
          {index % 2 === 0 ? (
            <>
              <rect className="art-tint" x="86" y={y + 3} width="20" height="12" rx="6" />
              <path className="art-brand" d={`M96 ${y + 3}h4a6 6 0 010 12h-4z`} />
            </>
          ) : (
            <>
              <circle className="art-tint" cx="96" cy={y + 9} r="8" />
              <path className="art-line-white" d={`M90.5 ${y + 9}h11`} />
            </>
          )}
          <rect className="art-tint" x="116" y={y + 3} width="54" height="5" rx="2.5" />
          <rect className="art-pale2" x="116" y={y + 12} width="32" height="4" rx="2" />
          {index === 2 ? (
            <>
              <circle className="art-brand" cx="196" cy={y + 9} r="9" />
              <path className="art-line-white" d={`M196 ${y + 4.5}v5.5M196 ${y + 13.6}v.1`} />
            </>
          ) : (
            <>
              <circle className="art-pale" cx="196" cy={y + 9} r="8" />
              <path className="art-check" d={`M192 ${y + 9.3}l2.8 2.8 5.2-5.6`} />
            </>
          )}
        </Fragment>
      ))}
      <circle className="art-lens" cx="200" cy="141" r="25" />
      <path className="art-handle" d="M219 160l24 24" />
      <g transform="rotate(-24 40 209)">
        <rect className="art-paper" x="20" y="201" width="40" height="16" rx="8" />
        <path className="art-brand" d="M40 201h12a8 8 0 010 16H40z" />
      </g>
      <circle className="art-paper" cx="258" cy="70" r="12" />
      <path className="art-line-tint" d="M250 70h16" />
      <g transform="rotate(38 262 112)">
        <rect className="art-tint" x="246" y="105" width="32" height="14" rx="7" />
        <path className="art-brand" d="M262 105h9a7 7 0 010 14h-9z" />
      </g>
    </svg>
  );
}

export function StepRow() {
  return (
    <ol className="steprow">
      {STEPS.map((step, index) => (
        <li key={step.title}>
          <i className="pict">
            <Icon name={step.icon} size={24} weight={1.6} />
          </i>
          <div>
            <strong>
              <b>{index + 1}</b>
              {step.title}
            </strong>
            <span>{step.text}</span>
          </div>
        </li>
      ))}
    </ol>
  );
}

export function FourRow() {
  return (
    <ul className="fourrow">
      {CHECKS.map((item) => (
        <li key={item.title}>
          <i className="pict">
            <Icon name={item.icon} size={22} weight={1.6} />
          </i>
          <strong>{item.title}</strong>
          <span>{item.text}</span>
        </li>
      ))}
    </ul>
  );
}

export function FlowFigure() {
  return (
    <figure className="flowfig" aria-label="통합약물관리의 흐름">
      <ul className="flowfig__sources">
        {SOURCES.map((source) => (
          <li key={source}>{source}</li>
        ))}
      </ul>
      <Icon name="arrowDown" size={18} className="flowfig__arrow" />
      <div className="flowfig__node">
        <strong>{DOES[0].title}</strong>
        <span>{DOES[0].text}</span>
      </div>
      <Icon name="arrowDown" size={18} className="flowfig__arrow" />
      <div className="flowfig__node flowfig__node--main">
        <strong>약사 검토</strong>
        <ul>
          {CHECKS.map((item) => (
            <li key={item.title}>
              <Icon name={item.icon} size={15} />
              {item.title}
            </li>
          ))}
        </ul>
      </div>
      <div className="flowfig__split" aria-hidden="true" />
      <div className="flowfig__pair">
        <div className="flowfig__node">
          <strong>처방의</strong>
          <span>조정이 필요한 약에 대한 의견 전달</span>
        </div>
        <div className="flowfig__node">
          <strong>환자</strong>
          <span>복용법 안내, 다음 상담에서 변화 확인</span>
        </div>
      </div>
    </figure>
  );
}

export function CascadeFigure() {
  return (
    <figure className="cascade">
      <ol>
        {CASCADE.map((step, index) => (
          <li key={step.label} className={index % 2 === 1 ? "is-effect" : undefined}>
            <small>{step.label}</small>
            <strong>{step.text}</strong>
          </li>
        ))}
      </ol>
      <figcaption>약의 부작용을 새 병으로 여기면 약이 하나 더 늘어납니다.</figcaption>
    </figure>
  );
}
