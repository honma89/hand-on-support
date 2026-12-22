"use client";

import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { EVENT_CATEGORIES, EVENT_DISTRICTS } from "@/lib/constants/bhutan";

export interface SelectFilter<K extends string> {
  key: K;
  /** Accessible name, e.g. "Filter by status". */
  label: string;
  /** Text of the "no filter" option, e.g. "All statuses". */
  allLabel: string;
  options: readonly { value: string; label: string }[];
}

const toOptions = (values: readonly string[]) => values.map((v) => ({ value: v, label: v }));

export const CATEGORY_FILTER: SelectFilter<"category"> = {
  key: "category",
  label: "Filter by category",
  allLabel: "All categories",
  options: toOptions(EVENT_CATEGORIES),
};

export const DZONGKHAG_FILTER: SelectFilter<"dzongkhag"> = {
  key: "dzongkhag",
  label: "Filter by dzongkhag (district)",
  allLabel: "All districts",
  options: toOptions(EVENT_DISTRICTS),
};

export const STATUS_FILTER: SelectFilter<"status"> = {
  key: "status",
  label: "Filter by status",
  allLabel: "All statuses",
  options: [
    { value: "draft", label: "Draft" },
    { value: "published", label: "Published" },
    { value: "cancelled", label: "Cancelled" },
    { value: "completed", label: "Completed" },
  ],
};

export interface ListFiltersProps<K extends string> {
  value: Record<K | "query", string>;
  onChange: (next: Record<K | "query", string>) => void;
  searchLabel: string;
  selects: readonly SelectFilter<K>[];
}

/** Search box plus dropdown filters for management lists. Fully controlled. */
export function ListFilters<K extends string>({
  value,
  onChange,
  searchLabel,
  selects,
}: ListFiltersProps<K>) {
  return (
    <div className="glass-card mb-md flex flex-wrap items-center gap-sm rounded-xl p-sm shadow-ambient">
      <Input
        type="search"
        aria-label={searchLabel}
        placeholder={`${searchLabel}…`}
        value={value.query}
        onChange={(e) => onChange({ ...value, query: e.target.value })}
        className="h-11 min-w-48 flex-1 bg-surface-container-low"
      />
      {selects.map((select) => (
        <Select
          key={select.key}
          aria-label={select.label}
          value={value[select.key]}
          onChange={(e) => onChange({ ...value, [select.key]: e.target.value })}
          className="h-11 w-full py-0 sm:w-auto"
        >
          <option value="">{select.allLabel}</option>
          {select.options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      ))}
    </div>
  );
}
