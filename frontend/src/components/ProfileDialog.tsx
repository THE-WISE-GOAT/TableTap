import { useEffect, useRef, useState, type FormEvent } from "react";
import { PasswordInput } from "./ui/PasswordInput";
import { mediaUrl } from "../lib/api";
import { monogram } from "../lib/branding";
import {
  Button,
  ErrorNote,
  Field,
  Modal,
  inputClass,
} from "../pages/staff/ui";

export type ProfileUser = {
  full_name: string;
  email: string;
  avatar_url?: string | null;
  role?: string;
};

type ProfileDialogProps = {
  open: boolean;
  onClose: () => void;
  user: ProfileUser;
  onSaveName: (
    fullName: string,
  ) => Promise<{ full_name: string; avatar_url: string | null }>;
  onUploadAvatar: (
    file: File,
  ) => Promise<{ full_name: string; avatar_url: string | null }>;
  onChangePassword: (
    currentPassword: string,
    newPassword: string,
  ) => Promise<void>;
};

const MAX_AVATAR_BYTES = 5 * 1024 * 1024;
const AVATAR_TYPES = ["image/jpeg", "image/png", "image/webp"];

/**
 * The signed-in user's own profile: display name, picture and password.
 *
 * Every field calls the portal's own API; nothing here can change a role,
 * email or tenant. The current password is always required to set a new one.
 */
