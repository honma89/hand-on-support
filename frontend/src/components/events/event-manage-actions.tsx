"use client";

import Link from "next/link";
import { ConfirmDialog } from "@/components/common/confirm-dialog";
import { useUpdateEvent } from "@/lib/hooks/use-events";
import { toast } from "@/lib/hooks/use-toast";
import type { EventPublic, EventStatus } from "@/lib/types";

const PLAIN_BUTTON =
  "inline-flex items-center gap-xs rounded-full px-md py-sm text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function Icon({ name }: { name: string }) {
  return (
    <span aria-hidden="true" className="material-symbols-outlined text-lg">
      {name}
    </span>
  );
}

/**
 * Edit, publish, complete and cancel controls for one event. Shared by the
 * organizer dashboard and the admin list; the API decides who may use them.
 */
export function EventManageActions({ event }: { event: EventPublic }) {
  const updateEvent = useUpdateEvent(event.id);
  const isOpen = event.status === "draft" || event.status === "published";
  const hasStarted = new Date(event.start_datetime) <= new Date();

  const setStatus = async (status: EventStatus, successMsg: string) => {
    try {
      await updateEvent.mutateAsync({ status });
      toast.success(successMsg, event.title);
    } catch (err) {
      toast.error(err);
      throw err; // rethrow so ConfirmDialog keeps its dialog open
    }
  };

  if (!isOpen) return null;

  return (
    <>
      <Link
        href={`/organizer/events/${event.id}/edit`}
        className={`${PLAIN_BUTTON} text-on-surface-variant hover:bg-surface-container`}
      >
        <Icon name="edit" />
        Edit
      </Link>

      {/* Publishing a draft is non-destructive, so no confirmation needed. */}
      {event.status === "draft" && (
        <button
          onClick={() => setStatus("published", "Event published").catch(() => {})}
          disabled={updateEvent.isPending}
          className="btn-primary inline-flex items-center gap-xs rounded-full px-md py-sm text-sm"
        >
          <Icon name="publish" />
          Publish
        </button>
      )}

      {event.status === "published" && hasStarted && (
        <ConfirmDialog
          title="Mark this event as completed?"
          description="Sign-ups will close. You can still mark and correct attendance."
          confirmLabel="Mark completed"
          cancelLabel="Not yet"
          icon="task_alt"
          tone="default"
          onConfirm={() => setStatus("completed", "Event completed")}
          trigger={
            <button
              disabled={updateEvent.isPending}
              className="btn-primary inline-flex items-center gap-xs rounded-full px-md py-sm text-sm"
            >
              <Icon name="task_alt" />
              Mark completed
            </button>
          }
        />
      )}

      {/* Unpublishing hides the event from volunteers, so confirm. */}
      {event.status === "published" && !hasStarted && (
        <ConfirmDialog
          title="Unpublish this event?"
          description="It will be hidden from volunteers and move back to draft. Anyone already registered keeps their spot, but new sign-ups will pause until you publish again."
          confirmLabel="Unpublish"
          cancelLabel="Keep published"
          icon="unpublished"
          onConfirm={() => setStatus("draft", "Event unpublished")}
          trigger={
            <button
              disabled={updateEvent.isPending}
              className="btn-secondary inline-flex items-center gap-xs rounded-full px-md py-sm text-sm"
            >
              <Icon name="unpublished" />
              Unpublish
            </button>
          }
        />
      )}

      <ConfirmDialog
        title="Cancel this event?"
        description="Registered volunteers will be notified and the event will be marked cancelled. This can't be undone."
        confirmLabel="Yes, cancel event"
        cancelLabel="Keep event"
        icon="cancel"
        onConfirm={() => setStatus("cancelled", "Event cancelled")}
        trigger={
          <button
            disabled={updateEvent.isPending}
            className={`${PLAIN_BUTTON} text-error hover:bg-error/10`}
          >
            <Icon name="cancel" />
            Cancel
          </button>
        }
      />
    </>
  );
}
