import { fileTooLargeMessage, unsupportedFormatMessage } from '@/utils/fileFormats'
import { SERVER_BUSY_CODE } from '@/utils/serverBusy'

/**
 * Map an upload failure to a message that says what to do next.
 *
 * One set of copy for 413, 415, 429, 5xx and network errors, shared by the testing tools and the
 * trial balance upload, instead of "Failed to analyze file (500)".
 */
export function getActionableError(
  toolName: string,
  status: number,
  errorCode?: string,
  serverError?: string,
): string {
  if (status === 401) {
    return `Your session has expired. Please sign in again to run ${toolName}.`
  }
  if (errorCode === 'EMAIL_NOT_VERIFIED') {
    return `Email verification required. Check your inbox for a verification link, then try ${toolName} again.`
  }
  if (errorCode === 'TIER_LIMIT_EXCEEDED' && serverError) {
    return serverError
  }
  if (status === 403) {
    return `Your current plan doesn't include ${toolName}. Upgrade to unlock all diagnostic tools.`
  }
  if (status === 408) {
    return 'The upload stopped or was too slow to finish. Check your connection and try again.'
  }
  if (status === 413) {
    return fileTooLargeMessage()
  }
  if (status === 415) {
    return unsupportedFormatMessage()
  }
  if (status === 422) {
    // Column mapping / validation errors from backend — pass through
    // Name no columns here: "Account, Debit, Credit" is wrong for every testing tool.
    return serverError || `Could not process the file. Check that it has the columns ${toolName} needs (listed under the upload area) and try again.`
  }
  if (status === 429) {
    return 'Too many requests. Please wait a moment before trying again.'
  }
  if (errorCode === SERVER_BUSY_CODE && serverError) {
    // The server stayed busy through every automatic retry.
    return serverError
  }
  if (status >= 500) {
    // Say where support is and what to send.
    return "Our server encountered an issue. Please try again in a few seconds. If this persists, use Help & support in the account menu and include this message — don't attach client files."
  }
  if (status === 0) {
    return 'Unable to connect to the server. Check your internet connection and try again.'
  }
  return serverError || `Failed to run ${toolName}. Please try again.`
}
