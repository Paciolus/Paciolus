/**
 * Sprint 969 (council 2026-12-15, D-11 / D-12): every app overlay is a real
 * modal dialog — role, accessible name, Escape, focus kept inside — and the two
 * TB modals use only shades that pass 4.5:1 on the light page.
 */
import userEvent from '@testing-library/user-event'
import { ColumnMappingModal } from '@/components/mapping/ColumnMappingModal'
import { MappingToolbar } from '@/components/mapping/MappingToolbar'
import { ModalShell } from '@/components/ui/ModalShell'
import { WorkbookInspector } from '@/components/workbook/WorkbookInspector'
import type { WorkbookInfo } from '@/types/mapping'
import { render, screen, waitFor } from '@/test-utils'

jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, custom, children, ...rest }: any) =>
      <div {...rest}>{children}</div>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

const mockClearAllMappings = jest.fn()
jest.mock('@/contexts/MappingContext', () => ({
  useMappings: () => ({
    manualMappingCount: 2,
    downloadConfig: jest.fn(),
    importConfig: jest.fn(),
    clearAllMappings: mockClearAllMappings,
  }),
}))

const workbook: WorkbookInfo = {
  filename: 'tb.xlsx',
  sheet_count: 2,
  sheets: [
    { name: 'TB', row_count: 10, column_count: 3, columns: ['Account', 'Debit', 'Credit'], has_data: true },
    { name: 'Blank', row_count: 0, column_count: 0, columns: [], has_data: false },
  ],
  total_rows: 10,
  is_multi_sheet: true,
  format: 'xlsx',
  requires_sheet_selection: true,
}

const detection = {
  account_column: 'Account',
  debit_column: null,
  credit_column: 'Credit',
  account_confidence: 0.9,
  debit_confidence: 0.3,
  credit_confidence: 0.6,
  overall_confidence: 0.6,
  requires_mapping: true,
  all_columns: ['Account', 'Debit', 'Credit'],
  detection_notes: ['Debit column has low confidence'],
}

// Shades below these fail 4.5:1 for text on the light page (lint_design_tokens.py).
const ILLEGIBLE_ON_LIGHT = /\btext-(?:sage-(?:[1-5]00|50)|clay-(?:[1-4]00|50))\b/

describe('ModalShell', () => {
  it('is a named modal dialog that closes on Escape and on the backdrop', async () => {
    const user = userEvent.setup()
    const onClose = jest.fn()
    render(
      <ModalShell onClose={onClose} labelledBy="t" testId="shell">
        <h2 id="t">Title</h2>
        <button>Inside</button>
      </ModalShell>,
    )
    const dialog = screen.getByRole('dialog', { name: 'Title' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Inside' })).toHaveFocus())
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
    await user.click(screen.getByTestId('shell-backdrop'))
    expect(onClose).toHaveBeenCalledTimes(2)
  })

  it('keeps the backdrop inert when closeOnBackdrop is false', async () => {
    const user = userEvent.setup()
    const onClose = jest.fn()
    render(
      <ModalShell onClose={onClose} labelledBy="t" testId="shell" closeOnBackdrop={false}>
        <h2 id="t">Form</h2>
      </ModalShell>,
    )
    await user.click(screen.getByTestId('shell-backdrop'))
    expect(onClose).not.toHaveBeenCalled()
  })
})

describe('WorkbookInspector (D-11 / D-12)', () => {
  it('is a named dialog, closes on Escape, and its sheets are keyboard checkboxes', async () => {
    const user = userEvent.setup()
    const onClose = jest.fn()
    render(<WorkbookInspector isOpen onClose={onClose} onConfirm={jest.fn()} workbookInfo={workbook} />)

    expect(screen.getByRole('dialog', { name: 'Workbook Inspector' })).toBeInTheDocument()
    const tb = screen.getByRole('checkbox', { name: /TB/ })
    expect(tb).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByRole('checkbox', { name: /Blank/ })).toBeDisabled()

    tb.focus()
    await user.keyboard(' ')
    expect(tb).toHaveAttribute('aria-checked', 'false')
    expect(screen.getByText('0 sheets selected')).toBeInTheDocument()

    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('uses no text shade that fails on the light page', () => {
    const { container } = render(
      <WorkbookInspector isOpen onClose={jest.fn()} onConfirm={jest.fn()} workbookInfo={workbook} />,
    )
    container.querySelectorAll('[class]').forEach(el => {
      expect(el.getAttribute('class')).not.toMatch(ILLEGIBLE_ON_LIGHT)
    })
  })
})

describe('ColumnMappingModal (D-11)', () => {
  it('closes on Escape and uses no text shade that fails on the light page', async () => {
    const user = userEvent.setup()
    const onClose = jest.fn()
    const { container } = render(
      <ColumnMappingModal isOpen onClose={onClose} onConfirm={jest.fn()} columnDetection={detection} filename="tb.csv" />,
    )
    expect(screen.getByRole('dialog', { name: 'Column Mapping Required' })).toBeInTheDocument()
    // Duplicate columns bring up the uniqueness warning in clay-700.
    await user.selectOptions(screen.getByLabelText(/Debit Column/), 'Credit')
    expect(screen.getByText('Each column must be unique. Please select different columns.')).toHaveClass('text-clay-700')
    container.querySelectorAll('[class]').forEach(el => {
      expect(el.getAttribute('class')).not.toMatch(ILLEGIBLE_ON_LIGHT)
    })
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
  })
})

describe('MappingToolbar clear confirmation (D-12)', () => {
  it('is a named alert dialog that Escape dismisses without clearing', async () => {
    const user = userEvent.setup()
    render(<MappingToolbar />)
    await user.click(screen.getByRole('button', { name: /clear/i }))

    expect(screen.getByRole('alertdialog', { name: 'Clear Mappings' })).toBeInTheDocument()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(mockClearAllMappings).not.toHaveBeenCalled()
  })
})
