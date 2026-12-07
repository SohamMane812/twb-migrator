/** Prominent statement of what the user is looking at: synthetic data, real metadata without data, or supplied data. */
import type { DashboardSummary } from '../api/schemas'

export function DataBanner({ summary }: { summary: DashboardSummary }) {
  if (summary.data_label === 'synthetic-fixture') {
    return (
      <div className="banner banner-synthetic" role="note" data-banner="synthetic">
        <strong>SYNTHETIC TEST DATA.</strong> Hand-written fixture rows used to exercise the engine — not data from any real
        workbook. Results are not validated against Tableau.
      </div>
    )
  }
  if (summary.cards_execution_ready === 0) {
    return (
      <div className="banner banner-metadata" role="note" data-banner="metadata-only">
        <strong>Real Tableau metadata</strong> from <code>{summary.workbook_file}</code>. Its source data has not been supplied, so
        every data card shows the missing-data state. Nothing is fabricated.
      </div>
    )
  }
  return (
    <div className="banner banner-data" role="note" data-banner="supplied-data">
      <strong>Supplied data</strong> for <code>{summary.workbook_file}</code> ({summary.cards_execution_ready} of {summary.cards} cards
      ready). Results have not been compared with the Tableau rendering.
    </div>
  )
}
