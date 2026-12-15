'use client'

import { useState, Suspense } from 'react'
import { useSearchParams } from 'next/navigation'
import { apiPost } from '@/utils/apiClient'
import './contact.css'

const INQUIRY_TYPES = ['General', 'Walkthrough Request', 'Support', 'Organization'] as const

function ContactForm() {
  const searchParams = useSearchParams()
  // Sprint 906: links use ?inquiry=Support and ?inquiry_type=organization; match either, any case.
  const requestedInquiry = (searchParams.get('inquiry') || searchParams.get('inquiry_type') || '').toLowerCase()
  const preselectedInquiry = INQUIRY_TYPES.find(t => t.toLowerCase() === requestedInquiry) ?? ''

  const [form, setForm] = useState({
    name: '',
    email: '',
    company: '',
    inquiry_type: INQUIRY_TYPES.includes(preselectedInquiry as typeof INQUIRY_TYPES[number])
      ? preselectedInquiry
      : '',
    message: '',
    honeypot: '',
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [submitting, setSubmitting] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [submitError, setSubmitError] = useState('')

  function validate(): Record<string, string> {
    const errs: Record<string, string> = {}
    if (!form.name.trim()) errs.name = 'Name is required'
    if (!form.email.trim()) errs.email = 'Email is required'
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) errs.email = 'Invalid email format'
    if (!form.inquiry_type) errs.inquiry_type = 'Please select an inquiry type'
    if (!form.message.trim()) errs.message = 'Message is required'
    else if (form.message.trim().length < 10) errs.message = 'Message must be at least 10 characters'
    return errs
  }

  function handleChange(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) {
    const { name, value } = e.target
    setForm(prev => ({ ...prev, [name]: value }))
    if (errors[name]) setErrors(prev => { const next = { ...prev }; delete next[name]; return next })
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setSubmitError('')

    const validationErrors = validate()
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors)
      return
    }

    setSubmitting(true)
    try {
      const res = await apiPost('/contact/submit', null, form as Record<string, unknown>)

      if (!res.ok) {
        throw new Error(res.error || 'Failed to send message')
      }

      setSubmitted(true)
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Something went wrong. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  if (submitted) {
    return (
      <div className="ps-contact-sent" role="status">
        <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        <h3 className="font-serif">Message Sent</h3>
        <p className="ps-body-l">
          We aim to reply within 1&ndash;2 business days.
        </p>
      </div>
    )
  }

  const inputClasses = 'ps-contact-input font-sans'
  const errorClasses = 'font-sans text-sm text-clay-300'
  const invalid = (field: string) => (errors[field] ? { 'aria-invalid': true, 'aria-describedby': `${field}-error` } : {})

  return (
    <form onSubmit={handleSubmit}>
      {submitError && (
        <div className="mt-6 rounded-lg border border-clay-500/40 bg-clay-500/10 p-4" role="alert">
          <p className="font-sans text-sm text-clay-300">{submitError}</p>
        </div>
      )}

      {/* Honeypot — hidden from users, bots fill it */}
      <div className="absolute opacity-0 -z-10" aria-hidden="true">
        <label htmlFor="honeypot">Leave this empty</label>
        <input
          type="text"
          id="honeypot"
          name="honeypot"
          value={form.honeypot}
          onChange={handleChange}
          tabIndex={-1}
          autoComplete="off"
        />
      </div>

      <div className="ps-contact-grid2">
        {/* Name */}
        <div className="ps-contact-field">
          <label htmlFor="name">Name *</label>
          <input
            type="text"
            id="name"
            name="name"
            value={form.name}
            onChange={handleChange}
            className={inputClasses}
            placeholder="Your name"
            autoComplete="name"
            {...invalid('name')}
          />
          {errors.name && <p id="name-error" className={errorClasses}>{errors.name}</p>}
        </div>

        {/* Email */}
        <div className="ps-contact-field">
          <label htmlFor="email">Email *</label>
          <input
            type="email"
            id="email"
            name="email"
            value={form.email}
            onChange={handleChange}
            className={inputClasses}
            placeholder="you@company.com"
            autoComplete="email"
            {...invalid('email')}
          />
          {errors.email && <p id="email-error" className={errorClasses}>{errors.email}</p>}
        </div>
      </div>

      <div className="ps-contact-grid2">
        {/* Company */}
        <div className="ps-contact-field">
          <label htmlFor="company">Company</label>
          <input
            type="text"
            id="company"
            name="company"
            value={form.company}
            onChange={handleChange}
            className={inputClasses}
            placeholder="Your firm or organization"
            autoComplete="organization"
          />
        </div>

        {/* Inquiry Type */}
        <div className="ps-contact-field">
          <label htmlFor="inquiry_type">Inquiry Type *</label>
          <select
            id="inquiry_type"
            name="inquiry_type"
            value={form.inquiry_type}
            onChange={handleChange}
            className={inputClasses}
            {...invalid('inquiry_type')}
          >
            <option value="" disabled>Select inquiry type</option>
            {INQUIRY_TYPES.map(type => (
              <option key={type} value={type}>{type}</option>
            ))}
          </select>
          {errors.inquiry_type && <p id="inquiry_type-error" className={errorClasses}>{errors.inquiry_type}</p>}
        </div>
      </div>

      {/* Message */}
      <div className="ps-contact-field">
        <label htmlFor="message">Message *</label>
        <textarea
          id="message"
          name="message"
          value={form.message}
          onChange={handleChange}
          rows={6}
          className={inputClasses}
          placeholder="Tell us how we can help..."
          {...invalid('message')}
        />
        {errors.message && <p id="message-error" className={errorClasses}>{errors.message}</p>}
      </div>

      <button
        type="submit"
        disabled={submitting}
        className="ps-btn ps-btn-primary ps-btn-lg"
      >
        {submitting ? 'Sending...' : 'Send Message'}
      </button>
    </form>
  )
}

/** Sprint 953: the reply time is stated once, in the lead (the live wording). */
const CONTACT_LEAD =
  'Questions about pricing, platform fit, or deployment. Send a message — we aim to reply within 1–2 business days.'

export default function ContactPage() {
  return (
    <main id="main-content">
      <section className="ps-hero ps-contact">
        <div className="ps-hero-grid" aria-hidden="true" />
        <div className="ps-wrap">
          <div className="ps-contact-row">
            {/* Reach us */}
            <div>
              <span className="ps-eyebrow">Contact</span>
              <h1 className="ps-display ps-grad-text font-serif">Contact us</h1>
              <p className="ps-lead ps-contact-lead">{CONTACT_LEAD}</p>

              <dl className="ps-contact-items">
                <div>
                  <dt>General inquiries</dt>
                  <dd>
                    <a href="mailto:contact@paciolus.com" className="ps-contact-mail font-mono">
                      contact@paciolus.com
                    </a>
                  </dd>
                </div>
                <div>
                  <dt>Organization &amp; sales</dt>
                  <dd>
                    Need a walkthrough or have deployment questions?
                    <br />
                    <a href="mailto:sales@paciolus.com?subject=Organization%20Inquiry" className="ps-link">
                      Schedule a call
                    </a>
                  </dd>
                </div>
              </dl>
            </div>

            {/* The form */}
            <div className="ps-contact-formwrap">
              <div
                className="ps-glow"
                aria-hidden="true"
                style={{ width: 700, maxWidth: '140%', height: 640, left: '50%', top: '50%', transform: 'translate(-50%, -50%)' }}
              />
              <div className="ps-card ps-contact-form">
                <h2 className="font-serif">Send a message</h2>
                <Suspense fallback={
                  <div className="animate-pulse space-y-6 mt-6">
                    <div className="h-12 bg-obsidian-800 rounded-lg" />
                    <div className="h-12 bg-obsidian-800 rounded-lg" />
                    <div className="h-32 bg-obsidian-800 rounded-lg" />
                  </div>
                }>
                  <ContactForm />
                </Suspense>
              </div>
            </div>
          </div>
        </div>
      </section>
    </main>
  )
}
