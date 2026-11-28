"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";

const PROFILE_STORAGE_KEY = "veda-saved-profiles";
const ACTIVE_PROFILE_KEY = "veda-active-profile";

type LocationResult = { label: string; latitude: number; longitude: number; timezone: string };
type Profile = {
  id: string; name: string; relationship: string; birth_datetime: string;
  place?: string; timezone: string; latitude: number; longitude: number; updated_at: string;
};
type ChatMessage = { from: "user" | "guide"; text: string };

const emptyDraft = (): Omit<Profile, "id" | "updated_at"> => ({
  name: "", relationship: "Self", birth_datetime: "1995-08-15T10:30", place: "",
  timezone: "Asia/Kolkata", latitude: 28.6139, longitude: 77.2090,
});

const relationships = ["Self", "Father", "Mother", "Sister", "Brother", "Wife", "Husband", "Son", "Daughter", "Child", "Partner", "Friend", "Other"];

function initials(name: string) { return name.trim().split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase() || "V"; }

export default function WorkspacePage() {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [profileView, setProfileView] = useState(false);
  const [draft, setDraft] = useState(emptyDraft());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [conversations, setConversations] = useState<Record<string, ChatMessage[]>>({});

  const selected = useMemo(() => profiles.find((profile) => profile.id === selectedId) || null, [profiles, selectedId]);
  const chatMessages = selected ? conversations[selected.id] || [] : [];

  useEffect(() => {
    const previousTheme = document.documentElement.dataset.theme;
    document.documentElement.dataset.theme = "light";
    return () => { document.documentElement.dataset.theme = previousTheme || "dark"; };
  }, []);

  useEffect(() => {
    setProfileView(new URLSearchParams(window.location.search).get("view") === "profiles");
  }, []);

  useEffect(() => {
    try {
      const saved = JSON.parse(window.localStorage.getItem(PROFILE_STORAGE_KEY) || "[]") as Profile[];
      if (!Array.isArray(saved)) return;
      const valid = saved.filter((profile) => profile && typeof profile.id === "string" && typeof profile.name === "string");
      setProfiles(valid);
      const active = window.localStorage.getItem(ACTIVE_PROFILE_KEY);
      setSelectedId(valid.some((profile) => profile.id === active) ? active || "" : valid[0]?.id || "");
    } catch { window.localStorage.removeItem(PROFILE_STORAGE_KEY); }
  }, []);

  useEffect(() => {
    const onLocation = (event: Event) => {
      const location = (event as CustomEvent<LocationResult>).detail;
      if (!location) return;
      setDraft((current) => ({ ...current, place: location.label, latitude: location.latitude, longitude: location.longitude, timezone: location.timezone }));
    };
    window.addEventListener("veda-location-selected", onLocation);
    return () => window.removeEventListener("veda-location-selected", onLocation);
  }, []);

  function persist(next: Profile[]) { setProfiles(next); window.localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(next)); }
  function chooseProfile(id: string) { setSelectedId(id); window.localStorage.setItem(ACTIVE_PROFILE_KEY, id); }
  function addProfile() { setEditingId(null); setDraft(emptyDraft()); setModalOpen(true); }
  function editProfile() { if (!selected) return; const { id, updated_at, ...next } = selected; setEditingId(id); setDraft(next); setModalOpen(true); }
  function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft.name.trim()) return;
    const profile: Profile = { ...draft, name: draft.name.trim(), id: editingId || globalThis.crypto?.randomUUID?.() || `profile-${Date.now()}`, updated_at: new Date().toISOString() };
    const next = editingId ? profiles.map((item) => item.id === editingId ? profile : item) : [profile, ...profiles];
    persist(next); chooseProfile(profile.id); setModalOpen(false);
    // New profiles begin in their own integrated profile chat; edits remain here.
    if (!editingId) window.location.href = "/workspace?view=profiles#astro-chat";
  }
  function removeProfile() {
    if (!selected || !window.confirm(`Remove ${selected.name} from this browser?`)) return;
    const next = profiles.filter((item) => item.id !== selected.id); persist(next); chooseProfile(next[0]?.id || "");
  }
  function openLocation() { window.dispatchEvent(new Event("veda-open-location-search")); }
  function openTool(tool: string) {
    if (!selected) { addProfile(); return; }
    window.localStorage.setItem(ACTIVE_PROFILE_KEY, selected.id);
    if (tool === "kundli") { window.location.href = "/advanced/pro?tool=kundli&direct=1"; return; }
    window.location.href = `/advanced/pro?tool=${encodeURIComponent(tool)}`;
  }
  function focusChat() { window.setTimeout(() => document.getElementById("profile-chat-input")?.focus(), 0); }
  function openChat() { if (!selected) { openProfiles(); return; } window.localStorage.setItem(ACTIVE_PROFILE_KEY, selected.id); if (profileView) { focusChat(); return; } window.location.href = "/workspace?view=profiles#astro-chat"; }
  function openProfiles() { window.location.href = "/workspace?view=profiles"; }
  function openDaily() { if (!selected) { openProfiles(); return; } window.localStorage.setItem(ACTIVE_PROFILE_KEY, selected.id); window.location.href = "/workspace/daily"; }
  function sendChat(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = chatInput.trim();
    if (!question || !selected) return;
    const reply = question.toLowerCase().includes("kundli") ? "I can open the Kundli studio for this profile. Use My Kundli to view the birth chart." : question.toLowerCase().includes("daily") || question.toLowerCase().includes("today") ? "Use Daily Astro for this profile's Panchang, Muhurat and current Gochar." : `For ${selected.name}, I can help with Kundli, current Gochar, Dasha, Nakshatra, Yoga/Dosha and the right report to open.`;
    setConversations((current) => ({ ...current, [selected.id]: [...(current[selected.id] || []), { from: "user", text: question }, { from: "guide", text: reply }] }));
    setChatInput("");
  }

  if (!profileView) return <main className="workspace-page workspace-home-page">
    <header className="workspace-header">
      <a className="workspace-brand" href="/workspace?view=profiles"><span>✦</span> VEDA<i>/OS</i></a>
      <a className="workspace-visual-link" href="/workspace/visual">✦ Palm &amp; Face</a>
    </header>

    <section className="workspace-home-shell">
      <div className="workspace-home-copy">
        <p>YOUR PRIVATE ASTROLOGY SPACE</p>
        <h1>One place for every<br/><em>personal cosmos.</em></h1>
        <span>Keep family birth profiles together, ask profile-aware questions, and view the day&apos;s calculated Panchang.</span>
        <div className="workspace-selected-profile"><b>ACTIVE PROFILE</b><strong>{selected ? selected.name : "No profile selected"}</strong><small>{selected ? `${selected.relationship} · ${selected.place || selected.timezone}` : "Open Profile to add yourself or a family member."}</small></div>
      </div>
      <div className="workspace-home-visuals" aria-label="VEDA astrology workspace visuals">
        <div className="workspace-orbit-card"><span className="workspace-visual-label top">SIDEREAL / KP / TROPICAL</span><div className="workspace-home-orbit"><i className="ring ring-one"/><i className="ring ring-two"/><i className="ring ring-three"/><b className="orbit-sun">Su</b><b className="orbit-moon">Mo</b><b className="orbit-mars">Ma</b><b className="orbit-venus">Ve</b><div className="workspace-orbit-core"><strong>ॐ</strong><small>VEDA</small></div></div><span className="workspace-visual-label bottom">A PERSONAL COSMOS</span></div>
        <div className="workspace-astrolabe-card"><img src="/images/celestial-observatory-workspace.png" alt="Moonlit celestial observatory"/></div>
      </div>
      <div className="workspace-home-actions" aria-label="Workspace actions">
        <button type="button" onClick={openProfiles}><b>◉</b><span><strong>Profile</strong><small>Add, edit and select family profiles</small></span></button>
        <button type="button" onClick={openChat}><b>✦</b><span><strong>Ask AI Astro</strong><small>{selected ? `Chat for ${selected.name}` : "Select a profile to begin"}</small></span></button>
        <button type="button" onClick={openDaily}><b>☀</b><span><strong>Daily Astro</strong><small>Sun, Moon, Tithi, Muhurat & horoscope</small></span></button>
      </div>
    </section>
  </main>;

  return <main className="workspace-page">
    <header className="workspace-header">
      <a className="workspace-brand" href="/workspace?view=profiles"><span>✦</span> VEDA<i>/OS</i></a>
      <a className="workspace-visual-link" href="/workspace/visual">✦ Palm &amp; Face</a>
    </header>

    <section className="workspace-shell">
      <aside className="profiles-panel">
        <div className="panel-heading"><div><p>PRIVATE FAMILY SPACE</p><h1>My profiles</h1></div><button type="button" onClick={addProfile} aria-label="Add profile">+</button></div>
        <p className="profiles-note">Saved on this device. Each profile keeps its own birth details and location.</p>
        <div className="profile-list">{profiles.length ? profiles.map((profile) => <button type="button" key={profile.id} className={`profile-item${profile.id === selectedId ? " active" : ""}`} onClick={() => chooseProfile(profile.id)}><span className="profile-avatar">{initials(profile.name)}</span><span><b>{profile.name}</b><small>{profile.relationship}</small></span><i>•••</i></button>) : <div className="profiles-empty"><b>Your family workspace is ready.</b><span>Add yourself, family members, partner or friends to start.</span></div>}</div>
        <button className="add-profile-button" type="button" onClick={addProfile}><span>＋</span> Add profile</button>
      </aside>

      <section className="workspace-main">
        {selected ? <>
          <div className="workspace-intro"><div><p>SELECTED PROFILE</p><h2>{selected.name}&apos;s cosmic workspace</h2><span>{selected.relationship} · {selected.place || `${selected.latitude.toFixed(4)}, ${selected.longitude.toFixed(4)}`} · {selected.timezone}</span></div><div className="profile-actions"><button type="button" onClick={editProfile}>Edit profile</button><button type="button" onClick={removeProfile}>Remove</button></div></div>
          <section className="birth-snapshot"><div className="snapshot-wheel" aria-hidden="true"><span>ॐ</span><i>RASHI</i></div><div><p>BIRTH REFERENCE</p><h3>{new Date(selected.birth_datetime).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}</h3><span>{selected.place || "Location saved"} · {selected.latitude.toFixed(4)}, {selected.longitude.toFixed(4)}</span></div><button type="button" onClick={() => openTool("kundli")}>Open Kundli studio</button></section>
          <section className="workspace-actions profile-tool-actions" aria-label="Selected profile actions">
            <button className="action-chat" type="button" onClick={focusChat}><b>✦</b><span><strong>Ask AI Astro</strong><small>Ask about this profile</small></span></button>
            <button type="button" onClick={() => openTool("kundli")}><b>◇</b><span><strong>My Kundli</strong><small>North, South & wheel charts</small></span></button>
            <button type="button" onClick={openDaily}><b>☼</b><span><strong>Daily Astro</strong><small>Panchang, Muhurat & transits</small></span></button>
            <button className="action-advanced" type="button" onClick={() => openTool("dasha")}><b>⌘</b><span><strong>Advanced</strong><small>Open all 16 astrology studios</small></span></button>
          </section>
          <section className="profile-chat-panel" id="astro-chat" aria-label={`VEDA Astro chat for ${selected.name}`}>
            <header className="profile-chat-header"><div><span className="profile-chat-avatar">ॐ</span><span><strong>VEDA Astro</strong><small>Online · Profile: {selected.name}</small></span></div><span className="profile-chat-time"><small>LEFT TIME</small><b>00:00:00</b></span></header>
            <div className="profile-chat-feed">
              {chatMessages.length ? chatMessages.map((message, index) => <article className={message.from} key={index}><b>{message.from === "guide" ? "VEDA Astro" : "You"}</b><p>{message.text}</p></article>) : <article className="guide"><b>VEDA Astro</b><p>You are chatting for {selected.name}. Ask about Kundli, current Gochar, Dasha, Nakshatra, Yoga/Dosha or which report to open.</p></article>}
            </div>
            <form className="profile-chat-input" onSubmit={sendChat}><input id="profile-chat-input" value={chatInput} onChange={(event) => setChatInput(event.target.value)} placeholder="Type your message here..."/><button type="submit" aria-label="Send message">➤</button></form>
          </section>
        </> : <section className="workspace-welcome"><p>YOUR PRIVATE ASTROLOGY WORKSPACE</p><h2>Start with someone&apos;s birth details.</h2><span>Create a profile to unlock Kundli, Today Horoscope, Advanced studies and reports for that person.</span><button type="button" onClick={addProfile}>Add your first profile</button></section>}
      </section>
    </section>

    {modalOpen && <div className="profile-modal-backdrop" role="presentation"><section className="profile-modal" role="dialog" aria-modal="true" aria-labelledby="profile-modal-title"><header><div><p>{editingId ? "EDIT PROFILE" : "NEW PROFILE"}</p><h2 id="profile-modal-title">{editingId ? "Update profile" : "Add profile"}</h2></div><button type="button" onClick={() => setModalOpen(false)} aria-label="Close">×</button></header><form onSubmit={saveProfile}><label className="wide"><span>Name</span><input required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} placeholder="e.g. Vinay Pathak" maxLength={60}/></label><label><span>Date & time of birth</span><input required type="datetime-local" value={draft.birth_datetime} onChange={(event) => setDraft({ ...draft, birth_datetime: event.target.value })}/></label><label><span>Relationship</span><select value={draft.relationship} onChange={(event) => setDraft({ ...draft, relationship: event.target.value })}>{relationships.map((relation) => <option key={relation}>{relation}</option>)}</select></label><label className="wide"><span>Birth place / location</span><div className="place-input"><input value={draft.place || ""} onChange={(event) => setDraft({ ...draft, place: event.target.value })} placeholder="Search with Set location or type a place"/><button type="button" onClick={openLocation}>Set location</button></div></label><label><span>Latitude</span><input required type="number" step="any" value={draft.latitude} onChange={(event) => setDraft({ ...draft, latitude: Number(event.target.value) })}/></label><label><span>Longitude</span><input required type="number" step="any" value={draft.longitude} onChange={(event) => setDraft({ ...draft, longitude: Number(event.target.value) })}/></label><label className="wide"><span>Time zone</span><input required value={draft.timezone} onChange={(event) => setDraft({ ...draft, timezone: event.target.value })}/></label><p className="location-help">Set location opens the existing city search. Selecting a city fills place, coordinates and time zone automatically.</p><footer><button type="button" onClick={() => setModalOpen(false)}>Cancel</button><button type="submit">{editingId ? "Save changes" : "Save profile"}</button></footer></form></section></div>}
  </main>;
}
