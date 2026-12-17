/**
 * WorkspaceFooter — Sprint 385: Phase LII Foundation
 *
 * Shared footer extracted from portfolio and engagements pages.
 * Oat & Obsidian semantic tokens only.
 */

export function WorkspaceFooter() {
  return (
    <footer className="py-6 px-6 border-t border-theme">
      <div className="max-w-[1440px] mx-auto flex flex-col md:flex-row justify-between items-center gap-4">
        <div className="text-content-tertiary text-sm font-sans">
          {/* Sprint 976: the year was fixed at 2025; same form as the marketing footer. */}
          &copy; {new Date().getFullYear()} Paciolus LLC. Built for Financial Professionals.
        </div>
        <div className="text-content-tertiary text-sm font-sans">
          Uploaded files are not kept after analysis.
        </div>
      </div>
    </footer>
  );
}
