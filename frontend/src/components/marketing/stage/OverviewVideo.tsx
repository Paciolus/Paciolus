'use client'

import { useRef, useState } from 'react'

/** The files are cached for a year (`next.config.js`): a new render needs a new version number. */
const FILE = '/marketing/video/overview-v2'

/**
 * The product overview on the demo page. The still and a play button show first and nothing
 * downloads until the visitor presses it, so the page stays light and music never starts by itself.
 * After that the browser's own controls take over.
 */
export function OverviewVideo() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const [started, setStarted] = useState(false)

  const play = () => {
    setStarted(true)
    const video = videoRef.current
    void video?.play()?.catch(() => undefined)
    video?.focus()
  }

  return (
    <figure className="ps-video">
      <div className="ps-video-frame">
        {/* eslint-disable-next-line jsx-a11y/media-has-caption -- no speech; the captions are drawn into the picture and repeated as text below */}
        <video
          ref={videoRef}
          src={`${FILE}.mp4`}
          poster={`${FILE}.webp`}
          preload="none"
          controls={started}
          playsInline
          tabIndex={started ? 0 : -1}
          width={1920}
          height={1080}
          aria-label="Paciolus overview video"
        />
        {!started && (
          <button type="button" className="ps-video-play" onClick={play} aria-label="Play the overview video, 84 seconds, with music">
            <span aria-hidden="true">
              <svg viewBox="0 0 24 24" width="34" height="34" fill="currentColor">
                <path d="M8 5l12 7-12 7z" />
              </svg>
            </span>
          </button>
        )}
      </div>
      <figcaption>An 84-second look at the tools, on made-up data. Captions are in the picture.</figcaption>
      <details className="ps-video-text">
        <summary>Read what the video shows</summary>
        <p>
          An engagement is more than a trial balance. Paciolus has eighteen tools in one place, and the video shows a
          result from each of the twelve that write a memo.
        </p>
        <p>
          To analyze the ledger: trial balance diagnostics, multi-period comparison and statistical sampling. To test the
          detail: journal entries, AP payments, payroll, revenue, AR aging, fixed assets and inventory. To match and
          reconcile: bank reconciliation and three-way match.
        </p>
        <p>
          All twelve write a memo for your file, and the conclusions stay yours. Six more tools are in beta and export to
          CSV. Files are processed in memory and not kept after the analysis. Every tool is on every paid plan.
        </p>
      </details>
    </figure>
  )
}
