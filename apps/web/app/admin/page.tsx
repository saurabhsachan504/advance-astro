"use client";

import { ChangeEvent, FormEvent, useEffect, useState } from "react";

type SessionUser = { name: string; email: string };
type AdminUser = { id: string; name: string; email: string; profile_count: number; created_at: string; last_signed_in_at: string };
type Profile = {
  id: string; name: string; relationship: string; birth_datetime: string;
  place?: string; timezone: string; latitude: number; longitude: number;
  marital_status?: string; children_status?: string; updated_at: string;
};
type Overview = {
  admin: SessionUser; users_total: number; profiles_total: number;
  recent_access: Array<{ action: string; created_at: string }>;
};
type KnowledgeChunk = { id: string; ordinal: number; raw_text?: string | null; text: string; quality_status?: string; chapter?: string | null; page_start: number; page_end: number; topic?: string | null; status: string; reviewer?: string | null };
type KnowledgeSource = {
  id: string; work_title: string; edition: string; text_language: string; source_url: string;
  license_reference: string; status: string; sha256?: string | null; page_count?: number | null;
  ocr_available?: boolean; ocr_page_count?: number | null; native_text_available?: boolean; text_quality_status?: string; review_notes?: string | null;
  chunk_counts?: Record<string, number>; chunks?: KnowledgeChunk[];
};
type QuestionBankUpload = { file_name: string; question_count: number; bytes: number; message: string };

function displayDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleString();
}

async function api<T>(path: string): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { cache: "no-store" });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body?.detail || "Request could not be completed.");
  return body as T;
}

async function apiWrite<T>(path: string, method = "POST", body?: unknown): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method, cache: "no-store", headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload?.detail || "Knowledge action could not be completed.");
  return payload as T;
}

