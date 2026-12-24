/**
 * File/blob download transport adapter.
 *
 * Owns: blob download with retry, browser download trigger.
 * Uses auth middleware for header injection, transport for error helpers.
 */

import { injectAuthHeaders, CSRF_METHODS, getCsrfToken, renewSessionAfter401 } from '@/utils/authMiddleware'
import { DOWNLOAD_TIMEOUT } from '@/utils/constants'
import { MAX_BUSY_RETRIES, busyRetrySeconds, isServerBusyBody, readBusyBody, waitForBusyServer } from '@/utils/serverBusy'
import { tierLimitFromBody } from '@/utils/tierLimit'
import type { ApiRequestOptions } from '@/utils/transport'
import {
  isRetryableError,
  parseApiError,
  getStatusMessage,
  codedErrorMessage,
  buildUrl,
  BASE_RETRY_DELAY,
  IDEMPOTENT_METHODS,
  MAX_RETRIES,
} from '@/utils/transport'
import { markResultsExported } from '@/lib/unexportedResults'

/** Sprint 1038: the signed header the server puts on every export it builds for a signed-in user. */
export const EXPORT_TOKEN_HEADER = 'X-Paciolus-Export-Token'

export interface ApiDownloadResult {
  blob?: Blob
  filename?: string
  error?: string
  ok: boolean
  /**
   * Sprint 1038 (pre-launch order 36A): the export token from the response, when present.
   * Share creation needs it to prove the bytes are this export. Kept in memory only:
   * never written to browser storage, a log line or a URL.
   */
  exportToken?: string
}

/**
 * Download a file from an API endpoint.
 */
export async function apiDownload(
  endpoint: string,
  token: string | null,
  options: ApiRequestOptions = {}
): Promise<ApiDownloadResult> {
  const {
    method = 'GET',
    body,
    headers: customHeaders = {},
    timeout = DOWNLOAD_TIMEOUT,
    retries = IDEMPOTENT_METHODS.has(options.method ?? 'GET') ? MAX_RETRIES : 0,
    idempotencyKey,
  } = options;

  const headers: Record<string, string> = {
    ...customHeaders,
  };

  injectAuthHeaders(headers, token, method, idempotencyKey);

  let requestBody: string | FormData | undefined;
  if (options.jsonBody !== undefined) {
    headers['Content-Type'] = 'application/json';
    requestBody = options.jsonBody;
  } else if (body) {
    if (body instanceof FormData) {
      requestBody = body;
    } else {
      headers['Content-Type'] = 'application/json';
      requestBody = JSON.stringify(body);
    }
  }

  const url = buildUrl(endpoint);

  let lastError: string | undefined;
  let renewed = false;
  let busyRetries = 0;

  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), timeout);

      const response = await fetch(url, {
        method,
        headers,
        body: requestBody,
        signal: controller.signal,
        credentials: 'include',
      });

      clearTimeout(timeoutId);

      // Sprint 919: an expired access cookie (15 minutes) renews the session
      // once and repeats this attempt, as apiFetch does.
      if (response.status === 401 && !renewed) {
        renewed = true;
        if (await renewSessionAfter401()) {
          const csrf = getCsrfToken();
          if (csrf && CSRF_METHODS.has(method)) headers['X-CSRF-Token'] = csrf;
          attempt--;
          continue;
        }
      }

      // Sprint 1013: the worker is finishing another large analysis or export. Wait the
      // stated delay and send the same request again; it doesn't count as a failed attempt.
      if (response.status === 503 && busyRetries < MAX_BUSY_RETRIES) {
        const busyBody = await readBusyBody(response);
        if (isServerBusyBody(response.status, busyBody)) {
          busyRetries++;
          await waitForBusyServer(busyRetrySeconds(response, busyBody));
          attempt--;
          continue;
        }
      }

      if (!response.ok) {
        // Sprint 860: a coded refusal (e.g. TAX_YEAR_NOT_SIGNED_OFF) keeps its
        // mapped message; anything else stays the generic status text.
        let coded: string | null = null;
        try {
          const body: unknown = await response.json();
          coded = body && typeof body === 'object' && 'detail' in body
            ? codedErrorMessage((body as { detail: unknown }).detail)
            : null;
        } catch {
          coded = null;
        }
        lastError = coded ?? getStatusMessage(response.status);

        // Sprint 903 (A8): a Free user's export reads as the plan limit it is.
        if (response.status === 403) {
          const body = await response.json().catch(() => null);
          const tierLimit = tierLimitFromBody(body);
          if (tierLimit) return { error: tierLimit.message, ok: false };
        }

        if (!isRetryableError(response.status)) {
          return { error: lastError, ok: false };
        }

        if (attempt < retries) {
          const delay = BASE_RETRY_DELAY * Math.pow(2, attempt);
          await new Promise(resolve => setTimeout(resolve, delay));
          continue;
        }

        return { error: lastError, ok: false };
      }

      let filename: string | undefined;
      const contentDisposition = response.headers.get('Content-Disposition');
      if (contentDisposition) {
        const match = contentDisposition.match(/filename="?([^";\n]+)"?/);
        if (match) {
          filename = match[1];
        }
      }

      const exportToken = response.headers.get(EXPORT_TOKEN_HEADER);
      const blob = await response.blob();
      return exportToken ? { blob, filename, ok: true, exportToken } : { blob, filename, ok: true };
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') {
        lastError = 'Download timed out';
      } else {
        lastError = parseApiError(err, 'Download failed');
      }

      if (attempt < retries) {
        const delay = BASE_RETRY_DELAY * Math.pow(2, attempt);
        await new Promise(resolve => setTimeout(resolve, delay));
        continue;
      }
    }
  }

  return { error: lastError, ok: false };
}

/**
 * Trigger a browser download for a blob.
 * Also clears the unexported-results guard (Sprint 910): what is on screen has been saved.
 */
export function downloadBlob(blob: Blob, filename: string): void {
  markResultsExported();
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.style.display = 'none';

  document.body.appendChild(link);
  link.click();

  setTimeout(() => {
    document.body.removeChild(link);
    window.URL.revokeObjectURL(url);
  }, 100);
}
