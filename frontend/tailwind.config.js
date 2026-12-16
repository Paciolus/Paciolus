/** @type {import('tailwindcss').Config} */
const config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        // Oat & Obsidian Theme
        // See: skills/theme-factory/themes/oat-and-obsidian.md

        obsidian: {
          50: '#f5f5f5',
          100: '#e0e0e0',
          200: '#bdbdbd',
          300: '#9e9e9e',
          400: '#757575',
          500: '#616161',
          600: '#424242',
          700: '#303030',
          800: '#212121',  // Base
          900: '#121212',
          DEFAULT: '#212121',
        },

        oatmeal: {
          50: '#FAFAF9',
          100: '#F5F4F2',
          200: '#EBE9E4',  // Base
          300: '#DDD9D1',
          400: '#C9C3B8',
          500: '#B5AD9F',
          600: '#9A9486',
          700: '#7F7A6E',
          DEFAULT: '#EBE9E4',
        },

        clay: {
          50: '#FDF2F2',
          100: '#FBE5E5',
          200: '#F5CCCC',
          300: '#E99A9B',
          400: '#D16C6E',
          500: '#BC4749',  // Base
          600: '#A33D3F',
          700: '#882F31',
          800: '#6E2224',
          DEFAULT: '#BC4749',
        },

        sage: {
          50: '#F2F7F4',
          100: '#E5EFE9',
          200: '#C8DED1',
          300: '#9BC5AB',
          400: '#6FA882',
          500: '#4A7C59',  // Base
          600: '#3D6649',
          700: '#30503A',
          DEFAULT: '#4A7C59',
        },

        // Sprint 708: scarcity-scoped accent — ONLY used on the
        // "Most Popular" pricing badge + one hairline on the
        // Professional card. The rarity is the design point; adding
        // brass anywhere else dilutes it. See docs/04-compliance/
        // brand-guidelines if/when that doc exists.
        brass: {
          400: '#B08D57',  // warm metallic accent
          DEFAULT: '#B08D57',
        },

        // Sprint 962 (E2 "Annual Report" look): the warm white page ground of
        // the light (app) theme. A ground only — never a text or accent colour.
        paper: {
          DEFAULT: '#FCFBF8',
        },

        // Semantic theme tokens — reference CSS custom properties
        // These adapt automatically based on data-theme attribute
        surface: {
          page: 'var(--surface-page)',
          card: 'var(--surface-card)',
          'card-secondary': 'var(--surface-card-secondary)',
          'card-elevated': 'var(--surface-card-elevated)',
          'card-inset': 'var(--surface-card-inset)',
          elevated: 'var(--surface-elevated)',
          input: 'var(--surface-input)',
        },
        content: {
          primary: 'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          tertiary: 'var(--text-tertiary)',
          disabled: 'var(--text-disabled)',
        },
        'theme-success': {
          text: 'var(--color-success-text)',
          bg: 'var(--color-success-bg)',
          border: 'var(--color-success-border)',
        },
        'theme-error': {
          text: 'var(--color-error-text)',
          bg: 'var(--color-error-bg)',
          border: 'var(--color-error-border)',
        },
      },
      fontFamily: {
        // Oat & Obsidian Typography.
        // Sprint 807: the families come from `next/font/google` in the root
        // layout, which self-hosts them and sets these custom properties. The
        // literal names stay in the stack as a fallback for any surface that
        // renders outside the layout (e.g. an email preview).
        serif: ['var(--font-serif)', 'Merriweather', 'Georgia', 'serif'],
        sans: ['var(--font-sans)', 'Lato', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['var(--font-mono)', 'JetBrains Mono', 'Menlo', 'Monaco', 'monospace'],
      },
      borderColor: {
        theme: {
          DEFAULT: 'var(--border-default)',
          hover: 'var(--border-hover)',
          active: 'var(--border-active)',
          divider: 'var(--border-divider)',
          hairline: 'var(--border-hairline)',
        },
      },
      boxShadow: {
        // Semantic theme shadows (adapt via data-theme)
        'theme-card': 'var(--shadow-theme-card)',
        'theme-card-hover': 'var(--shadow-theme-card-hover)',
        'theme-card-lg': 'var(--shadow-theme-card-lg)',
        'theme-elevated': 'var(--shadow-theme-elevated)',
        'theme-card-inset': 'var(--shadow-theme-card-inset)',
      },
    },
  },
  plugins: [],
}
module.exports = config
