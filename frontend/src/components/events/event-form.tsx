"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { isAxiosError } from "axios";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useCreateEvent, useUpdateEvent, useUploadEventImage } from "@/lib/hooks/use-events";
import { useCurrentUser } from "@/lib/hooks/use-auth";
import { EVENT_CATEGORIES, EVENT_DISTRICTS, MAX_EVENT_POINTS, withCurrent } from "@/lib/constants/bhutan";
import { getErrorMessage, toast } from "@/lib/hooks/use-toast";
import type { EventDetail } from "@/lib/types";

const eventSchema = z
  .object({
    title: z
      .string()
      .min(3, "Title must be at least 3 characters")
      .max(200, "Title must be at most 200 characters"),
    description: z.string().min(1, "Description is required"),
    category: z.string().min(1, "Category is required").max(100),
    dzongkhag: z.string().min(1, "Dzongkhag is required"),
    location_detail: z.string().max(300, "Please keep this under 300 characters").optional(),
    start_datetime: z.string().min(1, "Start date and time is required"),
    end_datetime: z.string().min(1, "End date and time is required"),
    capacity: z.preprocess(
      (val) => (val === "" || val === undefined ? undefined : Number(val)),
      z.number().int().positive("Capacity must be a positive number").optional(),
    ),
    points_reward: z.preprocess(
      (val) => (val === "" || val === undefined ? 10 : Number(val)),
      z
        .number()
        .int()
        .min(0, "Points reward cannot be negative")
        .max(MAX_EVENT_POINTS, `Points reward can be at most ${MAX_EVENT_POINTS}`),
    ),
    status: z.enum(["draft", "published"]),
    // Accepts either a full URL (from the "paste an image URL" field) or a
    // relative path like "/uploads/events/<uuid>.jpg" (from the file
    // upload, which is served from local disk and has no host/protocol).
    image_url: z
      .union([
        z.string().url("Enter a valid URL"),
        z.string().regex(/^\/[^\s]+$/, "Enter a valid URL"),
        z.literal(""),
      ])
      .optional(),
  })
  .refine((data) => new Date(data.end_datetime) > new Date(data.start_datetime), {
    message: "End date/time must be after the start date/time",
    path: ["end_datetime"],
  });

type EventForm = z.infer<typeof eventSchema>;

