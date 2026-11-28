import { API_BASE } from "./config";

// Generous timeouts: a sleeping free-tier backend has taken over two minutes to wake up
const GET_TIMEOUT_MS = 180_000;
const UPLOAD_TIMEOUT_MS = 210_000;

export class ApiError extends Error {
  constructor(message: string, public readonly status?: number) {
    super(message);
    this.name = "ApiError";
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let errorMessage = `HTTP error! status: ${res.status}`;
    try {
      const errorData = (await res.json()) as any;
      if (errorData.detail) {
        // FastAPI validation errors are arrays
        errorMessage = Array.isArray(errorData.detail) 
          ? errorData.detail[0].msg 
          : errorData.detail;
      } else if (errorData.error && errorData.error.message) {
        errorMessage = errorData.error.message;
      }
    } catch {
      // If it's not JSON (e.g. a proxy error page), fallback to standard status
      if (res.status === 413) errorMessage = "File too large. Maximum size is 5MB.";
    }
    throw new ApiError(errorMessage, res.status);
  }
  return (await res.json()) as T;
}

async function request<T>(endpoint: string, timeoutMs: number, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${endpoint}`, { ...init, signal: AbortSignal.timeout(timeoutMs) });
  } catch (e) {
    const timedOut = e instanceof Error && e.name === "TimeoutError";
    throw new ApiError(
      timedOut
        ? "The server took too long to respond. It may still be waking up, so please try again."
        : "Network Error: Unable to connect to the backend.",
      // 408 is not retried: after waiting this long, let the user decide
      timedOut ? 408 : undefined
    );
  }
  return handleResponse<T>(res);
}

export const apiClient = {
  get: <T>(endpoint: string) => request<T>(endpoint, GET_TIMEOUT_MS),
  postFormData: <T>(endpoint: string, formData: FormData) =>
    request<T>(endpoint, UPLOAD_TIMEOUT_MS, { method: "POST", body: formData }),
};
