import { useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Inbox,
} from "lucide-react";

/**
 * Reusable theme-aware enterprise data table with sorting and pagination.
 */
export default function DataTable({
  title,
  subtitle,
  headerRight,
  columns,
  data = [],
  rowKey,
  onRowClick,
  emptyTitle = "No matching records found",
  emptyDescription = "Try adjusting your search or filter criteria.",
  pageSize: initialPageSize = 12,
  minWidth = "min-w-[820px]",
}) {
  const [sortConfig, setSortConfig] = useState({ key: null, direction: "asc" });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(initialPageSize);

  const handleSort = (col) => {
    if (!col.sortable) return;
    setPage(1);
    setSortConfig((prev) => {
      if (prev.key === col.key) {
        return {
          key: col.key,
          direction: prev.direction === "asc" ? "desc" : "asc",
        };
      }
      return { key: col.key, direction: "asc" };
    });
  };

  const sortedData = useMemo(() => {
    if (!sortConfig.key) return data;
    const col = columns.find((c) => c.key === sortConfig.key);
    if (!col) return data;

    const getVal = (row) =>
      typeof col.sortValue === "function" ? col.sortValue(row) : row[col.key];

    return [...data].sort((a, b) => {
      const va = getVal(a);
      const vb = getVal(b);

      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;

      const na = Number(va);
      const nb = Number(vb);
      let cmp = 0;
      if (
        typeof va !== "boolean" &&
        typeof vb !== "boolean" &&
        va !== "" &&
        vb !== "" &&
        Number.isFinite(na) &&
        Number.isFinite(nb)
      ) {
        cmp = na - nb;
      } else {
        cmp = String(va).localeCompare(String(vb), undefined, {
          numeric: true,
          sensitivity: "base",
        });
      }

      return sortConfig.direction === "asc" ? cmp : -cmp;
    });
  }, [data, columns, sortConfig]);

  const totalPages = Math.max(1, Math.ceil(sortedData.length / pageSize));
  const safePage = Math.min(page, totalPages);

  const pagedData = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return sortedData.slice(start, start + pageSize);
  }, [sortedData, safePage, pageSize]);

  const startRow = sortedData.length === 0 ? 0 : (safePage - 1) * pageSize + 1;
  const endRow = Math.min(safePage * pageSize, sortedData.length);

  return (
    <div className="mr-card overflow-hidden rounded-2xl">
      {(title || subtitle || headerRight) && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--mr-border)] px-5 py-4">
          <div>
            {title && (
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                {subtitle}
              </p>
            )}
          </div>
          {headerRight}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className={`w-full ${minWidth} text-left text-sm`}>
          <thead className="border-b border-[var(--mr-border)] bg-slate-50/90 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:bg-[#112748] dark:text-slate-300">
            <tr>
              {columns.map((col) => {
                const isSorted = sortConfig.key === col.key;
                return (
                  <th
                    key={col.key}
                    className={`px-5 py-3.5 ${col.align === "right" ? "text-right" : ""} ${col.headerClassName || ""}`}
                  >
                    {col.sortable ? (
                      <button
                        type="button"
                        onClick={() => handleSort(col)}
                        className={`inline-flex items-center gap-1.5 font-semibold uppercase tracking-wider transition hover:text-slate-900 dark:hover:text-white ${
                          isSorted
                            ? "text-blue-700 dark:text-cyan-300"
                            : "text-slate-500 dark:text-slate-300"
                        }`}
                      >
                        <span>{col.label}</span>
                        {isSorted ? (
                          sortConfig.direction === "asc" ? (
                            <ArrowUp size={13} />
                          ) : (
                            <ArrowDown size={13} />
                          )
                        ) : (
                          <ArrowUpDown size={13} className="opacity-50" />
                        )}
                      </button>
                    ) : (
                      col.label
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>

          <tbody className="divide-y divide-[var(--mr-border)]">
            {pagedData.length > 0 ? (
              pagedData.map((row, index) => {
                const key =
                  typeof rowKey === "function"
                    ? rowKey(row, index)
                    : row[rowKey] ?? index;
                return (
                  <tr
                    key={key}
                    onClick={onRowClick ? () => onRowClick(row) : undefined}
                    className={`transition-colors ${
                      onRowClick
                        ? "cursor-pointer hover:bg-blue-50/40 dark:hover:bg-blue-500/10"
                        : "hover:bg-slate-50/80 dark:hover:bg-white/[0.03]"
                    }`}
                  >
                    {columns.map((col) => (
                      <td
                        key={col.key}
                        className={`px-5 py-3.5 ${
                          col.align === "right" ? "text-right" : ""
                        } ${col.cellClassName || "text-slate-700 dark:text-slate-200"}`}
                      >
                        {typeof col.render === "function"
                          ? col.render(row)
                          : row[col.key] ?? "—"}
                      </td>
                    ))}
                  </tr>
                );
              })
            ) : (
              <tr>
                <td colSpan={columns.length} className="px-5 py-14 text-center">
                  <div className="mx-auto flex max-w-sm flex-col items-center">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400 dark:bg-[#112748] dark:text-slate-400">
                      <Inbox size={22} />
                    </div>
                    <p className="mt-3 text-sm font-semibold text-slate-800 dark:text-white">
                      {emptyTitle}
                    </p>
                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                      {emptyDescription}
                    </p>
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      {sortedData.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--mr-border)] bg-slate-50/60 px-5 py-3 text-xs text-slate-500 dark:bg-[#0a192f]/60 dark:text-slate-400">
          <div className="flex items-center gap-3">
            <span className="num-tabular">
              Showing{" "}
              <strong className="text-slate-800 dark:text-white">
                {startRow}
              </strong>
              –
              <strong className="text-slate-800 dark:text-white">
                {endRow}
              </strong>{" "}
              of{" "}
              <strong className="text-slate-800 dark:text-white">
                {sortedData.length}
              </strong>
            </span>

            <select
              aria-label="Rows per page"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              className="mr-input rounded-lg px-2 py-1 text-xs font-medium"
            >
              {[10, 12, 25, 50].map((size) => (
                <option
                  key={size}
                  value={size}
                  className="bg-white text-slate-900 dark:bg-[#0d1f3a] dark:text-slate-100"
                >
                  {size} / page
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={safePage <= 1}
              className="mr-btn-secondary inline-flex h-8 w-8 items-center justify-center rounded-lg disabled:opacity-40"
              aria-label="Previous page"
            >
              <ChevronLeft size={15} />
            </button>

            <span className="num-tabular px-2 font-medium text-slate-700 dark:text-slate-200">
              Page {safePage} of {totalPages}
            </span>

            <button
              type="button"
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={safePage >= totalPages}
              className="mr-btn-secondary inline-flex h-8 w-8 items-center justify-center rounded-lg disabled:opacity-40"
              aria-label="Next page"
            >
              <ChevronRight size={15} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
