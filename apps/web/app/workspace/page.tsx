"use client";

import {
  ChangeEvent,
  FormEvent,
  ReactNode,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { normaliseHindiChatReply, shouldUseHindiReply } from "../hindi-chat";
import {
  createSavedProfile,
  deleteSavedProfile,
  fetchSavedProfiles,
  importSavedProfiles,
  updateSavedProfile,
} from "../profile-client";
import { deleteAccountPermanently, downloadAccountExport } from "../account-client";

const PROFILE_STORAGE_KEY = "veda-saved-profiles";
const ACTIVE_PROFILE_KEY = "veda-active-profile";
const VISUAL_CONSENT_KEY = "veda-visual-analysis-consent-v1";
// Kept in the server-rendered markup so a live deployment can be verified
// without exposing a visual debug label to visitors.
const WORKSPACE_RELEASE = "source-indicator-v2-20261128";

type LocationResult = {
  label: string;
  latitude: number;
  longitude: number;
  timezone: string;
};
type Profile = {
  id: string;
  name: string;
  relationship: string;
  birth_datetime: string;
  place?: string;
  timezone: string;
  latitude: number;
  longitude: number;
  updated_at: string;
  marital_status?:
    | "unknown"
    | "single"
    | "engaged"
    | "married"
    | "separated"
    | "divorced"
    | "widowed";
  children_status?: "unknown" | "no_children" | "has_children" | "expecting";
};
type ChatMessage = {
  from: "user" | "guide";
  text: string;
  streaming?: boolean;
  hindi?: boolean;
  sources?: string[];
  ragUsed?: boolean;
  imagePreview?: string;
};
type AuthUser = {
  id: string;
  email: string;
  name: string;
  picture?: string | null;
  provider: "google";
  is_admin?: boolean;
};

const emptyDraft = (): Omit<Profile, "id" | "updated_at"> => ({
  name: "",
  relationship: "Self",
  birth_datetime: "1995-08-15T10:30",
  place: "",
  timezone: "Asia/Kolkata",
  latitude: 28.6139,
  longitude: 77.209,
  marital_status: "unknown",
  children_status: "unknown",
});

const relationships = [
  "Self",
  "Father",
  "Mother",
  "Sister",
  "Brother",
  "Wife",
  "Husband",
  "Son",
  "Daughter",
  "Child",
  "Partner",
  "Friend",
  "Other",
];

function initials(name: string) {
  return (
    name
      .trim()
      .split(/\s+/)
      .map((part) => part[0])
      .join("")
      .slice(0, 2)
      .toUpperCase() || "V"
  );
}

const highlightTerm =
  /lagna|ascendant|dasha|mahadasha|antardasha|gochar|transit|nakshatra|kundli|rahu|ketu|shani|saturn|jupiter|career|relationship|remedy|upay|लग्न|दशा|गोचर|कुंडली|राहु|केतु|शनि|करियर|उपाय/giu;
const wordCharacter = /[\p{L}\p{M}\p{N}]/u;

type HighlightKind = "term" | "direction" | "timing" | "placement" | "key";
type HighlightCandidate = {
  start: number;
  end: number;
  kind: HighlightKind;
  priority: number;
};

// Highlight only concrete chart facts and useful advice. This keeps a reply
// easy to scan instead of colouring every astrology word it contains.
const semanticHighlightPatterns: ReadonlyArray<{
  expression: RegExp;
  kind: Exclude<HighlightKind, "term">;
  priority: number;
}> = [
  {
    expression:
      /(?:मुख्य\s*(?:सलाह|बात)|ध्यान रखें|सावधानी|महत्वपूर्ण)\s*[:：-]?\s*[^।!?]{1,180}[।!?]?/gu,
    kind: "key",
    priority: 5,
  },
  {
    expression:
      /(?:सूर्य|चंद्र|मंगल|बुध|गुरु|शुक्र|शनि|राहु|केतु)\s+की\s+महादशा(?:\s*(?:और|तथा)\s*(?:सूर्य|चंद्र|मंगल|बुध|गुरु|शुक्र|शनि|राहु|केतु)\s+की\s+अंतरदशा)?/gu,
    kind: "timing",
    priority: 4,
  },
  {
    expression:
      /(?:प्रथम|द्वितीय|तृतीय|चतुर्थ|पंचम|षष्ठ|सप्तम|अष्टम|नवम|दशम|एकादश|द्वादश|पहले|दूसरे|तीसरे|चौथे|पांचवें|छठे|सातवें|आठवें|नौवें|दसवें|ग्यारहवें|बारहवें)\s+भाव\s+के\s+(?:स्वामी|स्वामिनी)\s+(?:सूर्य|चंद्र|मंगल|बुध|गुरु|शुक्र|शनि|राहु|केतु)(?:\s+(?:अपनी ही राशि|उच्च राशि|नीच राशि)\s+(?:मेष|वृषभ|मिथुन|कर्क|सिंह|कन्या|तुला|वृश्चिक|धनु|मकर|कुंभ|मीन))?/gu,
    kind: "placement",
    priority: 4,
  },
  {
    expression:
      /(?:मेष|वृषभ|मिथुन|कर्क|सिंह|कन्या|तुला|वृश्चिक|धनु|मकर|कुंभ|मीन)\s+(?:राशि|लग्न)/gu,
    kind: "placement",
    priority: 3,
  },
  {
    expression:
      /(?:उत्तर|दक्षिण|पूर्व|पश्चिम)(?:[-–—\s](?:पूर्व|पश्चिम|उत्तर|दक्षिण))?\s+दिशा|(?:ईशान|आग्नेय|नैऋत्य|वायव्य)(?:\s+कोण|\s+दिशा)?/gu,
    kind: "direction",
    priority: 3,
  },
  {
    expression:
      /\b(?:north|south|east|west)(?:[-\s](?:east|west|north|south))?\s+direction\b|\b(?:[A-Z][a-z]+)\s+Mahadasha(?:\s+(?:and|with)\s+[A-Z][a-z]+\s+Antardasha)?\b/giu,
    kind: "timing",
    priority: 3,
  },
];

function hasTermBoundaries(text: string, start: number, length: number) {
  const before = start > 0 ? text.charAt(start - 1) : "";
  const after = text.charAt(start + length);
  return !wordCharacter.test(before) && !wordCharacter.test(after);
}

function highlightAstroTerms(text: string, keyPrefix: string): ReactNode[] {
  const candidates: HighlightCandidate[] = [];
  let match: RegExpExecArray | null;
  highlightTerm.lastIndex = 0;
  while ((match = highlightTerm.exec(text)) !== null) {
    const term = match[0];
    if (hasTermBoundaries(text, match.index, term.length)) {
      candidates.push({
        start: match.index,
        end: match.index + term.length,
        kind: "term",
        priority: 1,
      });
    }
  }

  for (const pattern of semanticHighlightPatterns) {
    pattern.expression.lastIndex = 0;
    while ((match = pattern.expression.exec(text)) !== null) {
      candidates.push({
        start: match.index,
        end: match.index + match[0].length,
        kind: pattern.kind,
        priority: pattern.priority,
      });
    }
  }

  const selected: HighlightCandidate[] = [];
  for (const candidate of candidates.sort(
    (left, right) =>
      right.priority - left.priority ||
      right.end - right.start - (left.end - left.start) ||
      left.start - right.start,
  )) {
    if (
      selected.length < 12 &&
      !selected.some(
        (existing) =>
          candidate.start < existing.end && candidate.end > existing.start,
      )
    ) {
      selected.push(candidate);
    }
  }

  selected.sort((left, right) => left.start - right.start);
  const parts: ReactNode[] = [];
  let cursor = 0;
  selected.forEach((candidate, index) => {
    if (candidate.start > cursor) parts.push(text.slice(cursor, candidate.start));
    parts.push(
      <mark
        className={`astro-highlight astro-highlight--${candidate.kind}`}
        key={`${keyPrefix}-${candidate.kind}-${index}`}
      >
        {text.slice(candidate.start, candidate.end)}
      </mark>,
    );
    cursor = candidate.end;
  });
  if (cursor < text.length) parts.push(text.slice(cursor));
  return parts.length ? parts : [text];
}

function formatInlineAstroReply(text: string, keyPrefix: string): ReactNode[] {
  return text
    .replace(/__(.*?)__/g, "**$1**")
    .split(/(\[\[(?:TIMING|टीआईएमआईएनजी)\s*:{1,2}[\s\S]*?\]\]|\*\*[^*]+?\*\*)/g)
    .map((part, index) => {
      const timingMarker = part.match(
        /^\[\[(?:TIMING|टीआईएमआईएनजी)\s*:{1,2}\s*/,
      );
      if (timingMarker && part.endsWith("]]")) {
        return (
          <span
            className="astro-timing-inline"
            key={`${keyPrefix}-timing-${index}`}
          >
            {part.slice(timingMarker[0].length, -2)}
          </span>
        );
      }
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={`${keyPrefix}-bold-${index}`}>
            {highlightAstroTerms(
              part.slice(2, -2),
              `${keyPrefix}-bold-${index}`,
            )}
          </strong>
        );
      }
      return (
        <span key={`${keyPrefix}-text-${index}`}>
          {highlightAstroTerms(part, `${keyPrefix}-text-${index}`)}
        </span>
      );
    });
}

function formatAstroReply(text: string, forceHindi = false): ReactNode[] {
  // Keep this guard at the rendering boundary as well as the stream boundary.
  // A proxy, reconnect, or future chat-state change must never be able to put
  // an unnormalised Latin-script word back into a Hindi answer card.
  const safeText = forceHindi ? normaliseHindiChatReply(text) : text;
  const lines = safeText
    .replace(/\r/g, "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  return (lines.length ? lines : [safeText]).map((line, index) => {
    const cleanLine = line.replace(/^#{1,6}\s*/, "");
    const listItem = cleanLine.match(/^(?:\d+[.)]|[-*•])\s+(.+)$/);
    if (listItem) {
      return (
        <div className="astro-list-item" key={`line-${index}`}>
          <span aria-hidden="true">•</span>
          <div>{formatInlineAstroReply(listItem[1], `line-${index}`)}</div>
        </div>
      );
    }
    return (
      <p key={`line-${index}`}>
        {formatInlineAstroReply(cleanLine, `line-${index}`)}
      </p>
    );
  });
}

