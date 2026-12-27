// Public guest version or this-computer version? Asked once, before any screen is drawn.
// The server says so in /api/about (app/public.py); the local app gets null.
export const guest = await fetch("/api/about").then((r) => r.json()).then((a) => a.public || null).catch(() => null);

/** Wording written for the local app, adjusted when the site is public. */
export const here = (text) => guest
  ? text.replace("Everything here runs on this computer", "No installation needed: everything here works in your browser")
    .replace(/on this computer|on this PC/g, "for your guest session")
  : text;
