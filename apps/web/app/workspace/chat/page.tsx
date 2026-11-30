"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { normaliseHindiChatReply, shouldUseHindiReply } from "../../hindi-chat";

const PROFILE_STORAGE_KEY = "veda-saved-profiles";
const ACTIVE_PROFILE_KEY = "veda-active-profile";
const CHAT_TIME_KEY = "veda-chat-time-wallet";

type Profile = { id: string; name: string; relationship?: string; birth_datetime: string; place?: string; timezone: string; latitude: number; longitude: number };
type Message = { from: "user" | "guide"; text: string; sources?: string[]; ragUsed?: boolean; hindi?: boolean };
type Plan = { price: number; minutes: number };
const plans: Plan[] = [{ price: 30, minutes: 15 }, { price: 55, minutes: 30 }, { price: 90, minutes: 60 }];

const displayTime = (seconds: number) => `${Math.floor(seconds / 3600).toString().padStart(2, "0")}:${Math.floor((seconds % 3600) / 60).toString().padStart(2, "0")}:${(seconds % 60).toString().padStart(2, "0")}`;
const consultationParagraphs = (text: string) => text.split(/\n\s*\n/).map((paragraph) => paragraph.trim()).filter(Boolean);

export default function AstroChatPage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [plansOpen, setPlansOpen] = useState(false);
  const [selectedPlan, setSelectedPlan] = useState<Plan | null>(null);
  const [notice, setNotice] = useState("");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const previousTheme = document.documentElement.dataset.theme;
    document.documentElement.dataset.theme = "light";
    return () => { document.documentElement.dataset.theme = previousTheme || "dark"; };
  }, []);

  useEffect(() => {
    try {
      const profiles = JSON.parse(window.localStorage.getItem(PROFILE_STORAGE_KEY) || "[]") as Profile[];
      const activeId = window.localStorage.getItem(ACTIVE_PROFILE_KEY);
      if (Array.isArray(profiles)) setProfile(profiles.find((item) => item.id === activeId) || profiles[0] || null);
      const savedSeconds = Number(window.localStorage.getItem(CHAT_TIME_KEY) || "0");
      setSeconds(Number.isFinite(savedSeconds) && savedSeconds > 0 ? savedSeconds : 0);
    } catch { setProfile(null); }
  }, []);

  useEffect(() => {
    if (seconds <= 0) return;
    const interval = window.setInterval(() => setSeconds((current) => Math.max(0, current - 1)), 1000);
    return () => window.clearInterval(interval);
  }, [seconds > 0]);

  useEffect(() => { window.localStorage.setItem(CHAT_TIME_KEY, String(seconds)); }, [seconds]);

  const profileLabel = profile?.name || "Private profile";
  const conversation = useMemo<Message[]>(() => messages.length ? messages : [{ from: "guide", text: `You are chatting for ${profileLabel}. Ask about Kundli, current Gochar, Dasha, Nakshatra, Yoga/Dosha or which report to open.` }], [messages, profileLabel]);

  function choosePlan(plan: Plan) { setSelectedPlan(plan); setPlansOpen(false); setNotice(`₹${plan.price} / ${plan.minutes} min selected. Connect a payment gateway to activate this paid time credit.`); }
  function openVisualForProfile() { if (!profile) { setNotice("Select a profile before opening Palm & Face analysis."); return; } window.localStorage.setItem(ACTIVE_PROFILE_KEY, profile.id); window.location.href = "/workspace/visual"; }
  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const question = input.trim(); if (!question || !profile || loading) return;
    const priorMessages = messages.slice(-8);
    setMessages((current) => [...current, { from: "user", text: question }]);
    setInput(""); setLoading(true);
    try {
      const response = await fetch("/api/v1/astro/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, profile_name: profile.name, relationship: profile.relationship || "Profile", birth_datetime: profile.birth_datetime, timezone: profile.timezone, latitude: profile.latitude, longitude: profile.longitude, history: priorMessages.map((message) => ({ role: message.from === "user" ? "user" : "assistant", content: message.text.slice(0, 1500) })) }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || typeof payload.answer !== "string") throw new Error(payload.detail || "Astro AI could not reply right now.");
      const hindi = shouldUseHindiReply(question);
      setMessages((current) => [...current, { from: "guide", text: hindi ? normaliseHindiChatReply(payload.answer) : payload.answer, sources: Array.isArray(payload.sources) ? payload.sources : [], ragUsed: Boolean(payload.rag_used) || (Array.isArray(payload.sources) && payload.sources.length > 0), hindi }]);
    } catch (error) {
      setMessages((current) => [...current, { from: "guide", text: error instanceof Error ? error.message : "Astro AI could not reply right now." }]);
    } finally { setLoading(false); }
  }
  return <main className="astro-chat-page">
    <header className="astro-chat-topbar">
      <nav className="chat-tool-links" aria-label="Profile tools">
        <a href="/advanced/pro?tool=kundli&amp;direct=1"><span className="chat-tool-icon" aria-hidden="true">◇</span><span>My Kundli</span></a>
        <a href="/workspace/daily"><span className="chat-tool-icon" aria-hidden="true">☼</span><span>Daily Astro</span></a>
        <a href="/advanced/pro?tool=dasha"><span className="chat-tool-icon" aria-hidden="true">⌘</span><span>Advanced</span></a>
      </nav>
      <div className="chat-time"><button type="button" className="add-time" onClick={() => setPlansOpen((open) => !open)}>＋ Add Time</button>{plansOpen && <div className="time-dropdown" role="menu"><b>Choose chat time</b>{plans.map((plan) => <button type="button" key={plan.minutes} onClick={() => choosePlan(plan)}><strong>₹{plan.price}</strong><span>→ {plan.minutes} min</span></button>)}</div>}</div>
    </header>

    <section className="astro-chat-shell">
      <section className="chat-window" aria-label={`Astro chat for ${profileLabel}`} data-no-translate>
        <header className="bot-header"><span className="bot-avatar"><img src="/images/avatars/veda-jyotishi-avatar.png" alt="VEDA Astro guide" /></span><div><strong>VEDA Astro</strong><small>Online · Profile: {profileLabel}</small></div><div className="time-left"><small>Left Time</small><strong>{displayTime(seconds)}</strong></div><a href="/workspace" aria-label="Close chat">×</a></header>
        <div className="chat-profile-label">Chatting for <b>{profileLabel}</b>{profile && <span> · {profile.relationship || "Profile"}</span>}</div>
        <div className="chat-body">
          {notice && <div className="chat-notice" role="status"><span>{notice}</span><button type="button" onClick={() => setNotice("")}>×</button></div>}
          <div className="full-chat-feed">{conversation.map((message, index) => <article className={`${message.from}${message.from === "guide" ? " consultation-reply" : ""}`} key={index}><b>{message.from === "guide" ? "VEDA Astro" : "You"}</b>{consultationParagraphs(message.text).map((paragraph, paragraphIndex) => <p key={paragraphIndex}>{paragraph}</p>)}{message.from === "guide" && message.ragUsed && message.sources?.length ? <aside className="chat-knowledge-sources" aria-label="Referenced knowledge"><span>{message.hindi ? "संदर्भित ज्ञान" : "Referenced knowledge"}</span><div>{message.sources.slice(0, 3).map((source) => <small key={source}>{source}</small>)}</div></aside> : null}</article>)}{loading && <article className="guide consultation-reply" aria-live="polite"><b>VEDA Astro</b><p>Looking at your chart…</p></article>}</div>
        </div>
        <form className="full-chat-input" onSubmit={sendMessage}><input value={input} onChange={(event) => setInput(event.target.value)} placeholder="Type your message here…" disabled={loading}/><button className="full-chat-visual" style={{ width: "auto", minWidth: "94px", padding: "0 8px", background: "#eee4fb", color: "#713a9d", fontSize: "9px", fontWeight: 800, whiteSpace: "nowrap" }} type="button" onClick={openVisualForProfile} aria-label="Open Palm and Face analysis" disabled={loading}>✋ Palm &amp; Face</button><button type="submit" aria-label="Send message" disabled={loading}>➤</button></form>
        <footer className="chat-powered">Powered by <b>VEDA/OS</b></footer>
      </section>
      {selectedPlan && <p className="payment-footnote">Selected: ₹{selectedPlan.price} for {selectedPlan.minutes} minutes. A payment provider is required before paid minutes can be credited.</p>}
    </section>
  </main>;
}