/** An API date as the local "2030-01-31T09:00" that date inputs use. */
function toInputValue(iso: string): string {
  const date = new Date(iso);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

function toForm(event: EventDetail): Partial<EventForm> {
  return {
    title: event.title,
    description: event.description,
    category: event.category,
    dzongkhag: event.dzongkhag,
    location_detail: event.location_detail ?? "",
    start_datetime: toInputValue(event.start_datetime),
    end_datetime: toInputValue(event.end_datetime),
    capacity: event.capacity ?? undefined,
    points_reward: event.points_reward,
    // Not shown when editing: the dashboard has its own publish controls.
    status: "draft",
    image_url: event.image_url ?? "",
  };
}

/** Creates an event, or edits the one given. */
export function EventForm({ event }: { event?: EventDetail }) {
  const router = useRouter();
  const createEvent = useCreateEvent();
  const updateEvent = useUpdateEvent(event?.id ?? "");
  const saveEvent = event ? updateEvent : createEvent;
  const uploadImage = useUploadEventImage();
  const { data: currentUser } = useCurrentUser();
  const [uploadError, setUploadError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, dirtyFields, isDirty },
  } = useForm<EventForm>({
    resolver: zodResolver(eventSchema),
    defaultValues: event ? toForm(event) : { status: "draft", points_reward: 10 },
  });

  const imageUrl = watch("image_url");

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadError(null);
    try {
      const url = await uploadImage.mutateAsync(file);
      setValue("image_url", url, { shouldValidate: true, shouldDirty: true });
    } catch (err) {
      setUploadError(
        isAxiosError(err)
          ? (err.response?.data?.detail as string | undefined) ?? "Could not upload the image."
          : "Could not upload the image.",
      );
    } finally {
      // Allow re-selecting the same file again later (e.g. after an error).
      e.target.value = "";
    }
  };

  const isAdmin = currentUser?.role === "admin";
  const listPage = isAdmin ? "/admin/events" : "/organizer";

  const onSubmit = handleSubmit(async (data) => {
    const values = {
      title: data.title,
      description: data.description,
      category: data.category,
      dzongkhag: data.dzongkhag,
      location_detail: data.location_detail || null,
      start_datetime: new Date(data.start_datetime).toISOString(),
      end_datetime: new Date(data.end_datetime).toISOString(),
      capacity: data.capacity ?? null,
      points_reward: data.points_reward,
      image_url: data.image_url || null,
    };
    try {
      if (event) {
        // Send only what was edited, so nobody else's changes are overwritten.
        await updateEvent.mutateAsync(
          Object.fromEntries(
            Object.entries(values).filter(([field]) => dirtyFields[field as keyof EventForm]),
          ),
        );
        toast.success("Event updated", data.title);
      } else {
        await createEvent.mutateAsync({
          ...values,
          location_detail: values.location_detail ?? undefined,
          capacity: values.capacity ?? undefined,
          image_url: values.image_url ?? undefined,
          status: data.status,
        });
      }
    } catch {
      return; // shown above the button
    }
    router.push(listPage);
  });

  return (
    <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
      <div className="max-w-2xl mx-auto">
        <Link
          href={listPage}
          className="inline-flex items-center gap-xs font-label-md text-label-md text-on-surface-variant hover:text-primary mb-md"
        >
          <span className="material-symbols-outlined text-lg">arrow_back</span>
          Back to events
        </Link>

        <h1 className="font-display-lg text-headline-lg md:text-display-lg text-on-surface mb-lg">
          {event ? "Edit Event" : "Create Event"}
        </h1>

        <form onSubmit={onSubmit} className="glass-card rounded-xl p-md md:p-lg shadow-ambient space-y-md">
          <div className="space-y-xs">
            <Label htmlFor="title">Title</Label>
            <Input id="title" placeholder="Riverside Cleanup Drive" {...register("title")} />
            {errors.title && <p className="text-sm text-error">{errors.title.message}</p>}
          </div>

          <div className="space-y-xs">
            <Label htmlFor="description">Description</Label>
            <Textarea
              id="description"
              rows={4}
              placeholder="Describe what volunteers will be doing…"
              {...register("description")}
            />
            {errors.description && (
              <p className="text-sm text-error">{errors.description.message}</p>
            )}
          </div>

          <div className="grid gap-md sm:grid-cols-2">
            <div className="space-y-xs">
              <Label htmlFor="category">Category</Label>
              <Select id="category" defaultValue={event?.category ?? ""} {...register("category")}>
                <option value="" disabled>
                  Select a category
                </option>
                {withCurrent(EVENT_CATEGORIES, event?.category).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </Select>
              {errors.category && <p className="text-sm text-error">{errors.category.message}</p>}
            </div>

            <div className="space-y-xs">
              <Label htmlFor="dzongkhag">Dzongkhag</Label>
              <Select id="dzongkhag" defaultValue={event?.dzongkhag ?? ""} {...register("dzongkhag")}>
                <option value="" disabled>
                  Select a dzongkhag
                </option>
                {withCurrent(EVENT_DISTRICTS, event?.dzongkhag).map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </Select>
              {errors.dzongkhag && <p className="text-sm text-error">{errors.dzongkhag.message}</p>}
            </div>
          </div>

          <div className="space-y-xs">
            <Label htmlFor="location_detail">Location detail (optional)</Label>
            <Input
              id="location_detail"
              placeholder="Near Changlimithang Stadium"
              {...register("location_detail")}
            />
            {errors.location_detail && (
              <p className="text-sm text-error">{errors.location_detail.message}</p>
            )}
          </div>

          <div className="grid gap-md sm:grid-cols-2">
            <div className="space-y-xs">
              <Label htmlFor="start_datetime">Start date &amp; time</Label>
              <Input id="start_datetime" type="datetime-local" {...register("start_datetime")} />
              {errors.start_datetime && (
                <p className="text-sm text-error">{errors.start_datetime.message}</p>
              )}
            </div>

            <div className="space-y-xs">
              <Label htmlFor="end_datetime">End date &amp; time</Label>
              <Input id="end_datetime" type="datetime-local" {...register("end_datetime")} />
              {errors.end_datetime && (
                <p className="text-sm text-error">{errors.end_datetime.message}</p>
              )}
            </div>
          </div>

          {event && event.registered_count > 0 && (
            <p className="font-body-md text-sm text-on-surface-variant">
              {event.registered_count === 1
                ? "1 person is registered."
                : `${event.registered_count} people are registered.`}{" "}
              They&apos;ll get a notification if you change the time or place. Lowering the capacity
              doesn&apos;t remove anyone.
            </p>
          )}

          <div className="grid gap-md sm:grid-cols-3">
            <div className="space-y-xs">
              <Label htmlFor="capacity">Capacity (optional)</Label>
              <Input id="capacity" type="number" min={1} placeholder="Unlimited" {...register("capacity")} />
              {errors.capacity && <p className="text-sm text-error">{errors.capacity.message}</p>}
            </div>

            <div className="space-y-xs">
              <Label htmlFor="points_reward">Points reward</Label>
              <Input
                id="points_reward"
                type="number"
                min={0}
                max={MAX_EVENT_POINTS}
                {...register("points_reward")}
              />
              {errors.points_reward && (
                <p className="text-sm text-error">{errors.points_reward.message}</p>
              )}
            </div>

            {!event && (
              <div className="space-y-xs">
                <Label htmlFor="status">Status</Label>
                <Select id="status" {...register("status")}>
                  <option value="draft">Draft</option>
                  <option value="published">Published</option>
                </Select>
                <p className="text-xs text-on-surface-variant">
                  Draft events aren&apos;t visible to volunteers. Choose Published (or publish it
                  later from Manage Events) once it&apos;s ready.
                </p>
              </div>
            )}
          </div>

          <div className="space-y-xs">
            <Label htmlFor="image_upload">Event Image (optional)</Label>
            <div className="flex items-center gap-md flex-wrap">
              {imageUrl && (
                // Plain <img>, not next/image -- uploaded files are served
                // from an arbitrary local-disk URL, not a configured
                // Next.js image domain, and this is intentionally simple.
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={imageUrl}
                  alt="Event preview"
                  className="w-24 h-24 rounded-lg object-cover border border-outline-variant"
                />
              )}
              <div className="flex-1 min-w-[200px]">
                <input
                  id="image_upload"
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={handleFileSelect}
                  disabled={uploadImage.isPending}
                  className="block w-full text-sm text-on-surface-variant file:mr-3 file:rounded-full file:border-0 file:bg-primary-container file:px-4 file:py-2 file:text-sm file:font-semibold file:text-on-primary-container hover:file:bg-primary-fixed-dim"
                />
                <p className="text-xs text-on-surface-variant mt-xs">
                  JPEG, PNG, or WebP, up to 5 MB.{" "}
                  {uploadImage.isPending && "Uploading…"}
                </p>
              </div>
            </div>
            {uploadError && <p className="text-sm text-error">{uploadError}</p>}

            <details className="mt-sm">
              <summary className="text-xs text-on-surface-variant cursor-pointer hover:text-primary">
                Or paste an image URL instead
              </summary>
              <Input
                id="image_url"
                placeholder="https://…"
                className="mt-xs"
                {...register("image_url")}
              />
              {errors.image_url && <p className="text-sm text-error mt-xs">{errors.image_url.message}</p>}
            </details>
          </div>

          {saveEvent.isError && (
            <p className="text-sm text-error">
              {getErrorMessage(saveEvent.error, "Could not save the event. Please check the form and try again.")}
            </p>
          )}

          <div className="flex items-center gap-sm pt-xs">
            <Button type="submit" disabled={saveEvent.isPending || (!!event && !isDirty)}>
              {saveEvent.isPending ? "Saving…" : event ? "Save changes" : "Create event"}
            </Button>
            <Link href={listPage} className="font-label-md text-label-md text-on-surface-variant hover:text-primary">
              Cancel
            </Link>
          </div>
        </form>
      </div>
    </main>
  );
}