export default function WorkspacePage() {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [legacyProfiles, setLegacyProfiles] = useState<Profile[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [workspaceReady, setWorkspaceReady] = useState(false);
  const [authReady, setAuthReady] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(false);
  const [account, setAccount] = useState<AuthUser | null>(null);
  const [authNotice, setAuthNotice] = useState("");
  const [profileSaving, setProfileSaving] = useState(false);
  const [privacyOpen, setPrivacyOpen] = useState(false);
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [privacyError, setPrivacyError] = useState("");
  const [draft, setDraft] = useState(emptyDraft());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [conversations, setConversations] = useState<
    Record<string, ChatMessage[]>
  >({});
  const [chatLoading, setChatLoading] = useState(false);
  const [visualFile, setVisualFile] = useState<File | null>(null);
  const [visualPreview, setVisualPreview] = useState("");
  const [visualConsentModal, setVisualConsentModal] = useState(false);
  const chatFeedRef = useRef<HTMLDivElement>(null);
  const visualInputRef = useRef<HTMLInputElement>(null);

  const selected = useMemo(
    () => profiles.find((profile) => profile.id === selectedId) || null,
    [profiles, selectedId],
  );
  const chatMessages = selected ? conversations[selected.id] || [] : [];

  useEffect(() => {
    const feed = chatFeedRef.current;
    if (feed)
      feed.scrollTo({
        top: feed.scrollHeight,
        behavior: chatLoading ? "auto" : "smooth",
      });
  }, [chatMessages, chatLoading]);

  useEffect(() => {
    const previousTheme = document.documentElement.dataset.theme;
    document.documentElement.dataset.theme = "light";
    return () => {
      document.documentElement.dataset.theme = previousTheme || "dark";
    };
  }, []);

  useEffect(() => {
    try {
      const saved = JSON.parse(
        window.localStorage.getItem(PROFILE_STORAGE_KEY) || "[]",
      ) as Profile[];
      if (!Array.isArray(saved)) return;
      const valid = saved.filter(
        (profile) =>
          profile &&
          typeof profile.id === "string" &&
          typeof profile.name === "string",
      );
      setLegacyProfiles(valid);
    } catch {
      window.localStorage.removeItem(PROFILE_STORAGE_KEY);
    } finally {
      setWorkspaceReady(true);
    }
  }, []);

  useEffect(() => {
    const onLocation = (event: Event) => {
      const location = (event as CustomEvent<LocationResult>).detail;
      if (!location) return;
      setDraft((current) => ({
        ...current,
        place: location.label,
        latitude: location.latitude,
        longitude: location.longitude,
        timezone: location.timezone,
      }));
    };
    window.addEventListener("veda-location-selected", onLocation);
    return () =>
      window.removeEventListener("veda-location-selected", onLocation);
  }, []);

  useEffect(() => {
    let active = true;
    const query = new URLSearchParams(window.location.search);
    if (query.get("auth") === "google") setAuthNotice("Signed in with Google. New profiles are encrypted and saved to your VEDA Astro account.");
    if (query.get("auth_error")) setAuthNotice("Google sign-in could not be completed. Please try again.");
    Promise.all([
      fetch("/api/v1/auth/config").then((response) => response.json()),
      fetch("/api/v1/auth/me").then((response) => response.json()),
    ])
      .then(async ([config, session]) => {
        if (!active) return;
        setGoogleEnabled(Boolean(config?.google_enabled));
        const signedIn = session?.authenticated && session?.user;
        setAccount(signedIn ? (session.user as AuthUser) : null);
        if (signedIn) {
          await loadAccountProfiles();
          if (query.get("open_profile") === "1") {
            setEditingId(null);
            setDraft(emptyDraft());
            setModalOpen(true);
          }
        } else {
          setProfiles([]);
          setSelectedId("");
        }
      })
      .catch(() => {
        if (active) setAuthNotice("Account status is temporarily unavailable.");
      })
      .finally(() => {
        if (active) setAuthReady(true);
      });
    return () => {
      active = false;
    };
  }, []);

  function continueWithGoogle() {
    const query = new URLSearchParams(window.location.search);
    query.delete("auth");
    query.delete("auth_error");
    const suffix = query.toString();
    const returnTo = `${window.location.pathname}${suffix ? `?${suffix}` : ""}`;
    window.location.assign(`/api/v1/auth/google/start?return_to=${encodeURIComponent(returnTo)}`);
  }

  async function signOut() {
    try {
      await fetch("/api/v1/auth/logout", { method: "POST" });
    } finally {
      setAccount(null);
      setProfiles([]);
      setSelectedId("");
      setAuthNotice("Signed out. Your saved profiles remain available when you sign in again.");
    }
  }

  function openPrivacyControls() {
    setPrivacyError("");
    setPrivacyOpen(true);
  }

  async function exportAccountData() {
    if (!account || privacyBusy) return;
    setPrivacyBusy(true);
    setPrivacyError("");
    try {
      await downloadAccountExport();
      setAuthNotice("Your account data export has downloaded.");
    } catch (error) {
      setPrivacyError(error instanceof Error ? error.message : "Your data export could not be prepared.");
    } finally {
      setPrivacyBusy(false);
    }
  }

  async function permanentlyDeleteAccount() {
    if (!account || privacyBusy) return;
    if (!window.confirm("Permanently delete your VEDA Astro account, encrypted profiles, and saved account data? This does not delete your Google account and cannot be undone.")) return;
    setPrivacyBusy(true);
    setPrivacyError("");
    try {
      await deleteAccountPermanently(account.email);
      window.localStorage.removeItem(PROFILE_STORAGE_KEY);
      window.localStorage.removeItem(ACTIVE_PROFILE_KEY);
      setLegacyProfiles([]);
      setProfiles([]);
      setSelectedId("");
      setConversations({});
      setAccount(null);
      setPrivacyOpen(false);
      setAuthNotice("Your VEDA Astro account, encrypted profiles, and saved data were permanently deleted.");
    } catch (error) {
      setPrivacyError(error instanceof Error ? error.message : "Your account could not be deleted.");
    } finally {
      setPrivacyBusy(false);
    }
  }

  async function loadAccountProfiles() {
    const next = await fetchSavedProfiles();
    setProfiles(next);
    const active = window.localStorage.getItem(ACTIVE_PROFILE_KEY);
    setSelectedId(next.some((profile) => profile.id === active) ? active || "" : next[0]?.id || "");
  }
  function chooseProfile(id: string) {
    setSelectedId(id);
    window.localStorage.setItem(ACTIVE_PROFILE_KEY, id);
  }
  function addProfile() {
    if (!account) {
      if (!googleEnabled) {
        setAuthNotice("Google sign-in is not configured yet.");
        return;
      }
      const query = new URLSearchParams(window.location.search);
      query.set("open_profile", "1");
      const returnTo = `${window.location.pathname}?${query.toString()}`;
      window.location.assign(`/api/v1/auth/google/start?return_to=${encodeURIComponent(returnTo)}`);
      return;
    }
    setEditingId(null);
    setDraft(emptyDraft());
    setModalOpen(true);
  }
  function editProfile() {
    if (!selected) return;
    const { id, updated_at, ...next } = selected;
    setEditingId(id);
    setDraft({ ...emptyDraft(), ...next });
    setModalOpen(true);
  }
  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft.name.trim() || !account || profileSaving) return;
    const input = {
      ...draft,
      marital_status: draft.marital_status || "unknown",
      children_status: draft.children_status || "unknown",
      name: draft.name.trim(),
    };
    setProfileSaving(true);
    try {
      const profile = editingId
        ? await updateSavedProfile(editingId, input)
        : await createSavedProfile(input);
      setProfiles((current) => editingId ? current.map((item) => item.id === profile.id ? profile : item) : [profile, ...current]);
      chooseProfile(profile.id);
      setModalOpen(false);
      if (!editingId) window.location.href = "/workspace?view=profiles#astro-chat";
    } catch (error) {
      setAuthNotice(error instanceof Error ? error.message : "Profile could not be saved.");
    } finally {
      setProfileSaving(false);
    }
  }
  async function removeProfile() {
    if (
      !selected ||
      !window.confirm(`Remove ${selected.name} from your VEDA Astro account? This removes their saved birth profile and cannot be undone.`)
    )
      return;
    setProfileSaving(true);
    try {
      await deleteSavedProfile(selected.id);
      const next = profiles.filter((item) => item.id !== selected.id);
      setProfiles(next);
      chooseProfile(next[0]?.id || "");
    } catch (error) {
      setAuthNotice(error instanceof Error ? error.message : "Profile could not be deleted.");
    } finally {
      setProfileSaving(false);
    }
  }
  async function importLegacyProfiles() {
    if (!account || !legacyProfiles.length || profileSaving) return;
    setProfileSaving(true);
    try {
      await importSavedProfiles(legacyProfiles.map(({ id, updated_at, ...profile }) => ({ ...profile, client_profile_id: id })));
      window.localStorage.removeItem(PROFILE_STORAGE_KEY);
      setLegacyProfiles([]);
      await loadAccountProfiles();
      setAuthNotice("Your browser-only profiles were encrypted and imported to your VEDA Astro account.");
    } catch (error) {
      setAuthNotice(error instanceof Error ? error.message : "Profiles could not be imported.");
    } finally {
      setProfileSaving(false);
    }
  }
  function openLocation() {
    window.dispatchEvent(new Event("veda-open-location-search"));
  }
  function openTool(tool: string) {
    if (!selected) {
      addProfile();
      return;
    }
    window.localStorage.setItem(ACTIVE_PROFILE_KEY, selected.id);
    if (tool === "kundli") {
      window.location.href = "/advanced/pro?tool=kundli&direct=1";
      return;
    }
    window.location.href = `/advanced/pro?tool=${encodeURIComponent(tool)}`;
  }
  function focusChat() {
    window.setTimeout(
      () => document.getElementById("profile-chat-input")?.focus(),
      0,
    );
  }
  function openChat() {
    if (!selected) {
      openProfiles();
      return;
    }
    window.localStorage.setItem(ACTIVE_PROFILE_KEY, selected.id);
    focusChat();
  }
  function openProfiles() {
    window.location.href = "/workspace?view=profiles";
  }
  function openDaily() {
    if (!selected) {
      openProfiles();
      return;
    }
    window.localStorage.setItem(ACTIVE_PROFILE_KEY, selected.id);
    window.location.href = "/workspace/daily";
  }
  function chooseVisualImage(event: ChangeEvent<HTMLInputElement>) {
    const next = event.target.files?.[0] || null;
    event.target.value = "";
    if (!next) return;
    setVisualFile(next);
    setVisualPreview(URL.createObjectURL(next));
    if (window.localStorage.getItem(VISUAL_CONSENT_KEY) !== "accepted")
      setVisualConsentModal(true);
  }
  function clearVisualImage() {
    setVisualFile(null);
    setVisualPreview("");
    setVisualConsentModal(false);
  }
  async function sendVisualChat() {
    if (!selected || !visualFile || chatLoading) return;
    if (window.localStorage.getItem(VISUAL_CONSENT_KEY) !== "accepted") {
      setVisualConsentModal(true);
      return;
    }
    const profile = selected;
    const image = visualFile;
    const preview = visualPreview;
    const question = chatInput.trim();
    const imageLabel = question || "Image shared for traditional guidance.";
    setConversations((current) => ({
      ...current,
      [profile.id]: [
        ...(current[profile.id] || []),
        { from: "user", text: imageLabel, imagePreview: preview },
        { from: "guide", text: "", streaming: true, hindi: true },
      ],
    }));
    setChatInput("");
    clearVisualImage();
    setChatLoading(true);
    try {
      const form = new FormData();
      form.append("image", image);
      form.append("subject", "auto");
      form.append("consent_visual_analysis", "true");
      form.append("profile_name", profile.name);
      form.append("relationship", profile.relationship);
      form.append("birth_datetime", profile.birth_datetime);
      form.append("timezone", profile.timezone);
      form.append("latitude", String(profile.latitude));
      form.append("longitude", String(profile.longitude));
      if (question) form.append("question", question);
      const response = await fetch("/api/v1/visual-readings", {
        method: "POST",
        body: form,
      });
      const payload = (await response.json().catch(() => ({}))) as {
        interpretation?: string;
        profile_consultation?: string;
        sources?: string[];
        detail?: string;
      };
      if (!response.ok || typeof payload.interpretation !== "string")
        throw new Error(payload.detail || "Visual reading unavailable");
      const answer = [payload.interpretation, payload.profile_consultation]
        .filter(Boolean)
        .join("\n\n");
      setConversations((current) => {
        const messages = current[profile.id] || [];
        const last = messages.length - 1;
        return {
          ...current,
          [profile.id]: messages.map((message, index) =>
            index === last && message.from === "guide"
              ? {
                  ...message,
                  text: normaliseHindiChatReply(answer),
                  streaming: false,
                  hindi: true,
                  sources: Array.isArray(payload.sources)
                    ? payload.sources
                    : [],
                  ragUsed: Boolean(payload.sources?.length),
                }
              : message,
          ),
        };
      });
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Visual reading unavailable";
      setConversations((current) => {
        const messages = current[profile.id] || [];
        const last = messages.length - 1;
        return {
          ...current,
          [profile.id]: messages.map((item, index) =>
            index === last && item.from === "guide"
              ? { ...item, text: message, streaming: false, hindi: false }
              : item,
          ),
        };
      });
    } finally {
      setChatLoading(false);
    }
  }
  async function sendChat(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (visualFile) {
      await sendVisualChat();
      return;
    }
    const question = chatInput.trim();
    if (!question || !selected || chatLoading) return;
    const profile = selected;
    const hindiReply = shouldUseHindiReply(question);
    const priorMessages = chatMessages.slice(-8);
    setConversations((current) => ({
      ...current,
      [profile.id]: [
        ...(current[profile.id] || []),
        { from: "user", text: question },
        { from: "guide", text: "", streaming: true, hindi: hindiReply },
      ],
    }));
    setChatInput("");
    setChatLoading(true);
    try {
      const response = await fetch("/api/v1/astro/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          profile_reference: profile.id,
          profile_name: profile.name,
          relationship: profile.relationship,
          marital_status: profile.marital_status || "unknown",
          children_status: profile.children_status || "unknown",
          birth_datetime: profile.birth_datetime,
          timezone: profile.timezone,
          latitude: profile.latitude,
          longitude: profile.longitude,
          history: priorMessages.map((message) => ({
            role: message.from === "user" ? "user" : "assistant",
            content: message.text.slice(0, 1500),
          })),
        }),
      });
      if (!response.ok || !response.body) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(
          payload.detail || "Astro AI could not reply right now.",
        );
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let pending = "";
      let answer = "";
      const updateReply = (
        text: string,
        streaming: boolean,
        hindi = hindiReply,
        sources?: string[],
        ragUsed?: boolean,
      ) =>
        setConversations((current) => {
          const messages = current[profile.id] || [];
          const last = messages.length - 1;
          return {
            ...current,
            [profile.id]: messages.map((message, index) =>
              index === last && message.from === "guide"
                ? {
                    ...message,
                    text: hindi ? normaliseHindiChatReply(text) : text,
                    streaming,
                    hindi,
                    sources: sources ?? message.sources,
                    ragUsed: Boolean(
                      ragUsed || message.ragUsed || sources?.length,
                    ),
                  }
                : message,
            ),
          };
        });
      while (true) {
        const { value, done } = await reader.read();
        pending += decoder.decode(value || new Uint8Array(), { stream: !done });
        const events = pending.split("\n\n");
        pending = events.pop() || "";
        for (const event of events) {
          const data = event
            .split("\n")
            .find((line) => line.startsWith("data:"))
            ?.slice(5)
            .trim();
          if (!data) continue;
          const payload = JSON.parse(data) as {
            delta?: string;
            replace?: string;
            error?: string;
            done?: boolean;
            sources?: string[];
            rag_used?: boolean;
          };
          if (payload.error) throw new Error(payload.error);
          if (payload.delta) {
            answer += payload.delta;
            updateReply(answer, true);
          }
          if (typeof payload.replace === "string") {
            answer = payload.replace;
            updateReply(answer, false);
          }
          if (payload.done)
            updateReply(
              answer,
              false,
              hindiReply,
              payload.sources,
              payload.rag_used,
            );
        }
        if (done) break;
      }
      if (!answer.trim()) {
        // The API normally supplies a calculated fallback. Preserve a readable
        // last resort if an interrupted proxy drops every SSE event.
        answer = hindiReply
          ? "उत्तर: उपलब्ध कुंडली-गणना के आधार पर इस विषय में चरणबद्ध और संतुलित निर्णय लेना अधिक उचित रहेगा। कृपया प्रश्न दोबारा भेजें ताकि विस्तृत उत्तर दिया जा सके।"
          : "Based on the available chart context, a gradual and well-planned approach is the more balanced choice. Please send the question again for a detailed reading.";
        updateReply(answer, false, hindiReply);
      }
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "Astro AI could not reply right now.";
      setConversations((current) => {
        const messages = current[profile.id] || [];
        const last = messages.length - 1;
        return {
          ...current,
          [profile.id]: messages.map((item, index) =>
            index === last && item.from === "guide"
              ? { ...item, text: message, streaming: false, hindi: false }
              : item,
          ),
        };
      });
    } finally {
      setChatLoading(false);
    }
  }

  return (
    <main
      className={`workspace-page${workspaceReady ? " workspace-ready" : " workspace-booting"}`}
      data-workspace-release={WORKSPACE_RELEASE}
    >
      <header className="workspace-header">
        <a className="workspace-brand" href="/workspace?view=profiles">
          <span>✦</span> VEDA<i>/OS</i>
        </a>
        <div className="workspace-account" aria-live="polite">
          {authReady && account ? (
            <>
              {account.picture ? <img src={account.picture} alt="" referrerPolicy="no-referrer" /> : <span className="account-avatar">{initials(account.name)}</span>}
              <span><b>{account.name}</b><small>{account.email}</small></span>
              {account.is_admin ? <a className="workspace-admin-link" href="/admin">Admin</a> : null}
              <button className="workspace-privacy-button" type="button" onClick={openPrivacyControls}>Privacy</button>
              <button type="button" onClick={signOut}>Sign out</button>
            </>
          ) : authReady && googleEnabled ? (
            <button className="google-login" type="button" onClick={continueWithGoogle}>
              <span aria-hidden="true">G</span> Continue with Google
            </button>
          ) : null}
        </div>
      </header>

      {authNotice ? <p className="workspace-auth-notice">{authNotice}</p> : null}

      {account && legacyProfiles.length ? (
        <section className="workspace-import-notice">
          <div><b>{legacyProfiles.length} browser-only profile{legacyProfiles.length === 1 ? "" : "s"} found</b><span>Import them to your VEDA Astro account. Nothing is uploaded unless you choose this.</span></div>
          <button type="button" onClick={importLegacyProfiles} disabled={profileSaving}>Import securely</button>
        </section>
      ) : null}

      <section className="workspace-shell">
        <aside className="profiles-panel">
          <div className="panel-heading">
            <div>
              <p>PRIVATE FAMILY SPACE</p>
              <h1>My profiles</h1>
            </div>
            <button type="button" onClick={addProfile} aria-label="Add profile">
              +
            </button>
          </div>
          <p className="profiles-note">
            {account ? "Encrypted and saved to your VEDA Astro account." : "Sign in with Google before adding a private birth profile."}
          </p>
          <div className="profile-list">
            {profiles.length ? (
              profiles.map((profile) => (
                <button
                  type="button"
                  key={profile.id}
                  className={`profile-item${profile.id === selectedId ? " active" : ""}`}
                  onClick={() => chooseProfile(profile.id)}
                >
                  <span className="profile-avatar">
                    {initials(profile.name)}
                  </span>
                  <span>
                    <b>{profile.name}</b>
                    <small>{profile.relationship}</small>
                  </span>
                  <i>•••</i>
                </button>
              ))
            ) : (
              <div className="profiles-empty">
                <b>{account ? "Your family workspace is ready." : "Sign in to create profiles."}</b>
                <span>
                  {account ? "Add yourself, family members, partner, or friends. Each profile stays private to this account." : "Profiles can only be added after Google sign-in."}
                </span>
              </div>
            )}
          </div>
          <button
            className="add-profile-button"
            type="button"
            onClick={addProfile}
          >
            <span>＋</span> {account ? "Add profile" : "Continue with Google"}
          </button>
        </aside>

        <section className="workspace-main">
          {selected ? (
            <>
              <div className="workspace-intro">
                <div>
                  <p>SELECTED PROFILE</p>
                  <h2>{selected.name}&apos;s cosmic workspace</h2>
                  <span>
                    {selected.relationship} ·{" "}
                    {selected.place ||
                      `${selected.latitude.toFixed(4)}, ${selected.longitude.toFixed(4)}`}{" "}
                    · {selected.timezone}
                  </span>
                </div>
                <div className="profile-actions">
                  <button type="button" onClick={editProfile}>
                    Edit profile
                  </button>
                  <button type="button" onClick={removeProfile}>
                    Remove
                  </button>
                </div>
              </div>
              <section className="birth-snapshot">
                <div className="snapshot-wheel" aria-hidden="true">
                  <span>ॐ</span>
                  <i>RASHI</i>
                </div>
                <div>
                  <p>BIRTH REFERENCE</p>
                  <h3>
                    {new Date(selected.birth_datetime).toLocaleString(
                      undefined,
                      { dateStyle: "medium", timeStyle: "short" },
                    )}
                  </h3>
                  <span>
                    {selected.place || "Location saved"} ·{" "}
                    {selected.latitude.toFixed(4)},{" "}
                    {selected.longitude.toFixed(4)}
                  </span>
                </div>
                <button type="button" onClick={() => openTool("kundli")}>
                  Open Kundli studio
                </button>
              </section>
              <section
                className="workspace-actions profile-tool-actions"
                aria-label="Selected profile actions"
              >
                <button
                  className="action-chat"
                  type="button"
                  onClick={focusChat}
                >
                  <b>✦</b>
                  <span>
                    <strong>Ask AI Astro</strong>
                    <small>Ask about this profile</small>
                  </span>
                </button>
                <button type="button" onClick={() => openTool("kundli")}>
                  <b>◇</b>
                  <span>
                    <strong>My Kundli</strong>
                    <small>North, South & wheel charts</small>
                  </span>
                </button>
                <button type="button" onClick={openDaily}>
                  <b>☼</b>
                  <span>
                    <strong>Daily Astro</strong>
                    <small>Panchang, Muhurat & transits</small>
                  </span>
                </button>
                <button
                  className="action-advanced"
                  type="button"
                  onClick={() => openTool("dasha")}
                >
                  <b>⌘</b>
                  <span>
                    <strong>Advanced</strong>
                    <small>Open all 16 astrology studios</small>
                  </span>
                </button>
              </section>
              <section
                className="profile-chat-panel"
                id="astro-chat"
                aria-label={`VEDA Astro chat for ${selected.name}`}
                data-no-translate
              >
                <header className="profile-chat-header">
                  <div>
                    <span className="profile-chat-avatar">
                      <img
                        src="/images/avatars/veda-jyotishi-avatar.png"
                        alt="VEDA Astro guide"
                      />
                    </span>
                    <span>
                      <strong>VEDA Astro</strong>
                      <small>Online · Profile: {selected.name}</small>
                    </span>
                  </div>
                  <span className="profile-chat-time">
                    <small>LEFT TIME</small>
                    <b>00:00:00</b>
                  </span>
                </header>
                <div className="profile-chat-feed" ref={chatFeedRef}>
                  {chatMessages.length ? (
                    chatMessages.map((message, index) => (
                      <article
                        className={`${message.from}${message.from === "guide" ? " consultation-reply" : ""}${message.streaming ? " streaming" : ""}`}
                        key={index}
                      >
                        <b>{message.from === "guide" ? "VEDA Astro" : "You"}</b>
                        <div className="chat-message-content">
                          {message.from === "guide" ? (
                            message.text ? (
                              formatAstroReply(
                                message.text,
                                Boolean(message.hindi) ||
                                  /[\u0900-\u097f]/.test(message.text),
                              )
                            ) : (
                              <span className="astro-thinking">
                                Preparing your personalised reading
                              </span>
                            )
                          ) : (
                            <>
                              {message.imagePreview ? (
                                <img
                                  src={message.imagePreview}
                                  alt="Uploaded palm or face"
                                  style={{
                                    display: "block",
                                    width: "min(190px, 100%)",
                                    maxHeight: "190px",
                                    marginBottom: "7px",
                                    borderRadius: "8px",
                                    objectFit: "cover",
                                  }}
                                />
                              ) : null}
                              {message.text}
                            </>
                          )}
                        </div>
                        {message.from === "guide" &&
                        message.ragUsed &&
                        message.sources?.length ? (
                          <aside
                            className="chat-knowledge-sources"
                            aria-label="Referenced knowledge"
                          >
                            <span>
                              {message.hindi
                                ? "संदर्भित ज्ञान"
                                : "Referenced knowledge"}
                            </span>
                            <div>
                              {message.sources.slice(0, 3).map((source) => (
                                <small key={source}>{source}</small>
                              ))}
                            </div>
                          </aside>
                        ) : null}
                      </article>
                    ))
                  ) : (
                    <article className="guide consultation-reply">
                      <b>VEDA Astro</b>
                      <div className="chat-message-content">
                        You are chatting for {selected.name}. Ask about Kundli,
                        current Gochar, Dasha, Nakshatra, Yoga/Dosha or which
                        report to open.
                      </div>
                    </article>
                  )}
                </div>
                {visualFile ? (
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "8px",
                      padding: "6px 10px",
                      borderTop: "1px solid #e0e3e9",
                      background: "#fff",
                    }}
                  >
                    <img
                      src={visualPreview}
                      alt="Selected image"
                      style={{
                        width: "32px",
                        height: "32px",
                        borderRadius: "6px",
                        objectFit: "cover",
                      }}
                    />
                    <span style={{ color: "#58657b", fontSize: "10px" }}>
                      Photo ready · Press Enter to send
                    </span>
                    <button
                      type="button"
                      onClick={clearVisualImage}
                      aria-label="Remove selected image"
                      style={{
                        marginLeft: "auto",
                        border: 0,
                        background: "transparent",
                        color: "#8d5360",
                        fontSize: "16px",
                      }}
                    >
                      ×
                    </button>
                  </div>
                ) : null}
                <form className="profile-chat-input" onSubmit={sendChat}>
                  <input
                    id="profile-chat-input"
                    value={chatInput}
                    onChange={(event) => setChatInput(event.target.value)}
                    placeholder={
                      visualFile
                        ? "Ask about job, marriage, career or another topic..."
                        : "Type your message here..."
                    }
                    disabled={chatLoading}
                  />
                  <input
                    ref={visualInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={chooseVisualImage}
                    style={{ display: "none" }}
                  />
                  <button
                    className="profile-chat-visual"
                    style={{
                      width: "36px",
                      minWidth: "36px",
                      padding: 0,
                      background: "#7b42b8",
                      color: "#fff",
                      fontSize: "16px",
                    }}
                    type="button"
                    onClick={() => visualInputRef.current?.click()}
                    aria-label="Attach a palm or face image"
                    title="Attach Palm or Face image"
                    disabled={chatLoading}
                  >
                    <svg
                      aria-hidden="true"
                      viewBox="0 0 24 24"
                      width="17"
                      height="17"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2.2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.82-2.83l8.48-8.48" />
                    </svg>
                  </button>
                  <button
                    type="submit"
                    aria-label="Send message"
                    disabled={chatLoading}
                  >
                    ➤
                  </button>
                </form>
              </section>
            </>
          ) : (
            <section className="workspace-welcome">
              <p>YOUR PRIVATE ASTROLOGY WORKSPACE</p>
              <h2>Start with someone&apos;s birth details.</h2>
              <span>
                Create a profile to unlock Kundli, Today Horoscope, Advanced
                studies and reports for that person.
              </span>
              <button type="button" onClick={addProfile}>
                Add your first profile
              </button>
            </section>
          )}
        </section>
      </section>

      {visualConsentModal && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 30,
            display: "grid",
            placeItems: "center",
            padding: "18px",
            background: "rgba(27,24,38,.45)",
          }}
          role="presentation"
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-label="Visual analysis consent"
            style={{
              width: "min(420px, 100%)",
              padding: "22px",
              borderRadius: "16px",
              background: "#fff",
              color: "#26354b",
              boxShadow: "0 20px 55px rgba(0,0,0,.24)",
            }}
          >
            <p
              style={{
                margin: 0,
                color: "#7a42a9",
                fontSize: "10px",
                fontWeight: 900,
                letterSpacing: "1px",
              }}
            >
              ONE-TIME PHOTO CONSENT
            </p>
            <h2 style={{ margin: "8px 0", fontFamily: "Georgia, serif" }}>
              Use Palm &amp; Face guidance?
            </h2>
            <p
              style={{
                margin: 0,
                color: "#5b687d",
                fontSize: "13px",
                lineHeight: 1.55,
              }}
            >
              Your image will be processed for optional spiritual entertainment
              and is not stored by this app. It is not used for identity,
              health, legal, financial, or guaranteed future claims.
            </p>
            <div
              style={{
                display: "flex",
                justifyContent: "flex-end",
                gap: "8px",
                marginTop: "18px",
              }}
            >
              <button
                type="button"
                onClick={clearVisualImage}
                style={{
                  padding: "9px 12px",
                  border: "1px solid #d9d1e0",
                  borderRadius: "8px",
                  background: "#fff",
                  color: "#526078",
                  fontWeight: 800,
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  window.localStorage.setItem(VISUAL_CONSENT_KEY, "accepted");
                  setVisualConsentModal(false);
                }}
                style={{
                  padding: "9px 12px",
                  border: 0,
                  borderRadius: "8px",
                  background: "linear-gradient(135deg,#7440b2,#b52fcf)",
                  color: "#fff",
                  fontWeight: 900,
                }}
              >
                I Agree
              </button>
            </div>
          </section>
        </div>
      )}
      {privacyOpen && account && (
        <div className="privacy-modal-backdrop" role="presentation">
          <section className="privacy-modal" role="dialog" aria-modal="true" aria-labelledby="privacy-modal-title">
            <header>
              <div><p>ACCOUNT / PRIVACY</p><h2 id="privacy-modal-title">Your data, your control.</h2></div>
              <button type="button" onClick={() => setPrivacyOpen(false)} disabled={privacyBusy} aria-label="Close privacy controls">×</button>
            </header>
            <div className="privacy-modal-body">
              <p className="privacy-intro">Google is used only to sign you in. Your birth profiles are encrypted in VEDA Astro storage. You can download your account data or permanently erase it.</p>
              <section className="privacy-action-card">
                <div><b>Download your data</b><span>Get a JSON copy of your account, saved profiles, voluntary forecast feedback, and calculated evidence. Google sign-in identifiers, session credentials, and internal audit records are excluded.</span></div>
                <button type="button" onClick={exportAccountData} disabled={privacyBusy}>{privacyBusy ? "Preparing…" : "Download JSON"}</button>
              </section>
              <section className="privacy-danger-card">
                <div><b>Delete your VEDA Astro account</b><span>This permanently removes your VEDA Astro account, active sessions, encrypted saved profiles, related forecast feedback, and calculated evidence. Browser-only profiles on this device are also cleared. Your Google account is not deleted. This cannot be undone.</span></div>
                <button type="button" onClick={permanentlyDeleteAccount} disabled={privacyBusy}>{privacyBusy ? "Deleting…" : "Delete my account permanently"}</button>
              </section>
              {privacyError ? <p className="privacy-error" role="alert">{privacyError}</p> : null}
            </div>
          </section>
        </div>
      )}
      {modalOpen && (
        <div className="profile-modal-backdrop" role="presentation">
          <section
            className="profile-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="profile-modal-title"
          >
            <header>
              <div>
                <p>{editingId ? "EDIT PROFILE" : "NEW PROFILE"}</p>
                <h2 id="profile-modal-title">
                  {editingId ? "Update profile" : "Add profile"}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                aria-label="Close"
              >
                ×
              </button>
            </header>
            <form onSubmit={saveProfile}>
              <label className="wide">
                <span>Name</span>
                <input
                  required
                  value={draft.name}
                  onChange={(event) =>
                    setDraft({ ...draft, name: event.target.value })
                  }
                  placeholder="e.g. Vinay Pathak"
                  maxLength={60}
                />
              </label>
              <label>
                <span>Date & time of birth</span>
                <input
                  required
                  type="datetime-local"
                  value={draft.birth_datetime}
                  onChange={(event) =>
                    setDraft({ ...draft, birth_datetime: event.target.value })
                  }
                />
              </label>
              <label>
                <span>Relationship</span>
                <select
                  value={draft.relationship}
                  onChange={(event) =>
                    setDraft({ ...draft, relationship: event.target.value })
                  }
                >
                  {relationships.map((relation) => (
                    <option key={relation}>{relation}</option>
                  ))}
                </select>
              </label>
              <label>
                <span>Marital status</span>
                <select
                  value={draft.marital_status || "unknown"}
                  onChange={(event) =>
                    setDraft({ ...draft, marital_status: event.target.value as Profile["marital_status"] })
                  }
                >
                  <option value="unknown">Not specified</option>
                  <option value="single">Single</option>
                  <option value="engaged">Engaged</option>
                  <option value="married">Married</option>
                  <option value="separated">Separated</option>
                  <option value="divorced">Divorced</option>
                  <option value="widowed">Widowed</option>
                </select>
              </label>
              <label>
                <span>Children status</span>
                <select
                  value={draft.children_status || "unknown"}
                  onChange={(event) =>
                    setDraft({ ...draft, children_status: event.target.value as Profile["children_status"] })
                  }
                >
                  <option value="unknown">Not specified</option>
                  <option value="no_children">No children</option>
                  <option value="has_children">Has children</option>
                  <option value="expecting">Expecting</option>
                </select>
              </label>
              <label className="wide">
                <span>Birth place / location</span>
                <div className="place-input">
                  <input
                    value={draft.place || ""}
                    onChange={(event) =>
                      setDraft({ ...draft, place: event.target.value })
                    }
                    placeholder="Search with Set location or type a place"
                  />
                  <button type="button" onClick={openLocation}>
                    Set location
                  </button>
                </div>
              </label>
              <label>
                <span>Latitude</span>
                <input
                  required
                  type="number"
                  step="any"
                  value={draft.latitude}
                  onChange={(event) =>
                    setDraft({ ...draft, latitude: Number(event.target.value) })
                  }
                />
              </label>
              <label>
                <span>Longitude</span>
                <input
                  required
                  type="number"
                  step="any"
                  value={draft.longitude}
                  onChange={(event) =>
                    setDraft({
                      ...draft,
                      longitude: Number(event.target.value),
                    })
                  }
                />
              </label>
              <label className="wide">
                <span>Time zone</span>
                <input
                  required
                  value={draft.timezone}
                  onChange={(event) =>
                    setDraft({ ...draft, timezone: event.target.value })
                  }
                />
              </label>
              <p className="location-help">
                Set location opens the existing city search. Selecting a city
                fills place, coordinates and time zone automatically.
              </p>
              <footer>
                <button type="button" onClick={() => setModalOpen(false)}>
                  Cancel
                </button>
                <button type="submit" disabled={profileSaving}>
                  {profileSaving ? "Saving..." : editingId ? "Save changes" : "Save profile"}
                </button>
              </footer>
            </form>
          </section>
        </div>
      )}
    </main>
  );
}
