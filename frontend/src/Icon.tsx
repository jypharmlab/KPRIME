const PATHS = {
  check: ["M5 12.5l4.5 4.5L19 7.5"],
  chevron: ["M6 9l6 6 6-6"],
  alert: ["M12 4.5l8.5 14.5h-17L12 4.5z", "M12 10.5v3.5", "M12 16.8h.01"],
  caution: ["M12 21a9 9 0 100-18 9 9 0 000 18z", "M12 7.8v5", "M12 16h.01"],
  ok: ["M12 21a9 9 0 100-18 9 9 0 000 18z", "M8.3 12.4l2.6 2.6 4.8-5.3"],
  info: ["M12 21a9 9 0 100-18 9 9 0 000 18z", "M12 11v5.2", "M12 7.8h.01"],
  arrowDown: ["M12 5v14", "M6 13l6 6 6-6"],
  arrowRight: ["M5 12h14", "M13 6l6 6-6 6"],
  arrowLeft: ["M19 12H5", "M11 6l-6 6 6 6"],
  plus: ["M12 5v14", "M5 12h14"],
  user: ["M12 12a4 4 0 100-8 4 4 0 000 8z", "M4.5 20a7.5 7.5 0 0115 0"],
  search: ["M11 18a7 7 0 100-14 7 7 0 000 14z", "M20 20l-3.9-3.9"],
  lock: ["M6.5 11h11a1 1 0 011 1v7a1 1 0 01-1 1h-11a1 1 0 01-1-1v-7a1 1 0 011-1z", "M8.5 11V8a3.5 3.5 0 017 0v3"],
  reset: ["M4.5 12a7.5 7.5 0 102.4-5.5", "M4.5 4.5v4.6h4.6"],
  link: ["M9.5 14.5l5-5", "M11 6.5l.8-.8a4 4 0 015.7 5.7l-.8.8", "M13 17.5l-.8.8a4 4 0 01-5.7-5.7l.8-.8"],
  edit: ["M4.5 19.5h3.8L19 8.8 15.2 5 4.5 15.7v3.8z", "M13 7.2l3.8 3.8"],
  pin: ["M12 21s6.5-5.6 6.5-10.5a6.5 6.5 0 10-13 0C5.5 15.4 12 21 12 21z", "M12 12.5a2 2 0 100-4 2 2 0 000 4z"],
  book: ["M5 5.5A1.5 1.5 0 016.5 4H19v14H6.5A1.5 1.5 0 005 19.5v-14z", "M5 19.5A1.5 1.5 0 006.5 21H19", "M9 8.5h6"],
  gauge: ["M4.5 16a7.5 7.5 0 1115 0", "M12 16l3.5-5", "M4.5 19.5h15"],
  help: ["M12 21a9 9 0 100-18 9 9 0 000 18z", "M9.6 9.6a2.5 2.5 0 114 2c-.9.6-1.6 1.2-1.6 2.3", "M12 16.8h.01"],
  form: ["M6.5 3.5h8l4 4v13h-12z", "M14.5 3.5v4h4", "M9.5 12h6", "M9.5 15.5h6"],
  userCheck: ["M10 12a4 4 0 100-8 4 4 0 000 8z", "M3 20a7 7 0 0111.5-5.3", "M15.5 17.5l2 2 3.5-4"],
  talk: [
    "M4.5 5h9.5a1 1 0 011 1v6a1 1 0 01-1 1H9.5L6 16v-3H4.5a1 1 0 01-1-1V6a1 1 0 011-1z",
    "M18 9.5h1.5a1 1 0 011 1V16a1 1 0 01-1 1H18v2.5L15 17h-3",
  ],
  pill: ["M4.6 13.4l8.8-8.8a4.24 4.24 0 016 6l-8.8 8.8a4.24 4.24 0 01-6-6z", "M9 9l6 6"],
  trend: ["M4 16.5l5-5 3.5 3.5L20 7.5", "M15 7.5h5v5"],
  shield: ["M12 3.5l7 2.5v5.5c0 4.3-2.9 7.6-7 9-4.1-1.4-7-4.7-7-9V6l7-2.5z", "M9 12l2.2 2.2L15 10.2"],
  clock: ["M12 21a9 9 0 100-18 9 9 0 000 18z", "M12 7.5V12l3 2"],
  bottle: ["M8.5 3.5h7V7h-7z", "M7.5 7h9a1 1 0 011 1v11.5a1 1 0 01-1 1h-9a1 1 0 01-1-1V8a1 1 0 011-1z", "M6.5 11.5h11", "M6.5 16h11"],
  external: ["M14 5h5v5", "M19 5l-8 8", "M17.5 14v4a1.5 1.5 0 01-1.5 1.5H6A1.5 1.5 0 014.5 18V8A1.5 1.5 0 016 6.5h4"],
} as const;

export type IconName = keyof typeof PATHS;

interface Props {
  name: IconName;
  size?: number;
  weight?: number;
  className?: string;
}

export default function Icon({ name, size = 16, weight = 2, className }: Props) {
  return (
    <svg
      className={className ? `icon ${className}` : "icon"}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={weight}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}
