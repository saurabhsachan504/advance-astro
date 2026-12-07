"use client";

import { FormEvent, useEffect, useState } from "react";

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

export default function AdminPage() {
  const [session, setSession] = useState<SessionUser | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<{ owner: SessionUser; profiles: Profile[] } | null>(null);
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
        await loadUsers("");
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
      {message ? <p className="admin-message">{message}</p> : null}
    </section> : null}
  </main>;
}
