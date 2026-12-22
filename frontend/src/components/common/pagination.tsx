"use client";

import { useEffect } from "react";
import { PAGE_SIZE } from "@/lib/pagination";

export interface PaginationProps {
  /** Zero-based. */
  page: number;
  total: number;
  onPageChange: (page: number) => void;
  /** What is being listed, e.g. "events". */
  label: string;
}

const BUTTON_CLASS =
  "inline-flex h-11 items-center gap-xs rounded-full border border-outline bg-surface px-4 font-label-md text-label-md text-on-surface transition-colors hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/** "Showing 21–40 of 57" with previous/next buttons (hidden when one page is enough). */
export function Pagination({ page, total, onPageChange, label }: PaginationProps) {
  const lastPage = Math.max(Math.ceil(total / PAGE_SIZE) - 1, 0);

  // The list can shrink while someone is on its last page, e.g. after
  // publishing the only draft left there. Step back instead of showing nothing.
  useEffect(() => {
    if (page > lastPage) onPageChange(lastPage);
  }, [page, lastPage, onPageChange]);

  if (total === 0 || page > lastPage) return null;

  const first = page * PAGE_SIZE + 1;
  const last = Math.min(first + PAGE_SIZE - 1, total);

  return (
    <nav
      aria-label={`Pages of ${label}`}
      className="mt-md flex flex-wrap items-center justify-between gap-sm"
    >
      <p role="status" className="font-body-md text-sm text-on-surface-variant">
        Showing {first}–{last} of {total} {label}
      </p>
      {lastPage > 0 && (
        <div className="flex items-center gap-xs">
          <button
            type="button"
            className={BUTTON_CLASS}
            disabled={page === 0}
            onClick={() => onPageChange(page - 1)}
          >
            Previous
          </button>
          <button
            type="button"
            className={BUTTON_CLASS}
            disabled={page === lastPage}
            onClick={() => onPageChange(page + 1)}
          >
            Next
          </button>
        </div>
      )}
    </nav>
  );
}
