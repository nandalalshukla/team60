const paths = {
  moon: <path d="M21 12.8A9 9 0 0 1 11.2 3a9 9 0 1 0 9.8 9.8Z" />,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4" /></>,
  phone: <><path d="M7 3H4a1 1 0 0 0-1 1c0 9.4 7.6 17 17 17a1 1 0 0 0 1-1v-3l-5-2-1.5 2a13 13 0 0 1-7.5-7.5L9 8 7 3Z" /><path d="M14 3a7 7 0 0 1 7 7m-7-3a3 3 0 0 1 3 3" /></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></>,
  arrow: <path d="M12 20V4m-6 6 6-6 6 6" />,
  attach: <path d="m8 12 6-6a3 3 0 0 1 4.2 4.2l-8 8a4.5 4.5 0 1 1-6.4-6.4l8-8m4.2 4.2-8 8" />,
  mic: <><rect x="9" y="3" width="6" height="12" rx="3" /><path d="M5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-3 0h6" /></>,
  stop: <rect x="6" y="6" width="12" height="12" rx="2" />,
  speaker: <><path d="M11 5 6 9H3v6h3l5 4V5Z" /><path d="M15 9a4 4 0 0 1 0 6m3-9a8 8 0 0 1 0 12" /></>,
  heart: <path d="M20.8 8.3c0 4.3-8.8 9.6-8.8 9.6S3.2 12.6 3.2 8.3a4.4 4.4 0 0 1 8.8-.2 4.4 4.4 0 0 1 8.8.2Z" />,
  health: <path d="M12 5v14M5 12h14" />,
  book: <><path d="M12 5.5c-2.3-1.8-5.6-2-9-1v13c3.4-1 6.7-.8 9 1 2.3-1.8 5.6-2 9-1v-13c-3.4-1-6.7-.8-9 1Z" /><path d="M12 5.5v13" /></>,
  wallet: <><path d="M20 8V6a2 2 0 0 0-2-2H6a3 3 0 0 0 0 6h14a1 1 0 0 1 1 1v6a2 2 0 0 1-2 2H6a3 3 0 0 1-3-3V7" /><path d="M21 13h-4a1.5 1.5 0 0 0 0 3h4" /></>,
  home: <><path d="m3 10 9-7 9 7M5 9v11h14V9" /><path d="M10 20v-6h4v6" /></>,
  chat: <><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H4l1.6-3.4A7.5 7.5 0 1 1 20 11.5Z" /><path d="M9 11.5h.01m3.5 0h.01m3.5 0h.01" /></>,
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
