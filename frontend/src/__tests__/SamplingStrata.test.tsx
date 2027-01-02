/**
 * A stratified sample keeps its strata from the design to the evaluation result: the panel carries
 * (or asks for) the threshold and the high-value total, and the result shows each stratum.
 */
import { SamplingEvaluationPanel } from '@/components/statisticalSampling/SamplingEvaluationPanel'
import { SamplingResultCard } from '@/components/statisticalSampling/SamplingResultCard'
import type { SamplingDesignResult, SamplingEvaluationResult } from '@/types/statisticalSampling'
import { fireEvent, render, screen, waitFor, within } from '@/test-utils'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({ user: { is_verified: true }, isAuthenticated: true, isLoading: false, token: 't' })),
}))
jest.mock('@/utils/apiClient', () => ({
  apiGet: jest.fn(() => Promise.resolve({ ok: false })),
  apiPost: jest.fn(),
  apiFetch: jest.fn(),
}))
jest.mock('@/utils/telemetry', () => ({ trackEvent: jest.fn() }))
jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

const DESIGN: SamplingDesignResult = {
  method: 'random',
  confidence_level: 0.95,
  confidence_factor: 3,
  tolerable_misstatement: 60000,
  expected_misstatement: 0,
  population_size: 1009,
  population_value: 1000000,
  sampling_interval: null,
  calculated_sample_size: 100,
  actual_sample_size: 109,
  high_value_count: 9,
  high_value_total: 900000,
  remainder_count: 1000,
  remainder_sample_size: 100,
  selected_items: [],
  random_start: null,
  strata_summary: [],
  stratification_threshold: 50000,
}

async function submit(design: SamplingDesignResult | null, fill: Record<string, string> = {}) {
  const onRun = jest.fn(() => Promise.resolve())
  const { container } = render(
    <SamplingEvaluationPanel status="idle" error="" designResult={design} onRun={onRun} isVerified />,
  )
  for (const [label, value] of Object.entries(fill)) {
    fireEvent.change(screen.getByLabelText(new RegExp(label)), { target: { value } })
  }
  fireEvent.change(container.querySelector('input[type="file"]')!, { target: { files: [new File(['a'], 'sample.csv')] } })
  await screen.findByText('sample.csv')
  fireEvent.click(screen.getByRole('button', { name: 'Evaluate Sample' }))
  return onRun
}

describe('the evaluation of a stratified sample', () => {
  it('takes the threshold and the high-value total from the design', async () => {
    const onRun = await submit(DESIGN)
    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      expect.any(File),
      expect.objectContaining({ stratification_threshold: 50000, high_value_total: 900000 }),
    ))
  })

  it('sends no strata for a design without a threshold', async () => {
    const onRun = await submit({ ...DESIGN, stratification_threshold: null, high_value_total: 0 })
    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      expect.any(File),
      expect.objectContaining({ stratification_threshold: null, high_value_total: null }),
    ))
  })

  it('asks for the high-value total when only a threshold is entered', async () => {
    const onRun = await submit(null, {
      'Population Value': '1000000', 'Sample Size': '109', 'Tolerable Misstatement': '60000', 'Stratification Threshold': '50000',
    })
    expect(await screen.findByText(/enter both the threshold and the high-value total/)).toBeInTheDocument()
    expect(onRun).not.toHaveBeenCalled()
  })
})

const RESULT: SamplingEvaluationResult = {
  method: 'random',
  confidence_level: 0.95,
  tolerable_misstatement: 60000,
  expected_misstatement: 0,
  population_value: 1000000,
  sample_size: 109,
  sample_value: 910000,
  errors_found: 80,
  total_misstatement: 6400,
  projected_misstatement: 64000,
  basic_precision: 3000,
  incremental_allowance: 19200,
  upper_error_limit: 86200,
  conclusion: 'fail',
  conclusion_detail: '',
  errors: [],
  taintings_ranked: [],
}
const stratum = (key: 'high_value' | 'remainder', values: number[]) => ({
  stratum: key,
  population_value: values[0]!,
  items_evaluated: values[1]!,
  sample_value: values[2]!,
  errors_found: values[3]!,
  overstatement_found: values[4]!,
  understatement_found: 0,
  overstatement_projected: values[5]!,
  understatement_projected: 0,
})

describe('the evaluation result', () => {
  it('shows what was tested, found and projected in each stratum', () => {
    render(
      <SamplingResultCard
        result={{
          ...RESULT,
          stratification_threshold: 50000,
          strata: [
            stratum('high_value', [900000, 9, 900000, 0, 0, 0]),
            stratum('remainder', [100000, 100, 10000, 80, 6400, 64000]),
          ],
        }}
        onExportMemo={jest.fn()}
        exporting={false}
      />,
    )
    const remainder = within(screen.getByRole('row', { name: /Remainder \(sampled\)/ }))
    expect(remainder.getByText('$6,400.00')).toBeInTheDocument()
    expect(remainder.getByText('$64,000.00')).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /High value \(all tested\) \$900,000\.00/ })).toBeInTheDocument()
  })

  it('has no strata table for a sample that was not stratified', () => {
    render(<SamplingResultCard result={RESULT} onExportMemo={jest.fn()} exporting={false} />)
    expect(screen.queryByRole('table', { name: 'Results by stratum' })).not.toBeInTheDocument()
  })

  it('shows the warning about items without a readable audited amount', () => {
    render(
      <SamplingResultCard
        result={{ ...RESULT, missing_audited_warning: '20 of 109 evaluated items were missing audited amounts.' }}
        onExportMemo={jest.fn()}
        exporting={false}
      />,
    )
    expect(screen.getByRole('status')).toHaveTextContent('20 of 109')
  })
})

describe('a sample evaluated in a later session', () => {
  const FIGURES = { 'Population Value': '200000', 'Sample Size': '50', 'Tolerable Misstatement': '25000' }

  it('takes the interval the sample was selected with', async () => {
    const onRun = await submit(null, { ...FIGURES, 'Sampling Interval': '4000' })
    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      expect.any(File),
      expect.objectContaining({ method: 'mus', sampling_interval: 4000 }),
    ))
  })

  it('asks for the interval of a monetary unit sample', async () => {
    const onRun = await submit(null, FIGURES)
    expect(await screen.findByRole('alert')).toHaveTextContent('Enter the sampling interval the sample was selected with.')
    expect(onRun).not.toHaveBeenCalled()
  })

  it('can be a simple random sample, which has no interval', async () => {
    const onRun = await submit(null, { ...FIGURES, 'How the Sample Was Selected': 'random' })
    expect(screen.queryByLabelText(/Sampling Interval/)).not.toBeInTheDocument()
    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      expect.any(File),
      expect.objectContaining({ method: 'random' }),
    ))
  })
})
