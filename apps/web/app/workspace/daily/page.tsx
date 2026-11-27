"use client";

import { useEffect, useMemo, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "";
const PROFILE_STORAGE_KEY = "veda-saved-profiles";
const ACTIVE_PROFILE_KEY = "veda-active-profile";

type Profile = { id: string; name: string; relationship: string; birth_datetime: string; place?: string; timezone: string; latitude: number; longitude: number };
type Data = Record<string, unknown>;
const record = (value: unknown): Data => value !== null && typeof value === "object" && !Array.isArray(value) ? value as Data : {};
const records = (value: unknown): Data[] => Array.isArray(value) ? value.map(record) : [];
const text = (value: unknown, fallback = "—"): string => typeof value === "string" || typeof value === "number" ? String(value) : fallback;
const localDate = (timezone: string) => new Intl.DateTimeFormat("sv-SE", { timeZone: timezone, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
const localMoment = (timezone: string) => new Intl.DateTimeFormat("sv-SE", { timeZone: timezone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).format(new Date()).replace(" ", "T");
const time = (value: unknown, timezone: string) => { const instant = new Date(text(value, "")); return Number.isNaN(instant.getTime()) ? "—" : instant.toLocaleTimeString(undefined, { timeZone: timezone, hour: "numeric", minute: "2-digit" }); };

export default function DailyAstroPage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [event, setEvent] = useState("travel");
  const [panchang, setPanchang] = useState<Data | null>(null);
  const [muhurat, setMuhurat] = useState<Data | null>(null);
  const [gochar, setGochar] = useState<Data | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const previousTheme = document.documentElement.dataset.theme;
    document.documentElement.dataset.theme = "light";
    return () => { document.documentElement.dataset.theme = previousTheme || "dark"; };
  }, []);

  useEffect(() => {
    try {
      const profiles = JSON.parse(window.localStorage.getItem(PROFILE_STORAGE_KEY) || "[]") as Profile[];
      const activeId = window.localStorage.getItem(ACTIVE_PROFILE_KEY);
      const active = Array.isArray(profiles) ? profiles.find((item) => item.id === activeId) || profiles[0] : null;
      setProfile(active || null);
    } catch { window.localStorage.removeItem(PROFILE_STORAGE_KEY); setProfile(null); }
  }, []);

  useEffect(() => {
    if (!profile) { setLoading(false); return; }
    let cancelled = false;
    const load = async () => {
      setLoading(true); setError("");
      const date = localDate(profile.timezone);
      const location = { timezone: profile.timezone, latitude: profile.latitude, longitude: profile.longitude };
      try {
        const request = async (path: string, body: Data) => {
          const response = await fetch(`${API}/api/v1${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
          const raw = await response.text();
          let result: unknown;
          try { result = JSON.parse(raw); } catch { throw new Error("Calculation returned an invalid response. Please try again."); }
          if (!response.ok) throw new Error(text(record(result).detail, "Daily calculation unavailable"));
          return record(result);
        };
        const [nextPanchang, nextMuhurat, nextGochar] = await Promise.all([
          request("/calendar/panchang", { ...location, date }),
          request("/muhurat/plan", { ...location, date, end_date: date, event }),
          request("/gochar/dashboard", { birth_datetime: profile.birth_datetime, ...location, transit_datetime: localMoment(profile.timezone), range_days: 7 }),
        ]);
        if (!cancelled) { setPanchang(nextPanchang); setMuhurat(nextMuhurat); setGochar(nextGochar); }
      } catch (reason) { if (!cancelled) setError(reason instanceof Error ? reason.message : "Daily calculation unavailable"); }
      finally { if (!cancelled) setLoading(false); }
    };
    void load();
    return () => { cancelled = true; };
  }, [profile, event]);

  const planets = useMemo(() => records(record(gochar?.current).planets), [gochar]);
  const sun = planets.find((item) => text(item.name) === "Sun");
  const moon = planets.find((item) => text(item.name) === "Moon");
  const tithi = record(panchang?.tithi);
  const rahu = record(panchang?.rahu_kaal);
  const windows = records(muhurat?.windows);
  const choghadiya = records(record(panchang?.choghadiya).day);
  const dailyTransit = records(gochar?.daily_overview)[0] || {};

  return <main className="daily-astro-page">
    <header className="daily-astro-header"><a href="/workspace">← Workspace</a><div><p>DAILY ASTRO / FACTUAL PANCHANG</p><h1>{profile ? `${profile.name}'s daily sky` : "Daily Astro"}</h1></div><a href="/workspace?view=profiles">Profiles</a></header>
    {!profile ? <section className="daily-empty"><p>SELECT A PROFILE FIRST</p><h2>Daily Astro needs birth and location details.</h2><span>Add or select a profile, then its Panchang, Gochar and Muhurat will be calculated for that person.</span><a href="/workspace?view=profiles">Open profiles</a></section> : <>
      <section className="daily-intro"><div><p>PROFILE CONNECTED</p><strong>{profile.name} · {profile.relationship}</strong><span>{profile.place || `${profile.latitude.toFixed(4)}, ${profile.longitude.toFixed(4)}`} · {profile.timezone}</span></div><label>Plan a <select value={event} onChange={(input) => setEvent(input.target.value)}><option value="travel">Travel</option><option value="business">Business</option><option value="marriage">Marriage</option><option value="naming">Naming</option><option value="property_purchase">Property purchase</option></select></label></section>
      {loading ? <p className="daily-status">Calculating today&apos;s Panchang, Muhurat and Gochar…</p> : error ? <p className="daily-error">{error}</p> : <section className="daily-dashboard">
        <article className="daily-hero-card"><p>TODAY · {text(panchang?.date)}</p><h2>{text(tithi.name)} <em>· {text(tithi.paksha)} Paksha</em></h2><span>Nakshatra {text(panchang?.nakshatra)} · Yoga {text(panchang?.yoga)} · Lahiri sidereal calculation</span><div><b>Sunrise <strong>{time(panchang?.sunrise, profile.timezone)}</strong></b><b>Sunset <strong>{time(panchang?.sunset, profile.timezone)}</strong></b></div></article>
        <section className="daily-sky-cards"><article><span>☀</span><b>Sun calculation</b><strong>{text(sun?.sign)}</strong><small>{text(sun?.longitude)}° · current sidereal sign</small></article><article><span>☾</span><b>Moon calculation</b><strong>{text(moon?.sign)}</strong><small>House {text(moon?.house_from_lagna)} · {text(panchang?.nakshatra)}</small></article><article><span>◌</span><b>Current movement</b><strong>{text(dailyTransit.moon_sign)}</strong><small>Moon in house {text(dailyTransit.moon_house_from_lagna)} from Lagna</small></article></section>
        <section className="daily-panel-card daily-muhurat"><header><div><p>MUHURAT</p><h3>{windows.length} favourable windows for {event.replace(/_/g, " ")}</h3></div><span>Excludes Rahu Kaal</span></header><div className="daily-window-list">{windows.length ? windows.map((window, index) => <article key={`${text(window.start)}-${index}`}><b>{text(window.choghadiya)}</b><span>{time(window.start, profile.timezone)} – {time(window.end, profile.timezone)}</span><small>{text(record(window.tithi).name)} · {text(window.nakshatra)}</small></article>) : <p>No configured favourable Choghadiya window today for this event.</p>}</div></section>
        <section className="daily-panel-card daily-avoid"><header><div><p>CAUTION WINDOW</p><h3>Rahu Kaal</h3></div><strong>{time(rahu.start, profile.timezone)} – {time(rahu.end, profile.timezone)}</strong></header><span>Avoid timing important starts in this calculated interval. This screen is a Panchang baseline; regional and family-tradition rules are not added.</span></section>
        <section className="daily-panel-card daily-horoscope"><header><div><p>DAILY HOROSCOPE</p><h3>Personal Gochar facts</h3></div><span>Not a guaranteed prediction</span></header><div className="daily-transit-list">{planets.slice(0, 7).map((planet, index) => <article key={`${text(planet.name)}-${index}`}><b>{text(planet.name)}</b><span>{text(planet.sign)} · House {text(planet.house_from_lagna)}</span><small>{planet.retrograde === true ? "Retrograde" : "Direct"}</small></article>)}</div><p>{text(record(gochar?.current).notice, text(gochar?.notice))}</p></section>
        <section className="daily-panel-card daily-choghadiya"><header><div><p>DAYLIGHT WINDOWS</p><h3>Choghadiya</h3></div><span>Based on local sunrise and sunset</span></header><div>{choghadiya.map((window, index) => <article key={`${text(window.start)}-${index}`} className={window.favourable === true ? "favourable" : ""}><b>{text(window.name)}</b><span>{time(window.start, profile.timezone)} – {time(window.end, profile.timezone)}</span></article>)}</div></section>
      </section>}
    </>}
  </main>;
}