export function ProfileDialog({
  open,
  onClose,
  user,
  onSaveName,
  onUploadAvatar,
  onChangePassword,
}: ProfileDialogProps) {
  const [name, setName] = useState(user.full_name);
  const [avatarUrl, setAvatarUrl] = useState(user.avatar_url ?? null);
  const [nameBusy, setNameBusy] = useState(false);
  const [nameError, setNameError] = useState<string | null>(null);
  const [nameMessage, setNameMessage] = useState<string | null>(null);
  const [avatarBusy, setAvatarBusy] = useState(false);
  const [avatarError, setAvatarError] = useState<string | null>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordBusy, setPasswordBusy] = useState(false);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [passwordMessage, setPasswordMessage] = useState<string | null>(null);
  const [imageBroken, setImageBroken] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  // Reset the form when the dialog opens, not whenever the session's user
  // object changes: saving the name or the photo must not clear the password
  // fields or the success message the person is reading.
  const wasOpen = useRef(false);

  useEffect(() => {
    if (!open) {
      wasOpen.current = false;
      return;
    }
    if (wasOpen.current) return;
    wasOpen.current = true;
    setName(user.full_name);
    setAvatarUrl(user.avatar_url ?? null);
    setNameError(null);
    setNameMessage(null);
    setAvatarError(null);
    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
    setPasswordError(null);
    setPasswordMessage(null);
  }, [open, user.full_name, user.avatar_url]);

  useEffect(() => {
    setImageBroken(false);
  }, [avatarUrl]);

  const preview = mediaUrl(avatarUrl);

  async function saveName(event: FormEvent) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed.length < 1) {
      setNameError("Enter a display name.");
      return;
    }
    setNameBusy(true);
    setNameError(null);
    setNameMessage(null);
    try {
      const updated = await onSaveName(trimmed);
      setName(updated.full_name);
      setAvatarUrl(updated.avatar_url);
      setNameMessage("Display name updated.");
    } catch (error) {
      setNameError(
        error instanceof Error ? error.message : "The name could not be saved.",
      );
    } finally {
      setNameBusy(false);
    }
  }

  async function pickAvatar(file: File | undefined) {
    if (!file) return;
    setAvatarError(null);
    if (!AVATAR_TYPES.includes(file.type)) {
      setAvatarError("Choose a JPEG, PNG or WebP image.");
      return;
    }
    if (file.size > MAX_AVATAR_BYTES) {
      setAvatarError("The picture must be 5 MB or smaller.");
      return;
    }
    setAvatarBusy(true);
    try {
      const updated = await onUploadAvatar(file);
      setAvatarUrl(updated.avatar_url);
      setName(updated.full_name);
      setAvatarError(null);
    } catch (error) {
      setAvatarError(
        error instanceof Error
          ? error.message
          : "The picture could not be saved. Try again.",
      );
    } finally {
      setAvatarBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function savePassword(event: FormEvent) {
    event.preventDefault();
    setPasswordError(null);
    setPasswordMessage(null);
    if (!currentPassword) {
      setPasswordError("Enter your current password.");
      return;
    }
    if (newPassword.length < 8) {
      setPasswordError("The new password must have at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("The two new passwords do not match.");
      return;
    }
    setPasswordBusy(true);
    try {
      await onChangePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPasswordMessage("Password changed.");
    } catch (error) {
      setPasswordError(
        error instanceof Error
          ? error.message
          : "The password could not be changed.",
      );
    } finally {
      setPasswordBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Your profile"
      subtitle={user.email}
      footer={
        <div className="flex justify-end">
          <Button variant="secondary" onClick={onClose}>
            Close
          </Button>
        </div>
      }
    >
      <section className="flex flex-wrap items-center gap-4">
        <span className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-brand-600 text-xl font-black text-white shadow-sm">
          {preview && !imageBroken ? (
            <img
              src={preview}
              alt=""
              className="h-full w-full object-cover"
              onError={() => setImageBroken(true)}
            />
          ) : (
            monogram(user.full_name)
          )}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-stone-900 dark:text-stone-100">
            Profile picture
          </p>
          <p className="mt-0.5 text-[12px] leading-relaxed text-stone-500">
            JPEG, PNG or WebP. 5 MB max. Cropped to a square.
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              loading={avatarBusy}
              onClick={() => fileRef.current?.click()}
            >
              {preview ? "Change photo" : "Add photo"}
            </Button>
            {user.role ? (
              <span className="rounded-full bg-stone-100 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-stone-600">
                {user.role}
              </span>
            ) : null}
          </div>
          <input
            ref={fileRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(event) => void pickAvatar(event.target.files?.[0])}
          />
        </div>
      </section>
      {avatarError ? (
        <div className="mt-3">
          <ErrorNote message={avatarError} />
        </div>
      ) : null}

      <form className="mt-5" onSubmit={(event) => void saveName(event)}>
        <Field label="Display name">
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
            required
            autoComplete="name"
            className={inputClass}
          />
        </Field>
        <div className="mt-2 flex items-center gap-3">
          <Button type="submit" size="sm" loading={nameBusy}>
            Save name
          </Button>
          {nameMessage ? (
            <span
              role="status"
              aria-live="polite"
              className="text-[12px] font-medium text-emerald-700 dark:text-emerald-300"
            >
              {nameMessage}
            </span>
          ) : null}
        </div>
        {nameError ? (
          <div className="mt-2">
            <ErrorNote message={nameError} />
          </div>
        ) : null}
      </form>

      <form
        className="mt-6 border-t border-stone-200 pt-4 dark:border-stone-800"
        onSubmit={(event) => void savePassword(event)}
      >
        <p className="text-[12px] font-semibold uppercase tracking-wide text-stone-500">
          Change password
        </p>
        <div className="mt-2 space-y-3">
          <Field label="Current password">
            <PasswordInput
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              className={inputClass}
              autoComplete="current-password"
              required
            />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="New password" hint="At least 8 characters">
              <PasswordInput
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
                className={inputClass}
                minLength={8}
                autoComplete="new-password"
                required
              />
            </Field>
            <Field label="Confirm new password">
              <PasswordInput
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                className={inputClass}
                minLength={8}
                autoComplete="new-password"
                required
              />
            </Field>
          </div>
        </div>
        <div className="mt-3 flex items-center gap-3">
          <Button type="submit" loading={passwordBusy}>
            Change password
          </Button>
          {passwordMessage ? (
            <span
              role="status"
              aria-live="polite"
              className="text-[12px] font-medium text-emerald-700 dark:text-emerald-300"
            >
              {passwordMessage}
            </span>
          ) : null}
        </div>
        {passwordError ? (
          <div className="mt-2">
            <ErrorNote message={passwordError} />
          </div>
        ) : null}
      </form>
    </Modal>
  );
}
