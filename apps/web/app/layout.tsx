import type { Metadata } from "next";
import "./styles.css";
import "./dual-insight.css";
import "./systems.css";
import "./navigation.css";
import "./light-premium.css";
import "./advanced/advanced.css";
import "./advanced-link.css";
import "./advanced/pro/pro.css";
import "./ashtakavarga.css";
import "./premium-ui.css";
import "./noir-copper.css";
import "./light-clarity.css";
import "./hero-mobile.css";
import "./language.css";
import "./location-search.css";
import "./workspace.css";
import "./workspace-visual.css";
import "./studios.css";
import "./timeline.css";
import "./traditional-kundli.css";
import "./traditional-kundli-fix.css";
import "./traditional-kundli-contrast.css";
import "./kundli-wheel-fix.css";
import "./kundli-wheel-contrast.css";
import "./kundli-north-size.css";
import "./kundli-traditional-themes.css";
import "./kundli-north-traditional.css";
import "./kundli-wheel-subtitle.css";
import "./astrocartography-map-fix.css";
import "./astrocartography-label-contrast.css";
import "./yoga-dosha.css";
import "./sacred-om.css";
import "./tubenotes-theme.css";
import "./daily-astro-polish.css";
import "./match-evidence.css";
import "./admin/admin.css";
import "./admin/admin-knowledge.css";
import "./advanced-contrast.css";
import LanguageToggle from "./language-toggle";
import LocationSearch from "./location-search";

export const metadata: Metadata = {
  title: "Advance Astro",
  description: "Private astrology insights with encrypted, account-controlled birth profiles."
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}<LocationSearch /><LanguageToggle /></body></html>;
}

