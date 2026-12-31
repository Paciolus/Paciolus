/**
 * The adjustment list: a listed item with no usual direction is not computed until the user chooses one.
 */
import { BookToTaxForm } from '@/components/bookToTax/BookToTaxForm'
import type { StandardAdjustment } from '@/types/bookToTax'
import { fireEvent, render, screen } from '@/test-utils'

const CATALOG: StandardAdjustment[] = [
  { code: 'fines_penalties', description: 'Fines and penalties', difference_type: 'permanent', typical_direction: 'add' },
  {
    code: 'prepaid_expenses',
    description: 'Prepaid expenses timing',
    difference_type: 'temporary',
    typical_direction: null,
    direction_note: 'Subtract when tax deducts first; add when it reverses.',
  },
]

function setup() {
  const onAnalyze = jest.fn()
  render(<BookToTaxForm onAnalyze={onAnalyze} onExport={jest.fn()} loading={false} standardAdjustments={CATALOG} />)
  fireEvent.change(screen.getByLabelText('Book pretax income'), { target: { value: '500000' } })
  fireEvent.change(screen.getByLabelText('Total assets'), { target: { value: '1000000' } })
  fireEvent.change(screen.getByPlaceholderText('0.00'), { target: { value: '10000' } })
  return { onAnalyze, compute: () => fireEvent.click(screen.getByRole('button', { name: /Compute M-1/ })) }
}

describe('BookToTaxForm', () => {
  it('asks for the direction of prepaid expenses, with the note that explains it', () => {
    const { onAnalyze, compute } = setup()
    fireEvent.change(screen.getByLabelText('Standard'), { target: { value: 'prepaid_expenses' } })

    expect(screen.getByLabelText('Direction')).toHaveValue('')
    expect(screen.getByText(/Subtract when tax deducts first/)).toBeInTheDocument()
    compute()
    expect(onAnalyze).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('Direction'), { target: { value: 'subtract' } })
    compute()
    expect(onAnalyze.mock.calls[0][0].adjustments).toEqual([
      expect.objectContaining({ code: 'prepaid_expenses', direction: 'subtract', difference_type: 'temporary' }),
    ])
  })

  it('fills in the usual direction of an item that has one', () => {
    const { onAnalyze, compute } = setup()
    fireEvent.change(screen.getByLabelText('Standard'), { target: { value: 'fines_penalties' } })
    compute()
    expect(onAnalyze.mock.calls[0][0].adjustments[0].direction).toBe('add')
  })
})
