import { controlCategories, securityControls } from '@/content/trust'

/**
 * ControlMatrix — the Trust page's security control inventory.
 *
 * Sprint 952 (Product Stage): every control is visible at once (the old
 * accordion hid them), one card per domain, each control with the reference
 * it follows in a mono chip ("—" where none applies). Data: `content/trust.ts`.
 * Styles: the `ps-trust-*` classes in `app/(marketing)/trust/trust.css`.
 */

export const CONTROL_DOMAINS = controlCategories.map(cat => ({
  ...cat,
  controls: securityControls.filter(c => c.category === cat.key),
}))

export function ControlMatrix() {
  return (
    <div className="ps-trust-inv">
      {CONTROL_DOMAINS.map(domain => (
        <section key={domain.key} className="ps-card ps-trust-dom" aria-labelledby={`domain-${domain.key}`}>
          <div className="ps-trust-dom-head">
            <h3 id={`domain-${domain.key}`} className="font-serif">
              {domain.label}
            </h3>
            <span className="font-mono">
              {domain.controls.length} {domain.controls.length === 1 ? 'control' : 'controls'}
            </span>
          </div>
          <ul>
            {domain.controls.map(control => (
              <li key={control.name} className="ps-trust-ctl">
                <h4 className="font-sans">{control.name}</h4>
                {control.standard === '—' ? (
                  <span className="ps-trust-ref ps-trust-ref-none font-mono">
                    <span aria-hidden="true">—</span>
                    <span className="sr-only">No external reference</span>
                  </span>
                ) : (
                  <code className="ps-trust-ref font-mono">{control.standard}</code>
                )}
                <p>{control.description}</p>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
