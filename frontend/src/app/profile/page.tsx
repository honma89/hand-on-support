"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { EVENT_DISTRICTS, withCurrent } from "@/lib/constants/bhutan";
import { useChangePassword, useCurrentUser, useUpdateProfile } from "@/lib/hooks/use-auth";
import { getErrorMessage, toast } from "@/lib/hooks/use-toast";
import type { User } from "@/lib/types";

const CARD_CLASS = "glass-card rounded-xl p-md md:p-lg shadow-ambient space-y-md";

const profileSchema = z.object({
  full_name: z.string().trim().min(2, "Enter your full name").max(150, "That name is too long"),
  phone_number: z.string().trim().max(20, "That phone number is too long"),
  dzongkhag: z.string(),
  bio: z.string().trim().max(1000, "Please keep this under 1,000 characters"),
  skills: z.string().trim().max(500, "Please keep this under 500 characters"),
});

type ProfileForm = z.infer<typeof profileSchema>;

function toForm(user: User): ProfileForm {
  return {
    full_name: user.full_name,
    phone_number: user.phone_number ?? "",
    dzongkhag: user.dzongkhag ?? "",
    bio: user.bio ?? "",
    skills: user.skills ?? "",
  };
}

function ProfileDetails({ user }: { user: User }) {
  const updateProfile = useUpdateProfile();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<ProfileForm>({ resolver: zodResolver(profileSchema), defaultValues: toForm(user) });

  const onSubmit = handleSubmit((data) =>
    updateProfile.mutate(
      {
        full_name: data.full_name,
        phone_number: data.phone_number || null,
        dzongkhag: data.dzongkhag || null,
        bio: data.bio || null,
        skills: data.skills || null,
      },
      {
        onSuccess: (saved) => {
          reset(toForm(saved));
          toast.success("Profile saved");
        },
      },
    ),
  );

  return (
    <form onSubmit={onSubmit} className={CARD_CLASS}>
      <h2 className="font-headline-md text-headline-md text-on-surface">Your details</h2>
      <p className="font-body-md text-sm text-on-surface-variant">
        Other members can see your name, dzongkhag, bio and skills. Only admins and the organizers
        of events you sign up for can see your email and phone number.
      </p>

      <div className="space-y-xs">
        <Label htmlFor="email">Email</Label>
        <Input id="email" type="email" value={user.email} disabled readOnly />
      </div>
      <div className="grid gap-md sm:grid-cols-2">
        <div className="space-y-xs">
          <Label htmlFor="full_name">Full name</Label>
          <Input id="full_name" autoComplete="name" {...register("full_name")} />
          {errors.full_name && <p className="text-sm text-error">{errors.full_name.message}</p>}
        </div>
        <div className="space-y-xs">
          <Label htmlFor="phone_number">Phone number (optional)</Label>
          <Input
            id="phone_number"
            type="tel"
            autoComplete="tel"
            placeholder="17123456"
            {...register("phone_number")}
          />
          {errors.phone_number && (
            <p className="text-sm text-error">{errors.phone_number.message}</p>
          )}
        </div>
      </div>
      <div className="space-y-xs">
        <Label htmlFor="dzongkhag">Dzongkhag (optional)</Label>
        <Select id="dzongkhag" {...register("dzongkhag")}>
          <option value="">Not set</option>
          {withCurrent(EVENT_DISTRICTS, user.dzongkhag).map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </Select>
      </div>
      <div className="space-y-xs">
        <Label htmlFor="bio">About you (optional)</Label>
        <Textarea
          id="bio"
          rows={4}
          placeholder="Tell us what causes you care about…"
          {...register("bio")}
        />
        {errors.bio && <p className="text-sm text-error">{errors.bio.message}</p>}
      </div>
      <div className="space-y-xs">
        <Label htmlFor="skills">Skills (optional)</Label>
        <Input id="skills" placeholder="First aid, driving, photography" {...register("skills")} />
        {errors.skills && <p className="text-sm text-error">{errors.skills.message}</p>}
      </div>

      {updateProfile.isError && (
        <p className="text-sm text-error">{getErrorMessage(updateProfile.error)}</p>
      )}
      <Button type="submit" disabled={!isDirty || updateProfile.isPending}>
        {updateProfile.isPending ? "Saving…" : "Save changes"}
      </Button>
    </form>
  );
}

const passwordSchema = z
  .object({
    current_password: z.string().min(1, "Enter your current password"),
    new_password: z
      .string()
      .min(8, "Password must be at least 8 characters")
      .max(128, "Password must be at most 128 characters"),
    confirm: z.string(),
  })
  .refine((data) => data.confirm === data.new_password, {
    message: "The two new passwords don't match",
    path: ["confirm"],
  });

type PasswordForm = z.infer<typeof passwordSchema>;

const PASSWORD_FIELDS = [
  { name: "current_password", label: "Current password", autoComplete: "current-password" },
  { name: "new_password", label: "New password", autoComplete: "new-password" },
  { name: "confirm", label: "New password again", autoComplete: "new-password" },
] as const;

function ChangePassword() {
  const changePassword = useChangePassword();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<PasswordForm>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { current_password: "", new_password: "", confirm: "" },
  });

  const onSubmit = handleSubmit(({ current_password, new_password }) =>
    changePassword.mutate(
      { current_password, new_password },
      {
        onSuccess: () => {
          reset();
          toast.success("Password changed", "Your other devices have been logged out.");
        },
      },
    ),
  );

  return (
    <form onSubmit={onSubmit} className={CARD_CLASS}>
      <h2 className="font-headline-md text-headline-md text-on-surface">Change password</h2>
      {PASSWORD_FIELDS.map(({ name, label, autoComplete }) => (
        <div key={name} className="space-y-xs">
          <Label htmlFor={name}>{label}</Label>
          <Input id={name} type="password" autoComplete={autoComplete} {...register(name)} />
          {errors[name] && <p className="text-sm text-error">{errors[name]?.message}</p>}
        </div>
      ))}
      {changePassword.isError && (
        <p className="text-sm text-error">{getErrorMessage(changePassword.error)}</p>
      )}
      <Button type="submit" disabled={changePassword.isPending}>
        {changePassword.isPending ? "Changing…" : "Change password"}
      </Button>
    </form>
  );
}

export default function ProfilePage() {
  const { data: user, isError } = useCurrentUser();

  return (
    <main className="min-h-screen bg-background px-margin-mobile md:px-margin-desktop py-xl">
      <div className="mx-auto max-w-2xl space-y-lg">
        <h1 className="font-display-lg text-headline-lg md:text-display-lg text-on-surface">
          My Profile
        </h1>
        {isError && (
          <p className="font-body-md text-body-md text-error">
            We couldn&apos;t load your profile. Refresh the page to try again.
          </p>
        )}
        {!user && !isError && (
          <p className="font-body-md text-body-md text-on-surface-variant">Loading your profile…</p>
        )}
        {user && (
          <>
            <ProfileDetails user={user} />
            <ChangePassword />
          </>
        )}
      </div>
    </main>
  );
}
