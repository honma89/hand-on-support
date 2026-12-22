import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";
import { toast } from "@/lib/hooks/use-toast";
import { fetchPage } from "@/lib/pagination";
import type { User, UserRole } from "@/lib/types";

export interface UserListFilters {
  q?: string;
  role?: string;
  /** "true" or "false". */
  is_active?: string;
}

export function useUsersPage(page: number, filters: UserListFilters) {
  return useQuery({
    queryKey: ["admin", "users", page, filters],
    queryFn: () => fetchPage<User>("/users", page, { ...filters }),
    // Keep the current rows on screen while the next page loads.
    placeholderData: keepPreviousData,
  });
}

export interface AdminUserUpdateInput {
  role?: UserRole;
  is_active?: boolean;
}

export function useUpdateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ userId, data }: { userId: string; data: AdminUserUpdateInput }) =>
      (await apiClient.put<User>(`/users/${userId}`, data)).data,
    onError: (error) => toast.error(error),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "dashboard"] });
    },
  });
}
