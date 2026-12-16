'use client'

import { useState, useMemo } from 'react'
import { motion } from 'framer-motion'
import { ModalShell } from '@/components/ui/ModalShell'
import type { WorkbookInfo } from '@/types/mapping'

interface WorkbookInspectorProps {
  isOpen: boolean
  onClose: () => void
  onConfirm: (selectedSheets: string[]) => void
  workbookInfo: WorkbookInfo
}

/**
 * WorkbookInspector - Day 11 Multi-Sheet Selection Modal
 *
 * Premium "Workbook Inspector" UI for selecting which Excel sheets to audit.
 * Follows Oat & Obsidian design system with Merriweather aesthetic.
 *
 * Features:
 * - Sheet list with checkboxes
 * - Row count and column preview
 * - Select All / Deselect All
 * - Subtle hover effects
 *
 * See: skills/theme-factory/themes/oat-and-obsidian.md
 *
 * Sprint 969 (council D-11/D-12): E2 look in the shared ModalShell (dialog role,
 * focus trap, Escape). Each sheet row is a real checkbox button, so the list can
 * be used from the keyboard inside the trap; sage-700 for the selected state and
 * links, 2px corners, btn-primary / btn-secondary.
 */
export function WorkbookInspector({
  isOpen,
  onClose,
  onConfirm,
  workbookInfo,
}: WorkbookInspectorProps) {
  const [selectedSheets, setSelectedSheets] = useState<Set<string>>(() => {
    // Pre-select all sheets with data by default
    return new Set(workbookInfo.sheets.filter(s => s.has_data).map(s => s.name))
  })

  const sheetsWithData = useMemo(
    () => workbookInfo.sheets.filter(s => s.has_data),
    [workbookInfo.sheets]
  )

  const allSelected = selectedSheets.size === sheetsWithData.length
  const noneSelected = selectedSheets.size === 0

  const toggleSheet = (sheetName: string) => {
    setSelectedSheets(prev => {
      const next = new Set(prev)
      if (next.has(sheetName)) {
        next.delete(sheetName)
      } else {
        next.add(sheetName)
      }
      return next
    })
  }

  const toggleAll = () => {
    if (allSelected) {
      setSelectedSheets(new Set())
    } else {
      setSelectedSheets(new Set(sheetsWithData.map(s => s.name)))
    }
  }

  const handleConfirm = () => {
    onConfirm(Array.from(selectedSheets))
  }

  const totalSelectedRows = useMemo(() => {
    return workbookInfo.sheets
      .filter(s => selectedSheets.has(s.name))
      .reduce((sum, s) => sum + s.row_count, 0)
  }, [workbookInfo.sheets, selectedSheets])

  const listItemVariants = {
    hidden: { opacity: 0, x: -10 },
    visible: (i: number) => ({
      opacity: 1,
      x: 0,
      transition: { delay: i * 0.03 },
    }),
  } as const

  if (!isOpen) return null

  return (
    <ModalShell onClose={onClose} labelledBy="workbook-inspector-title" panelClassName="max-w-lg overflow-hidden">
          {/* Header */}
          <div className="px-6 py-5 border-b border-theme">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xs bg-oatmeal-100 border border-oatmeal-300 flex items-center justify-center">
                <svg
                  className="w-5 h-5 text-content-secondary"
                  aria-hidden="true"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                  />
                </svg>
              </div>
              <div>
                <h2 id="workbook-inspector-title" className="text-xl font-serif font-bold text-content-primary">
                  Workbook Inspector
                </h2>
                <p className="text-sm text-content-secondary font-mono">
                  {workbookInfo.filename}
                </p>
              </div>
            </div>
          </div>

          {/* Sheet Summary */}
          <div className="px-6 py-3 bg-surface-card-secondary border-b border-theme">
            <div className="flex items-center justify-between text-sm font-sans">
              <span className="text-content-secondary">
                {workbookInfo.sheet_count} sheet{workbookInfo.sheet_count !== 1 ? 's' : ''} found
              </span>
              <span className="text-content-secondary font-mono">
                {workbookInfo.total_rows.toLocaleString()} total rows
              </span>
            </div>
          </div>

          {/* Instructions */}
          <div className="px-6 py-3 border-b border-theme">
            <p className="text-sm text-content-secondary font-sans">
              Select the sheets to include in the consolidated audit. Multiple sheets will be aggregated using Summation Consolidation.
            </p>
          </div>

          {/* Select All Toggle */}
          <div className="px-6 py-3 border-b border-theme">
            <button
              type="button"
              onClick={toggleAll}
              className="flex items-center gap-2 text-sm font-sans font-bold text-sage-700 hover:text-obsidian-800 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
            >
              <div
                aria-hidden="true"
                className={`w-5 h-5 rounded-xs border-2 flex items-center justify-center transition-all ${
                  allSelected
                    ? 'bg-sage-700 border-sage-700'
                    : 'border-obsidian-500'
                }`}
              >
                {allSelected && (
                  <svg className="w-3 h-3 text-oatmeal-50" fill="currentColor" viewBox="0 0 20 20">
                    <path
                      fillRule="evenodd"
                      d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                      clipRule="evenodd"
                    />
                  </svg>
                )}
              </div>
              {allSelected ? 'Deselect All' : 'Select All'}
            </button>
          </div>

          {/* Sheet List */}
          <div className="max-h-64 overflow-y-auto">
            <div className="px-6 py-2">
              {workbookInfo.sheets.map((sheet, index) => (
                <motion.div
                  key={sheet.name}
                  custom={index}
                  variants={listItemVariants}
                  initial="hidden"
                  animate="visible"
                  className="mb-2"
                >
                <button
                  type="button"
                  role="checkbox"
                  aria-checked={selectedSheets.has(sheet.name)}
                  disabled={!sheet.has_data}
                  className={`
                    w-full text-left flex items-center gap-3 p-3 rounded-xs cursor-pointer
                    transition-colors duration-150
                    focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700
                    ${selectedSheets.has(sheet.name)
                      ? 'bg-sage-50 border border-sage-700'
                      : 'bg-surface-card border border-oatmeal-300 hover:border-obsidian-500'
                    }
                    ${!sheet.has_data ? 'opacity-60 cursor-not-allowed' : ''}
                  `}
                  onClick={() => sheet.has_data && toggleSheet(sheet.name)}
                >
                  {/* Checkbox */}
                  <div
                    aria-hidden="true"
                    className={`w-5 h-5 rounded-xs border-2 flex items-center justify-center flex-shrink-0 transition-all ${
                      selectedSheets.has(sheet.name)
                        ? 'bg-sage-700 border-sage-700'
                        : 'border-obsidian-500'
                    }`}
                  >
                    {selectedSheets.has(sheet.name) && (
                      <svg className="w-3 h-3 text-oatmeal-50" fill="currentColor" viewBox="0 0 20 20">
                        <path
                          fillRule="evenodd"
                          d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                          clipRule="evenodd"
                        />
                      </svg>
                    )}
                  </div>

                  {/* Sheet Info */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-content-primary font-sans font-medium truncate">
                        {sheet.name}
                      </span>
                      {!sheet.has_data && (
                        <span className="text-xs bg-oatmeal-100 border border-oatmeal-300 text-content-secondary px-2 py-0.5 rounded-xs font-sans">
                          Empty
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-3 mt-1 text-xs text-content-secondary font-sans">
                      <span className="font-mono">{sheet.row_count.toLocaleString()} rows</span>
                      <span className="font-mono">{sheet.column_count} columns</span>
                    </div>
                    {sheet.columns.length > 0 && (
                      <div className="mt-1 text-xs text-content-secondary font-mono truncate">
                        {sheet.columns.slice(0, 4).join(', ')}
                        {sheet.columns.length > 4 && ` +${sheet.columns.length - 4} more`}
                      </div>
                    )}
                  </div>
                </button>
                </motion.div>
              ))}
            </div>
          </div>

          {/* Footer */}
          <div className="px-6 py-4 border-t border-theme bg-surface-card-secondary">
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm text-content-secondary font-sans">
                {selectedSheets.size} sheet{selectedSheets.size !== 1 ? 's' : ''} selected
              </span>
              <span className="text-sm text-content-secondary font-mono">
                {totalSelectedRows.toLocaleString()} rows to audit
              </span>
            </div>

            <div className="flex gap-3">
              <button
                type="button"
                onClick={onClose}
                className="btn-secondary flex-1"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirm}
                disabled={noneSelected}
                className="btn-primary flex-1 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {selectedSheets.size > 1 ? 'Consolidate & Audit' : 'Audit Selected'}
              </button>
            </div>
          </div>
    </ModalShell>
  )
}

export default WorkbookInspector
