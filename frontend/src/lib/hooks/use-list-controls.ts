import { useEffect, useState } from "react";

const SEARCH_DELAY_MS = 300;

/** Filter and page state for a list. `query` is free text; anything else applies at once. */
export function useListControls<F extends { query: string }>(initial: F) {
  const [filters, setFiltersState] = useState(initial);
  const [page, setPage] = useState(0);
  const [search, setSearch] = useState(initial.query);

  // Wait for a pause in typing instead of sending a request per keystroke.
  useEffect(() => {
    const timer = setTimeout(() => setSearch(filters.query.trim()), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [filters.query]);

  const setFilters = (next: F) => {
    setFiltersState(next);
    setPage(0); // the old page number means nothing for a different result set
  };

  const isFiltered = (Object.keys(filters) as (keyof F)[]).some(
    (key) => filters[key] !== initial[key],
  );

  return { filters, setFilters, search, page, setPage, isFiltered };
}
