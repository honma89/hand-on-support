"use client";

import { use } from "react";
import { EmptyState } from "@/components/common/empty-state";
import { EventForm } from "@/components/events/event-form";
import { useCurrentUser } from "@/lib/hooks/use-auth";
import { useEvent } from "@/lib/hooks/use-events";

export default function EditEventPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: event, isError } = useEvent(id);
  const { data: user } = useCurrentUser();

  if (event && user) {
    const canManage = user.role === "admin" || event.organizer_id === user.id;
    const isOpen = event.status === "draft" || event.status === "published";
    if (canManage && isOpen) return <EventForm event={event} />;
  }

  return (
    <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
      <div className="mx-auto max-w-2xl">
        {isError || (event && user) ? (
          <EmptyState
            variant="error"
            title="You can't edit this event"
            description="It may be cancelled or completed, or it belongs to another organizer."
          />
        ) : (
          <p className="font-body-md text-body-md text-on-surface-variant">Loading event…</p>
        )}
      </div>
    </main>
  );
}
