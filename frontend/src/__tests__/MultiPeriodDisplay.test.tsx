/**
 * Multi-period display rules.
 *
 * MP-4  credit-normal changes on the economic basis (Product Revenue Cr 8.2M → Cr 9.1M
 *       reads +$900.0K / +11.0%, sage, beside "Increase")
 * MP-8  an out-of-balance period gets a banner
 * MP-9  budget variances counted and coloured by favorable / unfavorable
 */
import { AccountMovementTable } from '@/components/multiPeriod/AccountMovementTable'
import { BudgetSummaryCards } from '@/components/multiPeriod/BudgetSummaryCards'
import { CombinedAccountsNotice } from '@/components/multiPeriod/CombinedAccountsNotice'
import { PeriodBalanceBanner } from '@/components/multiPeriod/PeriodBalanceBanner'
import type { AccountMovement, MovementSummaryResponse } from '@/hooks'
import { render, screen } from '@/test-utils'

const productRevenue: AccountMovement = {
  account_name: 'Product Revenue',
  account_type: 'revenue',
  prior_balance: -8_200_000,
  current_balance: -9_100_000,
  change_amount: -900_000,
  change_percent: -10.975609756097562,
  display_change_amount: 900_000,
  display_change_percent: 10.975609756097562,
  is_credit_normal: true,
  movement_type: 'increase',
  significance: 'material',
  lead_sheet: 'L',
  lead_sheet_name: 'Revenue',
  lead_sheet_category: 'Revenue',
  is_dormant: false,
  budget_variance: {
    budget_balance: -9_500_000,
    variance_amount: 400_000,
    variance_percent: 4.2,
    variance_significance: 'material',
    variance_direction: 'unfavorable',
  },
}

const noFilter = { type: 'all', significance: 'all', search: '' }

describe('AccountMovementTable (MP-4, MP-9)', () => {
  it('shows a credit-normal increase as a positive change in sage', () => {
    render(<AccountMovementTable movements={[productRevenue]} filter={noFilter} hasBudget={false} />)
    const change = screen.getByText('+$900.0K')
    expect(change.className).toContain('text-sage-700')
    expect(screen.getByText('+11.0%').className).toContain('text-sage-700')
    expect(screen.getByText('Increase')).toBeInTheDocument()
    expect(screen.getByText('$8200.0K Cr')).toBeInTheDocument()
    expect(screen.queryByText('-$900.0K')).not.toBeInTheDocument()
  })

  it('colours revenue under budget as unfavorable (clay), not by its raw sign', () => {
    render(<AccountMovementTable movements={[productRevenue]} filter={noFilter} hasBudget />)
    expect(screen.getByText('+$400.0K').className).toContain('text-clay-700')
  })

  it('falls back to the raw change when the response has no display fields', () => {
    const legacy = { ...productRevenue, display_change_amount: undefined, display_change_percent: undefined }
    render(<AccountMovementTable movements={[legacy]} filter={noFilter} hasBudget={false} />)
    expect(screen.getByText('-$900.0K')).toBeInTheDocument()
  })
})

describe('BudgetSummaryCards (MP-9, MP-3)', () => {
  const comparison = {
    current_label: 'FY2025',
    budget_label: 'Budget FY2025',
    accounts_favorable: 12,
    accounts_unfavorable: 19,
    accounts_on_budget: 3,
    accounts_over_budget: 18,
    accounts_under_budget: 13,
    accounts_budget_neutral: 77,
    budget_only_accounts: ['Sponsorships'],
  } as unknown as MovementSummaryResponse

  it('counts by direction and leaves balance-sheet accounts out', () => {
    render(<BudgetSummaryCards comparison={comparison} />)
    expect(screen.getByText('Favorable')).toBeInTheDocument()
    expect(screen.getByText('12').className).toContain('text-sage-700')
    expect(screen.getByText('19').className).toContain('text-clay-700')
    expect(screen.getByText(/77 balance sheet accounts with a budget are not counted/)).toBeInTheDocument()
    expect(screen.getByText(/1 budget line with no actuals in either period/)).toBeInTheDocument()
    expect(screen.queryByText('Over Budget')).not.toBeInTheDocument()
  })
})

describe('PeriodBalanceBanner (MP-8)', () => {
  it('names the out-of-balance period and the difference', () => {
    render(
      <PeriodBalanceBanner
        periods={[
          { period: 'prior', label: 'FY2024', total_debits: 100, total_credits: 100, difference: 0, balanced: true },
          {
            period: 'current',
            label: 'FY2025',
            total_debits: 19_972_537.5,
            total_credits: 19_925_287.5,
            difference: 47_250,
            balanced: false,
          },
        ]}
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('FY2025')
    expect(screen.getByRole('alert')).toHaveTextContent('$47,250.00')
    expect(screen.getByRole('alert')).not.toHaveTextContent('FY2024')
  })

  it('renders nothing when every period balances', () => {
    const { container } = render(
      <PeriodBalanceBanner
        periods={[{ period: 'prior', label: 'FY2024', total_debits: 1, total_credits: 1, difference: 0, balanced: true }]}
      />,
    )
    expect(container).toBeEmptyDOMElement()
  })
})

describe('CombinedAccountsNotice', () => {
  const labels = { prior_label: 'FY1', current_label: 'FY2', budget_label: 'Plan' }

  it('names the lines that were added together, with their file', () => {
    render(
      <CombinedAccountsNotice
        comparison={{
          ...labels,
          duplicate_account_warnings: [
            { period: 'current', original_accounts: ['RENT EXPENSE', 'Rent Expense'], line_count: 2 },
            { period: 'budget', original_accounts: ['Postage'], line_count: 3 },
          ],
        }}
      />,
    )
    expect(screen.getByText('FY2: RENT EXPENSE, Rent Expense (2 lines)')).toBeInTheDocument()
    expect(screen.getByText('Plan: Postage (3 lines)')).toBeInTheDocument()
  })

  it('shows nothing when no lines were added together', () => {
    render(<CombinedAccountsNotice comparison={{ ...labels, duplicate_account_warnings: [] }} />)
    expect(screen.queryByRole('region', { name: 'Combined accounts' })).not.toBeInTheDocument()
  })
})
