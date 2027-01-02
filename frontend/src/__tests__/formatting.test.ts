/**
 * formatting.ts utility tests
 */
import {
  formatCurrency,
  formatCurrencyWhole,
  parseCurrency,
  formatNumber,
  formatPercent,
  formatPercentWhole,
  formatDate,
  formatTime,
  formatDateTime,
  formatDateTimeCompact,
  getRelativeTime,
} from '@/utils/formatting'

describe('formatCurrency', () => {
  it('formats positive amounts', () => {
    expect(formatCurrency(1234.5)).toBe('$1,234.50')
  })

  it('formats zero', () => {
    expect(formatCurrency(0)).toBe('$0.00')
  })

  it('returns dash for zero when showZeroAsEmpty is true', () => {
    expect(formatCurrency(0, true)).toBe('-')
  })

  it('prints negative zero and sub-cent residue as $0.00', () => {
    expect(formatCurrency(-0)).toBe('$0.00')
    expect(formatCurrency(-0.004)).toBe('$0.00')
    expect(formatCurrency(-0.005)).toBe('-$0.01')
    expect(formatCurrency(-12.5)).toBe('-$12.50')
  })

  it('formats negative amounts', () => {
    expect(formatCurrency(-500)).toBe('-$500.00')
  })

  it('rounds to 2 decimal places', () => {
    expect(formatCurrency(99.999)).toBe('$100.00')
  })
})

describe('formatCurrencyWhole', () => {
  it('formats without decimals', () => {
    expect(formatCurrencyWhole(5000)).toBe('$5,000')
  })

  it('rounds to nearest whole number', () => {
    expect(formatCurrencyWhole(1234.56)).toBe('$1,235')
  })

  it('prints negative zero as $0', () => {
    expect(formatCurrencyWhole(-0)).toBe('$0')
    expect(formatCurrencyWhole(-0.4)).toBe('$0')
  })
})

describe('parseCurrency', () => {
  it('parses formatted currency strings', () => {
    expect(parseCurrency('$1,234.56')).toBe(1234.56)
  })

  it('parses plain numbers', () => {
    expect(parseCurrency('1234')).toBe(1234)
  })

  it('returns null for invalid input', () => {
    expect(parseCurrency('invalid')).toBeNull()
  })

  it('handles whitespace', () => {
    expect(parseCurrency(' $ 1,000 ')).toBe(1000)
  })
})

describe('formatNumber', () => {
  it('adds thousands separators', () => {
    expect(formatNumber(1234567)).toBe('1,234,567')
  })

  it('handles small numbers', () => {
    expect(formatNumber(42)).toBe('42')
  })
})

describe('formatPercent', () => {
  it('formats decimal as percentage', () => {
    expect(formatPercent(0.1234)).toBe('12.34%')
  })

  it('handles values over 100%', () => {
    expect(formatPercent(1.5)).toBe('150.00%')
  })

  it('formats zero', () => {
    expect(formatPercent(0)).toBe('0.00%')
  })
})

describe('formatPercentWhole', () => {
  it('formats whole number as percentage', () => {
    expect(formatPercentWhole(12.34)).toBe('12.34%')
  })

  it('handles 100%', () => {
    expect(formatPercentWhole(100)).toBe('100.00%')
  })
})

describe('formatDate', () => {
  it('formats ISO string as readable date', () => {
    // Use UTC midnight to avoid timezone shifts
    const result = formatDate('2026-02-04T00:00:00Z')
    expect(result).toMatch(/Feb/)
    expect(result).toMatch(/2026/)
  })
})

describe('formatTime', () => {
  it('formats ISO string as readable time', () => {
    const result = formatTime('2026-02-04T15:45:00Z')
    expect(result).toMatch(/\d{1,2}:\d{2}\s?(AM|PM)/i)
  })
})

describe('formatDateTime', () => {
  // The suite runs in US Eastern (jest.config.js).
  it('shows an instant with an offset in local time: 01:08 UTC on 1 January is 8:08 PM on 31 December', () => {
    expect(formatDateTime('2027-01-01T01:08:00+00:00')).toBe('Dec 31, 2026 at 8:08 PM')
  })

  it('keeps the calendar day of a period date, which carries no offset', () => {
    expect(formatDate('2026-12-31T00:00:00')).toBe('Dec 31, 2026')
  })

  it('combines date and time with "at"', () => {
    const result = formatDateTime('2026-02-04T15:45:00Z')
    expect(result).toContain('at')
    expect(result).toMatch(/2026/)
  })
})

describe('formatDateTimeCompact', () => {
  it('formats compact date+time', () => {
    const result = formatDateTimeCompact('2026-02-04T15:45:00Z')
    expect(result).toMatch(/Feb/)
  })
})

describe('getRelativeTime', () => {
  it('returns "Today" for current date', () => {
    expect(getRelativeTime(new Date().toISOString())).toBe('Today')
  })

  it('returns "Yesterday" for one day ago', () => {
    const yesterday = new Date(Date.now() - 1 * 24 * 60 * 60 * 1000)
    expect(getRelativeTime(yesterday.toISOString())).toBe('Yesterday')
  })

  describe('counts calendar days where the user is (the suite runs in New York)', () => {
    afterEach(() => jest.useRealTimers())
    // Each case: now, the moment described, the answer. January is UTC-5, July UTC-4.
    it.each([
      ['8 AM, for 11 PM the night before (9 hours ago)', '2026-01-15T13:00:00Z', '2026-01-15T04:00:00Z', 'Yesterday'],
      ['11 PM, for 1 AM the same day (22 hours ago)', '2026-01-16T04:00:00Z', '2026-01-15T06:00:00Z', 'Today'],
      ['8 AM, for 11 PM two nights before (33 hours ago)', '2026-01-15T13:00:00Z', '2026-01-14T04:00:00Z', '2 days ago'],
      ['the day after clocks go forward, a 23-hour day', '2026-03-09T04:30:00Z', '2026-03-08T05:30:00Z', 'Yesterday'],
      ['a date still to come', '2026-07-01T16:00:00Z', '2026-07-03T16:00:00Z', 'Jul 3, 2026'],
    ])('%s', (_case, now, then, expected) => {
      jest.useFakeTimers().setSystemTime(new Date(now))
      expect(getRelativeTime(then)).toBe(expected)
    })
  })

  it('returns "X days ago" for recent dates', () => {
    const threeDaysAgo = new Date(Date.now() - 3 * 24 * 60 * 60 * 1000)
    expect(getRelativeTime(threeDaysAgo.toISOString())).toBe('3 days ago')
  })

  it('returns "X weeks ago" for dates within a month', () => {
    const twoWeeksAgo = new Date(Date.now() - 14 * 24 * 60 * 60 * 1000)
    expect(getRelativeTime(twoWeeksAgo.toISOString())).toBe('2 weeks ago')
  })

  it('returns formatted date for dates older than a month', () => {
    const result = getRelativeTime('2025-01-15T12:00:00Z')
    expect(result).toMatch(/Jan/)
    expect(result).toMatch(/2025/)
  })
})
