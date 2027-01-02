import { getActionableError } from '@/utils/uploadErrors'

it('says what to do when an upload stopped or was too slow', () => {
  expect(getActionableError('AP Payment Testing', 408, 'UPLOAD_TOO_SLOW')).toBe(
    'The upload stopped or was too slow to finish. Check your connection and try again.',
  )
})
