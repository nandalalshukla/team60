const paths = {
  moon: <path d="M21 12.8A9 9 0 0 1 11.2 3a9 9 0 1 0 9.8 9.8Z" />,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4" /></>,
  help: <><circle cx="12" cy="12" r="9.5" /><path d="M9.4 9a2.7 2.7 0 0 1 5.3.6c0 1.8-2.7 2.4-2.7 4M12 17h.01" /></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></>,
  arrow: <path d="M12 20V4m-6 6 6-6 6 6" />,
  heart: <path d="M20.8 8.3c0 4.3-8.8 9.6-8.8 9.6S3.2 12.6 3.2 8.3a4.4 4.4 0 0 1 8.8-.2 4.4 4.4 0 0 1 8.8.2Z" />,
  health: <path d="M12 5v14M5 12h14" />,
  book: <><path d="M12 5.5c-2.3-1.8-5.6-2-9-1v13c3.4-1 6.7-.8 9 1 2.3-1.8 5.6-2 9-1v-13c-3.4-1-6.7-.8-9 1Z" /><path d="M12 5.5v13" /></>,
  wallet: <><path d="M20 8V6a2 2 0 0 0-2-2H6a3 3 0 0 0 0 6h14a1 1 0 0 1 1 1v6a2 2 0 0 1-2 2H6a3 3 0 0 1-3-3V7" /><path d="M21 13h-4a1.5 1.5 0 0 0 0 3h4" /></>,
  home: <><path d="m3 10 9-7 9 7M5 9v11h14V9" /><path d="M10 20v-6h4v6" /></>,
  chat: <><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H4l1.6-3.4A7.5 7.5 0 1 1 20 11.5Z" /><path d="M9 11.5h.01m3.5 0h.01m3.5 0h.01" /></>,
  reset: <><path d="M4 11a8 8 0 1 1 1.9 6.3M4 5v6h6" /></>,
  close: <path d="m6 6 12 12M18 6 6 18" />,
  alert: <><circle cx="12" cy="12" r="9" /><path d="M12 7.5v5m0 3.5h.01" /></>,
};

export function Icon({ name }: { name: keyof typeof paths }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.85" strokeLinecap="round" strokeLinejoin="round">
      {paths[name]}
    </svg>
  );
}
