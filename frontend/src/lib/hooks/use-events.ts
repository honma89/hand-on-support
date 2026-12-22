import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";
import { fetchPage } from "@/lib/pagination";
import type {
  AttendancePublic,
  AttendanceStatus,
  EventDetail,
  EventPublic,
  EventStatus,
  RegistrationWithEvent,
  RegistrationWithUser,
} from "@/lib/types";

export interface EventCreateInput {
  title: string;
  description: string;
  category: string;
  dzongkhag: string;
  location_detail?: string;
  start_datetime: string;
  end_datetime: string;
  capacity?: number;
  points_reward: number;
  status: EventStatus;
  image_url?: string;
  location_id?: string;
}


/** Only what changed. Null clears an optional field. */
export type EventUpdateInput = Partial<
  Omit<EventCreateInput, "location_detail" | "capacity" | "image_url">
> & {
  location_detail?: string | null;
  capacity?: number | null;
  image_url?: string | null;
};

export function useEvents(params?: { category?: string; dzongkhag?: string }) {
  return useQuery({
    queryKey: ["events", params],
    queryFn: async () =>
      (
        await apiClient.get<EventPublic[]>("/events", {
          params: { status: "published", upcoming_only: true, ...params },
        })
      ).data,
  });
}

export interface EventListFilters {
  q?: string;
  status?: string;
  category?: string;
  dzongkhag?: string;
  upcoming_only?: boolean;
  organizer_id?: string;
  sort_by?: "soonest" | "latest";
  /** Leave out the current user's own events. */
  exclude_own?: boolean;
}

/**
 * One page of events. The backend decides which ones the current user may
 * see: admins everything, organizers their own plus published ones,
 * everyone else published only.
 */
export function useEventsPage(page: number, filters: EventListFilters, enabled = true) {
  return useQuery({
    queryKey: ["events", "page", page, filters],
    queryFn: () => fetchPage<EventPublic>("/events", page, { ...filters }),
    // Keep the current rows on screen while the next page loads.
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useEvent(eventId: string) {
  return useQuery({
    queryKey: ["events", eventId],
    queryFn: async () => (await apiClient.get<EventDetail>(`/events/${eventId}`)).data,
    enabled: !!eventId,
  });
}

export function useMyRegistrations() {
  return useQuery({
    queryKey: ["registrations", "me"],
    queryFn: async () =>
      (await apiClient.get<RegistrationWithEvent[]>("/registrations/me")).data,
  });
}

export function useRegisterForEvent(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => apiClient.post(`/events/${eventId}/register`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["events", eventId] });
      queryClient.invalidateQueries({ queryKey: ["registrations", "me"] });
    },
  });
}

export function useCreateEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: EventCreateInput) =>
      (await apiClient.post<EventPublic>("/events", data)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "dashboard"] });
    },
  });
}

export function useUpdateEvent(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: EventUpdateInput) =>
      (await apiClient.patch<EventPublic>(`/events/${eventId}`, data)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "dashboard"] });
    },
  });
}

export function useUploadEventImage() {
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      // IMPORTANT: don't set Content-Type here. The instance default sets
      // it to application/json, but a multipart request needs a boundary
      // parameter that only the browser can generate -- setting `undefined`
      // lets axios delete the default and let the browser fill it in
      // correctly (e.g. "multipart/form-data; boundary=----WebKit...").
      const response = await apiClient.post<{ url: string }>("/uploads/event-image", formData, {
        headers: { "Content-Type": undefined },
      });
      return response.data.url;
    },
  });
}

export function useEventRegistrations(eventId: string) {
  return useQuery({
    queryKey: ["events", eventId, "registrations"],
    queryFn: async () =>
      (await apiClient.get<RegistrationWithUser[]>(`/events/${eventId}/registrations`)).data,
    enabled: !!eventId,
  });
}

/** Attendance saved so far, for the event's organizer and admins. */
export function useEventAttendance(eventId: string) {
  return useQuery({
    queryKey: ["events", eventId, "attendance"],
    queryFn: async () =>
      (await apiClient.get<AttendancePublic[]>(`/events/${eventId}/attendance`)).data,
    enabled: !!eventId,
  });
}

export function useMarkBulkAttendance(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (records: { user_id: string; status: AttendanceStatus }[]) =>
      (
        await apiClient.post(`/events/${eventId}/attendance/bulk`, { records })
      ).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "dashboard"] });
      // Returned so "saving" lasts until the page has the new attendance.
      return queryClient.invalidateQueries({ queryKey: ["events", eventId] });
    },
  });
}

export function useCancelRegistration(eventId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => apiClient.delete(`/events/${eventId}/register`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["events", eventId] });
      queryClient.invalidateQueries({ queryKey: ["registrations", "me"] });
    },
  });
}
