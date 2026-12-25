import { Fragment } from 'react'
import { LegalLayout } from '@/components/marketing/legal'
import { scrollRegion } from '@/utils/scrollRegion'
import { PRIVACY_COMMITMENTS, PRIVACY_SECTIONS } from './sections'

/**
 * Privacy Policy. Sprint 954 put it in the shared legal layout: the markup was
 * restructured and restyled, the text was not touched (legal pages change only
 * through counsel). The page title, the effective-date line and the four
 * commitments at the top are the policy's own lines, passed to the layout.
 * The policy states no version number, so none is shown.
 */

export default function PrivacyPolicy() {
  return (
    <main id="main-content" className="ps-legal">
    <LegalLayout
      href="/privacy"
      title="Privacy Policy"
      meta={[<Fragment key="effective"><b>Effective Date:</b> December 24, 2026</Fragment>]}
      brief={{ label: 'In brief', items: PRIVACY_COMMITMENTS }}
      toc={PRIVACY_SECTIONS}
    >
      {/* Section 1: Information We Collect */}
      <section className="ps-legal-section">
        <h2 id="section-1">
          1. Information We Collect
        </h2>

        {/* 1.1 Information You Provide Directly */}
        <h3>
          1.1 Information You Provide Directly
        </h3>
        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Category</th>
              <th>Examples</th>
              <th>Purpose</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Account Registration</td>
              <td>Name, email address, password</td>
              <td>Account creation, authentication</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Client Metadata</td>
              <td>Client name, industry, fiscal year-end</td>
              <td>Client management, benchmark selection</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Support Requests</td>
              <td>Issue description, contact info</td>
              <td>Customer support, troubleshooting</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Payment Information</td>
              <td>Billing address (processed by Stripe)</td>
              <td>Subscription management</td>
            </tr>
          </tbody>
        </table>
        </div>

        {/* 1.2 Information We Collect Automatically */}
        <h3>
          1.2 Information We Collect Automatically
        </h3>
        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Category</th>
              <th>Examples</th>
              <th>Purpose</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Usage Data</td>
              <td>Which tools you run and how many uploads you make</td>
              <td>Upload allowance, product improvement</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Device Information</td>
              <td>Browser and operating system (from your browser&apos;s user-agent)</td>
              <td>Listing your active sessions so you can revoke them</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Cookies</td>
              <td>Session token, preferences</td>
              <td>Authentication, user experience</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Log Data</td>
              <td>IP address, timestamps, error logs</td>
              <td>Security, debugging, fraud prevention</td>
            </tr>
          </tbody>
        </table>
        </div>

        {/* 1.3 What We Keep From Your Analyses (Sprint 841) */}
        <h3>
          1.3 What We Keep From Your Analyses
        </h3>
        <div className="ps-legal-note">
          <p>
            <strong>In short:</strong> your uploaded files are processed in memory and not kept after analysis. We do save a summary of each analysis and anything you enter in an engagement.
          </p>
          <div className="ps-legal-table" {...scrollRegion('Table')}>
          <table>
            <thead>
              <tr>
                <th>Category</th>
                <th>Examples</th>
                <th className="ps-legal-c">Kept?</th>
                <th>How Long</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="ps-legal-k">Uploaded Files</td>
                <td>CSV, Excel, PDF and other files you upload</td>
                <td className="ps-legal-c">
                  <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-label="Not kept" role="img">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </td>
                <td>Not kept</td>
              </tr>
              <tr>
                <td className="ps-legal-k">Line-Level Rows From Uploads</td>
                <td>Individual accounts and balances, journal entries, invoices, payments, payroll records</td>
                <td className="ps-legal-c">
                  <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-label="Not kept" role="img">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </td>
                <td>Not kept (except a currency rate table you load: 2 hours, then deleted within 30 minutes)</td>
              </tr>
              <tr>
                <td className="ps-legal-k">Analysis Summaries</td>
                <td>Category totals, ratios, row counts, total debits and credits for each analysis</td>
                <td className="ps-legal-c">
                  <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-label="Kept" role="img">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </td>
                <td>While your account is open: archived (hidden) after 365 days, deleted when you delete your account</td>
              </tr>
              <tr>
                <td className="ps-legal-k">Flagged Account Names</td>
                <td>Names of accounts a tool flagged — no amounts or entry details</td>
                <td className="ps-legal-c">
                  <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-label="Kept" role="img">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </td>
                <td>With the engagement tool run they belong to, until you delete your account</td>
              </tr>
              <tr>
                <td className="ps-legal-k">What You Enter in an Engagement</td>
                <td>Materiality, follow-up notes, intercompany mappings, analytical expectations (expected and actual values), uncorrected misstatements (account, debit or credit, amount)</td>
                <td className="ps-legal-c">
                  <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-label="Kept" role="img">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </td>
                <td>Until you delete it or close your account</td>
              </tr>
              <tr>
                <td className="ps-legal-k">Database Backups</td>
                <td>A daily copy of the stored data above</td>
                <td className="ps-legal-c">
                  <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-label="Kept" role="img">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </td>
                <td>30 daily and 3 monthly copies; deleted data leaves them within 90 days</td>
              </tr>
              <tr>
                <td className="ps-legal-k">Reports Shared by Link</td>
                <td>The PDF, Excel or CSV file you choose to share</td>
                <td className="ps-legal-c">
                  <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-label="Kept" role="img">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </td>
                <td>Up to 48 hours, then deleted</td>
              </tr>
            </tbody>
          </table>
          </div>
        </div>
      </section>

      {/* Section 2: How We Use Your Information */}
      <section className="ps-legal-section">
        <h2 id="section-2">
          2. How We Use Your Information
        </h2>

        <p>
          We use the information we collect for the following purposes:
        </p>

        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Purpose</th>
              <th>Description</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Provide Service</td>
              <td>Process uploaded files, run analytics, generate reports</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Account Management</td>
              <td>Maintain user accounts, handle authentication</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Security</td>
              <td>Detect fraud, prevent abuse, enforce terms of service</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Analytics</td>
              <td>Improve product features, understand usage patterns</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Support</td>
              <td>Respond to inquiries, troubleshoot issues</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Legal Compliance</td>
              <td>Comply with laws, regulations, legal processes</td>
            </tr>
          </tbody>
        </table>
        </div>

        <div className="ps-legal-note">
          <h4>Aggregate Statistics</h4>
          <p>
            We may store anonymized, aggregated statistics such as:
          </p>
          <ul className="ps-legal-ul">
            <li>"12 users uploaded trial balances in January 2026"</li>
            <li>"Journal Entry Testing used 347 times this month"</li>
          </ul>
          <p>
            These statistics cannot be used to identify you or reconstruct your financial data.
          </p>
        </div>

        <div className="ps-legal-note">
          <h4>We Do NOT:</h4>
          <ul className="ps-legal-icons">
            {[
              'Sell your personal information to third parties',
              'Use your financial data for advertising or marketing',
              'Share your data with data brokers or affiliates',
              'Train AI models on your uploaded financial data'
            ].map((item, idx) => (
              <li key={idx}>
                <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Section 3: How We Handle Uploaded Files (Sprint 841) */}
      <section className="ps-legal-section">
        <h2 id="section-3">
          3. How We Handle Uploaded Files
        </h2>

        <p>
          <strong>Your uploaded files are processed in memory and not kept after analysis.</strong>{' '}
          We do save your account, your client list, a summary of each analysis and anything you enter in an engagement &mdash; Section 1 and the{' '}
          <a href="/trust#transparency">Trust page</a> list exactly what.
        </p>

        <div className="ps-legal-box">
          <h4>How It Works</h4>
          <ol className="ps-legal-steps">
            <li>
              <span className="ps-legal-step-n">1.</span>
              <span>You upload a trial balance, journal entry file, or other financial document</span>
            </li>
            <li>
              <span className="ps-legal-step-n">2.</span>
              <span>Our server reads the file into memory (it is not written to disk)</span>
            </li>
            <li>
              <span className="ps-legal-step-n">3.</span>
              <span>We run analytics, detect anomalies, and generate reports</span>
            </li>
            <li>
              <span className="ps-legal-step-n">4.</span>
              <span>Results are streamed back to your browser in real-time</span>
            </li>
            <li>
              <span className="ps-legal-step-n">5.</span>
              <span className="ps-legal-em">When the response completes, the uploaded file is released from memory and not kept. A summary of the result (totals, ratios, row counts and the names of any accounts flagged) is saved to your history.</span>
            </li>
          </ol>
        </div>

        <div className="ps-legal-grid">
          <div className="ps-legal-tile">
            <h5>Security</h5>
            <p className="ps-legal-small">No uploaded files or ledger rows at rest to leak</p>
          </div>
          <div className="ps-legal-tile">
            <h5>Privacy</h5>
            <p className="ps-legal-small">We keep summaries, not your source files</p>
          </div>
          <div className="ps-legal-tile">
            <h5>Compliance</h5>
            <p className="ps-legal-small">Less personal data held, so less to export or delete</p>
          </div>
        </div>

        <p>
          <strong>Technical Details:</strong> Uploaded files are held in server memory for the duration of the request and are not written to disk. Three exceptions hold data from an upload a little longer: when you preview a PDF or workbook before running a tool, its contents are kept in memory for up to 10 minutes so the tool can reuse them; the rates in a currency rate table you load are stored so the conversion can be re-run, usable for 2 hours and then deleted within 30 minutes; and a report you choose to share by link is stored, encrypted, with our storage provider (Cloudflare R2) for up to 48 hours and then deleted. Otherwise PDF, Excel and CSV exports are generated on request and sent to your browser without being saved.
        </p>
      </section>

      {/* Section 4: Information We Share */}
      <section className="ps-legal-section">
        <h2 id="section-4">
          4. Information We Share
        </h2>

        <p>
          We share limited personal information with the following third-party service providers:
        </p>

        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Service</th>
              <th>Data Shared</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Vercel</td>
              <td>Frontend hosting</td>
              <td>IP address, browser info, access logs</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Render</td>
              <td>Backend hosting and logs</td>
              <td>API request logs (no uploaded file contents)</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Render Key Value</td>
              <td>Rate limiting</td>
              <td>Request counters keyed by user or IP</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Neon</td>
              <td>Database (PostgreSQL)</td>
              <td>Accounts, client metadata, analysis summaries, engagement entries</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Cloudflare R2</td>
              <td>Shared report storage</td>
              <td>Report files you share by link, up to 48 hours</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Stripe</td>
              <td>Payment processing</td>
              <td>Email, billing address, payment method</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Resend</td>
              <td>Transactional email</td>
              <td>Email address, message content (verification, password reset, billing notices, contact-form messages)</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Sentry</td>
              <td>Error monitoring</td>
              <td>Error type and stack location, user ID; no request bodies, local variables or error text</td>
            </tr>
          </tbody>
        </table>
        </div>

        <div className="ps-legal-note">
          <h4>Legal Requirements</h4>
          <p>
            We may disclose personal information if required to do so by law or in response to:
          </p>
          <ul className="ps-legal-ul">
            <li>Valid court orders or subpoenas</li>
            <li>Government investigations</li>
            <li>Requests from law enforcement agencies</li>
          </ul>
        </div>

        <div className="ps-legal-box">
          <h4>Business Transfers</h4>
          <p>
            In the event of a merger, acquisition, or sale of assets, your personal information may be transferred to the acquiring entity. We will notify you via email at least 30 days before any such transfer.
          </p>
        </div>
      </section>

      {/* Section 5: Your Rights and Choices */}
      <section className="ps-legal-section">
        <h2 id="section-5">
          5. Your Rights and Choices
        </h2>

        <div className="ps-legal-stack">
          {/* Access and Portability */}
          <div className="ps-legal-box">
            <h4>Access and Portability</h4>
            <p>
              <strong>Right:</strong> GDPR Article 15, CCPA § 1798.100
            </p>
            <p>
              You can download a copy of everything we hold about your account, in a machine-readable format (JSON), at any time from <strong>Settings &rarr; Profile &rarr; Your Data</strong>, or request it from privacy@paciolus.com and we will provide it within 30 days.
            </p>
          </div>

          {/* Correction */}
          <div className="ps-legal-box">
            <h4>Correction</h4>
            <p>
              <strong>Right:</strong> GDPR Article 16
            </p>
            <p>
              You can update your account information (name, email, practice settings) at any time via the Settings page. For corrections requiring verification, contact <a href="mailto:privacy@paciolus.com">privacy@paciolus.com</a>.
            </p>
          </div>

          {/* Deletion */}
          <div className="ps-legal-box">
            <h4>Deletion ("Right to be Forgotten")</h4>
            <p>
              <strong>Right:</strong> GDPR Article 17, CCPA § 1798.105
            </p>
            <p>
              You can delete your account at any time in <strong>Settings &rarr; Profile &rarr; Your Data</strong>, or by emailing <a href="mailto:privacy@paciolus.com">privacy@paciolus.com</a> (we act on emailed requests within 30 days). Deletion is <strong>permanent</strong>. You can download a copy of your data from the same page first.
            </p>
            <div className="ps-legal-box">
              <p className="ps-legal-small">What gets deleted:</p>
              <ul className="ps-legal-ul">
                <li>User account record (email, password hash, profile)</li>
                <li>Client metadata (names, industries, fiscal year-ends)</li>
                <li>Engagement records, analytical expectations and uncorrected misstatements</li>
                <li>Follow-up items and comments</li>
                <li>Analysis summaries, activity history and shared links</li>
                <li>Your subscription (cancelled with Stripe)</li>
              </ul>
              <p className="ps-legal-small">
                <strong>What we keep:</strong> Stripe retains the invoice and payment records the law requires; we keep billing history with your identity removed; security-log entries about your account are kept, no longer linked to it, until they are 365 days old; and copies in our database backups are removed as those backups age out, within 90 days of the deletion. Uploaded files are not kept after analysis, so there are none to delete. History entries older than 365 days are archived (hidden); deleting your account removes them.
              </p>
            </div>
            <p>
              If you don&apos;t verify your email address within 30 days of signing up, we delete your account and the information in it. We email you a reminder about 7 days before.
            </p>
          </div>

          {/* Objection and Restriction */}
          <div className="ps-legal-box">
            <h4>Objection and Restriction</h4>
            <p>
              <strong>Right:</strong> GDPR Articles 18, 21
            </p>
            <p>
              You can object to specific processing activities or request temporary restriction. Contact <a href="mailto:privacy@paciolus.com">privacy@paciolus.com</a> to exercise this right.
            </p>
          </div>

          {/* Do Not Sell */}
          <div className="ps-legal-box">
            <h4>Do Not Sell My Personal Information</h4>
            <p>
              <strong>Right:</strong> CCPA § 1798.120
            </p>
            <p>
              <strong>We do not sell personal information.</strong> We have never sold user data and never will. No opt-out mechanism is necessary because sale never occurs.
            </p>
          </div>
        </div>
      </section>

      {/* Section 6: Data Security */}
      <section className="ps-legal-section">
        <h2 id="section-6">
          6. Data Security
        </h2>

        <p>
          We implement industry-standard security measures to protect your personal information:
        </p>

        <div className="ps-legal-grid">
          {[
            { label: 'TLS Encryption', desc: 'Data in transit uses TLS 1.2 or higher (1.3 where supported), terminated at Vercel and Render' },
            { label: 'bcrypt Password Hashing', desc: 'Passwords salted and hashed with 12 rounds' },
            { label: 'JWT Authentication', desc: 'Stateless token-based session management' },
            { label: 'Account Isolation', desc: 'Every query is scoped to your account in application code' },
            { label: 'Uploads Not Kept', desc: 'No uploaded files or ledger rows at rest to expose' },
            { label: 'Rate Limiting', desc: 'Protection against brute-force attacks' }
          ].map((item, idx) => (
            <div key={idx} className="ps-legal-box">
              <h5>{item.label}</h5>
              <p className="ps-legal-small">{item.desc}</p>
            </div>
          ))}
        </div>

        <div className="ps-legal-note">
          <h4>Breach Notification</h4>
          <p>
            In the unlikely event of a data breach affecting personal information, we will:
          </p>
          <ul className="ps-legal-decimal">
            <li>Notify affected users by email without undue delay</li>
            <li>Notify regulators as the law requires (for example, within 72 hours to an EU supervisory authority under GDPR Article 33)</li>
            <li>Provide details on the nature of the breach and mitigation steps</li>
          </ul>
        </div>
      </section>

      {/* Section 7: International Data Transfers */}
      <section className="ps-legal-section">
        <h2 id="section-7">
          7. International Data Transfers
        </h2>

        <p>
          Paciolus operates globally. Your personal information may be transferred to and processed in the following jurisdictions:
        </p>

        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Service</th>
              <th>Data Location</th>
              <th>Safeguards</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Frontend (Vercel)</td>
              <td>United States (Virginia)</td>
              <td>Provider&apos;s standard data processing terms</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Backend (Render)</td>
              <td>United States (Virginia)</td>
              <td>Provider&apos;s standard data processing terms</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Database (Neon PostgreSQL)</td>
              <td>United States (N. Virginia, us-east-1)</td>
              <td>Encryption at rest, TLS in transit</td>
            </tr>
          </tbody>
        </table>
        </div>

        <div className="ps-legal-box">
          <h4>EEA Users</h4>
          <p>
            For users in the European Economic Area (EEA), we rely on <strong>Standard Contractual Clauses (SCCs)</strong> approved by the European Commission for international data transfers. These clauses ensure your data receives equivalent protection as required under GDPR.
          </p>
        </div>
      </section>

      {/* Section 8: Children's Privacy */}
      <section className="ps-legal-section">
        <h2 id="section-8">
          8. Children's Privacy
        </h2>

        <p>
          Paciolus is a professional financial platform intended for use by licensed accountants, auditors, and financial professionals. Our services are <strong>not directed to individuals under the age of 16</strong>.
        </p>

        <div className="ps-legal-note">
          <p>
            We do not knowingly collect personal information from children under 16. If you believe we have inadvertently collected such information, contact <a href="mailto:privacy@paciolus.com">privacy@paciolus.com</a> immediately, and we will delete it within 48 hours.
          </p>
        </div>
      </section>

      {/* Section 9: Changes to This Policy */}
      <section className="ps-legal-section">
        <h2 id="section-9">
          9. Changes to This Policy
        </h2>

        <p>
          We may update this Privacy Policy from time to time to reflect changes in our practices, legal requirements, or service offerings.
        </p>

        <div className="ps-legal-note">
          <h4>Material Changes</h4>
          <p>
            For material changes (e.g., new data sharing practices, changes to your rights), we will:
          </p>
          <ul className="ps-legal-decimal">
            <li>Email you at least <strong>30 days in advance</strong></li>
            <li>Display a prominent notice on the platform</li>
            <li>Update the "Effective Date" at the top of this document</li>
          </ul>
        </div>

        <p>
          <strong>Non-Material Changes:</strong> Minor updates (e.g., clarifications, typo fixes, contact email changes) will be posted immediately with an updated "Effective Date."
        </p>
      </section>

      {/* Section 10: Contact Us */}
      <section className="ps-legal-section">
        <h2 id="section-10">
          10. Contact Us
        </h2>

        <p>
          For privacy-related inquiries, data requests, or security concerns, contact us at:
        </p>

        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Request Type</th>
              <th>Contact</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">General Privacy Questions</td>
              <td>
                <a href="mailto:privacy@paciolus.com">
                  privacy@paciolus.com
                </a>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Data Access Requests</td>
              <td>
                <a href="mailto:privacy@paciolus.com">
                  privacy@paciolus.com
                </a>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Data Deletion Requests</td>
              <td>
                <a href="mailto:privacy@paciolus.com">
                  privacy@paciolus.com
                </a>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">GDPR/CCPA Compliance</td>
              <td>
                <a href="mailto:privacy@paciolus.com">
                  privacy@paciolus.com
                </a>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Security Incidents / Breach Notifications</td>
              <td>
                <a href="mailto:security@paciolus.com">
                  security@paciolus.com
                </a>
              </td>
            </tr>
          </tbody>
        </table>
        </div>

        <div className="ps-legal-box">
          <h4>Response Time</h4>
          <p>
            We aim to respond to all privacy inquiries within <strong>5 business days</strong>. Data access requests will be fulfilled within <strong>30 days</strong> as required by GDPR Article 15.
          </p>
        </div>
      </section>

      {/* Section 11: GDPR-Specific Information */}
      <section className="ps-legal-section">
        <h2 id="section-11">
          11. GDPR-Specific Information
        </h2>

        <p>
          For users in the European Economic Area (EEA), the following additional information applies:
        </p>

        {/* Data Controller */}
        <div className="ps-legal-box">
          <h4>Data Controller</h4>
          <p>
            Paciolus LLC is the data controller responsible for your personal information under GDPR.
          </p>
        </div>

        {/* Lawful Basis */}
        <h4>Lawful Basis for Processing</h4>
        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Processing Activity</th>
              <th>Lawful Basis (GDPR Article 6)</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Account creation and authentication</td>
              <td>Contract (Article 6(1)(b)) — necessary to provide service</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Payment processing</td>
              <td>Contract (Article 6(1)(b)) — necessary to fulfill subscription</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Security monitoring and fraud prevention</td>
              <td>Legitimate Interests (Article 6(1)(f)) — protect platform integrity</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Product analytics and improvement</td>
              <td>Legitimate Interests (Article 6(1)(f)) — improve user experience</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Legal compliance and law enforcement</td>
              <td>Legal Obligation (Article 6(1)(c))</td>
            </tr>
          </tbody>
        </table>
        </div>

        {/* Privacy contact (Sprint 844: there is no appointed DPO) */}
        <div className="ps-legal-box">
          <h4>Privacy Contact</h4>
          <p>
            For GDPR and other privacy inquiries, email <a href="mailto:privacy@paciolus.com">privacy@paciolus.com</a>.
          </p>
        </div>

        {/* Supervisory Authority */}
        <div className="ps-legal-box">
          <h4>Supervisory Authority</h4>
          <p>
            If you are located in the EEA, you have the right to lodge a complaint with your local supervisory authority if you believe we have violated your data protection rights.
          </p>
        </div>
      </section>

      {/* Section 12: CCPA-Specific Information */}
      <section className="ps-legal-section">
        <h2 id="section-12">
          12. CCPA-Specific Information
        </h2>

        <p>
          For California residents, the following additional information applies under the California Consumer Privacy Act (CCPA):
        </p>

        {/* Categories of PI */}
        <h4>Categories of Personal Information Collected</h4>
        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Category</th>
              <th>Examples</th>
              <th className="ps-legal-c">Collected?</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Identifiers</td>
              <td>Name, email, IP address, unique ID</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Commercial Information</td>
              <td>Subscription tier, payment history</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Internet/Network Activity</td>
              <td>Browser type, device info, usage data</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Professional Information</td>
              <td>Practice name, client metadata</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Sensitive Personal Information</td>
              <td>Account credentials (password hash)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Geolocation Data</td>
              <td>Precise GPS coordinates</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </td>
            </tr>
            <tr>
              <td className="ps-legal-k">Biometric Information</td>
              <td>Fingerprints, facial recognition</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </td>
            </tr>
          </tbody>
        </table>
        </div>

        {/* Business Purposes */}
        <div className="ps-legal-box">
          <h4>Business Purposes for Collection</h4>
          <ul className="ps-legal-ul">
            <li>Providing and maintaining the service</li>
            <li>Processing transactions and payments</li>
            <li>Detecting security incidents and fraud</li>
            <li>Debugging and error resolution</li>
            <li>Internal analytics and product improvement</li>
          </ul>
        </div>

        {/* Sale of PI */}
        <div className="ps-legal-note">
          <h4>Sale of Personal Information</h4>
          <p>
            <strong>We do NOT sell personal information.</strong>
          </p>
          <p>
            Paciolus has not sold personal information in the past 12 months and does not share personal information with third parties for cross-context behavioral advertising.
          </p>
        </div>

        {/* California Rights */}
        <div className="ps-legal-box">
          <h4>Your California Privacy Rights</h4>
          <p>
            California residents have the following rights under the CCPA as amended by the CPRA:
          </p>
          <ul className="ps-legal-ul">
            <li><strong>Right to Know:</strong> Request disclosure of PI collected, sources, purposes, and third parties</li>
            <li><strong>Right to Delete:</strong> Request deletion of PI we hold about you</li>
            <li><strong>Right to Correct:</strong> Ask us to correct inaccurate PI (most of it you can edit in Settings)</li>
            <li><strong>Right to Opt-Out of Sale or Sharing:</strong> We do not sell PI or share it for cross-context behavioral advertising</li>
            <li><strong>Right to Limit Use of Sensitive PI:</strong> We do not use sensitive PI for purposes that would require this</li>
            <li><strong>Right to Non-Discrimination:</strong> We will not discriminate against you for exercising CCPA rights</li>
          </ul>
          <p>
            To exercise these rights, contact <a href="mailto:privacy@paciolus.com">privacy@paciolus.com</a>.
          </p>
        </div>
      </section>

      {/* Summary Table */}
      <section className="ps-legal-section">
        <h2 id="summary">
          Summary: What We Collect vs. Store
        </h2>

        <div className="ps-legal-table" {...scrollRegion('Table')}>
        <table>
          <thead>
            <tr>
              <th>Data Type</th>
              <th className="ps-legal-c">Collected?</th>
              <th className="ps-legal-c">Stored?</th>
              <th className="ps-legal-c">Retention</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="ps-legal-k">Account Information (name, email)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">Until account deletion</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Client Metadata (names, industries)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">Until account deletion</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Analysis Summaries (totals, ratios, row counts)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">365 days, then archived; deleted with your account</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Engagement Entries (materiality, expectations, misstatements)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">Until you delete them or your account</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Billing History (plan changes, payments)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">Kept with your identity removed after you delete your account</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Security Log (sign-ins, lockouts, account changes; hashed IP)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">365 days, then deleted</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Trial Balance Data</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </td>
              <td className="ps-legal-c">For the request only (not kept)</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Journal Entries / Invoices</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </td>
              <td className="ps-legal-c">For the request only (not kept)</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Uploaded CSV/Excel Files</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-no" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </td>
              <td className="ps-legal-c">For the request only (not kept)</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Flagged Account Names (no amounts)</td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">
                <svg className="ps-legal-icon ps-legal-yes" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </td>
              <td className="ps-legal-c">With the engagement tool run they belong to, until you delete your account</td>
            </tr>
          </tbody>
        </table>
        </div>
      </section>

      {/* Footer CTA */}
      <div className="ps-legal-note">
        <h3>
          Questions About This Policy?
        </h3>
        <p>
          We're committed to transparency and protecting your privacy. If you have questions or concerns about this Privacy Policy, contact us at <a href="mailto:privacy@paciolus.com">privacy@paciolus.com</a>.
        </p>
        <p className="ps-legal-small">
          Last updated: December 24, 2026
        </p>
      </div>
    </LegalLayout>
    </main>
  )
}
