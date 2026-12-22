"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { EVENT_CATEGORIES, EVENT_DISTRICTS } from "@/lib/constants/bhutan";
import { useEventsPage } from "@/lib/hooks/use-events";
import { useListControls } from "@/lib/hooks/use-list-controls";
import { EventCard } from "@/components/events/event-card";
import {
  EventsFilterBar,
  EMPTY_EVENT_FILTERS,
  type EventFilters,
} from "@/components/events/events-filter-bar";
import { EventCardGridSkeleton } from "@/components/common/loading-skeletons";
import { Pagination } from "@/components/common/pagination";
import { EmptyState } from "@/components/common/empty-state";

/** Only values the dropdowns offer, so the page never filters by something it can't show. */
function known(options: readonly string[], value: string | null): string {
  return options.find((option) => option.toLowerCase() === value?.toLowerCase()) ?? "";
}

export default function EventsPage() {
  return (
    <Suspense fallback={null}>
      <EventsFromLink />
    </Suspense>
  );
}

/** Lets links open the list already filtered, e.g. /events?category=Health or ?q=hiking. */
function EventsFromLink() {
  const params = useSearchParams();
  return (
    <EventList
      key={params.toString()}
      initial={{
        ...EMPTY_EVENT_FILTERS,
        query: params.get("q") ?? "",
        category: known(EVENT_CATEGORIES, params.get("category")),
        dzongkhag: known(EVENT_DISTRICTS, params.get("dzongkhag")),
      }}
    />
  );
}

function EventList({ initial }: { initial: EventFilters }) {
  const { filters, setFilters, search, page, setPage } = useListControls<EventFilters>(initial);
  const isFiltered = !!(search || filters.category || filters.dzongkhag);
  const { data, isLoading, isError } = useEventsPage(page, {
    q: search,
    category: filters.category,
    dzongkhag: filters.dzongkhag,
    status: "published",
    upcoming_only: filters.upcomingOnly,
    // With past events included, "soonest" would start with the oldest.
    sort_by: filters.upcomingOnly ? "soonest" : "latest",
  });
  const events = data?.items;

  return (
    <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-xs font-display-lg text-headline-lg text-on-surface md:text-display-lg text-balance">
          {filters.upcomingOnly ? "Upcoming Opportunities" : "All Events"}
        </h1>
        <p className="mb-lg font-body-lg text-body-lg text-on-surface-variant text-pretty">
          Find a community service event near you and start earning Point Bank rewards.
        </p>

        <div className="mb-lg">
          <EventsFilterBar value={filters} onChange={setFilters} />
        </div>

        {/* Loading: skeleton grid matching the real card layout. */}
        {isLoading && <EventCardGridSkeleton />}

        {/* Error: friendly, retry-able empty state. */}
        {isError && (
          <EmptyState
            variant="error"
            title="We couldn't load events"
            description="Something went wrong reaching the server. Please check your connection and try again."
          />
        )}

        {/* Loaded but nothing matches. Distinguish "no events at all" from
            "no events for these filters" so the CTA makes sense. */}
        {data?.total === 0 && (
          <EmptyState
            icon={isFiltered ? "search_off" : "event_busy"}
            title={isFiltered ? "No matching events" : filters.upcomingOnly ? "No upcoming events yet" : "No events yet"}
            description={
              isFiltered
                ? "Try widening your filters — a different district or category might have openings."
                : "There are no opportunities posted right now. Check back soon — new events are added regularly."
            }
          />
        )}

        {events && events.length > 0 && (
          <div className="grid gap-gutter sm:grid-cols-2 lg:grid-cols-3">
            {events.map((event) => (
              // Public list: every event is already published, so hide the
              // status pill to keep the card clean.
              <EventCard key={event.id} event={event} showStatus={false} />
            ))}
          </div>
        )}

        {data && (
          <Pagination page={page} total={data.total} onPageChange={setPage} label="events" />
        )}
      </div>
    </main>
  );
}
