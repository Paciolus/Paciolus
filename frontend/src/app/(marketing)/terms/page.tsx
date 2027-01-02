import { Fragment } from 'react'
import Link from 'next/link'
import { LegalLayout } from '@/components/marketing/legal'
import { scrollRegion } from '@/utils/scrollRegion'
import { TERMS_SECTIONS } from './sections'

/**
 * Terms of Service. They are shown in the shared legal layout. Their text changes only through
 * counsel. The title, the effective-date line and the opening notice are the document's own lines,
 * passed to the layout. The Terms have no summary lines, so there is no "In brief" box, and no
 * version number to show.
 */

export default function TermsPage() {
  return (
    <main id="main-content" className="ps-legal">
    <LegalLayout
      href="/terms"
      title="Terms of Service"
      meta={[<Fragment key="effective"><b>Effective Date:</b> January 2, 2027</Fragment>]}
      preamble={
        <div className="ps-legal-note">
          <p>
            This is a legal agreement between you and Paciolus LLC. Please read it carefully.
          </p>
        </div>
      }
      toc={TERMS_SECTIONS}
    >
      {/* Section 1: Service Description */}
      <section id="section-1" className="ps-legal-section">
        <h2>
          1. Service Description
        </h2>

        <h3>
          1.1 What Paciolus Provides
        </h3>
        <p>
          Paciolus is diagnostic software for professional accountants, auditors and financial analysts. Our service includes:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Eighteen diagnostic tools for trial balances, ledgers and registers, accepting the file formats listed on our pricing page</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Automated account classification and anomaly detection</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Materiality threshold configuration</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Diagnostic summary reports (PDF/Excel exports)</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Client metadata management</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Activity history tracking (aggregate summaries only)</span>
          </li>
        </ul>

        <h3>
          1.2 What Paciolus Does NOT Provide
        </h3>
        <div className="ps-legal-note">
          <p className="ps-legal-strong">CRITICAL: Paciolus does NOT provide:</p>
          <ul className="ps-legal-icons">
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Accounting services</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Audit services or audit opinions</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Tax advice or preparation</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Financial advisory services</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Assurance or attestation services</span>
            </li>
          </ul>
        </div>

        <h3>
          1.3 Professional Judgment Required
        </h3>
        <div className="ps-legal-note">
          <p>
            All outputs from Paciolus are diagnostic indicators, not conclusions. Users must apply professional judgment, perform independent verification, and comply with all applicable professional standards. Paciolus does not replace audit procedures, substantive testing, or professional skepticism.
          </p>
        </div>
      </section>

      {/* Section 2: Eligibility */}
      <section id="section-2" className="ps-legal-section">
        <h2>
          2. Eligibility
        </h2>
        <p>
          To use Paciolus, you must:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Be at least 18 years of age</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Be a professional accountant, auditor, financial analyst, or similar role (CPA, CA, ACCA, or equivalent credential preferred)</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Have the legal capacity to enter into binding agreements</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Not be prohibited from using the service under applicable laws</span>
          </li>
        </ul>
      </section>

      {/* Section 3: Account Registration */}
      <section id="section-3" className="ps-legal-section">
        <h2>
          3. Account Registration
        </h2>
        <p>
          When you create a Paciolus account:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You must provide accurate, complete, and current information</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You are limited to one account per person</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You are responsible for maintaining the confidentiality of your password</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You accept responsibility for all activity under your account</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You must notify us immediately of any unauthorized access</span>
          </li>
        </ul>
      </section>

      {/* Section 4: Acceptable Use */}
      <section id="section-4" className="ps-legal-section">
        <h2>
          4. Acceptable Use
        </h2>

        <h3>
          4.1 Permitted Uses
        </h3>
        <p>
          You may use Paciolus for:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Professional financial analysis and diagnostic purposes</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Internal quality control and review procedures</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Educational and training purposes within your organization</span>
          </li>
        </ul>

        <h3>
          4.2 Prohibited Uses
        </h3>
        <p>
          You may NOT:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>Use the service for any illegal purpose or in violation of professional standards</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>Upload data you do not have permission to analyze</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>Reverse engineer, decompile, or attempt to derive source code from the platform</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>Engage in excessive automated queries, stress testing, or denial-of-service attacks</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>Resell, sublicense, or redistribute Paciolus outputs as a standalone service</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>Share your account credentials with others</span>
          </li>
        </ul>
      </section>

      {/* Section 5: How We Handle Your Data (counsel reviews the wording) */}
      <section id="section-5" className="ps-legal-section">
        <h2>
          5. How We Handle Your Data
        </h2>
        <div className="ps-legal-note">
          <p className="ps-legal-strong">
            Your uploaded files are processed in memory and not kept after analysis.
          </p>
          <p>
            We do store your account, your client list, a summary of each analysis and anything you enter in an engagement, as described below and in our <Link href="/privacy">Privacy Policy</Link>.
          </p>
        </div>
        <h3>
          5.1 Processing an Upload
        </h3>
        <p>
          When you upload a file:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>The file is held in server memory for the duration of the request and is not written to disk</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Analysis results are returned to your browser</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>The uploaded file and the line-level rows in it are then released from memory and not kept</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>If you previewed the file first, its contents are held in memory for up to 10 minutes so the tool can reuse them, then released</span>
          </li>
        </ul>
        <h3>
          5.2 What We Store
        </h3>
        <p>
          Paciolus stores:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your account details (name, email, hashed password)</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Client metadata (company names, industry classifications, fiscal year-ends)</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Practice configuration settings (materiality thresholds, testing thresholds, preferences)</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>A summary of each analysis: category totals, ratios, row counts, total debits and credits, the materiality used, anomaly counts, the first characters of the filename and a hash of it</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>The names of accounts a tool flagged (without amounts or entry details)</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Anything you enter in an engagement, including materiality, follow-up items, intercompany mappings, analytical expectations (expected and actual values) and uncorrected misstatements (account, debit or credit, amount). Deleting an entry or a client archives it: it is hidden but still stored until you delete your account</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Reports you choose to share by link, stored encrypted with our storage provider for up to 48 hours and then deleted</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>A daily backup of the stored data above (not shared reports), kept as 30 daily and 3 monthly copies; data leaves the backups within 90 days after it is deleted</span>
          </li>
        </ul>
        <h3>
          5.3 What We Do Not Store
        </h3>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>Uploaded files, or copies of them</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>The line-level rows in your uploads: individual account balances, journal entries, invoices, payments or payroll records (the one exception: the rates in a currency rate table you load are kept so the conversion can be re-run, usable for 2 hours and then deleted within 30 minutes)</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
            <span>The detail behind a flag (the specific entries and amounts), beyond the flagged account names above</span>
          </li>
        </ul>
        <h3>
          5.4 What This Means for You
        </h3>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your saved history holds summaries, not your files; to re-run a test you upload the file again</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Line-level detail lives in the reports you export, so download the reports you need for your workpapers</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Because we keep summaries and engagement entries, they are covered by our security measures and the deletion rights in our Privacy Policy</span>
          </li>
        </ul>
      </section>

      {/* Section 6: Intellectual Property */}
      <section id="section-6" className="ps-legal-section">
        <h2>
          6. Intellectual Property
        </h2>
        <p>
          Paciolus LLC retains all rights, title, and interest in:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>The Paciolus platform, software, and algorithms</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Trademarks, logos, and branding</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>All diagnostic methodologies and classification logic</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Report templates and export formats</span>
          </li>
        </ul>
        <p>
          You retain all rights to your own data (client metadata, trial balances you upload, etc.).
        </p>
      </section>

      {/* Section 7: User Content */}
      <section id="section-7" className="ps-legal-section">
        <h2>
          7. User Content
        </h2>
        <p>
          You own all content you create in Paciolus, including:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Follow-up item narratives and documentation</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Client metadata and customizations</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Practice configuration settings</span>
          </li>
        </ul>
        <p>
          By using Paciolus, you grant us a limited, non-exclusive license to:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Display and process your content to provide the service</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Make backups and maintain system integrity</span>
          </li>
        </ul>
        <p>
          This license ends when you delete your account or terminate service.
        </p>
      </section>

      {/* Section 8: Fees and Payment */}
      <section id="section-8" className="ps-legal-section">
        <h2>
          8. Fees and Payment
        </h2>

        <h3>
          8.1 Subscription Tiers
        </h3>
        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Tier</th>
              <th>Price</th>
              <th>Features</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Free</td>
              <td className="ps-legal-num">$0</td>
              <td>Basic ratio analysis, limited diagnostics (10/mo, 3 clients)</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Solo</td>
              <td className="ps-legal-num">$100/mo or $1,000/yr</td>
              <td>All 18 tools, PDF/Excel/CSV export, 100 uploads/mo, unlimited clients</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Professional</td>
              <td className="ps-legal-num">$500/mo or $5,000/yr</td>
              <td>All 18 tools, all exports, 500 uploads/mo, unlimited clients, 7 seats included (up to 20), admin dashboard</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Enterprise</td>
              <td className="ps-legal-num">$1,000/mo or $10,000/yr</td>
              <td>All 18 tools, all exports, unlimited uploads/clients, 20 seats included (up to 100), custom PDF branding</td>
            </tr>
          </tbody>
        </table>
        </div>

        <h3>
          8.2 Payment Terms
        </h3>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Payments are processed through Stripe</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Subscriptions auto-renew unless cancelled</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You may cancel at any time with no penalty</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>When you cancel, your paid plan stays on until the end of the period you have paid for; your account then continues on the Free plan</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Price changes require 30 days advance notice</span>
          </li>
        </ul>

        <h3>
          8.3 Refund Policy
        </h3>
        <p>
          We offer a 30-day money-back guarantee for first-time paid subscribers (Solo, Professional or Enterprise). Refunds are issued manually. To request a refund, contact{' '}
          <Link href="mailto:support@paciolus.com">
            support@paciolus.com
          </Link>
          .
        </p>
      </section>

      {/* Section 9: Disclaimer of Warranties */}
      <section id="section-9" className="ps-legal-section">
        <h2>
          9. Disclaimer of Warranties
        </h2>
        <div className="ps-legal-note">
          <p className="ps-legal-caps">
            Important Legal Disclaimer
          </p>
          <p>
            PACIOLUS IS PROVIDED "AS IS" AND "AS AVAILABLE" WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO:
          </p>
          <ul className="ps-legal-icons">
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Warranties of merchantability or fitness for a particular purpose</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Warranties that the service will be uninterrupted, error-free, or secure</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Warranties that diagnostic outputs are complete, accurate, or suitable for use as audit evidence</span>
            </li>
          </ul>
          <p>
            WE DO NOT WARRANT THAT:
          </p>
          <ul className="ps-legal-icons">
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Paciolus will detect all anomalies, errors, or fraud in financial data</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Outputs are suitable as a substitute for professional audit procedures</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Use of Paciolus will satisfy any regulatory or professional standard requirements</span>
            </li>
          </ul>
          <p className="ps-legal-strong">
            YOU ARE SOLELY RESPONSIBLE FOR VERIFYING ALL OUTPUTS AND EXERCISING PROFESSIONAL JUDGMENT.
          </p>
        </div>
      </section>

      {/* Section 10: Limitation of Liability */}
      <section id="section-10" className="ps-legal-section">
        <h2>
          10. Limitation of Liability
        </h2>
        <div className="ps-legal-note">
          <p className="ps-legal-caps">
            Critical Liability Cap
          </p>
          <p>
            TO THE MAXIMUM EXTENT PERMITTED BY LAW, PACIOLUS LLC'S TOTAL LIABILITY TO YOU FOR ALL CLAIMS ARISING FROM OR RELATED TO THE SERVICE IS LIMITED TO THE AMOUNT YOU PAID US IN THE 12 MONTHS PRECEDING THE CLAIM (OR $100 IF YOU ARE ON THE FREE TIER).
          </p>
          <p>
            IN NO EVENT WILL PACIOLUS BE LIABLE FOR:
          </p>
          <ul className="ps-legal-icons">
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Indirect, incidental, special, consequential, or punitive damages</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Lost profits, revenue, or business opportunities</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Loss of data, goodwill, or reputation</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Professional liability or malpractice claims arising from your use of Paciolus</span>
            </li>
            <li>
              <svg className="ps-legal-icon ps-legal-no" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
              <span>Regulatory penalties or sanctions resulting from reliance on Paciolus outputs</span>
            </li>
          </ul>
          <p className="ps-legal-strong">
            THIS LIMITATION APPLIES EVEN IF PACIOLUS HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH DAMAGES.
          </p>
        </div>
      </section>

      {/* Section 11: Indemnification */}
      <section id="section-11" className="ps-legal-section">
        <h2>
          11. Indemnification
        </h2>
        <p>
          You agree to indemnify, defend, and hold harmless Paciolus LLC, its officers, directors, employees, and agents from any claims, damages, losses, liabilities, and expenses (including reasonable attorneys' fees) arising from:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your use or misuse of the service</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your violation of these Terms of Service</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your violation of any third-party rights</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Professional services you provide using Paciolus outputs</span>
          </li>
        </ul>
      </section>

      {/* Section 12: Termination */}
      <section id="section-12" className="ps-legal-section">
        <h2>
          12. Termination
        </h2>

        <h3>
          12.1 Your Right to Terminate
        </h3>
        <p>
          You may terminate your account at any time by contacting{' '}
          <Link href="mailto:support@paciolus.com">
            support@paciolus.com
          </Link>
          {' '}or by deleting it yourself in Settings &rarr; Profile &rarr; Your Data, which removes your stored data immediately.
        </p>

        <h3>
          12.2 Our Right to Terminate
        </h3>
        <p>
          We may suspend or terminate your account if:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You violate these Terms of Service</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your payment fails or your account is past due</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>You engage in prohibited activities or abuse the service</span>
          </li>
        </ul>

        <h3>
          12.3 Effect of Termination
        </h3>
        <p>
          Cancelling your subscription, or a subscription that ends after failed payments, is not termination: your account continues on the Free plan with your stored data.
        </p>
        <p>
          Upon termination:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your access to Paciolus will be revoked immediately</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Your stored data (account, clients, settings, analysis summaries and engagement entries) will be deleted within 30 days of termination, and removed from our database backups within 90 days after it is deleted</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Uploaded files were never kept; the analysis summaries and engagement entries we hold are deleted with your other stored data</span>
          </li>
        </ul>
      </section>

      {/* Section 13: Dispute Resolution */}
      <section id="section-13" className="ps-legal-section">
        <h2>
          13. Dispute Resolution
        </h2>

        <h3>
          13.1 Governing Law
        </h3>
        <p>
          These Terms are governed by the laws of the State of Delaware, United States, without regard to conflict of law principles.
        </p>

        <h3>
          13.2 Mandatory Arbitration
        </h3>
        <p>
          Any dispute, claim, or controversy arising from or related to these Terms or the use of Paciolus will be resolved by binding arbitration administered by JAMS (Judicial Arbitration and Mediation Services) in accordance with its Streamlined Arbitration Rules and Procedures.
        </p>

        <h3>
          13.3 Class Action Waiver
        </h3>
        <p>
          You agree that any arbitration or proceeding will be limited to the dispute between you and Paciolus individually. You waive any right to participate in a class action, collective action, or representative proceeding.
        </p>
      </section>

      {/* Section 14: Modifications */}
      <section id="section-14" className="ps-legal-section">
        <h2>
          14. Modifications to Terms
        </h2>
        <p>
          We reserve the right to modify these Terms at any time. Material changes will be communicated via:
        </p>
        <ul className="ps-legal-icons">
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Email to your registered address</span>
          </li>
          <li>
            <svg className="ps-legal-icon ps-legal-yes" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
            </svg>
            <span>Notice on the Paciolus platform</span>
          </li>
        </ul>
        <p>
          You will have 30 days to review changes before they take effect. Continued use of Paciolus after the effective date constitutes acceptance of the modified Terms.
        </p>
      </section>

      {/* Section 15: General Provisions */}
      <section id="section-15" className="ps-legal-section">
        <h2>
          15. General Provisions
        </h2>

        <h3>
          15.1 Severability
        </h3>
        <p>
          If any provision of these Terms is found to be invalid or unenforceable, the remaining provisions will remain in full force and effect.
        </p>

        <h3>
          15.2 Waiver
        </h3>
        <p>
          Our failure to enforce any right or provision of these Terms will not constitute a waiver of that right or provision.
        </p>

        <h3>
          15.3 Entire Agreement
        </h3>
        <p>
          These Terms, together with our Privacy Policy, constitute the entire agreement between you and Paciolus regarding the service.
        </p>

        <h3>
          15.4 Assignment
        </h3>
        <p>
          You may not assign or transfer these Terms or your account without our written consent. We may assign these Terms at any time.
        </p>
      </section>

      {/* Section 16: Contact Information */}
      <section id="section-16" className="ps-legal-section">
        <h2>
          16. Contact Information
        </h2>
        <p>
          For questions or concerns about these Terms, please contact us:
        </p>
        <div className="ps-legal-box">
          <div className="ps-legal-stack-sm">
            <div>
              <p className="ps-legal-strong">Legal Inquiries:</p>
              <Link href="mailto:legal@paciolus.com">
                legal@paciolus.com
              </Link>
            </div>
            <div>
              <p className="ps-legal-strong">Privacy Matters:</p>
              <Link href="mailto:privacy@paciolus.com">
                privacy@paciolus.com
              </Link>
            </div>
            <div>
              <p className="ps-legal-strong">General Support:</p>
              <Link href="mailto:support@paciolus.com">
                support@paciolus.com
              </Link>
            </div>
          </div>
        </div>
      </section>
    </LegalLayout>
    </main>
  )
}
