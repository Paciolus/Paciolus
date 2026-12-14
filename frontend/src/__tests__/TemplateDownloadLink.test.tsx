/**
 * Sprint 941: "Download the Excel template" beside the upload box.
 */
import { TemplateDownloadLink, templateUrl } from '@/components/shared/TemplateDownloadLink'
import { render, screen } from '@/test-utils'

describe('TemplateDownloadLink', () => {
  it('links to the public backend template endpoint', () => {
    render(<TemplateDownloadLink templates={[{ tool: 'trial_balance' }]} />)
    const link = screen.getByRole('link', { name: /Download the Excel template/ })
    expect(link).toHaveAttribute('href', templateUrl('trial_balance'))
    expect(link.getAttribute('href')).toMatch(/\/templates\/trial_balance\.xlsx$/)
    expect(link).toHaveAttribute('download')
  })

  it('offers one link per template with its own label', () => {
    render(
      <TemplateDownloadLink
        templates={[
          { tool: 'trial_balance', label: 'Trial balance template' },
          { tool: 'ar_aging', label: 'AR sub-ledger template' },
        ]}
      />,
    )
    expect(screen.getByRole('link', { name: /Trial balance template/ }).getAttribute('href')).toMatch(/trial_balance\.xlsx$/)
    expect(screen.getByRole('link', { name: /AR sub-ledger template/ }).getAttribute('href')).toMatch(/ar_aging\.xlsx$/)
  })

  it('renders nothing without templates', () => {
    const { container } = render(<TemplateDownloadLink templates={[]} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('CSV boxes link the header-row CSV plus the Excel instructions (Sprint 942)', () => {
    render(<TemplateDownloadLink templates={[{ tool: 'sod_users', label: 'Users CSV template', format: 'csv' }]} />)
    expect(screen.getByRole('link', { name: /^Users CSV template$/ }).getAttribute('href')).toMatch(/\/templates\/sod_users\.csv$/)
    expect(screen.getByRole('link', { name: /Instructions and example/ }).getAttribute('href')).toMatch(/\/templates\/sod_users\.xlsx$/)
  })
})
