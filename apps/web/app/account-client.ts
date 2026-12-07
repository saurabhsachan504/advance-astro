const API = process.env.NEXT_PUBLIC_API_BASE_URL || "";

async function accountRequest(path: string, init?: RequestInit) {
  const response = await fetch(`${API}/api/v1/account${path}`, {
    ...init,
    headers: { Accept: "application/json", ...(init?.headers || {}) },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body?.detail || "Account request could not be completed.");
  }
  return response;
}

export async function downloadAccountExport(): Promise<void> {
  const response = await accountRequest("/export");
  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = `veda-account-export-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export async function deleteAccountPermanently(email: string): Promise<void> {
  await accountRequest("", {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirmation: "DELETE", email }),
  });
}
