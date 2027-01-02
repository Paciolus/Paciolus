'use client'

import { useEffect, useRef, useState } from 'react'

const STILL = '/marketing/hero/window-light-v1'
const WIDE_VIDEO = `${STILL}.mp4`
const PHONE_VIDEO = '/marketing/hero/window-light-v2-phone.mp4'

const MOTION_QUERY = '(prefers-reduced-motion: no-preference)'
const PHONE_QUERY = '(max-width: 767px)'

function savesData(): boolean {
  const { connection } = navigator as Navigator & { connection?: { saveData?: boolean } }
  return connection?.saveData === true
}

/**
 * HeroVideo. The home page's "Window light" background:
 * ledger pages on a green desk with window light moving across them. Decorative,
 * silent and looped; the figures on the pages are made up. Phones held upright
 * get their own framing.
 *
 * The still is in the server HTML. The video is added only after the page has
 * loaded, so the headline never waits for it, and shows only once it is really
 * playing. A browser may refuse to start it (an iPhone in Low Power Mode does):
 * the still then stays, with no button, and each tap tries again.
 *
 * It starts by itself and runs past five seconds, so WCAG 2.2.2 requires the
 * pause button. Visitors who ask for less motion get the still and a play button:
 * nothing moves or downloads until they press it. Visitors who save data keep the still.
 *
 * The files are cached for a year (`next.config.js`): a new render needs a new
 * version number in the file names.
 */
export function HeroVideo() {
  // Null until the page has loaded, and for visitors who save data.
  const [view, setView] = useState<{ motion: boolean; phone: boolean } | null>(null)
  const [requested, setRequested] = useState(false)
  const [started, setStarted] = useState(false)
  const [playing, setPlaying] = useState(false)
  const videoRef = useRef<HTMLVideoElement>(null)
  // The ref is for the event listeners; the state keeps the play button when turning the phone changes the video.
  const pausedByVisitor = useRef(false)
  const [held, setHeld] = useState(false)
  const src = view && (view.motion || requested) ? (view.phone ? PHONE_VIDEO : WIDE_VIDEO) : null

  useEffect(() => {
    const motion = window.matchMedia(MOTION_QUERY)
    const phone = window.matchMedia(PHONE_QUERY)
    const update = () => setView(savesData() ? null : { motion: motion.matches, phone: phone.matches })
    // Turning motion off stops a video the visitor started earlier.
    const motionChanged = () => {
      setRequested(false)
      update()
    }
    const start = () => {
      update()
      motion.addEventListener('change', motionChanged)
      phone.addEventListener('change', update)
    }
    if (document.readyState === 'complete') start()
    else window.addEventListener('load', start, { once: true })
    return () => {
      window.removeEventListener('load', start)
      motion.removeEventListener('change', motionChanged)
      phone.removeEventListener('change', update)
    }
  }, [])

  useEffect(() => {
    const video = videoRef.current
    if (!src || !video) return
    // React sets only the `muted` property; iOS also looks for the attribute.
    video.muted = true
    video.setAttribute('muted', '')
    // No `autoPlay`: it would restart a video the visitor has paused.
    const tryToPlay = () => {
      if (video.paused && !pausedByVisitor.current && !document.hidden) void video.play()?.catch(() => undefined)
    }
    tryToPlay()
    // A refused start needs a tap; a phone also pauses the video when the page is hidden.
    const events = ['touchend', 'click', 'keydown'] as const
    events.forEach((e) => document.addEventListener(e, tryToPlay, { passive: true }))
    document.addEventListener('visibilitychange', tryToPlay)
    return () => {
      events.forEach((e) => document.removeEventListener(e, tryToPlay))
      document.removeEventListener('visibilitychange', tryToPlay)
      setStarted(false)
      setPlaying(false)
    }
  }, [src])

  const toggle = () => {
    if (!src) {
      pausedByVisitor.current = false
      setHeld(false)
      setRequested(true)
      return
    }
    const video = videoRef.current
    if (!video) return
    pausedByVisitor.current = playing
    setHeld(playing)
    if (playing) video.pause()
    else void video.play()?.catch(() => undefined)
  }

  return (
    <>
      <div className="ps-hero-video" aria-hidden="true">
        <picture>
          <source media={PHONE_QUERY} srcSet={`${STILL}-phone.webp`} width={1080} height={2338} />
          <img src={`${STILL}-poster.webp`} alt="" width={1920} height={1200} decoding="async" />
        </picture>
        {src && (
          <video
            key={src}
            ref={videoRef}
            src={src}
            muted
            loop
            playsInline
            disablePictureInPicture
            tabIndex={-1}
            data-started={started || undefined}
            onPlaying={() => {
              setStarted(true)
              setPlaying(true)
            }}
            onPause={() => setPlaying(false)}
          />
        )}
      </div>
      {view && (!view.motion || started || held) && (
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
