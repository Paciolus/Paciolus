/**
 * Admin Dashboard Types — Sprint 545a
 *
 * Interfaces for the team admin dashboard (Professional+ tier).
 */

export interface AdminOverview {
  total_members: number
  /** The firm's metered uploads in the current allowance period. */
  uploads_this_period: number
  /** The plan's allowance for the period; 0 means unlimited. */
  uploads_limit: number
  active_members_30d: number
  tool_usage: Record<string, number>
  organization_name: string
}

export interface TeamActivity {
  id: number
  member_email: string
  tool_name: string
  timestamp: string
  record_count: number
}

export interface MemberUsage {
  user_id: number
  /** The member's name, or their email if they have no name. */
  user_name: string
  /** Recorded runs in the allowance period, failed ones included (not the metered unit). */
  analyses_run: number
  /** Display label of the tool the member ran most. */
  top_tool: string | null
  last_active: string | null
}
