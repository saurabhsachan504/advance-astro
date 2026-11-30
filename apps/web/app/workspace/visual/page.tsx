"use client";

import { ChangeEvent, useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "";
const PROFILE_STORAGE_KEY = "veda-saved-profiles";
const ACTIVE_PROFILE_KEY = "veda-active-profile";

type Profile = {
  id: string; name: string; relationship: string; birth_datetime: string;
  timezone: string; latitude: number; longitude: number;
};

export default function PalmFacePage() {
  const [subject, setSubject] = useState<"palm" | "face">("palm");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [consent, setConsent] = useState(false);
  const [reading, setReading] = useState("");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [question, setQuestion] = useState("");
  const [consultation, setConsultation] = useState("");
  const [sources, setSources] = useState<string[]>([]);
  const [error, setError] = useState("");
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
    } catch { setProfile(null); }
  }, []);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const next = event.target.files?.[0] || null;
    if (preview) URL.revokeObjectURL(preview);
    setFile(next); setPreview(next ? URL.createObjectURL(next) : ""); setReading(""); setConsultation(""); setSources([]); setError("");
  }

  async function analyse() {
    if (!file) { setError(`Choose a clear ${subject} photo first.`); return; }
    if (!consent) { setError("Please confirm consent for visual analysis."); return; }
    setLoading(true); setError(""); setReading("");
    const form = new FormData();
    form.append("image", file); form.append("subject", subject); form.append("consent_visual_analysis", "true");
    if (profile) {
      form.append("profile_name", profile.name); form.append("relationship", profile.relationship);
      form.append("birth_datetime", profile.birth_datetime); form.append("timezone", profile.timezone);
      form.append("latitude", String(profile.latitude)); form.append("longitude", String(profile.longitude));
    }
    if (question.trim()) form.append("question", question.trim());
    try {
      const response = await fetch(`${API}/api/v1/visual-readings`, { method: "POST", body: form });
      const raw = await response.text();
      let data: { interpretation?: string; profile_consultation?: string; sources?: string[]; detail?: string };
      try { data = JSON.parse(raw) as { interpretation?: string; profile_consultation?: string; sources?: string[]; detail?: string }; } catch { throw new Error("Visual reading returned an invalid response. Please try again."); }
      if (!response.ok) throw new Error(data.detail || "Visual reading unavailable");
      setReading(data.interpretation || "No visual symbols were returned.");
      setConsultation(data.profile_consultation || ""); setSources(Array.isArray(data.sources) ? data.sources : []);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Visual reading unavailable"); }
    finally { setLoading(false); }
  }

  return <main className="visual-page">
    <header className="visual-header"><a className="workspace-brand" href="/workspace?view=profiles"><span>✦</span> VEDA<i>/OS</i></a><a href="/workspace?view=profiles">← Back to profiles</a></header>
    <section className="visual-shell">
      <div className="visual-copy"><p>OPTIONAL VISUAL SYMBOLISM</p><h1>Palm &amp; Face<br/><em>Studio.</em></h1><span>Get a warm, traditional visual-symbolism consultation based only on clearly visible features. Personal timing needs Kundli, Dasha and Gochar calculations.</span><ul><li>Choose Palm or Face</li><li>JPEG, PNG or WEBP · up to 10 MB</li><li>Raw photo is not stored</li></ul></div>
      <section className="visual-upload-card"><div className="visual-subject-tabs" role="group" aria-label="Photo subject"><button type="button" className={subject === "palm" ? "active" : ""} onClick={() => { setSubject("palm"); setReading(""); setConsultation(""); }}>Palm</button><button type="button" className={subject === "face" ? "active" : ""} onClick={() => { setSubject("face"); setReading(""); setConsultation(""); }}>Face</button></div><label className={`visual-dropzone${preview ? " has-file" : ""}`}>{preview ? <img src={preview} alt={`Selected ${subject} preview`}/> : <><b>{subject === "palm" ? "✋" : "◯"}</b><strong>Choose a clear {subject} photo</strong><span>Tap to browse your device</span></>}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={chooseFile}/></label>{file && <p className="visual-file-name">Selected: <b>{file.name}</b></p>}{profile ? <label className="visual-question"><span>Ask about {profile.name}&apos;s profile (optional)</span><input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="e.g. नौकरी या विवाह के लिए संभावित समय क्या है?" maxLength={500}/><small>Potential timing is calculated only from this profile&apos;s Kundli, Dasha and Gochar.</small></label> : <p className="visual-profile-needed">Select a workspace profile to ask a personal job, marriage or timing question.</p>}<label className="visual-consent"><input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)}/><span>I consent to analysis of this {subject} image. I understand this is spiritual entertainment, not identification, health, legal or financial advice.</span></label><button type="button" className="visual-analyse" onClick={() => void analyse()} disabled={loading}>{loading ? "Analysing visual symbols…" : question.trim() ? `Analyse ${subject} with profile` : `Analyse ${subject}`}</button>{error && <p className="visual-page-error">{error}</p>}</section>
    </section>
    {reading && <section className="visual-result-card"><p>TRADITIONAL VISUAL GUIDANCE</p><h2>{subject === "palm" ? "Palm consultation" : "Face consultation"}</h2><span>{reading}</span></section>}
    {consultation && <section className="visual-result-card visual-profile-consultation"><p>PROFILE-BASED CONSULTATION</p><h2>{profile ? `${profile.name}'s chart guidance` : "Chart guidance"}</h2><span>{consultation}</span>{sources.length ? <small className="visual-sources">Referenced knowledge: {sources.slice(0, 3).join(" · ")}</small> : null}</section>}
  </main>;
}
