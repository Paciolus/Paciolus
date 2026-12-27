/**
 * Segregation of Duties — Sprint 689b.
 *
 * Shapes mirror backend/routes/sod.py Pydantic schemas and
 * backend/sod_engine.py dataclasses.
 */

import type { MethodologyRecord } from './testingShared'

export type SODSeverity = 'high' | 'medium' | 'low'
export type SODRiskTier = 'high' | 'moderate' | 'low'

export interface SODUserAssignment {
  user_id: string
  user_name: string
  role_codes: string[]
}

export interface SODRolePermission {
  role_code: string
  permissions: string[]
}

export interface SODCustomRule {
  code: string
  title: string
  severity: SODSeverity
  permissions_required: string[]
  permissions_alternate: string[]
  mitigation: string
  rationale: string
}

export interface SODAnalysisRequest {
  user_assignments: SODUserAssignment[]
  role_permissions: SODRolePermission[]
  extra_rules?: SODCustomRule[]
}

export interface SODConflict {
  user_id: string
  user_name: string
  rule_code: string
  rule_title: string
  severity: SODSeverity
  triggering_permissions: string[]
  triggering_roles: string[]
  mitigation: string
  rationale: string
}

export interface SODUserSummary {
  user_id: string
  user_name: string
  conflict_count: number
  high_severity_count: number
  medium_severity_count: number
  low_severity_count: number
  risk_score: number
  risk_tier: SODRiskTier
  /**
   * Why the tier differs from the score band (Sprint 833) — e.g. a single
   * HIGH-severity conflict tiers the user high regardless of score. Null when
   * the tier is simply the score band.
   */
  risk_tier_reason?: string | null
}

export interface SODAnalysisResponse {
  conflicts: SODConflict[]
  user_summaries: SODUserSummary[]
  rules_evaluated: number
  users_evaluated: number
  users_with_conflicts: number
  high_risk_users: number
  /** Permissions in the uploaded matrix that no rule references (Sprint 827). */
  unmatched_permissions?: string[]
  /** Order 22: what this run applied. */
  methodology?: MethodologyRecord | null
}

export interface SODRule {
  code: string
  title: string
  severity: SODSeverity
  permissions_required: string[]
  permissions_alternate: string[]
  mitigation: string
  rationale: string
}

export interface SODRulesResponse {
  rules: SODRule[]
}
