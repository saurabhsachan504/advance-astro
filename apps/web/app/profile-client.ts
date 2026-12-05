export type SavedProfile = {
  id: string;
  name: string;
  relationship: string;
  birth_datetime: string;
  place?: string;
  timezone: string;
  latitude: number;
  longitude: number;
  marital_status?: "unknown" | "single" | "engaged" | "married" | "separated" | "divorced" | "widowed";
  children_status?: "unknown" | "no_children" | "has_children" | "expecting";
  updated_at: string;
};

export type ProfileInput = Omit<SavedProfile, "id" | "updated_at">;
export type LocalProfileImport = ProfileInput & { client_profile_id: string };

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "";

async function profileRequest(path: string, init?: RequestInit) {
  const response = await fetch(`${API}/api/v1/profiles${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body?.detail || "Profile request could not be completed.");
  return body;
}

export async function fetchSavedProfiles(): Promise<SavedProfile[]> {
  const body = await profileRequest("");
  return Array.isArray(body?.profiles) ? body.profiles as SavedProfile[] : [];
}

export async function createSavedProfile(input: ProfileInput): Promise<SavedProfile> {
  const body = await profileRequest("", { method: "POST", body: JSON.stringify(input) });
  return body.profile as SavedProfile;
}

export async function updateSavedProfile(id: string, input: ProfileInput): Promise<SavedProfile> {
  const body = await profileRequest(`/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(input) });
  return body.profile as SavedProfile;
}

export async function deleteSavedProfile(id: string): Promise<void> {
  await profileRequest(`/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export async function importSavedProfiles(profiles: LocalProfileImport[]): Promise<SavedProfile[]> {
  const body = await profileRequest("/import", { method: "POST", body: JSON.stringify({ profiles }) });
  return Array.isArray(body?.profiles) ? body.profiles as SavedProfile[] : [];
}
