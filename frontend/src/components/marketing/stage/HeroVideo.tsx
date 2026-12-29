'use client'

import { useEffect, useRef, useState } from 'react'

const DIR = '/marketing/hero/window-light-v1'

/** The still replaces the video on phones, and for visitors who ask for less motion or less data. */
const VIDEO_QUERY = '(min-width: 768px) and (prefers-reduced-motion: no-preference)'

function savesData(): boolean {
  const { connection } = navigator as Navigator & { connection?: { saveData?: boolean } }
  return connection?.saveData === true
}

/**
 * HeroVideo — Sprint 1140. The home page's "Window light" background: ledger
 * pages on a green desk with window light moving across them. Decorative, silent
 * and looped; the figures on the pages are made up.
 *
 * The still is in the server HTML. The video is added only after the page has
 * loaded, so the headline never waits for it. It starts by itself and runs past
 * five seconds, so WCAG 2.2.2 requires the pause button.
 *
 * The files are cached for a year (`next.config.js`): a new render needs a new
 * version number in the file names.
 */
export function HeroVideo() {
  const [allowed, setAllowed] = useState(false)
  const [playing, setPlaying] = useState(false)
  const videoRef = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const query = window.matchMedia(VIDEO_QUERY)
    const update = () => setAllowed(query.matches && !savesData())
    const start = () => {
      update()
      query.addEventListener('change', update)
    }
    if (document.readyState === 'complete') start()
    else window.addEventListener('load', start, { once: true })
    return () => {
      window.removeEventListener('load', start)
      query.removeEventListener('change', update)
    }
  }, [])

  const toggle = () => {
    const video = videoRef.current
    if (!video) return
    if (video.paused) void video.play().catch(() => setPlaying(false))
    else video.pause()
  }

  return (
    <>
      <div className="ps-hero-video" aria-hidden="true">
        <picture>
          <source media="(max-width: 767px)" srcSet={`${DIR}-phone.webp`} width={1080} height={2338} />
          <img src={`${DIR}-poster.webp`} alt="" width={1920} height={1200} decoding="async" />
        </picture>
        {allowed && (
          <video
            ref={videoRef}
            autoPlay
            muted
            loop
            playsInline
            disablePictureInPicture
            tabIndex={-1}
            width={1920}
            height={1200}
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
          >
            <source src={`${DIR}.webm`} type="video/webm" />
            <source src={`${DIR}.mp4`} type="video/mp4" />
          </video>
        )}
      </div>
      {allowed && (
        <button
          type="button"
          className="ps-hero-pause"
          onClick={toggle}
          aria-label={playing ? 'Pause background video' : 'Play background video'}
        >
          <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
            <path d={playing ? 'M3 2h3.5v12H3zM9.5 2H13v12H9.5z' : 'M4 2l10 6-10 6z'} />
          </svg>
        </button>
      )}
    </>
  )
}
