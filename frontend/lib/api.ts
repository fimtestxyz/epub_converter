/**
 * API client for the EPUB Converter backend.
 * Base URL defaults to http://localhost:8000/api/v1
 */

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export type JobStatus = "pending" | "processing" | "done" | "failed";

export interface ConvertResponse {
  job_id: string;
  filename: string;
  status: JobStatus;
  message: string;
}

export interface StatusResponse {
  job_id: string;
  status: JobStatus;
  progress: number;
  message: string;
  created_at: string;
  updated_at: string;
  download_url: string | null;
  chapter_count: number | null;
  image_count: number | null;
  title: string | null;
  author: string | null;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

/** Upload an EPUB file and start conversion. */
export async function uploadEpub(file: File): Promise<ConvertResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/convert`, { method: "POST", body: form });
  return handleResponse<ConvertResponse>(res);
}

/** Poll the status of a conversion job. */
export async function fetchStatus(jobId: string): Promise<StatusResponse> {
  const res = await fetch(`${BASE}/status/${jobId}`);
  return handleResponse<StatusResponse>(res);
}

/** Fetch the raw Markdown text for a completed job (for preview). */
export async function fetchMarkdownPreview(jobId: string): Promise<string> {
  const res = await fetch(`${BASE}/download/${jobId}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.text();
}

/** Download URL for a completed job (direct browser download). */
export function downloadUrl(jobId: string): string {
  return `${BASE}/download/${jobId}`;
}

/** Delete / cancel a job. */
export async function deleteJob(jobId: string): Promise<void> {
  await fetch(`${BASE}/jobs/${jobId}`, { method: "DELETE" });
}
