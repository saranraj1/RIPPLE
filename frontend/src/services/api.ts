import type {
  ConfirmResponse,
  DemoSessionResponse,
  InterpretResponse,
  RippleExtractionProposal,
  TranscribeResponse,
} from "../types/api";

const USER_ID_KEY = "ripple_user_id";

export function getSavedUserId(): string {
  return localStorage.getItem(USER_ID_KEY) || "demo-arun";
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") msg = data.detail;
      else if (data?.detail?.message) msg = data.detail.message;
    } catch {
      // ignore non-json error body
    }
    const err = new Error(msg) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<{ status: string; sarvam_mode: "live" | "degraded_manual" }> {
  const res = await fetch("/api/health");
  return handleJson(res);
}

export async function startDemoSession(): Promise<DemoSessionResponse> {
  const res = await fetch("/api/session/demo", { method: "POST" });
  const data = await handleJson<DemoSessionResponse>(res);
  localStorage.setItem(USER_ID_KEY, data.user_id);
  return data;
}

export async function acceptConsent(): Promise<{ accepted: boolean; consent_sarvam_at: string }> {
  const res = await fetch("/api/consent", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ accepted: true }),
  });
  return handleJson(res);
}

export async function deleteAllData(): Promise<{ deleted: boolean }> {
  const res = await fetch("/api/me", {
    method: "DELETE",
    headers: { "X-User-Id": getSavedUserId() },
  });
  return handleJson(res);
}

export async function transcribeAudioBlob(blob: Blob, filename: string): Promise<TranscribeResponse> {
  const form = new FormData();
  form.append("file", blob, filename);
  form.append("language_code", "unknown");
  const res = await fetch("/api/voice/transcribe", {
    method: "POST",
    headers: { "X-User-Id": getSavedUserId() },
    body: form,
  });
  return handleJson(res);
}

export async function interpretText(text: string): Promise<InterpretResponse> {
  const res = await fetch("/api/interpret", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ text }),
  });
  return handleJson(res);
}

export async function confirmInterpretation(
  interpretationId: string,
  editedProposal: RippleExtractionProposal
): Promise<ConfirmResponse> {
  const res = await fetch(`/api/interpret/${interpretationId}/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ edited_proposal: editedProposal }),
  });
  return handleJson(res);
}
