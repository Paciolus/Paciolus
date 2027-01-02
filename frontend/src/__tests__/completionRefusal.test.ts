/** The reasons an engagement cannot be completed reach the page; other server text does not. */
import { codedErrorMessage } from '@/utils/transport'

const detail = (open: object) => ({
  code: 'ENGAGEMENT_NOT_READY', message: 'server text', follow_ups: 0, expectations: 0, misstatements: 0, reasons_missing: false, ...open,
})

it('names everything that is still open, in the right number', () => {
  expect(codedErrorMessage(detail({ follow_ups: 1, expectations: 2, misstatements: 1200 }))).toBe(
    'This engagement cannot be completed yet. 1 follow-up item has not been reviewed. ' +
    '2 analytical expectations have no result. 1,200 uncorrected misstatements have no disposition.',
  )
})

it('asks for a note when the misstatements are material in total', () => {
  expect(codedErrorMessage(detail({ reasons_missing: true }))).toMatch(/more than overall materiality, and none has a note/)
})

it('leaves other errors alone', () => {
  expect(codedErrorMessage({ code: 'SOMETHING_ELSE', follow_ups: 1 })).toBeNull()
  expect(codedErrorMessage('1 follow-up item')).toBeNull()
})
