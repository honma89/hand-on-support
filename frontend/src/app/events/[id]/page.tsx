"use client";

import { use, useState } from "react";
import { EventStatusBadge } from "@/components/events/event-status-badge";
import { Button } from "@/components/ui/button";
import { useCurrentUser } from "@/lib/hooks/use-auth";
import {
  useCancelRegistration,
  useEvent,
  useMyRegistrations,
  useRegisterForEvent,
} from "@/lib/hooks/use-events";
import { toast } from "@/lib/hooks/use-toast";

function formatDateRange(startIso: string, endIso: string) {
  const start = new Date(startIso);
  const end = new Date(endIso);
  const dateStr = start.toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
  const timeStr = `${start.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })} – ${end.toLocaleTimeString(
    "en-US",
    { hour: "numeric", minute: "2-digit" },
  )}`;
  return `${dateStr} · ${timeStr}`;
}

export default function EventDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: event, isLoading } = useEvent(id);
  const { data: user } = useCurrentUser();
  const { data: myRegistrations } = useMyRegistrations();
  const registerMutation = useRegisterForEvent(id);
  const [imageFailed, setImageFailed] = useState(false);
  const cancelMutation = useCancelRegistration(id);

  const myRegistration = myRegistrations?.find((r) => r.event_id === id && r.status !== "cancelled");

  if (isLoading) {
    return (
      <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
        <p className="text-on-surface-variant font-body-md text-body-md">Loading event…</p>
      </main>
    );
  }

  if (!event) {
    return (
      <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
        <p className="text-error font-body-md text-body-md">Event not found.</p>
      </main>
    );
  }

  const isOver =
    event.status === "cancelled" ||
    event.status === "completed" ||
    new Date(event.end_datetime) <= new Date();
  const closedMessage =
    event.status === "cancelled"
      ? "This event has been cancelled."
      : isOver
        ? "This event has already finished."
        : event.status === "draft"
          ? "This event isn't open for registration right now."
          : null;
  const isFull = event.spots_remaining !== null && event.spots_remaining <= 0;

  return (
    <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
      <div className="max-w-3xl mx-auto">
        {event.image_url && !imageFailed && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={event.image_url}
            alt={`${event.title} event photo`}
            onError={() => setImageFailed(true)}
            className="mb-md h-56 w-full rounded-xl object-cover md:h-80"
          />
        )}
        <div className="mb-sm flex flex-wrap items-center gap-xs">
          <span className="inline-flex bg-secondary-container/10 text-secondary px-sm py-xs rounded-full font-label-md text-label-md">
            {event.category}
          </span>
          {event.status !== "published" && <EventStatusBadge status={event.status} />}
        </div>
        <h1 className="font-display-lg text-headline-lg md:text-display-lg text-on-surface mb-md">
          {event.title}
        </h1>

        <div className="grid gap-sm sm:grid-cols-2 mb-lg font-body-md text-body-md text-on-surface-variant">
          <div className="flex items-center gap-xs">
            <span className="material-symbols-outlined text-lg">calendar_month</span>
            {formatDateRange(event.start_datetime, event.end_datetime)}
          </div>
          <div className="flex items-center gap-xs">
            <span className="material-symbols-outlined text-lg">location_on</span>
            {event.dzongkhag}
            {event.location_detail ? ` — ${event.location_detail}` : ""}
          </div>
          <div className="flex items-center gap-xs text-primary font-label-md text-label-md">
            <span className="material-symbols-outlined text-lg">stars</span>
            {event.points_reward} points on completion
          </div>
          <div className="flex items-center gap-xs">
            <span className="material-symbols-outlined text-lg">group</span>
            {event.capacity
              ? `${event.registered_count} / ${event.capacity} registered`
              : `${event.registered_count} registered`}
          </div>
        </div>

        <div className="glass-card rounded-xl p-md mb-lg">
          <p className="font-body-md text-body-md text-on-surface-variant whitespace-pre-line leading-relaxed">
            {event.description}
          </p>
        </div>

        {closedMessage && (
          <p className="mb-md font-body-md text-body-md text-on-surface">{closedMessage}</p>
        )}

        {!user && !closedMessage && (
          <p className="font-body-md text-body-md text-on-surface-variant">
            Log in to register for this event.
          </p>
        )}

        {user && !myRegistration && !closedMessage && (
          <Button
            size="lg"
            className="rounded-full"
            onClick={() => registerMutation.mutate(undefined, { onError: (e) => toast.error(e) })}
            disabled={registerMutation.isPending}
          >
            {registerMutation.isPending
              ? "Registering…"
              : isFull
                ? "Join waitlist"
                : "Register for this event"}
          </Button>
        )}

        {/* Unpublishing keeps people's spots, so they can still give theirs up. */}
        {user && myRegistration && !isOver && (
          <div className="flex items-center gap-sm">
            <span className="rounded-full bg-primary-container/20 px-sm py-xs font-label-md text-label-md text-primary">
              {myRegistration.status === "waitlisted" ? "You're on the waitlist" : "You're registered"}
            </span>
            <Button
              variant="outline"
              className="rounded-full"
              onClick={() => cancelMutation.mutate(undefined, { onError: (e) => toast.error(e) })}
              disabled={cancelMutation.isPending}
            >
              {cancelMutation.isPending ? "Cancelling…" : "Cancel registration"}
            </Button>
          </div>
        )}
      </div>
    </main>
  );
}
