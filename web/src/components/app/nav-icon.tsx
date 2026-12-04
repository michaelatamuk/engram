export type NavIconName =
  | "today"
  | "notes"
  | "library"
  | "review"
  | "settings";

function Glyph({ name }: { name: NavIconName }) {
  switch (name) {
    case "today":
      return (
        <>
          <rect x="3.5" y="4.5" width="13" height="12" rx="2" />
          <path d="M3.5 8h13M7 3v3M13 3v3" />
        </>
      );
    case "notes":
      return (
        <>
          <path d="M5 3h7l3 3v11H5z" />
          <path d="M12 3v3h3M8 10h4M8 13h4" />
        </>
      );
    case "library":
      return (
        <>
          <path d="M4 3h4.5v14H4zM9.5 4l4.5 1-3 12-4.5-1z" />
        </>
      );
    case "review":
      return (
        <>
          <path d="M4.5 9a5.5 5.5 0 1 0 1.8-4" />
          <path d="M4 4v4h4" />
        </>
      );
    case "settings":
      return (
        <>
          <path d="M3 6h14M3 10h14M3 14h14" />
          <circle cx="7" cy="6" r="1.4" />
          <circle cx="13" cy="10" r="1.4" />
          <circle cx="8" cy="14" r="1.4" />
        </>
      );

  }
}

export function NavIcon({ name }: { name: NavIconName }) {
  return (
    <svg
      class="nav-icon"
      width={18}
      height={18}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      stroke-width="1.5"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <Glyph name={name} />
    </svg>
  );
}
