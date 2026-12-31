/** How every testing tool reads dates and amounts — reviewed against `backend/shared/file_reading.py`. */
export const DATES_AND_AMOUNTS_NOTE =
  'Dates such as 03/04/2026 are read in the order the rest of the column shows. If nothing in the column shows it, they are read month first, and the results say so. An amount that cannot be read as a number counts as zero, and the results say how many there were.'