export default function AdminPage() {
  const [session, setSession] = useState<SessionUser | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<{ owner: SessionUser; profiles: Profile[] } | null>(null);
  const [sources, setSources] = useState<KnowledgeSource[]>([]);
  const [selectedSource, setSelectedSource] = useState<KnowledgeSource | null>(null);
  const [editedChunkText, setEditedChunkText] = useState<Record<string, string>>({});
  const [showRejectedChunks, setShowRejectedChunks] = useState(false);
  const [knowledgeBusy, setKnowledgeBusy] = useState(false);
  const [state, setState] = useState<"loading" | "signed_out" | "forbidden" | "ready" | "error">("loading");
  const [message, setMessage] = useState("");

  useEffect(() => {
    const previousTheme = document.documentElement.dataset.theme;
    document.documentElement.dataset.theme = "light";
    return () => {
      document.documentElement.dataset.theme = previousTheme || "dark";
    };
  }, []);

  async function loadUsers(query: string) {
    const result = await api<{ users: AdminUser[] }>(`/admin/users?query=${encodeURIComponent(query)}`);
    setUsers(result.users);
  }

  async function loadSources() {
    const result = await api<{ sources: KnowledgeSource[] }>("/admin/knowledge/sources");
    setSources(result.sources);
  }

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const auth = await api<{ authenticated: boolean; user: SessionUser | null }>("/auth/me");
        if (!live) return;
        if (!auth.authenticated || !auth.user) {
          setState("signed_out");
          return;
        }
        setSession(auth.user);
        const nextOverview = await api<Overview>("/admin/overview");
        if (!live) return;
        setOverview(nextOverview);
        await Promise.all([loadUsers(""), loadSources()]);
        if (live) setState("ready");
      } catch (error) {
        if (!live) return;
        const detail = error instanceof Error ? error.message : "Admin status could not be checked.";
        setMessage(detail);
        setState(detail.includes("not authorised") ? "forbidden" : "error");
      }
    })();
    return () => { live = false; };
  }, []);

  async function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSelected(null);
    try { await loadUsers(search); setMessage(""); }
    catch (error) { setMessage(error instanceof Error ? error.message : "User directory could not be loaded."); }
  }

  async function viewProfiles(user: AdminUser) {
    try {
      setMessage("");
      const result = await api<{ owner: SessionUser; profiles: Profile[] }>(`/admin/users/${encodeURIComponent(user.id)}/profiles`);
      setSelected(result);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Profiles could not be revealed."); }
  }

  const reviewer = () => session?.name || session?.email || "VEDA Astro administrator";

  async function registerApprovedSource(slug: "brihat-jataka" | "brihat-samhita" | "jataka-chandrika" | "sarvartha-chintamani") {
    setKnowledgeBusy(true);
    try {
      const source = await apiWrite<KnowledgeSource>(`/admin/knowledge/sources/approved/${slug}`);
      const name = slug === "brihat-jataka" ? "Brihat Jataka" : slug === "brihat-samhita" ? "Brihat Samhita" : slug === "jataka-chandrika" ? "Jataka Chandrika" : "Sarvartha Chintamani";
      await loadSources(); setSelectedSource(source); setMessage(`Verified ${name} source record is ready for private download.`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Source could not be registered."); }
    finally { setKnowledgeBusy(false); }
  }

  async function refreshSource(sourceId: string) {
    const source = await api<KnowledgeSource>(`/admin/knowledge/sources/${encodeURIComponent(sourceId)}`);
    setSelectedSource(source); await loadSources();
  }

  async function sourceAction(source: KnowledgeSource, action: "download" | "ocr" | "extract" | "prepare" | "auto-review-index" | "index") {
    setKnowledgeBusy(true);
    try {
      const query = action === "index" ? `?reviewer=${encodeURIComponent(reviewer())}` : "";
      const actionPath = action === "ocr" ? "ocr/english" : action === "prepare" ? "prepare-clean-review" : action === "auto-review-index" ? "automatic-review-index" : action;
      const result = await apiWrite<KnowledgeSource>(`/admin/knowledge/sources/${encodeURIComponent(source.id)}/${actionPath}${query}`);
      await refreshSource(result.id);
      setMessage(action === "download" ? "Private PDF download has started on the server. It will refresh automatically when complete." : action === "ocr" ? "Private English OCR has started. It runs on the server; press Review after its status changes to ocr_ready." : action === "extract" ? (source.native_text_available ? "Verified Archive native text passed its quality check. Fresh drafts are ready for page-by-page review." : "Text-quality check passed. Draft text is ready for page-by-page review.") : action === "prepare" ? "Clean review is ready: front matter was rejected automatically and each remaining page has editable text plus its original page preview." : action === "auto-review-index" ? "Automatic clean review started. Only high-confidence chapter pages will be indexed; uncertain pages remain private." : "Approved chunks were indexed with citations.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Knowledge action could not be completed."); }
    finally { setKnowledgeBusy(false); }
  }

  async function uploadQuestionBankPdf(event: ChangeEvent<HTMLInputElement>) {
    const pdf = event.target.files?.[0];
    event.target.value = "";
    if (!pdf) return;
    setKnowledgeBusy(true);
    try {
      const form = new FormData();
      form.append("pdf", pdf);
      const response = await fetch("/api/v1/admin/quality-audits/question-bank-pdf", { method: "POST", cache: "no-store", body: form });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.detail || "The private PDF could not be uploaded.");
      const result = payload as QuestionBankUpload;
      setMessage(`Private 500-QA PDF uploaded and validated (${result.question_count} questions). It is not in RAG or visitor chat.`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "The private PDF could not be uploaded."); }
    finally { setKnowledgeBusy(false); }
  }

  useEffect(() => {
    if (!selectedSource || !["download_processing", "indexing"].includes(selectedSource.status)) return;
    const timer = window.setTimeout(() => { void refreshSource(selectedSource.id).catch((error) => setMessage(error instanceof Error ? error.message : "Index status could not be refreshed.")); }, 3000);
    return () => window.clearTimeout(timer);
  }, [selectedSource?.id, selectedSource?.status]);

  async function reviewChunk(source: KnowledgeSource, chunk: KnowledgeChunk, status: "draft" | "approved" | "rejected") {
    setKnowledgeBusy(true);
    try {
      await apiWrite(`/admin/knowledge/sources/${encodeURIComponent(source.id)}/chunks/${encodeURIComponent(chunk.id)}`, "PATCH", { status, reviewer: reviewer(), text: editedChunkText[chunk.id] ?? chunk.text, chapter: chunk.chapter || null, topic: chunk.topic || null });
      setEditedChunkText((current) => { const next = { ...current }; delete next[chunk.id]; return next; });
      await refreshSource(source.id);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Chunk review could not be saved."); }
    finally { setKnowledgeBusy(false); }
  }

  const signIn = () => window.location.assign(`/api/v1/auth/google/start?return_to=${encodeURIComponent("/admin")}`);

  return <main className="admin-page">
    <header className="admin-header"><a href="/workspace" className="admin-brand"><span>✦</span> VEDA<i>/OS</i></a><a href="/workspace" className="admin-back">Back to workspace</a></header>
    {state === "loading" ? <section className="admin-notice">Checking secure admin access…</section> : null}
    {state === "signed_out" ? <section className="admin-notice admin-gate"><p>PRIVATE OPERATOR AREA</p><h1>Sign in to continue.</h1><span>This dashboard is available only to authorised VEDA Astro operators.</span><button type="button" onClick={signIn}>Continue with Google</button></section> : null}
    {state === "forbidden" ? <section className="admin-notice admin-gate"><p>ACCESS RESTRICTED</p><h1>This Google account is not authorised.</h1><span>Admin access is controlled only by the server-side allow-list.</span><a href="/workspace">Return to workspace</a></section> : null}
    {state === "error" ? <section className="admin-notice admin-gate"><p>UNAVAILABLE</p><h1>Admin dashboard could not be opened.</h1><span>{message}</span></section> : null}
    {state === "ready" && overview ? <section className="admin-shell">
      <div className="admin-title"><div><p>RESTRICTED PROFILE ACCESS</p><h1>Admin dashboard</h1><span>Signed in as {session?.email}. Profile views are audited.</span></div><small>Private · no-store</small></div>
      <div className="admin-stats"><article><span>Accounts</span><b>{overview.users_total}</b></article><article><span>Saved profiles</span><b>{overview.profiles_total}</b></article><article><span>Recent access events</span><b>{overview.recent_access.length}</b></article></div>
      <p className="admin-warning">Use this only for support, security, or a user-approved request. Do not copy, export, or share birth details without a valid reason.</p>
      <section className="admin-directory"><header><div><p>ACCOUNT DIRECTORY</p><h2>Users and saved profiles</h2></div><form onSubmit={submitSearch}><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name or email" aria-label="Search users"/><button type="submit">Search</button></form></header><div className="admin-user-list">
        {users.map((user) => <article key={user.id}><div><b>{user.name}</b><span>{user.email}</span><small>Joined {displayDate(user.created_at)} · Last sign-in {displayDate(user.last_signed_in_at)}</small></div><div><strong>{user.profile_count}</strong><small>profile{user.profile_count === 1 ? "" : "s"}</small></div><button type="button" onClick={() => viewProfiles(user)}>View profiles</button></article>)}
        {!users.length ? <p className="admin-empty">No matching account was found.</p> : null}
      </div></section>
      {selected ? <section className="admin-profiles"><header><div><p>DECRYPTED PROFILE VIEW · AUDITED</p><h2>{selected.owner.name}</h2><span>{selected.owner.email}</span></div><button type="button" onClick={() => setSelected(null)}>Close details</button></header>{selected.profiles.length ? <div className="admin-profile-grid">{selected.profiles.map((profile) => <article key={profile.id}><h3>{profile.name}</h3><p>{profile.relationship}</p><dl><div><dt>Birth date & time</dt><dd>{profile.birth_datetime}</dd></div><div><dt>Birth place</dt><dd>{profile.place || "Not specified"}</dd></div><div><dt>Coordinates</dt><dd>{profile.latitude}, {profile.longitude}</dd></div><div><dt>Time zone</dt><dd>{profile.timezone}</dd></div><div><dt>Marital status</dt><dd>{profile.marital_status || "Not specified"}</dd></div><div><dt>Children status</dt><dd>{profile.children_status || "Not specified"}</dd></div><div><dt>Last updated</dt><dd>{displayDate(profile.updated_at)}</dd></div></dl></article>)}</div> : <p className="admin-empty">This account has no saved profiles.</p>}</section> : null}
      <section className="admin-knowledge">
        <header><div><p>REVIEWED KNOWLEDGE LIBRARY</p><h2>Public-domain source intake</h2><span>Only reviewed chunks can reach visitor chat.</span></div><div className="knowledge-actions"><button type="button" onClick={() => registerApprovedSource("brihat-jataka")} disabled={knowledgeBusy}>Register Brihat Jataka</button><button type="button" onClick={() => registerApprovedSource("brihat-samhita")} disabled={knowledgeBusy}>Register Brihat Samhita</button><button type="button" onClick={() => registerApprovedSource("jataka-chandrika")} disabled={knowledgeBusy}>Register Jataka Chandrika</button><button type="button" onClick={() => registerApprovedSource("sarvartha-chintamani")} disabled={knowledgeBusy}>Register Sarvartha Chintamani</button></div></header>
        <div className="knowledge-source-list">{sources.map((source) => { const drafts = source.chunk_counts?.draft || 0; const approved = source.chunk_counts?.approved || 0; const canDownload = !["download_processing", "indexing", "indexed"].includes(source.status); const canOcr = !source.native_text_available && source.text_language === "en" && ["downloaded", "needs_ocr", "review", "ocr_ready"].includes(source.status) && approved === 0; const canExtract = source.native_text_available ? ["downloaded", "needs_ocr", "ocr_ready", "review"].includes(source.status) && approved === 0 : ["downloaded", "needs_ocr", "ocr_ready"].includes(source.status) && drafts === 0; return <article key={source.id}><div><b>{source.work_title}</b><span>{source.edition} · {source.text_language.toUpperCase()} · {source.status}</span><small>{drafts} draft · {approved} approved · {source.chunk_counts?.indexed || 0} indexed{source.text_quality_status ? ` · text check: ${source.text_quality_status}` : ""}</small></div><div className="knowledge-actions"><button type="button" onClick={() => refreshSource(source.id)} disabled={knowledgeBusy}>Review</button>{canDownload ? <button type="button" onClick={() => sourceAction(source, "download")} disabled={knowledgeBusy}>{source.status === "registered" ? "Download PDF" : "Re-download PDF"}</button> : null}{canOcr ? <button type="button" onClick={() => sourceAction(source, "ocr")} disabled={knowledgeBusy}>{source.ocr_available ? "Re-run English OCR" : "Run English OCR"}</button> : null}{canExtract ? <button type="button" onClick={() => sourceAction(source, "extract")} disabled={knowledgeBusy}>{source.native_text_available ? (drafts ? "Re-extract native text" : "Extract native text") : source.ocr_available ? "Extract OCR text" : "Extract text"}</button> : null}{approved > 0 ? <button type="button" onClick={() => sourceAction(source, "index")} disabled={knowledgeBusy}>Index approved</button> : null}</div></article>})}{!sources.length ? <p className="admin-empty">No external source is registered yet. Registration never publishes a book.</p> : null}</div>
      </section>
      <section className="admin-knowledge admin-quality-audit">
        <header><div><p>CHAT QUALITY AUDIT · PRIVATE</p><h2>500-question audit bank</h2><span>Upload the master question PDF directly to this DGX server. It is validated, stored privately, and never added to RAG or visitor chat.</span></div><label className={`quality-upload-button${knowledgeBusy ? " disabled" : ""}`}>Upload 500 QA PDF<input type="file" accept="application/pdf,.pdf" onChange={uploadQuestionBankPdf} disabled={knowledgeBusy} /></label></header>
      </section>
      {selectedSource ? <section className="admin-knowledge admin-source-review"><header><div><p>SOURCE REVIEW · PRIVATE</p><h2>{selectedSource.work_title}</h2><span>{selectedSource.edition} · {selectedSource.license_reference}</span></div><button type="button" onClick={() => setSelectedSource(null)}>Close review</button></header><div className="knowledge-source-meta"><a href={selectedSource.source_url} target="_blank" rel="noreferrer">Open licence record ↗</a><span>SHA-256: {selectedSource.sha256 || "not downloaded"}</span><span>Original pages: {selectedSource.page_count || "not extracted"}</span>{selectedSource.ocr_available ? <span>English OCR pages: {selectedSource.ocr_page_count || "validating"}</span> : null}</div>{selectedSource.review_notes ? <p className="knowledge-quality-note">{selectedSource.review_notes}</p> : null}{selectedSource.chunks?.length ? <div className="knowledge-chunks">{selectedSource.chunks.map((chunk) => <article key={chunk.id}><header><b>Pages {chunk.page_start}{chunk.page_end !== chunk.page_start ? `–${chunk.page_end}` : ""} · chunk {chunk.ordinal}</b><span>{chunk.status}</span></header><p>{chunk.text}</p><footer>{chunk.status === "draft" ? <><button type="button" onClick={() => reviewChunk(selectedSource, chunk, "approved")} disabled={knowledgeBusy}>Approve chunk</button><button type="button" onClick={() => reviewChunk(selectedSource, chunk, "rejected")} disabled={knowledgeBusy}>Reject</button></> : <span>Reviewed by {chunk.reviewer || "administrator"}</span>}</footer></article>)}</div> : <p className="admin-empty">Download the verified PDF, run English OCR if the quality check requests it, then extract draft text for page-by-page review. No source is live yet.</p>}</section> : null}
      {selectedSource ? (() => {
        const reviewable = (selectedSource.chunks || []).filter((chunk) => showRejectedChunks || chunk.status !== "rejected");
        const hasDrafts = (selectedSource.chunks || []).some((chunk) => chunk.status === "draft");
        const canAutoReview = hasDrafts && selectedSource.text_quality_status === "clean_review_ready" && selectedSource.status !== "indexing";
        return <section className="admin-knowledge admin-clean-review">
          <header><div><p>CLEAN REVIEW WORKSPACE · PRIVATE</p><h2>Compare, clean, then approve</h2><span>Raw OCR is preserved separately and never reaches chat.</span></div><div className="knowledge-actions">{hasDrafts && selectedSource.status !== "indexed" ? <button type="button" onClick={() => sourceAction(selectedSource, "prepare")} disabled={knowledgeBusy || selectedSource.status === "indexing"}>Prepare clean review</button> : null}{canAutoReview ? <button type="button" onClick={() => sourceAction(selectedSource, "auto-review-index")} disabled={knowledgeBusy}>Auto-approve eligible + index</button> : null}</div></header>
          <div className="clean-review-controls"><label><input type="checkbox" checked={showRejectedChunks} onChange={(event) => setShowRejectedChunks(event.target.checked)} /> Show auto-rejected front matter</label><span>{reviewable.length} page chunks shown</span></div>
          <div className="clean-review-chunks">{reviewable.map((chunk) => <article key={chunk.id}>
            <header><div><b>Original PDF page {chunk.page_start} · chunk {chunk.ordinal}</b><span>Text check: {chunk.quality_status || "unassessed"}</span></div><strong>{chunk.status}</strong></header>
            <details><summary>View original scanned page and raw OCR</summary><img loading="lazy" src={`/api/v1/admin/knowledge/sources/${encodeURIComponent(selectedSource.id)}/pages/${chunk.page_start}/preview`} alt={`Original source page ${chunk.page_start}`} /><pre>{chunk.raw_text || "Raw OCR will be preserved when clean review is prepared."}</pre></details>
            <label className="clean-text-label">Cleaned review text<textarea value={editedChunkText[chunk.id] ?? chunk.text} onChange={(event) => setEditedChunkText((current) => ({ ...current, [chunk.id]: event.target.value }))} disabled={chunk.status !== "draft"} /></label>
            <footer>{chunk.status === "draft" ? <><button type="button" onClick={() => reviewChunk(selectedSource, chunk, "draft")} disabled={knowledgeBusy}>Save cleaned text</button><button type="button" onClick={() => reviewChunk(selectedSource, chunk, "approved")} disabled={knowledgeBusy}>Approve corrected chunk</button><button type="button" onClick={() => reviewChunk(selectedSource, chunk, "rejected")} disabled={knowledgeBusy}>Reject</button></> : <span>{chunk.quality_status === "front_matter" ? "Automatically excluded from RAG." : `Reviewed by ${chunk.reviewer || "administrator"}`}</span>}</footer>
          </article>)}</div>
        </section>;
      })() : null}
      {message ? <p className="admin-message">{message}</p> : null}
    </section> : null}
  </main>;
}
