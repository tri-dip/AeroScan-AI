import type { ScanApiResponse } from "./types";

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(
  /\/$/,
  ""
);

export class ScanApiError extends Error {}

export async function scanDocument(
  documentFile: File | Blob,
  selfieFile: File | Blob,
  signal?: AbortSignal
): Promise<ScanApiResponse> {
  const formData = new FormData();
  formData.append(
    "file",
    documentFile,
    documentFile instanceof File ? documentFile.name : "document.jpg"
  );
  formData.append(
    "selfie",
    selfieFile,
    selfieFile instanceof File ? selfieFile.name : "selfie.jpg"
  );

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/scan/`, {
      method: "POST",
      body: formData,
      signal,
    });
  } catch {
    throw new ScanApiError(
      `Could not reach the analysis API at ${API_BASE_URL}. Confirm it is running.`
    );
  }

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // Non-JSON error body - fall back to the status text.
    }
    throw new ScanApiError(detail);
  }

  const result: ScanApiResponse = await response.json();
  if (!Array.isArray(result?.flags) || !Array.isArray(result.errors) || !Array.isArray(result.node_trace)) {
    throw new ScanApiError("The server returned an incomplete response.");
  }
  return result;
}

export async function checkHealth(signal: AbortSignal): Promise<boolean> {
  try {
    const response = await fetch(API_BASE_URL + "/health", { signal, cache: "no-store" });
    return response.ok && (await response.json()).status === "ok";
  } catch {
    return false;
  }
}
