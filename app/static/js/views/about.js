import { api } from "../api.js";
import { guest } from "../site.js";
import { h, notice } from "../util.js";

export async function aboutView() {
  let info = null;
  try { info = await api.about(); } catch { /* shown below */ }
  return h("section", { class: "page narrow" },
    h("div", { class: "page-head" }, h("h1", null, "About")),
    h("div", { class: "card prose" },
      h("p", null, guest
        ? "KP Astrology — a Krishnamurti Paddhati workbench, offered here as a free guest version. Calculations run on this website’s server; typed questions are worded by a cloud AI."
        : "KP Astrology — a local, offline Krishnamurti Paddhati workbench. Everything runs on this computer; the app makes no internet requests."),
      h("ul", null,
        h("li", null, "Houses: Placidus. Sign / star / sub / sub-sub lords, significators (A/B/C/D), Rahu–Ketu agency, ruling planets and Vimshottari dasha."),
        h("li", null, "Calculation defaults are on the Settings page.")),
      h("h2", null, "Data and credits"),
      h("p", null, "Place data from GeoNames (", h("span", { class: "mono" }, "www.geonames.org"),
        "), used under the Creative Commons Attribution 4.0 licence (CC BY 4.0)."),
      h("p", null, "Planetary positions: Swiss Ephemeris (Astrodienst AG) via pysweph."),
      info && !info.places_db ? notice("error", "The places database has not been built. Run: .\\.venv\\Scripts\\python.exe -m app.build_places") : null));
}
