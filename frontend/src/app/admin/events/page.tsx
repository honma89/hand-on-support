"use client";

import Link from "next/link";
import { useEventsPage } from "@/lib/hooks/use-events";
import { ListFilters, CATEGORY_FILTER, DZONGKHAG_FILTER, STATUS_FILTER } from "@/components/common/list-filters";
import { Pagination } from "@/components/common/pagination";
import { useListControls } from "@/lib/hooks/use-list-controls";
import { EventStatusBadge } from "@/components/events/event-status-badge";
import { EventManageActions } from "@/components/events/event-manage-actions";
import { EmptyState } from "@/components/common/empty-state";
import { EventRowListSkeleton } from "@/components/common/loading-skeletons";
import type { EventPublic } from "@/lib/types";

function EventRow({ event }: { event: EventPublic }) {
  return (
    <div className="glass-card flex flex-wrap items-center justify-between gap-md rounded-xl p-md shadow-ambient">
      <div>
        <div className="mb-xs flex flex-wrap items-center gap-sm">
          <p className="font-headline-md text-headline-md text-on-surface">{event.title}</p>
          <EventStatusBadge status={event.status} />
        </div>
        <p className="font-body-md text-sm text-on-surface-variant">
          {new Date(event.start_datetime).toLocaleString(undefined, {
            dateStyle: "medium",
            timeStyle: "short",
          })}{" "}
          · {event.dzongkhag} · {event.category}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-xs">
        <EventManageActions event={event} />
        <Link
          href={`/organizer/events/${event.id}/attendance`}
          className="inline-flex items-center gap-xs rounded-full px-md py-sm text-sm text-on-surface-variant transition-colors hover:bg-surface-container"
        >
          <span aria-hidden="true" className="material-symbols-outlined text-lg">
            how_to_reg
          </span>
          Attendance
        </Link>
        <Link
          href={`/events/${event.id}`}
          className="inline-flex items-center gap-xs rounded-full px-md py-sm text-sm text-on-surface-variant transition-colors hover:bg-surface-container"
        >
          <span aria-hidden="true" className="material-symbols-outlined text-lg">
            visibility
          </span>
          View
        </Link>
      </div>
    </div>
  );
}

const NO_FILTERS = { query: "", status: "", category: "", dzongkhag: "" };
const SELECTS = [STATUS_FILTER, CATEGORY_FILTER, DZONGKHAG_FILTER];

export default function AdminEventsPage() {
  const { filters, setFilters, search, page, setPage, isFiltered } = useListControls(NO_FILTERS);
  const { data, isLoading, isError } = useEventsPage(page, {
    q: search,
    status: filters.status,
    category: filters.category,
    dzongkhag: filters.dzongkhag,
  });
  const events = data?.items;

  return (
    <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
      <div className="mx-auto max-w-5xl">
        <div className="mb-lg flex flex-wrap items-center justify-between gap-sm">
          <div>
            <Link
              href="/admin"
              className="mb-xs inline-flex items-center gap-xs font-label-md text-label-md text-on-surface-variant hover:text-primary"
            >
              <span aria-hidden="true" className="material-symbols-outlined text-lg">
                arrow_back
              </span>
              Back to dashboard
            </Link>
            <h1 className="font-display-lg text-headline-lg text-on-surface md:text-display-lg">
              Manage Events
            </h1>
            <p className="mt-xs font-body-md text-body-md text-on-surface-variant">
              All events across every organizer, including drafts that aren&apos;t visible to
              volunteers yet.
            </p>
          </div>
          <Link
            href="/organizer/events/new"
            className="btn-primary inline-flex items-center gap-xs rounded-full px-md py-sm"
          >
            <span aria-hidden="true" className="material-symbols-outlined text-lg">
              add_circle
            </span>
            Create Event
          </Link>
        </div>

        <ListFilters
          value={filters}
          onChange={setFilters}
          searchLabel="Search events"
          selects={SELECTS}
        />

        {isLoading && <EventRowListSkeleton />}

        {isError && (
          <EmptyState
            variant="error"
            title="Couldn't load events"
            description="Admin access is required, or the server is unreachable. Try refreshing the page."
          />
        )}

        {data?.total === 0 && isFiltered && (
          <EmptyState
            icon="search_off"
            title="No matching events"
            description="Try a different search or widen your filters."
          />
        )}

        {data?.total === 0 && !isFiltered && (
          <EmptyState
            icon="event_note"
            title="No events created yet"
            description="Once you or another organizer creates an event, it'll show up here for management."
            action={
              <Link
                href="/organizer/events/new"
                className="btn-primary inline-flex items-center gap-xs rounded-full px-md py-sm"
              >
                <span aria-hidden="true" className="material-symbols-outlined text-lg">
                  add_circle
                </span>
                Create the first event
              </Link>
            }
          />
        )}

        {events && events.length > 0 && (
          <div className="grid gap-gutter">
            {events.map((event) => (
              <EventRow key={event.id} event={event} />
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
