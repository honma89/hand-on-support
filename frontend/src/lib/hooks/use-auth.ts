import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { apiClient } from "@/lib/api-client";
import { endSession, startSession, waitForRefresh } from "@/lib/session";
import type { User } from "@/lib/types";

interface AuthResponse {
  access_token: string;
  user: User;
}

export function useCurrentUser() {
  return useQuery({
    queryKey: ["auth", "me"],
    queryFn: async () => (await apiClient.get<User>("/auth/me")).data,
    retry: false,
  });
}

export function useLogin(redirectTo?: string) {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: async (data: { email: string; password: string }) =>
      (await apiClient.post<AuthResponse>("/auth/login", data)).data,
    onSuccess: (data) => {
      startSession(data.access_token);
      queryClient.setQueryData(["auth", "me"], data.user);
      const isSafeInternalPath = !!redirectTo && redirectTo.startsWith("/") && !redirectTo.startsWith("//");
      router.push(isSafeInternalPath ? redirectTo : "/dashboard");
    },
  });
}

export function useRegister() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: async (data: {
      email: string;
      password: string;
      full_name: string;
      phone_number?: string;
    }) => (await apiClient.post<AuthResponse>("/auth/register", data)).data,
    onSuccess: (data) => {
      startSession(data.access_token);
      queryClient.setQueryData(["auth", "me"], data.user);
      router.push("/dashboard");
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: async () => {
      await waitForRefresh();
      return apiClient.post("/auth/logout");
    },
    onSuccess: () => {
      endSession();
      queryClient.setQueryData(["auth", "me"], null);
      queryClient.clear();
      router.push("/login");
    },
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: {
      full_name: string;
      phone_number: string | null;
      dzongkhag: string | null;
      bio: string | null;
      skills: string | null;
    }) => (await apiClient.put<User>("/users/me", data)).data,
    onSuccess: (user) => queryClient.setQueryData(["auth", "me"], user),
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: async (data: { current_password: string; new_password: string }) =>
      apiClient.post("/auth/change-password", data),
  });
}
