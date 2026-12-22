import { apiClient } from "@/lib/api-client";

export const PAGE_SIZE = 20;

export interface Page<T> {
  items: T[];
  /** Matches across all pages, not just this one. */
  total: number;
}

/** Fetches one page (zero-based) of a list endpoint. Empty filter values are left out. */
export async function fetchPage<T>(
  url: string,
  page: number,
  filters: Record<string, string | boolean | undefined>,
): Promise<Page<T>> {
  const active = Object.fromEntries(
    Object.entries(filters).filter(([, value]) => value !== "" && value !== undefined),
  );
  const { data, headers } = await apiClient.get<T[]>(url, {
    params: { ...active, offset: page * PAGE_SIZE, limit: PAGE_SIZE },
  });
  return { items: data, total: Number(headers["x-total-count"] ?? data.length) };
}
