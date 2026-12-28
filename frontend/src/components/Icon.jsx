const PATHS = {
  home: "M4 11.5 12 4l8 7.5V20a1 1 0 0 1-1 1h-5v-6H10v6H5a1 1 0 0 1-1-1z",
  scan: "M7 4h7l5 5v11a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zm7 1.5V10h4.5",
  activity: "M5 19V9m7 10V5m7 14v-7",
  folder: "M4 7.5A1.5 1.5 0 0 1 5.5 6H10l2 2h6.5A1.5 1.5 0 0 1 20 9.5v8A1.5 1.5 0 0 1 18.5 19h-13A1.5 1.5 0 0 1 4 17.5z",
  quarantine: "M8 11V8a4 4 0 0 1 8 0v3m-9 0h10v9H7z",
  connect: "M8 12h8M7 8H5a3 3 0 0 0 0 6h2m10-6h2a3 3 0 0 1 0 6h-2",
  advanced: "M5 7h14M5 12h14M5 17h9",
  help: "M12 17h.01M9.1 9a3 3 0 1 1 4.4 2.7c-.8.4-1.5 1.1-1.5 2.1",
  check: "M5 12.5 9.5 17 19 7",
  alert: "M12 8v5m0 3h.01M12 4 3.5 19h17z",
  block: "M7 7h10v10H7z",
  clock: "M12 7v5l3 2m6-2a9 9 0 1 1-18 0 9 9 0 0 1 18 0z",
  spark: "M4 16c3-6 5-2 8-8 2 4 4 2 8 6",
  chart: "M5 19V10m5 9V5m5 14v-7m5 7V8",
  threat: "M12 4 4 8v5c0 4.5 3.2 7.4 8 8.5 4.8-1.1 8-4 8-8.5V8z",
  file: "M8 4h6l4 4v12H8z",
  paste: "M9 5h6v3H9zm-2 3h10v12H7z",
  empty: "M5 8h14v11H5zm3-3h8v3H8z",
  restore: "M7 12a5 5 0 1 0 1.5-3.5M7 5v4h4",
  shield: "M12 3 5 6.5v5.2c0 4.2 2.9 7.2 7 8.3 4.1-1.1 7-4.1 7-8.3V6.5z",
};

export function Icon({ name, size = 18, className = "" }) {
  const d = PATHS[name] || PATHS.file;
  return (
    <svg
      className={`icon ${className}`.trim()}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  );
}
