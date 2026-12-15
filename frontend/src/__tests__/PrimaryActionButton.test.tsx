/**
 * Sprint 940: the main action on a tool screen stays recognisably primary.
 */
import { PrimaryActionButton } from '@/components/shared/PrimaryActionButton'
import { render, screen, fireEvent } from '@/test-utils'

describe('PrimaryActionButton', () => {
  it('is solid sage and clickable when ready', () => {
    const onClick = jest.fn()
    render(<PrimaryActionButton onClick={onClick} hint="Upload a file">Run</PrimaryActionButton>)
    const button = screen.getByRole('button', { name: 'Run' })
    expect(button).toBeEnabled()
    expect(button.className).toContain('bg-sage-700')
    expect(screen.queryByText('Upload a file')).not.toBeInTheDocument()
    fireEvent.click(button)
    expect(onClick).toHaveBeenCalledTimes(1)
  })

  it('stays sage (not grey) when not ready and explains what is missing', () => {
    render(<PrimaryActionButton disabled hint="Upload both periods to compare">Compare</PrimaryActionButton>)
    const button = screen.getByRole('button', { name: 'Compare' })
    expect(button).toBeDisabled()
    expect(button.className).toContain('border-sage-400')
    expect(button.className).not.toMatch(/obsidian|surface-card-secondary/)
    const hint = screen.getByText('Upload both periods to compare')
    expect(button).toHaveAttribute('aria-describedby', hint.id)
  })

  it('blocks clicks while busy and hides the not-ready hint', () => {
    const onClick = jest.fn()
    render(<PrimaryActionButton busy onClick={onClick} hint="Upload a file">Running</PrimaryActionButton>)
    const button = screen.getByRole('button', { name: 'Running' })
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
    expect(button.className).toContain('bg-sage-700')
    expect(screen.queryByText('Upload a file')).not.toBeInTheDocument()
  })

  it('supports submit buttons inside forms', () => {
    render(<PrimaryActionButton type="submit">Calculate</PrimaryActionButton>)
    expect(screen.getByRole('button', { name: 'Calculate' })).toHaveAttribute('type', 'submit')
  })
})
