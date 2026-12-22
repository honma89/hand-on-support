"use client";

import Link from "next/link";
import { ConfirmDialog } from "@/components/common/confirm-dialog";
import { EmptyState } from "@/components/common/empty-state";
import { EventRowListSkeleton } from "@/components/common/loading-skeletons";
import { EventStatusBadge } from "@/components/events/event-status-badge";
import { useCancelRegistration, useMyRegistrations } from "@/lib/hooks/use-events";
import { toast } from "@/lib/hooks/use-toast";
import type { RegistrationWithEvent } from "@/lib/types";

function isOver({ event }: RegistrationWithEvent) {
  return event.status === "completed" || new Date(event.end_datetime) <= new Date();
}

function SignupRow({ registration }: { registration: RegistrationWithEvent }) {
  const { event, status } = registration;
  const withdraw = useCancelRegistration(event.id);
  const isWaitlisted = status === "waitlisted";
  const canWithdraw = !isOver(registration) && event.status !== "cancelled";

  const handleWithdraw = async () => {
    try {
      await withdraw.mutateAsync();
      toast.success(isWaitlisted ? "You left the waitlist" : "You've withdrawn", event.title);
    } catch (err) {
      toast.error(err);
      throw err; // keeps the dialog open
    }
  };

  return (
    <li className="glass-card flex flex-wrap items-center justify-between gap-md rounded-xl p-md shadow-ambient">
      <div className="min-w-0">
        <div className="mb-xs flex flex-wrap items-center gap-sm">
          <Link
            href={`/events/${event.id}`}
            className="font-headline-md text-headline-md text-on-surface hover:text-primary hover:underline"
          >
            {event.title}
          </Link>
          {event.status === "cancelled" ? (
            <EventStatusBadge status="cancelled" />
          ) : (
            canWithdraw && (
              <span
                className={`rounded-full px-3 py-1 font-label-md text-label-md ${
                  isWaitlisted
                    ? "bg-secondary-container/10 text-secondary"
                    : "bg-primary-container text-on-primary-container"
                }`}
              >
                {isWaitlisted ? "On the waitlist" : "Registered"}
              </span>
            )
          )}
        </div>
        <p className="font-body-md text-sm text-on-surface-variant">
          {new Date(event.start_datetime).toLocaleString(undefined, {
            dateStyle: "medium",
            timeStyle: "short",
          })}{" "}
          · {event.location_detail ? `${event.location_detail}, ` : ""}
          {event.dzongkhag}
        </p>
      </div>

      {canWithdraw && (
        <ConfirmDialog
          title={isWaitlisted ? "Leave the waitlist?" : "Withdraw from this event?"}
          description={
            isWaitlisted
              ? "If you join again later, you'll be at the back of the waitlist."
              : "Your spot goes to the next person waiting. If the event is full, you may not get it back."
          }
          confirmLabel={isWaitlisted ? "Leave waitlist" : "Withdraw"}
          cancelLabel="Stay signed up"
          icon="event_busy"
          onConfirm={handleWithdraw}
          trigger={
            <button
              disabled={withdraw.isPending}
              className="btn-secondary inline-flex items-center gap-xs rounded-full px-md py-sm text-sm"
            >
              {isWaitlisted ? "Leave waitlist" : "Withdraw"}
            </button>
          }
        />
      )}
    </li>
  );
}

function Section({ title, items }: { title: string; items: RegistrationWithEvent[] }) {
  if (items.length === 0) return null;
  return (
    <section className="mb-lg">
      <h2 className="mb-sm font-headline-md text-headline-md text-on-surface">{title}</h2>
      <ul className="grid gap-gutter">
        {items.map((r) => (
          <SignupRow key={r.id} registration={r} />
        ))}
      </ul>
    </section>
  );
}

export default function MySignupsPage() {
  const { data, isLoading, isError } = useMyRegistrations();

  const active = data?.filter((r) => r.status !== "cancelled") ?? [];
  const byStart = (a: RegistrationWithEvent, b: RegistrationWithEvent) =>
    Date.parse(a.event.start_datetime) - Date.parse(b.event.start_datetime);
  const upcoming = active.filter((r) => !isOver(r)).sort(byStart);
  // Someone still waiting when the event ended never took part.
  const past = active
    .filter((r) => isOver(r) && r.status === "registered")
    .sort((a, b) => byStart(b, a));

  return (
    <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
      <div className="mx-auto max-w-4xl">
        <h1 className="mb-xs font-display-lg text-headline-lg md:text-display-lg text-on-surface">
          My Sign-ups
        </h1>
        <p className="mb-lg font-body-lg text-body-lg text-on-surface-variant">
          Events you&apos;ve joined or are waiting for a spot in.
        </p>

        {isLoading && <EventRowListSkeleton />}
        {isError && (
          <EmptyState
            variant="error"
            title="We couldn't load your sign-ups"
            description="Something went wrong reaching the server. Check your connection and try again."
          />
        )}
        {data && upcoming.length === 0 && (
          <EmptyState
            className="mb-lg"
            icon="event_available"
            title="Nothing coming up"
            description="Find an event near you and sign up."
            action={
              <Link
                href="/events"
                className="btn-primary inline-flex items-center rounded-full px-md py-sm"
              >
                Browse events
              </Link>
            }
          />
        )}
        <Section title="Coming up" items={upcoming} />
        <Section title="Past events" items={past} />
      </div>
    </main>
  );
}
