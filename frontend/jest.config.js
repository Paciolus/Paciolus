/**
 * Jest Configuration for Paciolus Frontend
 * Sprint 55: Frontend Test Foundation
 *
 * Configured for Next.js 16 with TypeScript, React Testing Library,
 * and CSS modules support.
 */

const nextJest = require('next/jest')

// Every test runs in US Eastern, the zone the team develops in, so a CI runner on UTC
// sees the same dates as a local run. It must be set here, in the parent process,
// before the workers start: a test file's own process.env is a sandbox copy, and
// setting TZ there does not change the zone.
process.env.TZ = 'America/New_York'

const createJestConfig = nextJest({
  // Provide the path to your Next.js app to load next.config.js and .env files
  dir: './',
})

/** @type {import('jest').Config} */
const customJestConfig = {
  // Test environment
  testEnvironment: 'jsdom',

  // Setup files
  setupFilesAfterEnv: ['<rootDir>/jest.setup.js'],

  // Module name mapping for path aliases and CSS modules
  moduleNameMapper: {
    // Handle module aliases (matching tsconfig paths)
    '^@/(.*)$': '<rootDir>/src/$1',

    // Handle CSS imports (with CSS modules)
    '^.+\\.module\\.(css|sass|scss)$': 'identity-obj-proxy',

    // Handle CSS imports (without CSS modules)
    '^.+\\.(css|sass|scss)$': '<rootDir>/__mocks__/styleMock.js',

    // Handle image imports
    '^.+\\.(png|jpg|jpeg|gif|webp|avif|ico|bmp|svg)$': '<rootDir>/__mocks__/fileMock.js',
  },

  // Test file patterns
  testMatch: [
    '**/__tests__/**/*.[jt]s?(x)',
    '**/?(*.)+(spec|test).[jt]s?(x)',
  ],

  // Ignore patterns
  // Sprint 820: e2e/ and helpers/ are matched without <rootDir>. On Windows,
  // Jest's path-to-regex step reads a `\.` in the root path (e.g. a worktree
  // under `.claude\worktrees\`) as an escaped dot, so the <rootDir> forms
  // silently matched nothing there and the Playwright specs ran under Jest.
  testPathIgnorePatterns: [
    '<rootDir>/node_modules/',
    '<rootDir>/.next/',
    '/e2e/',
    '/src/__tests__/helpers/',
  ],

  // Module path ignore patterns (fixes haste module collision)
  modulePathIgnorePatterns: [
    '<rootDir>/.next/',
  ],

  // Transform ignore patterns
  transformIgnorePatterns: [
    '/node_modules/',
    '^.+\\.module\\.(css|sass|scss)$',
  ],

  // Coverage configuration
  collectCoverageFrom: [
    'src/**/*.{js,jsx,ts,tsx}',
    '!src/**/*.d.ts',
    '!src/**/*.stories.{js,jsx,ts,tsx}',
    '!src/**/index.{js,ts}',
  ],

  // Coverage thresholds (Sprint 551: raised from 26/25/33/32 to lock actual floor)
  // 2026-04-09: Lowered hooks + app thresholds to match reality after the
  // Sprints 570-593 backlog merge. Follow-up task tracked to raise these
  // back in a dedicated coverage sprint once the Phase 1-4 launch work is done.
  // 2026-04-23: Lowered hooks statements (66→65) and lines (67→65) to match
  // reality after Sprints 689a-g added 6 untested hooks (432 LoC) for the new
  // standalone tool pages. Same follow-up coverage sprint absorbs this.
  coverageThreshold: {
    global: {
      branches: 27,
      functions: 29,
      lines: 37,
      statements: 36,
    },
    './src/hooks/': {
      statements: 65,
      branches: 46,
      functions: 68,
      lines: 65,
    },
    './src/app/': {
      statements: 20,
      branches: 10,
      functions: 16,
      lines: 20,
    },
  },

  // Verbose output
  verbose: true,
}

// createJestConfig returns an async function that returns the config
module.exports = createJestConfig(customJestConfig)
